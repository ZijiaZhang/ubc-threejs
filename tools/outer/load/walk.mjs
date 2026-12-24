// Walk the homes, the village and their streets with the page's own walker:
//   ROOTS='<folder with outer/>;<clone>/public;<shore>/public' node tools/outer/load/walk.mjs [lines] [random] [links] [-v] [box=x0,z0,x1,z1]
// lines   every road and path line near new things, one way; a stop counts only if the way is open without them
// random  500 landings anywhere there: the visitor must get 4 m away and never stand inside a house
// links   1000 old addresses inside the new houses: the page must find a place beside them
import assert from 'node:assert/strict'
import { readFileSync, existsSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { places } from '../../walk-world.mjs'

const roots=(process.env.ROOTS ?? 'public').split(';').filter(Boolean)
const find=file=>roots.map(r=>r+'/'+file).find(f=>existsSync(f))
globalThis.fetch=async url=>{
  const f=find(String(url).slice(2).split('?')[0])
  return f ? new Response(readFileSync(f)) : new Response(null,{status:404})
}
const args=process.argv.slice(2), loud=args.includes('-v'), only=args.filter(a=>/^[a-z]+$/.test(a))
const wanted=name=>!only.length || only.includes(name)
const box=args.find(a=>a.startsWith('box='))?.slice(4).split(',').map(Number)

const T=await import('three')
const {terrainCells}=await import('../../../src/terrain-cells.js')
const {createProps}=await import('../../../src/props.js')
const {createBuildings}=await import('../../../src/buildings.js')
const {json}=await import('../../../src/assets.js')
const {restoreRows}=await import('../../../src/plant-codec.js')
const {decodeCovered,decodeBarriers}=await import('../../../src/covered.js')
const {walker,footprints}=await import('../../../src/walk.js')
const {shoreGround}=await import('../../../src/shore-ground.js')
const {shoreWalk}=await import('../../../src/shore-walk.js')
const {decodeWalk}=await import('../../../src/shore-codec.js')
const {outlineRings}=await import('../../../src/outer-codec.js')
const {besideHouses}=await import('../../../src/outer-walk.js')

const open=file=>{const b=gunzipSync(readFileSync(find(file)));return b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}
const scene=new T.Scene(), camera=new T.PerspectiveCamera(62,1.6,.11,900)
const renderer={capabilities:{getMaxAnisotropy:()=>1},info:{render:{frame:0}},shadowMap:{}}
const strip=shoreGround(scene,new T.MeshBasicMaterial())
const ground=terrainCells(scene,await json('./ground/cells/index.json?v=beaty'),new T.MeshBasicMaterial(),
  {update() {}},{update() {},clear() {}},()=>1,strip)
const props=await createProps(scene,renderer,{},()=>{})
const buildings=await createBuildings(scene,renderer,{},camera)

// Trunks of the campus trees, as trees.js stops the walker at them.
const manifest=await json('./trees/cells/index.json'), n=manifest.trees
const layout={species:0,roots:n+(-n&3),count:manifest.count}
layout.axes=layout.roots+12*n
const data=new ArrayBuffer(layout.axes+18*n)
restoreRows(data,layout,open('trees/cells/trunks.bin'),0)
const kind=new Uint8Array(data,0,n), root=new Float32Array(data,layout.roots,3*n), axes=new Int16Array(data,layout.axes,9*n)
const trunks=new Map(), cell=(x,z)=>Math.floor(x/8)*4096+Math.floor(z/8)
for (let i=0;i<n;i++) {
  const name=manifest.models[kind[i]&127]?.name ?? 'Oak', scale=Math.hypot(axes[9*i],axes[9*i+6])/2048
  const r=name.includes('jacaranda') ? .64 : name.includes('Oak') ? .52 : name.includes('fir_tree') ? .245 : name.includes('sapling') ? .12 : .067
  const id=cell(root[3*i],root[3*i+2])
  if (!trunks.has(id)) trunks.set(id,[])
  trunks.get(id).push([root[3*i],root[3*i+2],(.23+Math.min(.74,Math.max(.048,r*scale)))**2])
}
const trees={blocked(x,z) {
  for (const u of [x-1,x+1]) for (const v of [z-1,z+1])
    for (const [a,b,r] of trunks.get(cell(u,v)) ?? []) if ((x-a)**2+(z-b)**2<r) return true
  return false
}}
const shore=shoreWalk(['things','built','woods'].filter(k=>find(`shore/${k}/walk.bin`)).map(k=>decodeWalk(open(`shore/${k}/walk.bin`))))
const covered=decodeCovered(new Uint8Array(open('ground/covered.bin')).buffer), barrier=decodeBarriers(new Uint8Array(open('ground/barriers.bin')).buffer)

const index=JSON.parse(readFileSync(find('outer/index.json'))), rings=outlineRings(index), houses=rings.map(ring=>({polygons:[ring]}))
const rows=index.files['walk.bin'] ? decodeWalk(open('outer/walk.bin')) : null, outer=shoreWalk(rows ? [rows] : [])
const old=footprints(places.buildings), walls=footprints([...places.buildings,...houses]), ours=footprints(houses)
const view=walker(camera,{ground,props,buildings,trees,shore,outer},walls,{covered,barrier})
const before=walker(camera,{ground,props,buildings,trees,shore},old,{covered,barrier})

let here=[1e9,0]
async function around(x,z) {
  if (Math.hypot(x-here[0],z-here[1])<9) return
  here=[x,z]
  const p=Object.assign(new T.Vector3(x,0,z),{yaw:0,travelYaw:0})
  await Promise.all([ground.update(p,false),buildings.update(p,false),props.update(p,false)])
}
// Squares of 16 m that hold something new. Only there a line can be shut by us.
const squares=new Set(), square=(x,z)=>Math.floor(x/16)*4096+Math.floor(z/16)
const mark=(ax,az,bx,bz)=>{
  const k=Math.max(1,Math.ceil(Math.hypot(bx-ax,bz-az)/8))
  for (let i=0;i<=k;i++) for (const u of [-6,6]) for (const v of [-6,6]) squares.add(square(ax+(bx-ax)*i/k+u,az+(bz-az)*i/k+v))
}
for (const ring of rings) ring.forEach(([x,z],i)=>mark(x,z,...ring[(i+1)%ring.length]))
if (rows) for (let i=0;i<rows.n;i++) mark(rows.line[6*i],rows.line[6*i+1],rows.line[6*i+3],rows.line[6*i+4])
const near=(x,z)=>squares.has(square(x,z)) && (!box || x>box[0] && z>box[1] && x<box[2] && z<box[3])

const bad=[], t0=Date.now()
// Follow a piece of a line, steering at a point 1.5 m ahead. Gives the place of a stop.
async function follow(w,points) {
  await around(...points[0])
  if (!w.enter({x:points[0][0],z:points[0][1],yaw:0,pitch:0})) return points[0]
  // Something stands on the line itself where it begins.
  if (Math.hypot(w.position.x-points[0][0],w.position.z-points[0][1])>1.3) return points[0]
  let stuck=0
  for (let next=1;next<points.length;) {
    const {x,z}=w.position
    if (Math.hypot(points[next][0]-x,points[next][1]-z)<.7) {next++;stuck=0;continue}
    await around(x,z)
    const [a,b]=points[next], side=stuck>15 ? Math.sin((stuck-15)/12)*1.2 : 0
    w.yaw=Math.atan2(x-a,z-b)+side
    w.update(1/15,0,1,true)
    const left=Math.hypot(a-w.position.x,b-w.position.z)
    if (left<Math.hypot(a-x,b-z)-.03) stuck=Math.max(0,stuck-1)
    else stuck++
    // Rounding a post or a bush is fine, a whole house on the line is not.
    if (Math.min(...points.slice(Math.max(0,next-4),next+5).map(p=>Math.hypot(p[0]-x,p[1]-z)))>2.5) return points[next]
    if (stuck>150) {
      // Something may stand on the point itself: the next one counts too.
      if (next+1<points.length && Math.hypot(points[next][0]-x,points[next][1]-z)<1.6) {next++;stuck=0;continue}
      return [x,z]
    }
  }
}
if (wanted('lines')) {
  let length=0, shut=0, same=0
  for (const [name,lines] of [['road',places.roads],['path',places.paths]]) for (const [number,line] of lines.entries()) {
    // Points every 1.5 m, only the runs near new things.
    let run=[]
    const runs=[]
    for (let k=1;k<line.length;k++) {
      const [ax,az]=line[k-1], [bx,bz]=line[k], d=Math.hypot(bx-ax,bz-az), m=Math.max(1,Math.ceil(d/1.5))
      for (let i=k===1 ? 0 : 1;i<=m;i++) {
        const x=ax+(bx-ax)*i/m, z=az+(bz-az)*i/m
        if (near(x,z)) run.push([x,z])
        else if (run.length) {runs.push(run);run=[]}
      }
    }
    if (run.length) runs.push(run)
    for (const points of runs) {
      if (points.length<2) continue
      length+=1.5*(points.length-1)
      const stop=await follow(view,points)
      if (!stop) continue
      if (await follow(before,points)) {same++;continue}
      shut++
      const [x,z]=stop
      bad.push(`${name} ${number} stops at ${x.toFixed(1)} ${z.toFixed(1)}`)
    }
  }
  console.log(`lines: ${(length/1000).toFixed(1)} km near new things, ${shut} stops from them, ${same} that were there before, ${((Date.now()-t0)/1000).toFixed(0)} s`)
}
let seed=5
const random=()=>(seed=(seed*16807)%2147483647)/2147483647
if (wanted('random')) {
  const list=[...squares]
  let count=0, held=0, none=0, inside=0, moved=0
  while (count<500) {
    const s=list[Math.floor(random()*list.length)], j=((s%4096)+4096+2048)%4096-2048, i=(s-j)/4096
    const x=(i+random())*16, z=(j+random())*16
    if (!near(x,z) || old(x,z)) continue
    await around(x,z)
    if (!ground.sample(x,z) || !before.enter({x,z,yaw:0,pitch:0})) continue
    count++
    const place=besideHouses({x,z,yaw:0,pitch:0},places,walls,houses)
    if (place.x!==x) moved++
    await around(place.x,place.z)
    if (!view.enter(place)) {none++;bad.push(`no place to stand for ${x.toFixed(1)} ${z.toFixed(1)}`);continue}
    const a=view.position.x, b=view.position.z
    if (ours(a,b,0)) {inside++;bad.push(`stands inside a house at ${a.toFixed(1)} ${b.toFixed(1)}`)}
    let most=0
    for (let d=0;d<8 && most<4;d++) {
      view.enter(place)
      view.yaw=d*Math.PI/4
      for (let k=0;k<150;k++) view.update(1/30,0,1,false)
      most=Math.max(most,Math.hypot(view.position.x-a,view.position.z-b))
    }
    if (most<4) {held++;bad.push(`held at ${x.toFixed(1)} ${z.toFixed(1)}, ${most.toFixed(1)} m of freedom`)}
  }
  console.log(`random: 500 landings, ${moved} moved out of a house, ${held} held, ${none} without a place, ${inside} inside a house`)
}
if (wanted('links')) {
  let count=0, far=0
  for (let tries=0;count<1000 && tries<20000;tries++) {
    const ring=rings[Math.floor(random()*rings.length)], xs=ring.map(p=>p[0]), zs=ring.map(p=>p[1])
    const x=Math.min(...xs)+random()*(Math.max(...xs)-Math.min(...xs)), z=Math.min(...zs)+random()*(Math.max(...zs)-Math.min(...zs))
    if (!footprints([{polygons:[ring]}])(x,z,0) || box && !near(x,z)) continue
    count++
    const place=besideHouses({x,z,yaw:0,pitch:0},places,walls,houses)
    assert(place.x!==x || place.z!==z)
    far=Math.max(far,Math.hypot(place.x-x,place.z-z))
    if (walls(place.x,place.z)) bad.push(`link ${x.toFixed(1)} ${z.toFixed(1)} ends in a wall`)
    if (count%10===0) {
      await around(place.x,place.z)
      if (!view.enter(place) || ours(view.position.x,view.position.z,0)) bad.push(`link ${x.toFixed(1)} ${z.toFixed(1)} finds no place`)
    }
  }
  console.log(`links: ${count} addresses inside new houses, moved ${far.toFixed(0)} m at most`)
}
console.log(`${((Date.now()-t0)/1000).toFixed(0)} s, ${bad.length ? bad.length+' wrong:\n  '+bad.slice(0,loud ? 1e9 : 40).join('\n  ') : 'everything open'}`)
process.exitCode=bad.length ? 1 : 0
