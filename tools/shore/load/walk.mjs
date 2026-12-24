// Walk the shore with the page's own walker, ground, buildings and shore rows:
// every trail and stair both ways, the breakwater, the bridge, into the sea, and
// from 200 random points.
//   ROOTS='<clone>/public;<project>/public' node tools/shore/load/walk.mjs [trails] [random] [-v]
import { readFileSync, existsSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { places } from '../../walk-world.mjs'

const roots=(process.env.ROOTS ?? 'public').split(';').filter(Boolean)
const find=file=>roots.map(r=>r+'/'+file).find(f=>existsSync(f))
globalThis.fetch=async url=>{
  const f=find(String(url).slice(2).split('?')[0])
  return f ? new Response(readFileSync(f)) : new Response(null,{status:404})
}
const args=process.argv.slice(2), loud=args.includes('-v'), only=args.filter(a=>a!=='-v')
const wanted=name=>!only.length || only.includes(name)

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
const ids=restoreRows(data,layout,open('trees/cells/trunks.bin'),0)
const kind=new Uint8Array(data,0,n), root=new Float32Array(data,layout.roots,3*n), axes=new Int16Array(data,layout.axes,9*n)
if (existsSync(new URL('../../../src/shore-old-plants.js',import.meta.url))) (await (await import('../../../src/shore-old-plants.js')).oldPlants())(ids,root)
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
const shore=shoreWalk(['things','built','woods'].filter(k=>find(`shore/${k}/walk.bin`)).map(k=>({...decodeWalk(open(`shore/${k}/walk.bin`)),loose:k!=='built'})))
const covered=decodeCovered(new Uint8Array(open('ground/covered.bin')).buffer), barrier=decodeBarriers(new Uint8Array(open('ground/barriers.bin')).buffer)
const view=walker(camera,{ground,props,buildings,trees,shore},footprints(places.buildings),{covered,barrier})

let here=[1e9,0]
async function around(x,z) {
  if (Math.hypot(x-here[0],z-here[1])<9) return
  here=[x,z]
  const p=Object.assign(new T.Vector3(x,0,z),{yaw:0,travelYaw:0})
  await Promise.all([ground.update(p,false),buildings.update(p,false),props.update(p,false)])
}
// Why the last metre is shut, for the report.
function why(x,z,y) {
  const g=ground.sample(x,z), out=[`ground ${g ? g.y.toFixed(2)+' '+g.surface+' '+(g.y-y).toFixed(2) : 'none'}`]
  if (trees.blocked(x,z)) out.push('old trunk')
  const f=shore.floor(x,z,g?.y,y)
  if (f!==undefined) out.push('shore floor '+(f-y).toFixed(2))
  if (shore.blocked(x,z,f ?? g?.y ?? y)) {
    const i=Math.floor(x/128), j=Math.floor(z/128)
    const near=(shore.tiles.get((i+512)*1024+j+512) ?? []).flatMap(({set,tile})=>Array.from({length:tile.count},(_,k)=>{
      const r=tile.first+k, l=[...set.line.slice(6*r,6*r+6)]
      const dx=set.type[r] ? l[3]-l[0] : 0, dz=set.type[r] ? l[4]-l[1] : 0, t=Math.max(0,Math.min(1,((x-l[0])*dx+(z-l[1])*dz)/(dx*dx+dz*dz || 1)))
      const d=Math.hypot(l[0]+t*dx-x,l[1]+t*dz-z)-set.r[r]
      return {d,text:`type ${set.type[r]} ${l.map(v=>v.toFixed(2)).join(' ')} r ${set.r[r].toFixed(2)} h ${set.h[r].toFixed(2)}`}
    })).sort((a,b)=>a.d-b.d)[0]
    out.push('shore thing, probably '+near?.text)
  }
  if (props.blocked(x,z,g?.y ?? y)) out.push('prop')
  if (barrier(x,z,g?.y ?? y)) out.push('barrier')
  return out.join(', ')
}
// Where the feet would be, without the outlines of buildings, to look for a way.
function foot(x,z,y,perched=false,from) {
  if (trees.blocked(x,z)) return
  const g=ground.sample(x,z), paving=props.floor(x,z,g?.y ?? null,y), base=paving ?? g?.y
  const f=shore.floor(x,z,base,y) ?? base
  if (!Number.isFinite(f) || f-y>.33 || y-f>(perched ? 1 : .5) || g?.surface==='water' && f-g.y<.7) return
  if (props.blocked(x,z,f) || shore.blocked(x,z,f,from) || barrier(x,z,f)) return
  return f
}
// The shortest way on a 20 cm grid to the first place where done(x,z,y) holds, as points.
function route(done,reach=34) {
  const step=.2, {x:x0,z:z0}=view.position, n=Math.ceil(reach/step), side=2*n+1
  const seen=new Map(), start=n*side+n, y0=foot(x0,z0,view.position.y) ?? view.position.y
  seen.set(start,{y:y0,from:-1,cost:0})
  const rings=[[start]]
  for (let c=0;c<rings.length;c++) for (const at of rings[c] ?? []) {
    const here=seen.get(at)
    if (Math.floor(here.cost)!==c || here.done) continue
    here.done=true
    const i=at%side, j=Math.floor(at/side), x=x0+(i-n)*step, z=z0+(j-n)*step, high=shore.perch(x,z,here.y)
    if (done(x,z,here.y)) {
      const out=[]
      for (let k=at;k!==-1;k=seen.get(k).from) out.push([x0+(k%side-n)*step,z0+(Math.floor(k/side)-n)*step])
      return out.reverse()
    }
    for (const [di,dj] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]]) {
      const u=i+di, v=j+dj, k=v*side+u, cost=here.cost+(di && dj ? 14 : 10)
      if (u<0 || v<0 || u>=side || v>=side || (seen.get(k)?.cost ?? Infinity)<=cost) continue
      const mid=foot(x+di*step/2,z+dj*step/2,here.y,high,{x,z}), y=mid===undefined ? undefined : foot(x+di*step,z+dj*step,mid,high,{x:x+di*step/2,z:z+dj*step/2})
      if (y===undefined) continue
      seen.set(k,{y,from:at,cost})
      ;(rings[cost]??=[]).push(k)
    }
  }
  return null
}
// Along such a way with the real walker.
async function take(way) {
  for (let next=1,i=0,still=0;next<way.length;i++) {
    const {x,z}=view.position
    if (i%20===0) await around(x,z)
    while (next<way.length && Math.hypot(way[next][0]-x,way[next][1]-z)<.2) next++
    if (next>=way.length) break
    view.yaw=Math.atan2(x-way[next][0],z-way[next][1])
    view.update(1/30,0,1,false)
    still=Math.hypot(view.position.x-x,view.position.z-z)<.004 ? still+1 : 0
    if (still>40) return false
  }
  return true
}
// To the nearest such place. Where the walker sticks, look again from there.
async function go(done,reach) {
  let length=0
  for (let n=0;n<8;n++) {
    const way=route(done,reach)
    if (!way) return 0
    length+=way.length*.24
    if (await take(way)) return length
  }
  return 0
}
// Follow the points. A visitor steers around things, so may this one: when a
// point is closed the next ones count too, up to eight metres on.
async function follow(points,name) {
  await around(...points[0])
  if (!view.enter({x:points[0][0],z:points[0][1],yaw:0,pitch:0})) return {name,ok:false,text:'cannot stand at the start'}
  let next=1, stuck=0, search=0, far=0, jump=0, length=0, detour=0, y=view.position.y
  const from=Math.hypot(view.position.x-points[0][0],view.position.z-points[0][1])
  for (let i=0;next<points.length && i<60000;i++) {
    const {x,z}=view.position
    if (i%20===0) await around(x,z)
    let best=next
    for (let k=next;k<points.length && k<next+4;k++) if (Math.hypot(points[k][0]-x,points[k][1]-z)<1.1) best=k+1
    if (best>next) {next=best;stuck=0;continue}
    const [a,b]=points[next]
    // When stuck, try to pass left, then right, in wider and wider arcs.
    const side=stuck>30 ? Math.sin((stuck-30)/40)*Math.min(1.35,.4+stuck/300) : 0
    view.yaw=Math.atan2(x-a,z-b)+side
    view.update(1/30,0,1,false)
    const step=Math.hypot(view.position.x-x,view.position.z-z)
    length+=step
    const now=view.position.y
    jump=Math.max(jump,Math.abs(now-y))
    y=now
    const left=Math.hypot(a-view.position.x,b-view.position.z)
    if (far===0 || left<far-.02) {far=left;if (stuck<=30) stuck=0;else {stuck=Math.max(0,stuck-3);detour++}}
    else stuck++
    if (best!==next) far=0
    if (stuck===1) far=left
    if (stuck===90 && search<30) {
      // Look for a way round to one of the next points.
      search++
      // The last point may lie under a log.
      const goals=points.slice(next,next+8), end=points[points.length-1]
      const way=await go((x,z)=>goals.some(g=>Math.hypot(g[0]-x,g[1]-z)<(g===end ? 2.5 : .9)),60)
      if (way) {stuck=0;far=0;detour++;y=view.position.y;length+=way;if (Math.hypot(end[0]-view.position.x,end[1]-view.position.z)<3) next=points.length;continue}
    }
    if (stuck>300) {
      const {x,y,z}=view.position, d=Math.hypot(a-x,b-z)
      return {name,ok:false,text:`stops at ${x.toFixed(1)} ${y.toFixed(2)} ${z.toFixed(1)}, ${d.toFixed(1)} m before point ${next} of ${points.length} (${a} ${b}): `
        +[.3,.6].map(s=>why(x+(a-x)/d*s,z+(b-z)/d*s,y)).join(' | ')}
    }
  }
  return {name,ok:next>=points.length,text:`${length.toFixed(0)} m, steepest frame ${jump.toFixed(2)} m${from>1.2 ? ', starts '+from.toFixed(1)+' m beside' : ''}${detour ? ', walks round something' : ''}`}
}
let done=0, open2=0
const bad=[]
async function both(name,points) {
  for (const [way,p] of [['',points],[' back',points.toReversed()]]) {
    const r=await follow(p,name+way)
    done++
    if (r.ok) open2++
    else bad.push(r.name+': '+r.text)
    if (loud || !r.ok) console.log(r.ok ? 'open ' : 'SHUT ',r.name,r.text)
  }
}
const t0=Date.now()
if (wanted('trails')) {
  const trails=JSON.parse(readFileSync(new URL('trails.json',import.meta.url)))
  for (const [i,p] of trails.entries()) await both('trail '+i,p)
  console.log(`trails and stairs: ${open2} of ${done} ways open, ${((Date.now()-t0)/1000).toFixed(0)} s`)
}
if (wanted('breakwater')) await both('breakwater',[[-583,699],[-604,722],[-640,752],[-662,780],[-690,820],[-732,860],[-764,900],[-802,940],[-840,980],[-868,1020],[-892,1060],[-906,1100],[-916,1140],[-924,1180],[-926,1220],[-926,1260],[-916,1300],[-905,1330],[-930,1340],[-986,1380],[-1000,1391]])
if (wanted('bridge')) await both('creek bridge',[[1688,-1281],[1695,-1282.6],[1702.5,-1283.9],[1710,-1285],[1717,-1286]])
// The creek of Spanish Banks: up through the water to the bridge, and over it from bank to bank.
if (wanted('creek')) {
  await both('up the creek',[[1737,-1346],[1728,-1340],[1722.5,-1332],[1714,-1324],[1707,-1315.5],[1703,-1304],[1702.4,-1294]])
  await both('over the creek at its mouth',[[1744,-1343],[1734,-1341],[1727,-1339.5],[1719,-1341],[1711,-1346]])
  await both('through the creek below the bridge',[[1717,-1312],[1712,-1315],[1707,-1318],[1702,-1321],[1698,-1323]])
}
if (wanted('beach')) {
  await both('along Wreck Beach',[[-566,509],[-572,540],[-575,570],[-580,610],[-586,650],[-590,690]])
  await both('along Tower Beach',[[-603,-436],[-588,-450],[-575,-462],[-548,-480],[-520,-496],[-480,-515]])
  await both('along Acadia',[[834,-1443],[858,-1427],[880,-1427],[910,-1425],[950,-1421]])
}
// The way above goes round a trunk that stands on the steps. So the middle of every
// ramp and deck must be free too, half a metre to each side.
if (wanted('stairs')) {
  const {type,line,r}=decodeWalk(open('shore/built/walk.bin')), full=new Map()
  let asked=0
  for (let k=0;k<type.length;k++) {
    if (type[k]!==3 || [.46,1.4,1.5].some(w=>Math.abs(w-r[k])<.006)) continue   // the backs of the groynes and of the breakwater carry driftwood; the ways 'breakwater' and 'belt' test those
    const [ax,az,ay,bx,bz,by]=line.subarray(6*k,6*k+6), long=Math.hypot(bx-ax,bz-az), n=Math.max(1,Math.round(long/.25))
    for (let i=0;i<=n;i++) for (const side of [-.5,0,.5]) {
      if (Math.abs(side)>r[k]-.35) continue
      const t=i/n, x=ax+t*(bx-ax)-side*(bz-az)/long, z=az+t*(bz-az)+side*(bx-ax)/long, y=ay+t*(by-ay)
      asked++
      if (shore.blocked(x,z,shore.floor(x,z,undefined,y) ?? y)) full.set(Math.round(x/2)+' '+Math.round(z/2),[x,y,z].map(v=>v.toFixed(1)).join(' '))
    }
  }
  console.log(`steps and decks: ${asked} places asked, something stands at ${full.size}`)
  for (const text of [...full.values()].slice(0,loud ? 99 : 12)) console.log('  on the way at',text)
  if (full.size) bad.push('things on the steps: '+full.size)
}
// Straight into the sea: it must stop where the bed is deeper than .35 m.
if (wanted('sea')) for (const [name,x,z,yaw] of [['Wreck Beach',-600,560,1.66],['Oasis',-150,1210,2.1],['Tower Beach',-590,-460,.9],['Acadia Beach',858,-1427,0],['Spanish Banks',1520,-1372,0]]) {
  await around(x,z)
  if (!view.enter({x,z,yaw,pitch:0})) {bad.push('sea at '+name+': no start');continue}
  const way=await go((x,z,y)=>y<.1,110)
  if (!way) {bad.push(`sea at ${name}: no way to the water`);continue}
  view.yaw=yaw
  let still=0, walked=way
  for (let i=0;i<20000 && still<40;i++) {
    const a=view.position.x, b=view.position.z
    if (i%15===0) await around(a,b)
    view.update(1/30,0,1,true)
    const step=Math.hypot(view.position.x-a,view.position.z-b)
    walked+=step
    still=step<.004 ? still+1 : 0
  }
  const g=ground.sample(view.position.x,view.position.z)
  const ok=g && g.y>-.36 && g.y<.3
  if (!ok) bad.push(`sea at ${name}: ends at ${view.position.x.toFixed(1)} ${view.position.z.toFixed(1)} on ${g?.y.toFixed(2)}`)
  if (loud || !ok) console.log('sea at',name,'stops after',walked.toFixed(0),'m at',view.position.x.toFixed(1),view.position.z.toFixed(1),'bed',g?.y.toFixed(2),g?.surface)
}
// Someone who taps the map anywhere on the shore must be able to walk away.
if (wanted('random') && strip) {
  const {strip:tiles}=JSON.parse(readFileSync(find('shore/index.json')))
  let seed=5, held=0, none=0, count=0
  const random=()=>(seed=(seed*16807)%2147483647)/2147483647
  while (count<200) {
    const k=2*Math.floor(random()*tiles.length/2), x=(tiles[k]+random())*128, z=(tiles[k+1]+random())*128
    await around(x,z)
    const g=ground.sample(x,z)
    // The old ground has its sea at 0.
    if (!g || g.surface==='water' || g.y<.02 && g.kind!==9 && g.kind!==19 || g.y<-.3 || g.y>70) continue
    count++
    if (!view.enter({x,z,yaw:0,pitch:0})) {none++;console.log('no place near',x.toFixed(1),z.toFixed(1));continue}
    let most=0
    const a=view.position.x, b=view.position.z
    for (let d=0;d<8 && most<4;d++) {
      view.enter({x,z,yaw:0,pitch:0})
      view.yaw=d*Math.PI/4
      for (let i=0;i<150;i++) view.update(1/30,0,1,false)
      most=Math.max(most,Math.hypot(view.position.x-a,view.position.z-b))
    }
    if (most<4) {held++;bad.push(`held at ${x.toFixed(1)} ${z.toFixed(1)}, height ${g.y.toFixed(1)}, ${most.toFixed(1)} m of freedom`)}
  }
  console.log(`random points: 200, held ${held}, no place to stand within 16 m ${none}`)
  if (none) bad.push(none+' random points without a place to stand')
}
// In among the driftwood, the hardest places to get out of: 200 spots beside a log.
if (wanted('belt') && strip && find('shore/things/walk.bin')) {
  const set=decodeWalk(open('shore/things/walk.bin'))
  let seed=9, held=0, count=0
  const random=()=>(seed=(seed*16807)%2147483647)/2147483647
  for (let n=0;count<200 && n<4000;n++) {
    const k=Math.floor(random()*set.n), l=6*k
    if (set.type[k]!==1) continue
    const t=random(), a=random()*2*Math.PI, r=set.r[k]+.4+random()
    const x=set.line[l]+t*(set.line[l+3]-set.line[l])+r*Math.cos(a), z=set.line[l+1]+t*(set.line[l+4]-set.line[l+1])+r*Math.sin(a)
    await around(x,z)
    const g=ground.sample(x,z)
    if (!g || g.surface==='water' || foot(x,z,g.y)===undefined) continue
    count++
    view.enter({x,z,yaw:0,pitch:0})
    const from=view.position.clone()
    if (await go((u,v)=>Math.hypot(u-from.x,v-from.z)>7,12)) continue
    // The walker's own help for people who are shut in needs a moment of pushing.
    let most=0
    for (let d=0;d<16;d++) {
      view.yaw=d*Math.PI/8
      for (let i=0;i<120;i++) view.update(1/30,0,1,false)
      most=Math.max(most,Math.hypot(view.position.x-from.x,view.position.z-from.z))
    }
    if (most<4) {held++;bad.push(`among the logs at ${x.toFixed(1)} ${z.toFixed(1)}: ${most.toFixed(1)} m of freedom`)}
  }
  console.log(`beside logs: ${count} places, held ${held}`)
}
console.log(`${((Date.now()-t0)/1000).toFixed(0)} s, ${bad.length ? bad.length+' shut:\n  '+bad.join('\n  ') : 'everything open'}`)
if (!strip) console.log('(old ground: shoreGround gives nothing yet)')
process.exitCode=bad.length ? 1 : 0
