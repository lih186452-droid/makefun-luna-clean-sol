import { createInterface } from 'node:readline'

const scale = new Map<string,bigint>()
const history = new Map<string,number[]>()
const entered = new Map<string,number>()
let warm = 0, peak = 0, trades = 0, pending = 0, previous = 0
const mean = (a:number[]) => a.reduce((s,x)=>s+x,0)/a.length

function decide(m:any) {
  const orders:any[] = []
  const hour = m.seq - warm
  const a = m.account
  const equity = Number(a.equity_quote_units)
  peak = Math.max(peak,equity)
  const dd = 1-equity/peak
  let cash = Number(a.cash_quote_units)
  trades += m.fills?.filter(f=>f.status!=='rejected').length ?? pending
  const rows = m.bars.filter(b=>scale.has(b.symbol) && Number(b.c)>0).map(b=>{
    const s = b.symbol, p = Number(b.c)
    const h = history.get(s)!
    h.push(p)
    if(h.length>7) h.shift()
    const changes = h.slice(1).map((x,i)=>x/h[i]-1)
    const last = changes.at(-1) ?? 0
    const short = p/h[Math.max(0,h.length-4)]-1
    const trend = p/h[0]-1
    const gap = p/h.reduce((e,x)=>.7*e+.3*x)-1
    const vol = Math.sqrt(mean(changes.map(x=>x*x)) || 0)
    const down = changes.filter(x=>x<0).length/Math.max(1,changes.length)
    const score = .25*short + .15*trend - Math.max(-.035,gap)
      + (last>=0 ? .025*down : 0)
    const pos = a.positions.find(x=>x.symbol===s)
    const qty = BigInt(pos?.qty ?? 0)
    const value = Number(qty*BigInt(b.c)/scale.get(s)!)
    if(!qty) entered.delete(s)
    else if(!entered.has(s)) entered.set(s,hour)
    const age = hour-(entered.get(s) ?? hour)
    const gain = value/Number(pos?.cost_quote_units || 1)-1
    return {s,qty,value,age,gain,short,last,gap,vol,score}
  }).sort((x,y)=>y.score-x.score || (x.s<y.s?-1:1))
  if(!rows.length) return orders
  const breadth = rows.filter(x=>x.short>0).length/rows.length
  const stable = breadth>=.4 || breadth>previous
  previous = breadth
  if(hour<1) return orders
  const activity = hour>=48 && trades<8
  const rebalance = hour%8===1
  const budget = equity*(.3+.6*breadth)*(dd>=.10?.4:1)
  const selected = (activity ? rows : rows.filter(x=>x.last>-.018 && x.gap>-.05)).slice(0,4)
  let slots = a.positions.filter(p=>BigInt(p.qty)>0).length
  for(const x of rows) {
    const base = {symbol:x.s,client_id:'b'+m.seq+'-'+orders.length,max_slippage_bps:150}
    const held = x.qty>0n
    const chosen = selected.includes(x)
    const risk = ['FARTCOIN','POPCAT','WIF'].includes(x.s)?.8:1
    const target = budget/4*risk*Math.min(1,.015/Math.max(.001,x.vol))
    const exit = dd>=.16 || x.gain<=-.05 || x.gain>=.05 || x.age>=24
      || (x.age>=10 && x.gap<0 && x.gain<0)
      || (rebalance && !chosen && x.age>=6)
    if(held) {
      let qty = exit ? x.qty : 0n
      if(!exit && (rebalance || dd>=.10) && x.value>target+.06*equity)
        qty = x.qty*BigInt(Math.floor(x.value-target))/BigInt(x.value)
      if(activity && !qty)
        qty = x.value>=50000000 ? x.qty*25000000n/BigInt(x.value) : x.qty
      if(qty && x.value>=2000000)
        orders.push({...base,side:'sell',qty:String(qty)})
    } else if(hour<66 && slots<4 && dd<.16 && chosen &&
              ((stable && rebalance) || activity)) {
      const amount = Math.floor(Math.min(cash*.997,equity*.24,
        stable && rebalance ? target : 30000000))
      if(amount<20000000) continue
      orders.push({...base,side:'buy',notional_quote_units:String(amount)})
      cash -= Math.ceil(amount*1.002)
      slots++
    }
  }
  return orders
}

for await(const line of createInterface({input:process.stdin})) {
  if(!line.trim()) continue
  const m = JSON.parse(line)
  if(m.type==='hello') {
    warm = m.warmup_bars ?? 0
    peak = Number(m.capital.quote_units)
    for(const x of m.symbols) {
      scale.set(x.symbol,10n**BigInt(x.price_scale+x.qty_scale-m.capital.quote_scale))
      history.set(x.symbol,[])
    }
  } else if(m.type==='batch') {
    const orders = decide(m)
    pending = orders.length
    console.log(JSON.stringify({type:'reply',seq:m.seq,orders}))
  } else if(m.type==='done') {
    process.stdin.unref?.()
    break
  }
}
