"""Cold-start replay with integer accounting and next-open execution."""
import gzip
import json
from pathlib import Path
from statistics import mean, median
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT.parent / 'u-luna-dev-clean-hourly-solana-7ff27998-kit/dataset'
START = 10_000_000_000


def replay(frames, symbols, bot):
    scales = {x['symbol']: 10 ** (x['price_scale'] + x['qty_scale'] - 6)
              for x in symbols}
    cash = peak = START
    trades = worst = 0
    book = {}
    pending = []
    if bot:
        proc = subprocess.Popen(['node', str(ROOT / 'main.ts')], text=True,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE)

        def send(kind, **fields):
            print(json.dumps(dict(type=kind, **fields)), file=proc.stdin, flush=True)

        send('hello', protocol='agent-fun/bars-replay/v1', seed='0', symbols=symbols,
             capital=dict(quote='USDC', quote_scale=6, quote_units=str(START)),
             bar_interval='1h', first_close_ms=frames[0][0]['t'], warmup_bars=0,
             caps=dict(max_weight_bps=2500, max_orders_per_bar=16, max_open_positions=10,
                       min_notional_quote_units='1000000'),
             fees=dict(fee_bps=10, slippage_bps=5), latency_bars=1)
    for i, bars in enumerate(frames):
        prices = {b['symbol']: b for b in bars}
        fills = []
        for order in pending:
            s = order['symbol']
            price = int(prices[s]['o'])
            scale = scales[s]
            held, cost = book.get(s, (0, 0))
            if order['side'] == 'buy':
                amount = int(order['notional_quote_units'])
                paid = amount + (amount * 15 + 9999) // 10000
                assert paid <= cash and amount >= 1_000_000
                qty = amount * scale // price
                book[s] = held + qty, cost + paid
                cash -= paid
            else:
                assert order['side'] == 'sell'
                qty = int(order['qty'])
                assert 0 < qty <= held
                amount = qty * price // scale
                if amount < 1_000_000:
                    continue
                cash += amount * 9985 // 10000
                if qty == held:
                    del book[s]
                else:
                    book[s] = held - qty, cost * (held - qty) // held
            fills.append(dict(order, qty=str(qty), price=str(price)))
        trades += len(fills)
        equity = cash + sum(q * int(prices[s]['c']) // scales[s]
                            for s, (q, _) in book.items())
        peak = max(peak, equity)
        worst = max(worst, 100 * (1 - equity / peak))
        if bot:
            account = dict(cash_quote_units=str(cash), equity_quote_units=str(equity),
                           positions=[dict(symbol=s, qty=str(q), cost_quote_units=str(c))
                                      for s, (q, c) in book.items()])
            send('batch', seq=i, t=bars[0]['t'], bars=bars, fills=fills, account=account)
            reply = json.loads(proc.stdout.readline())
            assert reply['type'] == 'reply' and reply['seq'] == i
            pending = reply['orders']
            assert len(pending) <= 16
            reserved = 0
            for order in pending:
                if order['side'] == 'buy':
                    s = order['symbol']
                    n = int(order['notional_quote_units'])
                    reserved += (n * 10015 + 9999) // 10000
                    assert n + book.get(s, (0,))[0] * int(prices[s]['c']) // scales[s] <= equity // 4
            assert reserved <= cash
        else:
            pending = [dict(side='buy', symbol=s,
                            notional_quote_units=str(START * 10000 // (10015 * len(scales)) - 1))
                       for s in scales] if i == 0 else []
    if bot:
        send('done', seq=len(frames), reason='end', account=account)
        proc.stdin.close()
        assert proc.wait(timeout=5) == 0
        assert not proc.stdout.read()
    return 100 * (equity / START - 1), trades, worst


def main(path):
    symbols = json.loads((path / 'manifest.json').read_text())['symbols']
    series = []
    for x in symbols:
        with gzip.open(path / x['file'], 'rt') as stream:
            series.append([dict(json.loads(line), symbol=x['symbol']) for line in stream])
    data = list(zip(*series, strict=True))
    assert all(len({b['t'] for b in bars}) == 1 for bars in data)
    print('window    bot%     BH%  excess pp   trades   maxDD%')
    rolling = []
    for start in [None, *range(0, len(data)-71, 8)]:
        frames = data if start is None else data[start:start+72]
        pnl, trades, dd = replay(frames, symbols, True)
        bh = replay(frames, symbols, False)[0]
        label = 'full' if start is None else str(start)
        print(f'{label:6} {pnl:7.3f} {bh:7.3f} {pnl-bh:9.3f} {trades:8} {dd:8.3f}')
        if start is not None:
            rolling.append((pnl, bh, pnl-bh, trades, dd))
    p, b, e, t, d = zip(*rolling)
    print(f'Rolling means {mean(p):.3f}% vs {mean(b):.3f}%, excess {mean(e):.3f} pp, '
          f'wins {mean(x>0 for x in e):.1%}, median excess {median(e):.3f} pp, '
          f'trades {min(t)}–{max(t)}, worst DD {max(d):.3f}%')


if __name__ == '__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT)
