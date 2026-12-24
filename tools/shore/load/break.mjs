// Take away each file of public/shore in turn: the walk still opens, the walker
// stands, nothing falls through the ground, and only a warning is written.
//   ROOTS=... node tools/shore/load/break.mjs [part of a name] ...
import { readFileSync, existsSync } from 'node:fs'
import assert from 'node:assert/strict'
import { site, desk } from './site.mjs'

const roots=(process.env.ROOTS ?? 'dist').split(';').filter(Boolean)
const index=JSON.parse(readFileSync(roots.map(r=>r+'/shore/index.json').find(existsSync)))
const only=process.argv.slice(2)
// The ground at Trail 6 as if every tile of one level were its own file, and the rest one by one.
const groups=[['index.json',p=>p==='/shore/index.json']]
for (const file of Object.keys(index.files)) if (!/^ground\/[01]\//.test(file)) groups.push([file,p=>p==='/shore/'+file])
if (Object.keys(index.files).some(f=>/^ground\/0\//.test(f))) groups.push(['ground/0 one tile',p=>p.startsWith('/shore/ground/0/-5_3')],
  ['ground/0 all',p=>p.startsWith('/shore/ground/0/')],['ground/1 one tile',p=>p.startsWith('/shore/ground/1/-2_0')],['ground/1 all',p=>p.startsWith('/shore/ground/1/')])
groups.push(['everything',p=>p.startsWith('/shore/')])
const s=await site(), bad=[]
try {
  for (const [name,test] of groups) {
    if (only.length && !only.some(part=>name.includes(part))) continue
    let asked=false
    s.missing=p=>test(p) && (asked=true)
    const page=await s.open(desk,'renderer=original&light=sun&lod=low&pose=-566,0,509,1.66,0')
    await s.quiet(page,8000)
    const result=await page.evaluate(async()=>{
      if (document.getElementById('retry')?.hidden===false) return {text:'the page gave up: '+document.getElementById('status')?.textContent}
      const {view,ground,scene,camera}=campus, start=view.position.clone(), T={Raycaster:null}
      // Rows of points on the beach and slope around: is there ground to stand on, and is one mesh of ground there to see?
      const holes=[]
      for (let x=-660;x<=-470;x+=10) for (let z=420;z<=600;z+=10) if (!ground.sample(x,z)) holes.push([x,z])
      view.yaw=-1.6
      let most=0
      for (let k=0;k<8 && most<3;k++) {
        view.yaw=k*Math.PI/4
        for (let i=0;i<120;i++) view.update(1/30,0,1,false)
        most=Math.max(most,Math.hypot(view.position.x-start.x,view.position.z-start.z))
      }
      return {holes,most,y:view.position.y}
    })
    const errors=page.log.filter(t=>t.startsWith('error'))
    const ok=!result.text && !errors.length && result.most>=3 && !result.holes.length
    if (!ok) bad.push(name)
    console.log(ok ? 'holds' : 'BREAKS',name+(asked ? '' : ' (not asked for here)'),result.text ?? `${result.holes.length} holes, walks ${result.most.toFixed(1)} m`,
      page.log.slice(0,3).map(t=>t.slice(0,160)))
    await Promise.race([page.close(),new Promise(done=>setTimeout(done,8000))])
  }
} finally { await s.close() }
assert.deepEqual(bad,[],'The walk breaks without these files')
