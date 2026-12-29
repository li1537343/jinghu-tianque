const fs=require('fs')
const spec=JSON.parse(fs.readFileSync('plan.json','utf8'))
const W=1920,H=1080,seconds=spec.length,clamp=x=>Math.min(1,Math.max(0,x)),ease=x=>{let a=clamp(x);return a*a*(3-2*a)}
const cfg={count:14,score:{space:"canvas",paths:spec.paths}}
let seed=736
planSwarm(()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296))
flights.forEach(p=>p.index=p.pen)
let out=Array.from({length:spec.count},(_,i)=>poses(i/spec.fps).map(q=>[...q.tip,q.index,q.opacity,q.press,q.tilt,...(q.pulse||[0,0,1]),q.role]))
fs.writeFileSync('movement.json',JSON.stringify(out))
