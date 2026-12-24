// Does the ground that the page draws stay under the treads of the five stairs?
//   ROOTS='<clone>/public;<project>/public' node tools/shore/built/stairground.mjs <points.json> [most metres above, default -.03]
// points.json is S/shore/d/course-points.json, written by every run of build.py: [stair|metre|side, x, z, y of the tread]
import { readFileSync, existsSync } from 'node:fs'
const roots=(process.env.ROOTS ?? 'public').split(';'), find=f=>roots.map(r=>r+'/'+f).find(existsSync)
globalThis.fetch=async u=>{const f=find(String(u).slice(2).split('?')[0]);return f ? new Response(readFileSync(f)) : new Response(null,{status:404})}
// The page falls back to the old ground when the shore does not load. Numbers from that mean nothing.
for (const k of ['warn','error']) {const old=console[k];console[k]=(...a)=>{old(...a);if (/old ground/.test(a.join(' '))) {console.log('INVALID: the shore ground did not load');process.exit(2)}}}
const T=await import('three')
const {shoreGround}=await import('../../../src/shore-ground.js')
const {terrainCells}=await import('../../../src/terrain-cells.js')
const {json}=await import('../../../src/assets.js')
const scene=new T.Scene(), strip=shoreGround(scene,new T.MeshBasicMaterial())
const g=terrainCells(scene,await json('./ground/cells/index.json?v=beaty'),new T.MeshBasicMaterial(),{update() {}},{update() {},clear() {}},()=>1,strip)
const most=Number(process.argv[3] ?? -.03), stairs=new Map(); let at=[1e9,0]
for (const [name,x,z,y] of JSON.parse(readFileSync(process.argv[2]))) {
  if (Math.hypot(x-at[0],z-at[1])>9) {at=[x,z];await g.update(Object.assign(new T.Vector3(x,0,z),{yaw:0,travelYaw:0}),false)}
  const s=g.sample(x,z), [stair,metre]=name.split('|')
  if (!s) continue
  if (!stairs.has(stair)) stairs.set(stair,[])
  stairs.get(stair).push([Number(metre),s.y-y])
}
let bad=0
for (const [name,v] of stairs) {
  const over=v.filter(q=>q[1]>most), runs=[]
  for (const m of [...new Set(over.map(q=>Math.round(q[0])))].sort((a,b)=>a-b)) if (runs.length && m-runs.at(-1)[1]<=2) runs.at(-1)[1]=m; else runs.push([m,m])
  bad+=over.length
  console.log(name,(100*over.length/v.length).toFixed(1)+' % of the points covered, highest',Math.max(...v.map(q=>q[1])).toFixed(2)+' m over the tread,','metres',runs.map(r=>r.join('-')).join(' '))
}
process.exit(bad ? 1 : 0)
