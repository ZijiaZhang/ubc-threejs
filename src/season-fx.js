// Petals and leaves in the air, on the way down and on the ground. They come from the crowns of real trees: the nearest ones that bloom or turn have a
// place each in a small table, and every place has the same number of petals or leaves. A small program on the card moves them: the wind of the campus
// (wind.js) takes them where they are, each falls in the way of its shape, comes to rest on the ground and is picked up again by a gust that is strong
// enough. Still air: a few, straight down. Strong wind: many, flat paths, much rolling. Script only keeps the table and a map of the ground heights
// round the eye (a third of a millisecond now and then while walking). One program and one mesh, both made while the page loads.
// Of each tree: FALL let go by the wind, LIE on the ground from the start, CLOUD only during a change of season, when the front passes.
import * as T from 'three/webgpu'
import {
  Fn, If, Return, cameraPosition, cameraProjectionMatrix, cameraViewMatrix, faceDirection, float, hash, instanceIndex, int, mix, positionGeometry,
  atan, mrt, positionWorld, screenSize, select, smoothstep, storage, uint, uniform as own, unpackUnorm4x8, varyingProperty, vec2, vec3, vec4,
} from 'three/tsl'
import { cornerNoise } from './gpu-ground.js'
import { LeafLight } from './gpu-plants.js'
import { mobile } from './device.js'
import { startLook } from './tier.js'
import { ROWS, rowOf } from './season.js'
import { LEAD, arrival, change, clock, frontAt, frontWay, now as now_, onChange, seasonAt, seasons, treeSeasonAt } from './season-change.js'
import { air, swayed, windAt } from './wind.js'

const look=startLook()?.lod, few=mobile
// How many trees, and how many pieces each. Low and Medium on a phone have none.
const [TREES,FALL,LIE,CLOUD]=!few ? [48,420,40,600] : [12,18,6,40]
const some=seasons && (!few || look==='high' || look==='ultra') && new URLSearchParams(globalThis.location?.search).get('fx')!=='0'
const EACH=FALL+LIE, MOST=TREES*(EACH+CLOUD), FAR=few ? 34 : 64, ROW=5, PART=6
// The map of the ground: points CELL apart, N by N, that go round the eye. A number holds the height and, in thousands, what is there.
const CELL=.5, N=few ? 96 : 192, KINDS={unknown:0,hard:1,soft:2,shut:3}
// Petals on the ground: how densely they lie, over the whole campus.
const MAP={x:-540,z:-340,cell:2.5,w:420,h:500}

// Half the length of a leaf in metres | width to length | lobes, how deep | 1: it rocks from side to side, 0: it spins
const FORMS={norway:[.060,1.05,5,.30,.9],bmaple:[.100,1.05,5,.36,1],redmaple:[.045,.98,5,.24,.8],jmap:[.034,1.05,7,.42,.3],vine:[.042,1.05,9,.20,.5],gum:[.058,1.05,5,.44,.8],
  dog:[.042,.62,0,0,.6],linden:[.045,.88,0,0,.6],ash:[.036,.42,0,0,.1],raywood:[.030,.30,0,0,0],katsura:[.030,.95,0,0,.4],birch:[.026,.72,0,0,.1],cherry:[.042,.52,0,0,.5],
  mag:[.080,.52,0,0,1],plane:[.085,1.05,5,.28,1],elm:[.036,.58,0,0,.3],zelkova:[.030,.50,0,0,.2],pin:[.056,.78,7,.34,.7],
  oak:[.055,.60,7,.15,.8],redoak:[.072,.72,7,.28,.9],beech:[.034,.60,0,0,.4],hornbeam:[.032,.58,0,0,.3],alder:[.036,.80,0,0,.5],tulip:[.060,1.0,4,.22,.9],ginkgo:[.034,1.25,2,.14,.5],
  pear:[.036,.66,0,0,.5],parrotia:[.042,.72,0,0,.6]}
const names=Object.keys(ROWS), light=c=>(c/255)**2.2, FLOWER={pale:1,blush:1,pink:2}

const all=[], slots=Array(TREES).fill(null), E=new T.Vector3()
let heights=null, trees=null, blooms=null, state=null, mesh=null, eye=null, sample=null, closed=()=>false, device=null, renderer=null, until=0, resolved=false, program=null, warm=0
if (some) {
  trees=new T.StorageBufferAttribute(new Float32Array(4*ROW*TREES),4)
  heights=new T.StorageBufferAttribute(new Float32Array(N*N),1)
  blooms=new T.StorageBufferAttribute(new Uint32Array(MAP.w*MAP.h),1)
  state=new T.StorageBufferAttribute(new Float32Array(4*PART*MOST),4)
}

// ---- what the page tells ----
// The trees of a planting: [kind,x,y,z,height,width, ...].
export function crowns(rows,camera) {
  if (!some) return
  eye=camera
  for (const r of rows) all.push({kind:r[0],x:r[1],y:r[2],z:r[3],tall:r[4],wide:r[5]})
  resolved=false
}
// The ground (terrain-cells.js) and the outlines of the buildings (walk.js).
export function standOn(ask,by) {
  if (!some) return
  sample=ask;renderer=by;device=by.backend.device
  for (const a of [trees,heights,blooms,state]) by.backend.createStorageAttribute(a)
  requestAnimationFrame(tick)
}
export function closedBy(walls) {if (some) closed=walls}

// ---- script: which trees, and the ground round the eye ----
const write=a=>device.queue.writeBuffer(renderer.backend.get(a).buffer,0,a.array)
function resolve() {
  resolved=true
  for (const t of all) if (t.row===undefined) {
    t.row=rowOf(t.kind,t.x,t.z)
    t.name=names[t.row-1]
    t.bloom=FLOWER[t.name] ?? 0
  }
  const sum=new Float32Array(2*MAP.w*MAP.h)
  for (const t of all) if (t.bloom) {
    // Under the crown and a little downwind.
    const R=t.wide/2, far=R*2+3.2, X=t.x+R*.3, Z=t.z+R*.18, c=v=>Math.round(v/MAP.cell)
    for (let j=c(Z-far-MAP.z);j<=c(Z+far-MAP.z);j++) for (let i=c(X-far-MAP.x);i<=c(X+far-MAP.x);i++) {
      if (i<0||j<0||i>=MAP.w||j>=MAP.h) continue
      const d=Math.hypot(i*MAP.cell+MAP.x-X,j*MAP.cell+MAP.z-Z)/far, v=Math.max(0,1-d)
      sum[2*(j*MAP.w+i)+t.bloom-1]+=v*(2-v)*.8
    }
  }
  const b=v=>Math.round(255*Math.min(1,v))
  for (let i=0;i<blooms.array.length;i++) blooms.array[i]=b(sum[2*i])|b(sum[2*i+1])<<8
  write(blooms)
}
function range() {
  const {x,y}=change.turn.value
  return {low:Math.min(x,y),high:Math.max(x,y)}
}
let lastX=Infinity, lastZ=0, lastPick=0, stale=true
function pick(now,{low,high}) {
  const {x,z}=eye.position
  if (!stale && (Math.hypot(x-lastX,z-lastZ)<3 || now-lastPick<250)) return
  lastX=x;lastZ=z;lastPick=now;stale=false
  const near=[]
  for (const t of all) {
    if (!(t.bloom && low<.9 || t.row && high>1.08)) continue
    const d=Math.hypot(t.x-x,t.z-z)-t.wide*.5
    if (d<FAR) near.push([slots.includes(t.as?.[0])?d*.82-2:d,t])      // who has a place keeps it until another is clearly nearer
  }
  near.sort((a,b)=>a[0]-b[0])
  // Half of the places for the nearest, and two more for each of the nearest quarter: far off a petal is no more than a point.
  const want=new Set(), free=[], give=(many,n)=>{for (const [,t] of near.slice(0,many)) if (want.size<TREES) want.add((t.as??=[0,1,2].map(n=>({t,n})))[n])}
  give(TREES/2,0);give(TREES/4,1);give(TREES/4,2);give(near.length,0)
  slots.forEach((t,i)=>{if (t && !want.has(t)) slots[i]=null;if (slots[i]) want.delete(slots[i]);else free.push(i)})
  for (const t of want) slots[free.shift()]=t
  const a=trees.array
  a.fill(0)
  slots.forEach((place,i)=>{
    if (!place) return
    const {t}=place
    const [one,two,from]=ROWS[t.name], [size,aspect,lobes,deep,rocks]=FORMS[t.name] ?? FORMS.cherry, paint=c=>{const r=light(c[0])*.62, g=light(c[1])*.62;return [r,g,(r+g)*.05]}
    a.set([t.x,t.y,t.z,t.tall, t.wide/2,0,t.bloom||3,from, ...paint(one),size, ...paint(two),aspect, lobes,deep,rocks,0],4*ROW*i)
  })
  write(trees)
}
// The ground: what has come into reach is asked for, nearest first, a few hundred points a picture; what nobody knows yet is asked again.
let cells=null, queue=[], next=0, atI=1e9, atJ=1e9, asked=0, sent=0, dirty=false
const ring=[]
if (some) {
  for (let j=-N/2+1;j<N/2;j++) for (let i=-N/2+1;i<N/2;i++) ring.push([i,j,i*i+j*j])
  ring.sort((a,b)=>a[2]-b[2])
  cells=new Int32Array(2*N*N).fill(0x7fffffff)
}
function survey(now,busy) {
  const I=Math.floor(eye.position.x/CELL), J=Math.floor(eye.position.z/CELL), m=v=>((v%N)+N)%N, moved=Math.abs(I-atI)+Math.abs(J-atJ)
  if (moved>=4 && now-asked>400 || moved>40 || now-asked>2500) {
    atI=I;atJ=J;asked=now;queue=[];next=0
    for (const [i,j] of ring) {const X=I+i, Z=J+j, k=m(Z)*N+m(X);if (cells[2*k]!==X || cells[2*k+1]!==Z || heights.array[k]===0) queue.push(X,Z,k)}
  }
  const stop=performance.now()+(busy ? 12 : .35)
  while (next<queue.length) {
    const X=queue[next++], Z=queue[next++], k=queue[next++], x=(X+.5)*CELL, z=(Z+.5)*CELL, hit=sample(x,z)
    cells[2*k]=X;cells[2*k+1]=Z
    heights.array[k]=!hit ? 0 : hit.y+50+1000*(closed(x,z,0) ? KINDS.shut : hit.kind===11||hit.kind>=12&&hit.kind<=17||hit.kind>=20 ? KINDS.hard : KINDS.soft)
    dirty=true
    if ((next/3&15)===0 && performance.now()>stop) break
  }
  if (dirty && now-sent>200) {sent=now;dirty=false;write(heights)}
}
export const fxState={get trees() {return slots.filter(Boolean).length},get ground() {return heights?.array.reduce((n,v)=>n+(v>0),0)},get waiting() {return (queue.length-next)/3},slots,off:false,more:0,at:(x,z)=>sample(x,z),spent:0,ticks:0,
  // For looking into it: how many are in the air, lie, fade, and one that flies.
  async count() {
    const a=new Float32Array(await renderer.getArrayBufferAsync(state)), n=[0,0,0,0], kinds=[0,0];let one=null
    for (let i=0;i<MOST;i++) {const w=Math.round(a[24*i+3]);n[w]++;if (w) kinds[a[24*i+15]<0?0:1]++;if (w===1) one??=[...a.subarray(24*i,24*i+24)].map(v=>+v.toFixed(2))}
    // In the picture: where, how far, how many points long.
    const c=eye, p=new T.Vector3(), seen=[], H=innerHeight*devicePixelRatio
    for (let i=0;i<MOST;i++) if (Math.round(a[24*i+3])===1) {
      p.set(a[24*i],a[24*i+1],a[24*i+2]);const d=p.distanceTo(c.position);p.project(c)
      if (Math.abs(p.x)<1&&Math.abs(p.y)<1&&p.z<1&&d<14) seen.push([Math.round((p.x+1)*innerWidth/2),Math.round((1-p.y)*innerHeight/2),+d.toFixed(1),+(Math.abs(a[24*i+15])*2*c.projectionMatrix.elements[5]*H/2/d).toFixed(1),+a[24*i+20].toFixed(1)])
    }
    const of=slots.map(()=>[0,0,0,0]);for (let i=0;i<MOST;i++) if (i>=TREES*EACH) of[i%TREES][Math.round(a[24*i+3])]++
    return {n,kinds,cloud:of.slice(0,12),near:slots.slice(0,12).map(p=>p && [p.n,+Math.hypot(p.t.x-c.position.x,p.t.z-c.position.z).toFixed(0)]),way:change.way.value,turn:change.turn.value,t:now_(),one,inView:seen.length,seen:seen.slice(0,40)}
  }}
if (some) globalThis.seasonFx=fxState
let before=0, made=false
const dt=own(0), frame=own(0,'uint'), look_=own(E), limit=own(0,'uint'), big=own(1)
fxState.big=big
function step(seconds) {
  dt.value=seconds
  frame.value=(frame.value+1)%1e6
  renderer.compute(program)
}
function tick() {
  requestAnimationFrame(tick)
  if (!eye || !mesh) return
  const now=performance.now(), s=range(), busy=!document.querySelector('#loading')?.hidden, on=s.low<.9 || s.high>1.08 || until>now_()
  const part=Math.min(.05,(now-before)/1000)
  before=now
  if (!resolved) resolve()
  mesh.visible=(on || busy) && !fxState.off
  if ((!on || fxState.off) && made) return
  limit.value=mesh.geometry.instanceCount=TREES*(EACH+(until>now_() ? CLOUD : 0))
  if (E.distanceTo(eye.position)>25) warm=110      // come to another place: what fell there before
  E.copy(eye.position)
  pick(now,s)
  survey(now,busy)
  if (warm && heights.array.some(v=>v>0)) for (let i=0;i<6&&warm;i++,warm--) step(.1)
  for (let i=0;i<fxState.more;i++) step(0)      // only to measure
  step(part)
  made=true
  fxState.spent+=performance.now()-now;fxState.ticks++
}
if (some) onChange(({until:end})=>{until=end ?? until;stale=true})

// ---- the card: how they move ----
// Petals fall mostly when the bloom is nearly over. s: the season there, late: how much later the pink ones are.
const LATE=.12, shedding=q=>smoothstep(-.16,.13,q).mul(smoothstep(.34,.60,q).oneMinus())
function ground_(map) {
  const cell=q=>map.element(int(q.y.sub(q.y.div(N).floor().mul(N))).mul(N).add(int(q.x.sub(q.x.div(N).floor().mul(N)))))
  // x: height of the ground, y: what is there. Between four points where the ground has no step, else the nearest.
  return (xz,other)=>{
    const q=xz.div(CELL).toVar(), raw=cell(q.floor()).toVar(), what=raw.div(1000).floor().toVar(), off=xz.sub(look_.xz).abs(), here=select(off.x.max(off.y).lessThan(N*CELL/2-2).and(what.greaterThan(0)),1,0).toVar()
    const c=q.sub(.5).floor().toVar(), t=q.sub(.5).sub(c).toVar(), [a,b,d,e]=[[0,0],[1,0],[0,1],[1,1]].map(([i,j])=>{const v=cell(c.add(vec2(i,j))).toVar();return v.sub(v.div(1000).floor().mul(1000)).sub(50).toVar()})
    const steep=a.max(b).max(d).max(e).sub(a.min(b).min(d).min(e)), h=select(steep.lessThan(.11),mix(mix(a,b,t.x),mix(d,e,t.x),t.y),raw.sub(what.mul(1000)).sub(50))
    return vec2(mix(other,h,here),what.mul(here)).toVar()
  }
}
function movement() {
  const buf=storage(state,'vec4',PART*MOST), table=storage(trees,'vec4',ROW*TREES).toReadOnly(), ground=ground_(storage(heights,'float',N*N).toReadOnly())
  return Fn(()=>{
    const id=uint(instanceIndex).toVar()
    If(id.greaterThanEqual(limit),()=>{Return()})
    const at=int(id).mul(PART).toVar(), S=[0,1,2,3,4,5].map(j=>buf.element(at.add(j)).toVar()), [s0,s1,s2,s3,s4,s5]=S
    const k=id.div(uint(TREES)).toVar(), slot=int(id.mod(uint(TREES))).mul(ROW).toVar(), rnd=n=>hash(id.mul(uint(7919)).add(frame.mul(uint(104729))).add(uint(n*131))), own_=n=>hash(id.mul(uint(31)).add(uint(n)))
    const cloud=k.greaterThanEqual(uint(EACH)).toVar()
    If(s0.w.lessThan(.5),()=>{
      // ---- not there: does it let go now ----
      s1.w.subAssign(dt)
      const A=table.element(slot).toVar(), B=table.element(slot.add(1)).toVar(), root=A.xyz, H=A.w, R=B.x, kind=B.z
      If(kind.greaterThan(.5).and(cloud.or(s1.w.lessThan(0))),()=>{
        const s=treeSeasonAt(root.xz).toVar(), cherry=kind.lessThan(2.5).toVar(), late=select(kind.greaterThan(1.5),LATE,0), before=change.turn.x, after=change.turn.y, back=change.way.z.greaterThan(.5)
        const leaf=s.greaterThan(.95).or(cherry.not()).toVar(), lying=k.greaterThanEqual(uint(FALL)).toVar(), goes=float(0).toVar(), here=windAt(root.xz).toVar()
        If(cloud,()=>{
          // Most go in the middle of what their tree goes through, on the way back from autumn at once. In a change it is a petal in the first half of the year.
          leaf.assign(before.max(after).greaterThan(1.12).and(cherry.and(before.lessThan(.7)).and(k.bitAnd(uint(1)).equal(uint(0))).not()))
          lying.assign(back.and(k.mod(uint(5)).lessThan(uint(2))))
          const mid=select(back,own_(4).mul(.42),select(leaf,mix(.35,1.3,own_(4)),mix(.0,.40,own_(4).add(own_(5)).mul(.5))))
          const due=clock.sub(arrival(root.xz)).sub(change.turn.w.mul(mid)).add(select(lying,LEAD,0)), loose=select(leaf,select(back,1,.34),.9)
          const has=select(leaf,select(back,smoothstep(1.1,1.5,before),1),select(cherry,smoothstep(.35,.62,before).oneMinus(),0)).mul(select(before.sub(after).abs().greaterThan(.1),1,select(leaf,smoothstep(.16,.75,s.sub(1)),shedding(s.sub(late)))))
          If(due.greaterThan(0).and(due.lessThan(3)).and(s5.z.notEqual(change.way.w)).and(change.way.y.greaterThan(0)),()=>{
            s5.z.assign(change.way.w)
            goes.assign(loose.mul(has).mul(change.way.y))
          })
        }).Else(()=>{
          // About once a second. In still air hardly any, in a gust many at once.
          s1.w.assign(rnd(1).mul(.8).add(.6))
          const there=select(leaf,smoothstep(.16,.75,s.sub(1)),shedding(s.sub(late))), hard=air.w.mul(here.z)
          goes.assign(there.mul(select(lying,.20,hard.mul(hard).mul(.018).add(.005).min(.8).mul(select(leaf,.11,1)))))
        })
        If(rnd(2).lessThan(goes),()=>{
          const C=table.element(slot.add(2)).toVar(), D=table.element(slot.add(3)).toVar(), F=table.element(slot.add(4)).toVar()
          const a=rnd(3).mul(6.2832), high=rnd(4).toVar(), wide=rnd(5).sqrt().mul(select(lying,1.3,high.mul(-.45).add(1.03))).mul(R)
          const from=vec3(root.x.add(a.cos().mul(wide)),root.y.add(H.mul(high.mul(.54).add(.36))),root.z.add(a.sin().mul(wide))).toVar()
          from.assign(swayed(from,root,here,look_))
          const g=ground(from.xz,root.y)
          If(g.y.notEqual(KINDS.shut).or(lying.not().and(from.y.sub(g.x).greaterThan(5))),()=>{
            s0.assign(vec4(from.x,select(lying,g.x,from.y),from.z,select(lying,2,1)))
            s1.assign(vec4(0,0,0,select(lying,rnd(6).mul(16).add(6),0)))
            s2.assign(vec4(rnd(7).mul(6.2832),select(lying,rnd(8).sub(.5).mul(.5),rnd(8).mul(6.2832)),rnd(9).mul(6.2832),rnd(10)))
            const pale=mix(vec3(.86,.65,.72),vec3(.90,.80,.82),rnd(11)), pink=mix(vec3(.78,.42,.54),vec3(.84,.58,.66),rnd(11)), dry=mix(vec3(1),vec3(.74,.55,.62),rnd(12).mul(rnd(12)))
            s3.assign(select(leaf,vec4(mix(C.xyz,D.xyz,rnd(11).mul(1.05).sub(.15).add(s.sub(1).max(0).mul(.15)).clamp(0,1)).mul(dry).mul(rnd(13).mul(.35).add(.72)),C.w.mul(mix(.72,1.18,rnd(14)))),
              vec4(select(kind.greaterThan(1.5),pink,pale),mix(.0130,.0175,rnd(14)).mul(select(kind.greaterThan(1.5),.92,1)).negate())))
            s4.assign(vec4(D.w,F.x,F.y,F.z))
            s5.x.assign(0);s5.y.assign(rnd(15));s5.w.assign(g.x)
          })
        })
      })
    }).Else(()=>{
      const petal=s3.w.lessThan(0).toVar(), heavy=select(petal,0,s4.w).toVar(), here=windAt(s0.xz).toVar(), front=frontAt(s0.xz).toVar(), blows=mix(here.xy,frontWay(s0.xz),front.min(1).mul(.85)).toVar(), hard=air.w.mul(here.z).toVar()
      const g0=ground(s0.xz,s5.w), h=s0.y.sub(g0.x).toVar()
      If(s0.w.lessThan(1.5),()=>{
        // ---- in the air ----
        s1.w.addAssign(dt)
        const u=hard.div(hard.mul(.07).add(1)).mul(mix(.24,.56,smoothstep(0,5,h))).toVar(), z=air.z, rough=u.mul(.20).add(.10), free=smoothstep(0,.5,h)
        const whirl=vec3(z.mul(1.9).add(s0.y.mul(1.7)).add(s0.z.mul(1.1)).sin(),z.mul(2.3).add(s0.x.mul(1.3)).add(s2.w.mul(9)).sin().mul(.7),z.mul(1.6).add(s0.x.mul(1.2)).sub(s0.y.mul(1.4)).sin()).mul(rough)
        const pace=select(petal,mix(2.6,4.4,s5.y),mix(4.2,2.3,heavy)), ph=s2.z.add(dt.mul(pace)).toVar()
        s2.z.assign(ph)
        // Petals wind down in loose spirals, a broad leaf swings from side to side and is slowest at the ends, a narrow one turns on the spot.
        const side=select(petal,vec2(ph.cos(),ph.mul(.83).sin()).mul(.30),vec2(s2.x.cos(),s2.x.sin()).mul(ph.cos().mul(mix(.15,.85,heavy)))).mul(free)
        const down=select(petal,mix(.58,1.02,s5.y),mix(1.25,1.0,heavy).mul(mix(.85,1.15,s5.y))).mul(ph.mul(2).cos().mul(heavy).mul(.45).add(1))
        const want=vec3(blows.x.mul(u).add(side.x).add(whirl.x),whirl.y.sub(down),blows.y.mul(u).add(side.y).add(whirl.z)), take=dt.div(select(petal,.22,mix(.25,.45,heavy))).negate().exp().oneMinus().toVar()
        const v=mix(s1.xyz,want,take).toVar(), to=s0.xyz.add(v.mul(dt)).toVar()
        // A wall stops it, and it slides down there.
        const g1=ground(to.xz,g0.x)
        If(g1.y.equal(KINDS.shut).and(g0.y.notEqual(KINDS.shut)).and(to.y.sub(g1.x).lessThan(9)),()=>{to.x.assign(s0.x);to.z.assign(s0.z);v.x.mulAssign(-.2);v.z.mulAssign(-.2);g1.assign(g0)})
        const rocks=select(petal,s5.y.greaterThan(.6),heavy.greaterThan(.45))
        s2.y.assign(select(rocks,mix(s2.y.sub(s2.y.div(Math.PI).add(.5).floor().mul(Math.PI)),ph.sin().mul(-.95),take),s2.y.add(dt.mul(mix(3.5,8.5,s5.y)).mul(u.mul(.15).add(1)))))
        s2.x.addAssign(dt.mul(select(petal,mix(-2.4,2.4,s2.w),mix(2.6,.3,heavy))))
        s0.assign(vec4(to,1));s1.assign(vec4(v,s1.w));s5.w.assign(g1.x)
        If(to.y.lessThanEqual(g1.x),()=>{
          s0.y.assign(g1.x);s0.w.assign(2)
          s1.assign(vec4(0,0,0,rnd(20).mul(10).add(5).div(hard.mul(.10).add(1))))
        })
        If(s1.w.greaterThan(45),()=>{s0.w.assign(3)})
      }).Else(()=>{
        // ---- on the ground: until a gust takes it again, or its time is over ----
        s1.w.subAssign(dt)
        const flat=s2.y.div(Math.PI).add(.5).floor().mul(Math.PI).add(s2.w.sub(.5).mul(.4))
        s2.y.assign(mix(flat,s2.y,dt.mul(-9).exp()))
        s0.y.assign(g0.x);s5.w.assign(g0.x)
        const near=hard.mul(.32).toVar(), needs=mix(1.3,5.2,s5.y).mul(select(petal,1,1.15)).mul(select(g0.y.equal(KINDS.soft),1.8,1))
        If(s1.w.lessThan(0),()=>{s0.w.assign(3)})
        If(near.greaterThan(needs).and(s0.w.lessThan(2.5)).and(rnd(21).lessThan(dt.mul(3))),()=>{
          s0.w.assign(1);s0.y.addAssign(.012)
          s1.assign(vec4(blows.x.mul(near).mul(.6),rnd(22).mul(select(petal,1.3,mix(1.0,.55,heavy))).mul(near.mul(.3)).add(.25),blows.y.mul(near).mul(.6),0))
        })
      })
      If(g0.y.equal(KINDS.shut).and(h.lessThan(3)),()=>{s0.w.assign(3)})
      s5.x.assign(s5.x.add(select(s0.w.lessThan(2.5),dt.mul(2.4),dt.mul(-1.1))).clamp(0,1))
      If(s0.w.greaterThan(2.5).and(s5.x.lessThan(.01)).or(s0.xz.sub(look_.xz).length().greaterThan(FAR*1.3)),()=>{s0.w.assign(0);s1.w.assign(rnd(23).mul(2));s5.x.assign(0)})
    })
    S.forEach((s,j)=>buf.element(at.add(j)).assign(s))
  })().compute(MOST)
}

// ---- how they look ----
// The anti-aliasing lays each picture over the ones before it. It is told where a petal was in the last one; taken for a thing at rest, a petal in
// flight would leave only a twentieth of itself.
let lenses=null
export const seenBy=(current,prior)=>{if (some) lenses=[current,prior]}
export function airOfTheSeason(scene) {
  if (!some) return
  // Made here: gpu-plants.js itself needs this file (by way of the lawn) before it is ready.
  class AirLight extends LeafLight {
    constructor(tint,...rest) {super(...rest);this.tint=tint}
    transmission() {return super.transmission().mul(this.tint)}
  }
  program=movement()
  const g=new T.InstancedBufferGeometry(), at=[], index=[], M=few ? 2 : 3
  for (let j=0;j<M;j++) for (let i=0;i<M;i++) at.push(i/(M-1)*2-1,0,j/(M-1)*2-1)
  for (let j=0;j<M-1;j++) for (let i=0;i<M-1;i++) {const a=j*M+i;index.push(a,a+M,a+1,a+1,a+M,a+M+1)}
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(at),3))
  g.setAttribute('normal',new T.BufferAttribute(new Float32Array(at.map((_,i)=>i%3===1?1:0)),3))
  g.setIndex(index)
  g.instanceCount=TREES*EACH
  const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide,alphaTest:.5}), buf=storage(state,'vec4',PART*MOST).toReadOnly()
  const out={uv:varyingProperty('vec2','fxUv'),way:varyingProperty('vec3','fxWay'),tint:varyingProperty('vec3','fxTint'),form:varyingProperty('vec4','fxForm'),normal:varyingProperty('vec3','fxNormal')}
  m.positionNode=Fn(()=>{
    const at=int(instanceIndex).mul(PART).toVar(), row=j=>buf.element(at.add(j)).toVar(), s0=row(0), world=vec3(0,-1e4,0).toVar(), p=positionGeometry
    out.uv.assign(vec2(0));out.way.assign(vec3(0));out.tint.assign(vec3(0));out.form.assign(vec4(0));out.normal.assign(vec3(0,1,0))
    If(s0.w.greaterThan(.5),()=>{
      const s2=row(2), s3=row(3), s4=row(4), s5=row(5), leaf=s3.w.greaterThan(0).toVar(), still=select(s0.w.greaterThan(1.5),1,0).toVar()
      const far=s0.xyz.sub(cameraPosition).length().toVar(), true_=s3.w.abs()
      const dots=cameraProjectionMatrix.element(1).y.mul(screenSize.y).mul(.5).div(far.max(.1)).mul(true_).mul(2).toVar()      // its length in points of the screen: never below three and a half, but then fewer of them
      const shown=s5.x.mul(smoothstep(.55,1.7,far)).mul(smoothstep(FAR*.9,FAR*1.2,far).oneMinus()).mul(select(s2.w.mul(37.3).fract().lessThan(dots.div(3.6).min(1).pow(1.5)),1,0)).toVar()
      If(shown.greaterThan(.01),()=>{
        const size=true_.mul(big).mul(float(3.6).div(dots).max(1)).mul(shown).toVar(), q=p.xz.mul(select(leaf,1.42,1.12)).toVar(), aspect=select(leaf,s4.x,.80), d=s5.y, e=s2.w
        // Cupped along the middle, curled at the tip; what lies is flatter.
        const cup=select(leaf,mix(.20,.50,d),mix(.30,.55,d)).mul(mix(1,.55,still)), curl=e.sub(.35).mul(.35), x=q.x.mul(aspect), y=q.x.mul(q.x).mul(cup).mul(aspect).add(q.y.mul(q.y).mul(curl))
        const ca=s2.x.cos(), sa=s2.x.sin(), cb=s2.y.cos(), sb=s2.y.sin()
        const rot=r=>{const y_=r.y.mul(cb).sub(r.x.mul(sb)), x_=r.x.mul(cb).add(r.y.mul(sb));return vec3(x_.mul(ca).add(r.z.mul(sa)),y_,r.z.mul(ca).sub(x_.mul(sa)))}
        const body=rot(vec3(x,y,q.y)).mul(size).toVar()
        world.assign(s0.xyz.add(vec3(0,still.mul(size).mul(.22).add(.010),0)).add(vec3(body.x,body.y.mul(mix(1,.8,still)),body.z)))
        out.normal.assign(rot(vec3(q.x.mul(cup).mul(-2),1,q.y.mul(curl).mul(-2)).normalize()))
        out.uv.assign(q)
        out.way.assign(select(still.greaterThan(.5),vec3(0),row(1).xyz.mul(dt)))
        out.form.assign(vec4(select(leaf,s4.y,0),select(leaf,s4.z,0),select(leaf,1,0),d))
        out.tint.assign(s3.xyz)
      })
    })
    return world
  })()
  // The outline is a formula: lobes round a middle for a leaf, a notch at the tip for a petal.
  const q=out.uv, f=out.form, isLeaf=f.z.greaterThan(.5), r=q.length(), turn_=q.x.atan(q.y.negate())
  const lobes=turn_.mul(f.x).cos().mul(f.y).add(turn_.mul(f.x.mul(3)).add(1.3).cos().mul(f.y.mul(.22)))
  const leafEdge=select(f.x.greaterThan(.5),lobes.add(.92),turn_.cos().mul(-.06).add(.96).add(smoothstep(.0,.5,turn_.abs()).oneMinus().mul(.16))), stalk=smoothstep(.02,.05,q.x.abs()).oneMinus().mul(select(q.y.greaterThan(.3),1,0))
  const petalEdge=float(.98).sub(smoothstep(0,.24,turn_.abs()).oneMinus().mul(.20)).sub(smoothstep(1.9,3.14,turn_.abs()).mul(.10))
  const inside=select(isLeaf,select(r.lessThan(leafEdge),1,0).max(stalk),select(r.lessThan(petalEdge),1,0))
  const vein=smoothstep(.0,.05,q.x.abs()).oneMinus().mul(.25).add(smoothstep(.72,.98,q.x.abs().mul(4).add(q.y.mul(5)).sin()).mul(.10))
  const leafTone=vein.add(1).mul(mix(1,.72,smoothstep(.55,1.05,r).mul(f.w))), petalTone=mix(vec3(1.02,.90,.95),vec3(1,1.03,1.02),smoothstep(-.7,.5,q.y.negate()))
  m.colorNode=vec4(out.tint.mul(select(isLeaf,vec3(leafTone),petalTone)),inside)
  m.normalNode=cameraViewMatrix.mul(vec4(out.normal.normalize(),0)).xyz.mul(faceDirection).normalize()
  const motion=mrt({motion:Fn(()=>{
    const at=(lens,p)=>{const clip=lens.mul(vec4(p,1));return clip.xy.div(clip.w.max(.00001))}
    return at(lenses[0],positionWorld).sub(at(lenses[1],positionWorld.sub(out.way)))
  })()})
  Object.defineProperty(m,'mrtNode',{get:()=>lenses && renderer?.getMRT() ? motion : null,set() {}})
  m.setupLightingModel=()=>new AirLight(select(isLeaf,vec3(1.04,.94,.76),vec3(.88,.75,1.80)),vec3(1.25),null,null,float(.012),{glow:select(isLeaf,1.25,.95)})
  mesh=new T.Mesh(g,m)
  mesh.name='Petals and leaves in the air'
  mesh.frustumCulled=false
  mesh.receiveShadow=true
  mesh.castShadow=false
  scene.add(mesh)
  return mesh
}

// ---- petals on the ground ----
// Read by the ground (gpu-ground.js) and by the blades of the lawn (sod-gpu.js). p: metres, z turned round.
export const hasPetals=some
let carpetMap=null
function lying(xz) {
  carpetMap??=storage(blooms,'uint',MAP.w*MAP.h).toReadOnly()
  const q=xz.sub(vec2(MAP.x,MAP.z)).div(MAP.cell).clamp(vec2(0),vec2(MAP.w-1.01,MAP.h-1.01)).toVar(), c=q.floor().toVar(), t=q.sub(c), i=int(c.y).mul(MAP.w).add(int(c.x)).toVar(), v=k=>unpackUnorm4x8(carpetMap.element(i.add(k))).xy
  const s=seasonAt(xz).toVar(), some_=late=>smoothstep(-.10,.26,s.sub(late)).mul(smoothstep(.45,.80,s.sub(late)).oneMinus())
  return mix(mix(v(0),v(1),t.x),mix(v(MAP.w),v(MAP.w+1),t.x),t.y).mul(vec2(some_(0),some_(LATE)))
}
// The wind lays them in heaps, thin veils and bare places of every size. (First a sum of sines over three full grids: petals at even distances,
// like a printed cloth; the user saw it.)
const rows_=p=>{
  const q=vec2(p.x.mul(.86).sub(p.y.mul(.51)).mul(.62),p.x.mul(.51).add(p.y.mul(.86))).toVar()
  return smoothstep(.40,.76,cornerNoise(q.mul(.47).add(5)).mul(.38).add(cornerNoise(q.mul(1.9).add(17)).mul(.36),cornerNoise(q.mul(6.7).add(41)).mul(.30)))
}
const shaken=(p,cell,turn,seed)=>{
  const c=Math.cos(turn), n=Math.sin(turn), q=vec2(p.x.mul(c).add(p.y.mul(n)),p.y.mul(c).sub(p.x.mul(n))).div(cell).toVar(), i=q.floor().add(seed)
  const a=vec3(i.x,i.y,i.x).mul(vec3(.1031,.1030,.0973)).fract().toVar(), b=a.add(a.dot(a.yxz.add(33.33))).toVar(), die=b.xxy.add(b.yzz).mul(b.zyx).fract().toVar()
  return {q,die,other:die.yzx.mul(vec3(47.3,61.7,83.9)).add(die.zxy.mul(vec3(29.1,13.7,57.3))).fract().toVar()}
}
// One grid holds a petal in some of its cells only, anywhere in the cell, of any size, narrow when it lies on its side. Five such grids of unlike
// size over each other have no spacing of their own.
function petal(p,cell,turn,seed,size) {
  const {q,die,other}=shaken(p,cell,turn,seed), long=other.x.mul(.55).add(.60).mul(size*.0130).toVar(), slim=mix(.38,.86,other.y.sqrt())
  const way=other.z.mul(6.28), off=q.fract().sub(.5).mul(cell).sub(vec2(die.y,die.z).sub(.5).mul(long.mul(-2).add(cell))).toVar(), x=off.x.mul(way.cos()).add(off.y.mul(way.sin())), y=off.y.mul(way.cos()).sub(off.x.mul(way.sin()))
  return {die,other,on:smoothstep(.84,1.10,vec2(x.div(long.mul(slim)),y.div(long)).length()).oneMinus()}
}
// Here and there a whole flower came down.
function flower_(p) {
  const {q,die,other}=shaken(p,.19,.9,211), off=q.fract().sub(.5).mul(.19).sub(vec2(die.y,die.z).sub(.5).mul(.15)).toVar(), r=off.length().toVar(), turn=atan(off.y,off.x).add(other.x.mul(6.28))
  return {die,r,on:smoothstep(.0150,.0172,r.div(turn.mul(2.5).cos().abs().mul(.34).add(.66))).oneMinus()}
}
const PALE=vec3(.68,.50,.56), PINK=vec3(.62,.34,.43), SIZES=few ? [[.055,.4,7,.9],[.079,1.9,59,1.15]] : [[.041,.4,7,.64],[.054,1.7,59,.82],[.067,2.6,113,.96],[.084,.95,151,1.1],[.107,2.1,173,1.25]]
export function petalsOnGround({k,p,dx,dy,color,rough,edge}) {
  If(seasonAt(positionWorld.xz).lessThan(.95),()=>{
    const both=lying(positionWorld.xz).toVar(), sum=both.x.add(both.y).toVar()
    If(sum.greaterThan(.01),()=>{
      const hard=k.greaterThanEqual(11).and(k.notEqual(18)).and(k.notEqual(19)), walk=k.equal(12).or(k.equal(16)).or(k.equal(17))
      // Feet and wheels keep the middle clear; along kerbs and edges they gather.
      const kerb=smoothstep(.03,.42,edge).oneMinus(), much=sum.min(1).mul(rows_(p).add(kerb.mul(hard.select(.6,0))).mul(.95).add(.05)).mul(select(hard,select(walk,.85,.6).add(kerb.mul(.9)),.80)).min(1).toVar()
      const tint=mix(PALE,PINK,both.y.div(sum)).toVar(), small=dx.length().max(dy.length()), sharp=smoothstep(.004,.016,small).oneMinus().toVar(), area=float(0).toVar()
      // Shifted by a few centimetres from place to place: no grid keeps a straight row.
      const at=p.add(vec2(cornerNoise(p.mul(6.3)),cornerNoise(p.mul(6.3).add(73))).sub(.5).mul(.05)).toVar()
      for (const [cell,turn,seed,size] of SIZES) {
        const {on,die,other}=petal(at,cell,turn,seed,size)
        color.assign(mix(color,tint.mul(die.z.mul(.50).add(.66)).mul(mix(vec3(1),vec3(.78,.62,.50),other.y.mul(other.z).mul(.9))),on.mul(select(die.x.lessThan(much.mul(.72)),1,0)).mul(sharp)))
        area.addAssign(Math.PI*(.0130*size)**2*.46*.72/(cell*cell))
      }
      if (!few) {
        const {on,die,r}=flower_(at)
        color.assign(mix(color,mix(tint.mul(vec3(.72,.42,.46)),tint.mul(1.08),smoothstep(.001,.006,r)),on.mul(select(die.x.lessThan(much.mul(.20)),1,0)).mul(sharp)))
      }
      color.assign(mix(color,tint.mul(.86),much.mul(area).mul(sharp.oneMinus()).min(.8)))
      rough.assign(mix(rough,.8,much.mul(.3)))
    })
  })
}
// A paving with a material of its own (ground-skins.js): petals and, by the ground's own function, autumn leaves.
export function strewnOn(colour,leaves) {
  if (!some) return colour
  return Fn(()=>{
    const color=vec3(colour).toVar(), p=positionWorld.xz.mul(vec2(1,-1)).toVar(), surface={k:float(12),p,dx:p.dFdx().toVar(),dy:p.dFdy().toVar(),color,rough:float(.9).toVar(),edge:float(1.2)}
    leaves(surface)
    petalsOnGround(surface)
    return color
  })()
}
// For a blade of grass at this foot: colour, and whether a petal lies on it. q: (x,-z), d: how far it is.
export const petalsOnLawn=(foot,q,d)=>Fn(()=>{
  const out=vec4(0).toVar()
  If(seasonAt(foot.xz).lessThan(.95),()=>{
    const both=lying(foot.xz).toVar(), sum=both.x.add(both.y).toVar()
    If(sum.greaterThan(.01),()=>{
      const much=sum.min(1).mul(rows_(q).mul(.95).add(.05)).mul(.80).toVar(), tint=mix(PALE,PINK,both.y.div(sum)), luck=hash(uint(foot.x.mul(97).add(5e5)).mul(uint(3001)).add(uint(foot.z.mul(97).add(5e5)))).toVar()
      out.assign(mix(select(luck.lessThan(much.mul(.16)),vec4(tint.mul(luck.mul(331).fract().mul(.35).add(.78)),1),vec4(tint,0)),vec4(tint.mul(.86),much.mul(.20)),smoothstep(14,34,d)))
    })
  })
  return out
})().toVar()
