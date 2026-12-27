// A far version of the tool and a few faces that it cannot make: letters and small things as flat plates.
//   node add.mjs <built folder> CODE ...    writes ../hand/<CODE>/<CODE>.glb
// add.json: "CODE": [{ink, box, size: at least this long, on: colour behind letters, both: also the back, every: only each nth}]
import fs from 'node:fs'
import {join} from 'node:path'
import {pieces} from './pieces.mjs'
import {plate} from './plate.mjs'
const T='../../../'
const {open,openFar}=await import(T+'mesh.mjs'), {marked}=await import(T+'glass.mjs'), {writeOrdered}=await import('./write.mjs')
const here=import.meta.dirname, P=(process.env.DATA ?? 'public/')+'buildings/', rows=JSON.parse(fs.readFileSync(P+'index.json')), [,,from,...codes]=process.argv, rules=JSON.parse(fs.readFileSync(join(here,'add.json')))
for (const c of codes) {
  const row=rows.find(r=>r.code===c), g=open(P+row.uid+'.bin'), built=JSON.parse(fs.readFileSync(join(here,from,'index.json'))).find(r=>r.uid===row.uid)
  const far=openFar(join(here,from)+'/',JSON.parse(fs.readFileSync(join(here,from,'horizon/index.json')))[row.uid]), seen=marked(built,far,1)
  const position=[...far.position], normal=[...far.normal], finish=[...far.finish], index=[...far.index], list=pieces(g).list, kinds=['plaster','glass','metal','roof','masonry','timber','granite','brick']
  for (const rule of rules[c]) {
    const B=rule.box, some=list.filter(q=>{
      if (q.ink!==rule.ink || Math.max(...q.size)<(rule.size ?? 0)) return false
      const v=3*g.index[3*q.t[0]]
      return [0,1,2].every(i=>g.position[v+i]>B[i] && g.position[v+i]<B[i+3])
    }).filter((_,i)=>i%(rule.every ?? 1)===0)
    for (const q of some) for (const f of plate(g,q,rule)) {
      const at=position.length/3
      for (const x of f.points) {position.push(...x); normal.push(...f.n.map(x=>Math.round(127*x))); finish.push(...f.ink,kinds.indexOf(rule.ink.split(' ')[0]))}
      index.push(at,at+1,at+2,at,at+2,at+3)
    }
    console.log(c,rule.ink,some.length,'pieces')
  }
  fs.mkdirSync(join(here,'../hand',c),{recursive:true})
  writeOrdered(join(here,'../hand',c,c+'.glb'),{position:Float32Array.from(position),normal:Int8Array.from(normal),finish:Uint8Array.from(finish),index:Uint32Array.from(index)},c,t=>t<far.count/3 ? seen[t] : 0)
  console.log(c,far.count/3,'and',index.length/3-far.count/3)
}
