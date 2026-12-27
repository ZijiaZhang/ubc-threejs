// The far version of one building, from its near version.
import {takeApart} from './parts.mjs'
import {dot,paint,parallel,project,tie} from './raster.mjs'
import {apart,linear,screen,shade,soften,spans} from './look.mjs'
import {convex,fans,frameOf,picture} from './plane.mjs'
import {lift,thicken} from './lift.mjs'
import {regions} from './regions.mjs'
import {rows} from './rows.mjs'
import {scatter} from './scatter.mjs'
import {hedges} from './hedges.mjs'
import {panels} from './panels.mjs'
import {backs} from './backs.mjs'
import {sets} from './mesh.mjs'

export const defaults={
  triangles:0,      // the wanted number, within a twentieth. 0: what "least" gives
  least:.014,       // square metres of a wrong picture that one triangle has to mend
  detail:.03,       // metres: bevels and roundings below this go
  large:1,          // square metres: faces from this size on are there from the start
  colour:true,      // give the faces the colour of what lay before them
  regions:1,        // cut faces where their colour changes: 0 never, 2 finer, .5 coarser
  keep:[],          // boxes [x0,y0,z0,x1,y1,z1] in the building's metres in which more is kept
  rows:true,        // fewer and wider balusters, pickets and louvres where all would cost too much
  hedges:true,      // a few boxes for a hedge of many lumps
  scatter:true,     // fewer and larger leaves and twigs
  panels:true,      // rectangles for skins of small pieces with nothing behind them
  rounds:3,         // how often to look again for what is missing most
  later:false,      // of two faces in one plane the later one counts, where the page shows that one
}
// How deep a skin may be and the finest picture, in metres, and how many places
// a metre has for the far vertices.
const before=.6, pixelLeast=.044, places=128

const turn=Math.PI/180
// Where the building is seen from: azimuth, height, weight. The first two rings
// are the eye level of a visitor and of one on higher ground.
const eyes=[
  ...Array.from({length:8},(_,i)=>[45*i+11,-9,1]), ...Array.from({length:8},(_,i)=>[45*i+33,13,.7]),
  ...Array.from({length:4},(_,i)=>[90*i+5,42,.3]), ...Array.from({length:4},(_,i)=>[90*i+40,-36,.2]), [0,89,.1],
].map(([a,h,w])=>[a*turn,h*turn,w])
const low=16

let scratch={}
function room(name,Type,size) {
  if (!scratch[name] || scratch[name].length<size) scratch[name]=new Type(size)
  return scratch[name].subarray(0,size)
}

let xy
function draw(v,mesh,ids,skip) {
  const m=v.W*v.H
  if (!xy || xy[0].length<mesh.count) xy=[0,0,0].map(()=>new Float64Array(Math.ceil(1.2*mesh.count)))
  project(v,mesh.position,mesh.count,xy)
  paint(...xy,mesh.corners,0,mesh.n,v.W,v.H,room('depth',Float32Array,m).fill(-1e9),ids.fill(-1),0,skip)
  return ids
}

// Pictures of a building from all sides, to hold others against.
class Views {
  constructor(bounds,mesh,skip) {
    const [x0,y0,z0,x1,y1,z1]=bounds
    this.pixel=Math.max(pixelLeast,Math.sqrt((x1-x0+z1-z0)*(y1-y0+3)*.7/500000))
    this.all=0
    this.seen=new Uint32Array(mesh.n)
    this.size=0
    this.list=eyes.map(([a,h,weight],i)=>{
      const v=parallel(bounds,a,h,this.pixel), m=v.W*v.H
      v.weight=weight
      this.all+=weight
      v.ids=draw(v,mesh,new Int32Array(m),skip)
      v.range=spans(v.ids,v.W,v.H)
      let covered=0
      for (let k=0;k<m;k++) if (v.ids[k]>=0) {this.seen[v.ids[k]]++; covered++}
      // Square metres, the mean of all directions at eye level.
      if (i<low) this.size+=covered*this.pixel**2/low
      v.u=new Int32Array(m)
      v.v=new Int32Array(m)
      this.colours(v,mesh,this.seen)
      soften(v.ids,this.rg,this.ba,v.W,v.H,v.range,v.u,v.v)
      return v
    })
  }
  colours(v,{n,kind,ink,face},some) {
    const rg=this.rg=room('rg',Int32Array,n), ba=this.ba=room('ba',Int32Array,n)
    const [ex,ey,ez]=v.to
    for (let t=0;t<n;t++) if (some[t]) {
      const x=face[3*t], y=face[3*t+1], z=face[3*t+2], turn=x*ex+y*ey+z*ez<0 ? -1 : 1
      shade(ink[3*t],ink[3*t+1],ink[3*t+2],kind[t],turn*x,turn*y,turn*z,v.to,rg,ba,t)
    }
  }
  // Calls each(near triangle, triangle of the mesh, difference, weight) for the pixels that show anything.
  // half: 0 or 1 for every other view, enough to choose by.
  against(mesh,skip,each,half) {
    const shown=new Uint32Array(mesh.n), drawn=this.list.map((v,i)=>{
      if (half===1-i%2) return
      const ids=draw(v,mesh,room('drawn'+i,Int32Array,v.W*v.H),skip)
      for (let k=0;k<ids.length;k++) if (ids[k]>=0) shown[ids[k]]++
      return ids
    })
    each.before?.(drawn,shown)
    const sums=[0,1].map(()=>({off:0,gone:0,cover:0}))
    this.list.forEach((v,i)=>{
      if (!drawn[i]) return
      const f=drawn[i], u=room('u',Int32Array,f.length), w=room('w',Int32Array,f.length), s=sums[i<low ? 0 : 1]
      this.colours(v,mesh,shown)
      soften(f,this.rg,this.ba,v.W,v.H,v.range,u,w)
      const unit=v.weight*this.pixel*this.pixel/this.all*(half===undefined ? 1 : 2)
      for (let y=1;y<v.H-1;y++) for (let k=y*v.W+v.range[2*y], end=y*v.W+v.range[2*y+1];k<=end;k++) {
        const a=v.ids[k], b=f[k]
        if (a<0 && b<0) continue
        const d=apart(v.u[k],v.v[k],u[k],w[k])
        s.cover++
        if (b<0) s.gone++
        if (d>60 || a<0 || b<0) s.off++
        const e=d>25 ? unit*Math.min(1,(d-25)/50) : 0
        if (e) each.pixel?.(a,b,e)
        each.any?.(i,k,b,e)
      }
    })
    return {shown,drawn,off:sums[0].off/sums[0].cover,gone:sums[0].gone/sums[0].cover,above:sums[1].off/sums[1].cover}
  }
}

// Sides of one shape and finish belong to a family. They are taken or left
// together: one window with a frame beside one without would look broken.
function familiesOf(s,g,box,long,size,first,up,keep) {
  const {sides,corners}=s, out=new Int32Array(sides), key=new Float64Array(sides)
  for (let q=0;q<sides;q++) {
    const v=corners[3*first[q]], u=up[q]/size[q], x=(box[6*q]+box[6*q+3])/2, y=(box[6*q+1]+box[6*q+4])/2, z=(box[6*q+2]+box[6*q+5])/2
    const inside=keep.findIndex(b=>x>b[0] && y>b[1] && z>b[2] && x<b[3] && y<b[4] && z<b[5])+1
    key[q]=((g.finish[4*v]*65536+g.finish[4*v+1]*256+g.finish[4*v+2])*64+g.finish[4*v+3]*4+(u>.7 ? 1 : u<-.7 ? 2 : 0))*64+inside
  }
  const order=Array.from({length:sides},(_,q)=>q).sort((a,b)=>key[a]-key[b] || long[a]-long[b])
  let count=0
  for (let i=0;i<sides;) {
    let j=i+1
    while (j<sides && key[order[j]]===key[order[i]] && long[order[j]]<1.6*long[order[i]]+.02 && long[order[j]]<1.25*long[order[j-1]]+.02) j++
    const run=order.slice(i,j).sort((a,b)=>size[a]-size[b])
    for (let a=0;a<run.length;count++) {
      let b=a+1
      while (b<run.length && size[run[b]]<1.8*size[run[a]]+1e-3 && size[run[b]]<1.3*size[run[b-1]]+1e-3) b++
      for (;a<b;a++) out[run[a]]=count
    }
    i=j
  }
  return [out,count,q=>key[q]%64>0]
}

// One typed array with room for more, the new places filled with one value.
function longer(a,size,value=0) {
  const out=new a.constructor(size).fill(value)
  out.set(a)
  return out
}

const LISTS=['corners','piece','source','side','face','area','bent','ink','kind','bounds']

// New faces join the near version, so that the pictures and all numbers go on.
function extend(s,faces) {
  const extra=faces.reduce((t,f)=>t+f.points.length-2,0), n0=s.n, v0=s.count, n=n0+extra
  const points=faces.reduce((t,f)=>t+f.points.length,0)
  s.position=longer(s.position,3*(v0+points))
  for (const name of LISTS) s[name]=longer(s[name],n*s[name].length/n0)
  let t=n0, v=v0
  for (const f of faces) {
    // The page turns the normal where one sees the back of a triangle.
    const [q0,q1,q2]=f.points, x=[0,1,2].map(k=>q1[k]-q0[k]), y=[0,1,2].map(k=>q2[k]-q0[k])
    if ((x[1]*y[2]-x[2]*y[1])*f.normal[0]+(x[2]*y[0]-x[0]*y[2])*f.normal[1]+(x[0]*y[1]-x[1]*y[0])*f.normal[2]<0) f.points.reverse()
    const from=v
    for (const q of f.points) s.position.set(q,3*v++)
    for (let i=2;i<f.points.length;i++,t++) {
      const c=[from,from+i-1,from+i]
      s.corners.set(c,3*t)
      s.piece[t]=s.pieces
      s.side[t]=s.sides
      s.source[t]=-1
      s.face.set(f.normal,3*t)
      s.ink.set(f.ink,3*t)
      s.kind[t]=f.kind
      const [a,b,d]=c.map(k=>s.position.subarray(3*k,3*k+3)), u=[0,1,2].map(k=>b[k]-a[k]), w=[0,1,2].map(k=>d[k]-a[k])
      s.area[t]=Math.hypot(u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0])/2
      s.bounds.set([0,1,2].map(k=>Math.min(a[k],b[k],d[k])),6*t)
      s.bounds.set([0,1,2].map(k=>Math.max(a[k],b[k],d[k])),6*t+3)
    }
    s.pieces++
    s.sides++
  }
  s.n=n
  s.count=v
  s.blocks=null
  s.added=faces.map(()=>[])
  for (let t=n0;t<n;t++) s.added[s.side[t]-s.sides+faces.length].push(t)
}

// A far version that somebody made by hand, with its numbers.
export function given(g,bounds,glass,out) {
  const s=whole(takeApart(g,0),g,bounds), views=new Views(bounds,s,Uint8Array.from(s.source,t=>glass?.[t] ?? 0)), total=thin(views,out,()=>{})
  return {hand:true,pack:how=>pack(out,how),measure:mesh=>measure(views,mesh),off:total.off,gone:total.gone,above:total.above,size:views.size}
}

// Leave the backs of thin plates out, as far as the picture stays the same.
function thin(views,out,say) {
  const mesh=pack(out), total=measure(views,mesh)
  for (const thick of [.08,.03]) {
    const gone=backs(mesh,total.shown,thick), number=gone.reduce((a,b)=>a+b,0)
    if (!number) break
    const left={...out,corners:out.corners.filter((_,i)=>!gone[i/3|0])}
    for (const name of ['source','clear','firm']) left[name]=out[name]?.filter((_,t)=>!gone[t])
    const now=measure(views,pack(left))
    if (now.off>total.off+.0006 || now.gone>total.gone+.0003 || now.above>total.above+.002) continue
    say(`${number} triangles at the back of thin plates left out`)
    Object.assign(out,left)
    return now
  }
  return total
}

// The finish and the box of each triangle.
function whole(s,g,bounds) {
  const {n,corners}=s
  s.position=thicken(s,s.position,bounds,t=>g.finish[4*corners[3*t]+3]===1)
  s.count=g.n
  s.kind=new Uint8Array(n)
  s.ink=new Float32Array(3*n)
  s.bounds=new Float32Array(6*n)
  for (let t=0;t<n;t++) {
    const v=4*corners[3*t]
    s.kind[t]=g.finish[v+3]
    for (let k=0;k<3;k++) {
      s.ink[3*t+k]=linear[g.finish[v+k]]
      const a=s.position[3*corners[3*t]+k], b=s.position[3*corners[3*t+1]+k], c=s.position[3*corners[3*t+2]+k]
      s.bounds[6*t+k]=Math.min(a,b,c)
      s.bounds[6*t+3+k]=Math.max(a,b,c)
    }
  }
  return s
}

export function build(g,bounds,settings={},glass=null,fixed=new Set(),say=()=>{}) {
  const o={...defaults,...settings}, tries=[]
  tie.later=o.later ? .0002 : 0
  // The number of triangles follows from what one of them has to do. Try again
  // with another price until it is the wanted one.
  for (let round=0;round<4;round++) {
    const one=attempt(g,bounds,{...o},glass,fixed,say)
    if (!o.triangles) return one
    const away=Math.log(one.count/o.triangles), last=tries.at(-1), here={one,away,price:Math.log(o.least)}
    tries.push(here)
    if (Math.abs(away)<.05) break
    const slope=last ? Math.min(-.12,Math.max(-1.2,(away-last.away)/(here.price-last.price))) : -.35
    o.least=Math.exp(here.price-Math.min(2.2,Math.max(-2.2,away/slope)))
    if (round<3) say('one triangle for every '+o.least.toFixed(4)+' m2')
  }
  const best=tries.reduce((a,b)=>Math.abs(b.away)<Math.abs(a.away) ? b : a)
  return Object.assign(best.one,{least:Math.exp(best.price)})
}

function attempt(g,bounds,o,glass,fixed,say) {
  const T0=performance.now(), ms=()=>(performance.now()-T0).toFixed(0)+' ms'
  const s=whole(takeApart(g,o.detail),g,bounds), near=s.n, own=s.sides
  let clear=new Uint8Array(near)
  if (glass) for (let t=0;t<near;t++) if (s.source[t]>=0) clear[t]=glass[s.source[t]]
  const views=new Views(bounds,s,clear), seen=views.seen
  o.least*=Math.min(1.5,Math.max(.2,Math.sqrt(views.size/1500)))
  // More than this never.
  o.triangles=Math.round(Math.max(3000+15*views.size,1.5*o.triangles))
  say(`${g.count/3} triangles, ${near} without bevels, ${own} sides, ${views.size.toFixed(0)} m2 to be seen, pixel ${views.pixel.toFixed(3)} m, ${ms()}`)

  const size=s.size=new Float64Array(own), long=new Float32Array(own), up=new Float64Array(own)
  const first=s.first=new Int32Array(own).fill(-1), price1=new Int32Array(own), round=s.round=new Uint8Array(own)
  const box=new Float32Array(6*own).map((_,i)=>i%6<3 ? Infinity : -Infinity)
  const start=new Int32Array(own+1), list=new Int32Array(near)
  for (let t=0;t<near;t++) start[s.side[t]+1]++
  for (let q=0;q<own;q++) start[q+1]+=start[q]
  const at=start.slice()
  for (let t=0;t<near;t++) {
    const q=s.side[t]
    list[at[q]++]=t
    if (first[q]<0 || s.area[t]>s.area[first[q]]) first[q]=t
    size[q]+=s.area[t]
    up[q]+=s.area[t]*s.face[3*t+1]
    if (seen[t]) price1[q]++
    if (s.bent[t]) round[q]=1
    for (let c=0;c<3;c++) {
      box[6*q+c]=Math.min(box[6*q+c],s.bounds[6*t+c])
      box[6*q+c+3]=Math.max(box[6*q+c+3],s.bounds[6*t+c+3])
    }
  }
  s.of=q=>q<own ? list.subarray(start[q],start[q+1]) : s.added[q-own]
  for (let q=0;q<own;q++) long[q]=Math.hypot(box[6*q+3]-box[6*q],box[6*q+4]-box[6*q+1],box[6*q+5]-box[6*q+2])
  const [family,families,dear]=familiesOf(s,g,box,long,size,first,up,o.keep), worth=new Float32Array(own).map((_,q)=>dear(q) ? 4 : 1)

  // Start with the large faces that are to be seen once the small ones are gone.
  let chosen=new Uint8Array(own), skip=new Uint8Array(near)
  const limit=Math.min(o.large,s.area.reduce((a,b)=>Math.max(a,b),0)*.025)
  // A course of boards is long but only a hand high: it has to prove its worth.
  const high=t=>{
    let l=0
    for (let k=0;k<3;k++) {
      const a=3*s.corners[3*t+k], b=3*s.corners[3*t+(k+1)%3], p=s.position
      l=Math.max(l,Math.hypot(p[a]-p[b],p[a+1]-p[b+1],p[a+2]-p[b+2]))
    }
    return 2*s.area[t]/l
  }
  for (let t=0;t<near;t++) if (!clear[t] && (s.kind[t]===1 ? s.area[t]>=Math.min(.09,limit) : s.area[t]>=limit && high(t)>.15)) chosen[s.side[t]]=1
  const settle=()=>{for (let t=0;t<s.n;t++) skip[t]=clear[t] || !chosen[s.side[t]] ? 1 : 0}
  settle()
  const kept=new Uint8Array(own)
  for (const v of views.list) for (const t of draw(v,s,room('drawn0',Int32Array,v.W*v.H),skip)) if (t>=0) kept[s.side[t]]=1
  chosen.set(kept)

  // What stands off a face by no more than so much is its skin.
  const height=(a,b)=>{
    const {corners,position:p,face}=s, i=3*corners[3*a], j=3*corners[3*b]
    return Math.abs(face[3*a]*(p[j]-p[i])+face[3*a+1]*(p[j+1]-p[i+1])+face[3*a+2]*(p[j+2]-p[i+2]))
  }
  const far={ink:s.ink.slice(),kind:s.kind.slice()}
  let keep=new Uint8Array(near)
  for (let t=0;t<near;t++) {
    const v=4*s.corners[3*t]
    if (fixed.has((g.finish[v]<<24|g.finish[v+1]<<16|g.finish[v+2]<<8|g.finish[v+3])>>>0)) keep[t]=1
  }
  let missing=new Float64Array(own), bare=new Float64Array(own)
  const gain=new Float64Array(families), price=new Float64Array(families)
  let sum=new Float64Array(4*own), result, open=new Uint8Array(own).fill(1), used=0
  const votes=new Map()
  const paintOver=drawn=>{
    const {side}=s, skin=s.skin=new Float64Array(s.sides)
    sum.fill(0)
    votes.clear()
    views.list.forEach((v,i)=>{
      if (!drawn[i]) return
      const f=drawn[i], w=v.weight
      for (let k=i%3;k<f.length;k+=3) {
        const a=f[k], b=v.ids[k]
        if (a<0 || b<0) continue
        const q=side[a]
        if (far.kind[a]===1 && a<near || s.kind[b]===1 && a<near || side[b]!==q && (chosen[side[b]] || height(a,b)>before)) continue
        const j=4*q, ink=s.ink
        if (side[b]!==q) skin[q]+=w
        sum[j]+=w*ink[3*b]; sum[j+1]+=w*ink[3*b+1]; sum[j+2]+=w*ink[3*b+2]; sum[j+3]+=w
        if (s.kind[b]!==s.kind[a]) votes.set(q*16+s.kind[b],(votes.get(q*16+s.kind[b]) ?? 0)+w)
      }
    })
    for (let q=0;q<s.sides;q++) skin[q]/=sum[4*q+3] || 1
    const top=new Map()
    for (const [key,w] of votes) {
      const q=Math.floor(key/16)
      if (w>.5*sum[4*q+3] && key%16!==1) top.set(q,key%16)
    }
    for (let t=0;t<s.n;t++) {
      const q=side[t]
      if (skip[t] || keep[t] || !sum[4*q+3]) continue
      for (let k=0;k<3;k++) far.ink[3*t+k]=sum[4*q+k]/sum[4*q+3]
      far.kind[t]=top.get(q) ?? s.kind[t]
    }
  }
  // Nothing there that could take its colour.
  const loose=(a,b)=>b<0 || far.kind[b]===1 && b<near || height(b,a)>before
  // Add what mends most for its triangles, look again, and so on.
  function select(rounds,share,any) {
    for (let round=0;;round++) {
      settle()
      missing.fill(0)
      bare.fill(0)
      result=views.against({...s,...far},skip,{
        before:o.colour ? paintOver : null,
        pixel(a,b,e) {
          if (a>=0 && !chosen[s.side[a]]) {
            missing[s.side[a]]+=e
            if (loose(a,b)) bare[s.side[a]]+=e
          }
        },
        any:round<rounds ? null : any,
      },round<rounds ? round%2 : undefined)
      used=0
      for (let t=0;t<s.n;t++) if (result.shown[t]) used++
      say(`${used} triangles, off ${(100*result.off).toFixed(1)} %, from above ${(100*result.above).toFixed(1)} %, gone ${(100*result.gone).toFixed(2)} %, ${ms()}`)
      if (round>=rounds) break
      gain.fill(0)
      price.fill(0)
      for (let q=0;q<own;q++) if (!chosen[q] && open[q] && price1[q]) {
        gain[family[q]]+=missing[q]*worth[q]
        price[family[q]]+=price1[q]
      }
      const best=[]
      for (let f=0;f<families;f++) if (price[f] && gain[f]>o.least*price[f]) best.push(f)
      best.sort((a,b)=>gain[b]/price[b]-gain[a]/price[a])
      let left=(o.triangles-used)*share
      const take=new Uint8Array(families)
      for (const f of best) if (price[f]<=left) {
        left-=price[f]
        take[f]=1
      }
      if (!take.includes(1)) {rounds=round+1; continue}
      for (let q=0;q<own;q++) if (take[family[q]] && price1[q] && open[q]) chosen[q]=1
    }
  }
  const wrong=views.list.map(v=>new Float32Array(v.W*v.H))
  select(o.rounds,.5,(i,k,b,e)=>{wrong[i][k]=e})

  // Rows of thin things and skins without a back get faces of their own.
  const faces=[], middle=[0,1,2].map(k=>(bounds[k]+bounds[k+3])/2)
  if (o.rows) {
    for (let q=0;q<own;q++) open[q]=chosen[q] || clear[first[q]] ? 0 : 1
    const {strips,replaced,rails}=rows(s,o,{open,missing,bare,middle})
    faces.push(...strips)
    for (const q of replaced) open[q]=0
    for (const q of rails) worth[q]=5
    if (strips.length) say(`${replaced.size} sides of thin things in rows as ${strips.length} strips`)
  }
  if (o.hedges) {
    const {found,replaced}=hedges(s,o,{clear:clear.length && Uint8Array.from(first,t=>clear[t]),missing})
    faces.push(...found)
    for (const q of replaced) open[q]=chosen[q]=0
    if (found.length) say(`${replaced.size} sides of hedges and bushes as ${found.length}`)
  }
  if (o.scatter) {
    for (let q=0;q<own;q++) if (chosen[q] || clear[first[q]]) open[q]=0
    const {found,replaced}=scatter(s,o,{open,missing,bare})
    faces.push(...found)
    for (const q of replaced) open[q]=0
    if (found.length) say(`${replaced.size} sides of leaves, twigs and the like as ${found.length}`)
  }
  if (o.panels) {
    // A skin counts as a whole: a tile in the shade hardly differs from the pane behind
    // it and belongs to it all the same.
    const members=[], alone=new Int32Array(own)
    views.list.forEach((v,i)=>{
      const f=result.drawn[i]
      if (f) for (let k=0;k<f.length;k++) if (v.ids[k]>=0) alone[s.side[v.ids[k]]]+=loose(v.ids[k],f[k]) ? 1 : -1
    })
    for (let q=0;q<own;q++) if (!chosen[q] && open[q] && !round[q] && (bare[q]>0 || alone[q]>0) && s.kind[first[q]]!==1) members.push(q)
    const found=panels(s,o,{members,missing:bare})
    for (const {frame:{right,up,n},at,rect:[x0,y0,x1,y1]} of found) {
      const points=[[x0,y0],[x1,y0],[x1,y1],[x0,y1]].map(([x,y])=>[0,1,2].map(k=>x*right[k]+y*up[k]+at*n[k]))
      faces.push({points,normal:n,ink:[.5,.5,.5],kind:0,panel:true})
    }
    if (found.length) say(`${found.length} panels for skins without a back`)
  }
  if (faces.length) {
    extend(s,faces)
    far.ink=longer(far.ink,3*s.n)
    far.ink.set(s.ink.subarray(3*near),3*near)
    far.kind=longer(far.kind,s.n)
    far.kind.set(s.kind.subarray(near),near)
    clear=longer(clear,s.n)
    skip=longer(skip,s.n)
    chosen=longer(chosen,s.sides,1)
    sum=new Float64Array(4*s.sides)
    missing=longer(missing,s.sides)
    // A strip keeps its colour, a panel or a hedge takes what the eye sees there.
    keep=longer(keep,s.n)
    for (let t=near;t<s.n;t++) keep[t]=faces[s.side[t]-own].panel || faces[s.side[t]-own].seen ? 0 : 1
    // Strips before a wall: courses of brick or boards are often better as its colour.
    const worse=new Map()
    select(1,1,(i,k,b,e)=>{
      const run=b<near ? 0 : faces[s.side[b]-own].skin
      if (run) worse.set(run,(worse.get(run) ?? 0)+e-wrong[i][k])
    })
    let less=0
    faces.forEach((f,i)=>{if (worse.get(f.skin)>0) {chosen[own+i]=0; less++}})
    if (less) {
      say(less+' strips left away again')
      select(0,1)
    }
  }
  return finish({g,s,far,o,views,clear,skip,result,chosen,say,ms,near,own,faces})
}

// Put the triangles together that stay, cut where the colour changes.
function finish({g,s,far,o,views,clear,skip,result,chosen,say,ms,near,own,faces:made}) {
  const {corners,side,source,face,size,first}=s
  const out={corners:[],position:[],normal:[],finish:[],source:[],clear:[],from:[],firm:[]}
  const count=new Int32Array(s.sides), whole=new Uint8Array(s.sides)
  for (let t=0;t<s.n;t++) {
    count[side[t]]++
    if (!skip[t] && result.shown[t]) whole[side[t]]=1
  }
  // The two halves of a pane stay together.
  const shown=result.shown.slice()
  for (let t=0;t+1<near;t++) if (s.kind[t]===1 && corners[3*t]===corners[3*t+3] && corners[3*t+2]===corners[3*t+4]) shown[t]=shown[t+1]=Math.max(shown[t],shown[t+1])
  // The facets of a curved side, the largest first. In a flat vault two that look the
  // same way may lie far apart.
  const facetsOf=(list,bent)=>{
    const found=[]
    for (const t of [...list].sort((a,b)=>s.area[b]-s.area[a])) {
      const n=[0,1,2].map(c=>face[3*t+c])
      const one=found.find(f=>(!bent || dot(f.n,n)>.9999) && [0,1,2].every(k=>Math.abs(dot(f.n,s.position.subarray(3*corners[3*t+k]))-f.at)<.04))
      if (one) one.list.push(t)
      else found.push({n,at:dot(n,s.position.subarray(3*corners[3*t])),list:[t]})
    }
    return found
  }
  const layers=[], large=list=>list.reduce((a,t)=>a+s.area[t],0)
  for (let q=0;q<s.sides;q++) if (whole[q]) for (const list of q>=own || !s.round[q] ? [s.of(q)] : size[q]<2 ? [] : facetsOf(s.of(q),true).map(f=>f.list).filter(list=>large(list)>.25)) {
    const t=list.reduce((a,b)=>s.area[b]>s.area[a] ? b : a), box=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]
    for (const t of list) for (let c=0;c<3;c++) {
      box[c]=Math.min(box[c],s.bounds[6*t+c])
      box[c+3]=Math.max(box[c+3],s.bounds[6*t+c+3])
    }
    layers.push({q,list,t,size:large(list),seen:views.pixel**2*list.reduce((a,t)=>a+result.shown[t],0),box})
  }
  const [lifted,blind]=lift(s,layers)
  if (lifted.size) say(lifted.size+' faces moved off what lies on them')
  const vertex=(q,n,ink,up=0,from=-1)=>{
    out.from.push(from)
    out.position.push(q[0]+up*n[0]/127,q[1]+up*n[1]/127,q[2]+up*n[2]/127)
    out.normal.push(...n)
    out.finish.push(...ink)
    return out.position.length/3-1
  }
  const cut=[], faces=new Map(), sight=o.colour && samples(s,views,result.drawn,near,b=>chosen[side[b]])
  if (o.colour) for (let q=0;q<s.sides;q++) if (whole[q]) {
    const list=[...s.of(q)].filter(t=>result.shown[t]), panel=q>=own, t=list[0]
    if (t===undefined || (panel ? !made[q-own].panel : s.kind[t]===1 || size[q]<(s.round[q] ? 20 : 1) || s.skin[q]<.03)) continue
    // A round wall is painted facet by facet, and only if one of them is cut.
    const facets=panel ? [{list}] : facetsOf(list,s.round[q])
    if (facets.length>200) continue
    const some=[]
    for (const {list:part} of facets) {
      const one=facade(s,q,part,near,clear,skip,b=>
        !panel && (side[b]!==q && chosen[side[b]] || s.kind[b]===1) ? null : [s.ink[3*b],s.ink[3*b+1],s.ink[3*b+2],s.kind[b]])
      if (one) some.push({...one,q,list:part,slope:facets.length>1 && slope(part,one.frame,s,g)})
    }
    if (some.length) faces.set(q,some)
  }
  // As many cuts as the wanted number of triangles allows.
  let base=0, price=o.regions ? 2.5*o.least/o.regions : Infinity
  const painted=new Set()
  for (const some of faces.values()) for (const {list} of some) for (const t of list) painted.add(t)
  for (let t=0;t<s.n;t++) if (result.shown[t] && !painted.has(t)) base++
  for (let round=0;round<12;round++,price*=1.5) {
    let sum=base
    cut.length=0
    for (const some of faces.values()) {
      const all=some.map(face=>({...face,parts:face.parts(price)}))
      const [{q,list:[t],parts:[one]}]=all
      if (all.every(({parts})=>parts.length<2) && (all.length>1 || sight(q,far.ink.subarray(3*t,3*t+3))<=sight(q,one.ink))) {
        for (const {list} of all) sum+=list.length
        continue
      }
      for (const face of all) {
        cut.push(face)
        for (const p of face.parts) sum+=fans(p.pieces)
      }
    }
    if (sum<=o.triangles) break
  }
  if (cut.length) say(cut.length+' faces painted, with '+cut.reduce((t,c)=>t+c.parts.length,0)+' colours')
  painted.clear()
  for (const {q,list} of cut) for (const t of s.round[q] && q<own ? list : s.of(q)) painted.add(t)
  for (let t=0;t<s.n;t++) {
    if (clear[t] ? s.area[t]<.09 : skip[t] || !(shown[t] || count[side[t]]<=2 && whole[side[t]])) continue
    if (painted.has(t) || blind.get(side[t])) continue
    const v=4*corners[3*t], ink=[0,1,2].map(k=>screen(far.ink[3*t+k])), flat=[0,1,2].map(k=>Math.round(127*face[3*t+k]))
    const same=t<near && far.kind[t]===s.kind[t] && ink.reduce((a,x,k)=>a+Math.abs(x-g.finish[v+k]),0)<8
    for (let k=0;k<3;k++) {
      const i=corners[3*t+k]
      out.corners.push(vertex(s.position.subarray(3*i,3*i+3),source[t]>=0 ? g.normal.subarray(3*i,3*i+3) : flat,
        same ? g.finish.subarray(4*i,4*i+4) : [...ink,classOf(far.kind[t])],lifted.get(side[t]),source[t]>=0 && s.kind[t]===1 ? i : -1))
    }
    out.source.push(blind.has(side[t]) ? -1 : source[t])
    out.clear.push(clear[t])
    out.firm.push(0)
  }
  for (const {q,parts,frame,at,slope} of cut) for (const {pieces,ink,kind} of parts) {
    const flat=frame.n.map(x=>Math.round(127*x)), bytes=[...ink.slice(0,3).map(screen),classOf(kind ?? (q<own ? far.kind[s.first[q]] : 0))]
    for (const piece of pieces) {
      const ids=piece.map(([x,y])=>vertex([0,1,2].map(k=>x*frame.right[k]+y*frame.up[k]+at*frame.n[k]),slope ? slope(x,y) : flat,bytes,lifted.get(q)))
      for (let i=2;i<ids.length;i++) {
        out.corners.push(ids[0],ids[i-1],ids[i])
        out.source.push(-1)
        out.clear.push(0)
        out.firm.push(1)
      }
    }
  }
  const mesh=pack(out), start=measure(views,mesh)
  // What has disappeared behind the new faces.
  const stay=mesh.clear.map((c,t)=>c || start.shown[t] || mesh.finish[4*mesh.index[3*t]+3]===1)
  out.corners=out.corners.filter((_,i)=>stay[i/3|0])
  out.source=out.source.filter((_,t)=>stay[t])
  out.clear=out.clear.filter((_,t)=>stay[t])
  out.firm=out.firm.filter((_,t)=>stay[t])
  // The wanted number counts the backs too, though they go.
  const number=out.source.length, total=thin(views,out,say)
  say(`${out.source.length} triangles, off ${(100*total.off).toFixed(1)} %, gone ${(100*total.gone).toFixed(2)} %, ${ms()}`)
  return {pack:how=>pack(out,how),measure:mesh=>measure(views,mesh),count:number,off:total.off,gone:total.gone,above:total.above,size:views.size}
}

// The parts of one flat side that differ in colour from each other.
function facade(s,q,list,near,clear,skip,colour) {
  const {position:p,corners,face}=s
  let edge, long=0
  for (const t of list) for (let k=0;k<3;k++) {
    const a=3*corners[3*t+k], b=3*corners[3*t+(k+1)%3], d=[p[b]-p[a],p[b+1]-p[a+1],p[b+2]-p[a+2]], l=Math.hypot(...d)
    if (l>long) {long=l; edge=d}
  }
  const t0=list.reduce((a,b)=>s.area[b]>s.area[a] ? b : a), n=[face[3*t0],face[3*t0+1],face[3*t0+2]], frame=frameOf(n,edge), {right,up}=frame
  const v0=3*corners[3*t0], at=p[v0]*n[0]+p[v0+1]*n[1]+p[v0+2]*n[2]
  const rect=[Infinity,Infinity,-Infinity,-Infinity], triangles=[]
  for (const t of list) triangles.push([0,1,2].map(k=>{
    const v=3*corners[3*t+k], q=[p[v]*right[0]+p[v+1]*right[1]+p[v+2]*right[2],p[v]*up[0]+p[v+1]*up[1]+p[v+2]*up[2]]
    for (const c of [0,1]) {rect[c]=Math.min(rect[c],q[c]); rect[c+2]=Math.max(rect[c+2],q[c])}
    return q
  }))
  const texel=Math.max(.055,Math.sqrt((rect[2]-rect[0])*(rect[3]-rect[1])/150000))
  const pixels=picture(s,frame,at,rect,texel,before,.02,t=>t<near && !clear[t])
  // Only where nothing else that stays lies on it.
  const top=picture(s,frame,at,rect,texel,before,.02,t=>!skip[t])
  for (let k=0;k<top.ids.length;k++) if (top.ids[k]<0 || s.side[top.ids[k]]!==q) pixels.ids[k]=-1
  const parts=regions(pixels,convex(triangles),colour,.35)
  return parts && {parts,frame,at}
}

// Single stones have their own look, one that a wall of them does not have.
const classOf=kind=>kind===12 || kind===13 ? 4 : kind

export function measure(views,mesh) {
  const n=mesh.index.length/3, face=new Float32Array(3*n), ink=new Float32Array(3*n), kind=new Uint8Array(n), skip=Uint8Array.from(mesh.clear)
  const {position:p,index}=mesh
  for (let t=0;t<n;t++) {
    const [a,b,c]=[0,1,2].map(k=>3*index[3*t+k]), v=4*index[3*t]
    const ux=p[b]-p[a], uy=p[b+1]-p[a+1], uz=p[b+2]-p[a+2], vx=p[c]-p[a], vy=p[c+1]-p[a+1], vz=p[c+2]-p[a+2]
    const x=uy*vz-uz*vy, y=uz*vx-ux*vz, z=ux*vy-uy*vx, l=Math.hypot(x,y,z) || 1
    face[3*t]=x/l; face[3*t+1]=y/l; face[3*t+2]=z/l
    for (let k=0;k<3;k++) ink[3*t+k]=linear[mesh.finish[v+k]]
    kind[t]=mesh.finish[v+3]>15 ? 1 : mesh.finish[v+3]
  }
  return views.against({position:p,corners:index,count:p.length/3,n,face,ink,kind},skip,{})
}

// What stands free and is thin or a pane may move by a few millimetres more, and packs
// better then. Between the parts of a wall that would open slits.
function freely({corners,position,finish,firm}) {
  const T=corners.length/3, up=sets(T), owner=new Map(), out=new Uint8Array(T), number=new Int32Array(T), wide=new Uint8Array(T)
  for (let t=0;t<T;t++) for (let k=0;k<3;k++) {
    const i=3*corners[3*t+k], key=[0,1,2].map(c=>Math.round(position[i+c]*places)).join()
    if (owner.has(key)) up.join(t,owner.get(key))
    else owner.set(key,t)
  }
  for (let t=0;t<T;t++) {
    const q=up.find(t), [a,b,c]=[0,1,2].map(k=>3*corners[3*t+k]), length=(a,b)=>Math.hypot(position[a]-position[b],position[a+1]-position[b+1],position[a+2]-position[b+2])
    const x=length(a,b), y=length(b,c), z=length(c,a), h=(x+y+z)/2, area=Math.sqrt(Math.max(0,h*(h-x)*(h-y)*(h-z)))
    number[q]++
    if (firm?.[t] || finish[4*corners[3*t]+3]!==1 && 2*area/Math.max(x,y,z)>.3) wide[q]=1
  }
  for (let t=0;t<T;t++) out[t]=!wide[up.find(t)] && number[up.find(t)]<=24 ? 1 : 0
  return out
}

// One vertex for each place, normal and finish, in the order of their use. Panes share
// corners as they do near by, or they would lose their rooms.
// keys: finishes the page finds by their place, which may not move by a millimetre,
// codes: the rooms of panes that the page would give another one, see glass.mjs, way:
// 'loose' for fewer bytes, 'still' where panes may not move, as in some made by hand.
function pack(out,{keys,codes,way}={}) {
  const {corners,position,normal,finish,source,clear,from}=out, free=way==='loose' && (out.free??=freely(out))
  const seen=new Map(), xyz=[], n=[], f=[], index=new Uint32Array(corners.length)
  corners.forEach((i,k)=>{
    const ink=(finish[4*i]<<24|finish[4*i+1]<<16|finish[4*i+2]<<8|finish[4*i+3])>>>0, tag=codes?.get(k/3|0)?.[k%3] ?? finish[4*i+3]
    const fine=keys?.has(ink) || way==='still' && finish[4*i+3]===1 ? 4096 : free?.[k/3|0] ? places/2 : places, q=[0,1,2].map(k=>Math.round(position[3*i+k]*fine)/fine)
    const key=q[0]+','+q[1]+','+q[2]+','+normal[3*i]+','+normal[3*i+1]+','+normal[3*i+2]+','+ink+','+tag+','+from[i]
    let j=seen.get(key)
    if (j===undefined) {
      seen.set(key,j=xyz.length/3)
      xyz.push(...q)
      n.push(normal[3*i],normal[3*i+1],normal[3*i+2])
      f.push(finish[4*i],finish[4*i+1],finish[4*i+2],tag)
    }
    index[k]=j
  })
  return {position:new Float32Array(xyz),normal:new Int8Array(n),finish:new Uint8Array(f),index,source,clear}
}

// The normals across a facet of a round wall, from those at its corners.
function slope(list,{right,up},s,g) {
  const rows=[]
  for (const t of list) for (let k=0;k<3;k++) {
    const v=3*s.corners[3*t+k], at=e=>s.position[v]*e[0]+s.position[v+1]*e[1]+s.position[v+2]*e[2]
    // The corner of a face made larger may be that of a bevel, whose normal is another.
    const own=[0,1,2].map(k=>127*s.face[3*t+k]), n=g.normal.subarray(v,v+3)
    rows.push([at(right),at(up),...dot(own,n)<.93*127*Math.hypot(...n) ? own : n])
  }
  const mean=rows[0].map((_,i)=>rows.reduce((t,r)=>t+r[i],0)/rows.length)
  let a=1e-6, b=0, c=1e-6
  const u=[0,0,0], w=[0,0,0]
  for (const r of rows) {
    const x=r[0]-mean[0], y=r[1]-mean[1]
    a+=x*x; b+=x*y; c+=y*y
    for (let k=0;k<3;k++) {u[k]+=x*r[2+k]; w[k]+=y*r[2+k]}
  }
  const det=a*c-b*b || 1
  return (x,y)=>{
    x-=mean[0]
    y-=mean[1]
    const n=[0,1,2].map(k=>mean[2+k]+(x*(c*u[k]-b*w[k])+y*(a*w[k]-b*u[k]))/det), l=Math.hypot(...n) || 1
    return n.map(q=>Math.round(127*q/l))
  }
}

// What the eye sees near by where the far version shows a side: the answer tells
// how wrong a colour is there, of 0 to 1.
function samples(s,views,drawn,near,other) {
  const {side,kind,ink}=s, number=new Int32Array(s.sides), lists=new Map()
  const each=visit=>views.list.forEach((v,i)=>{
    const f=drawn[i], b=v.ids
    if (f) for (let k=i%5;k<f.length;k+=5) if (f[k]>=0 && b[k]>=0 && kind[b[k]]!==1 && (side[b[k]]===side[f[k]] || !other(b[k]))) visit(side[f[k]],b[k])
  })
  each(q=>number[q]++)
  const step=number.map(n=>Math.ceil(n/300)), turn=new Int32Array(s.sides)
  each((q,b)=>{
    if (turn[q]++%step[q]) return
    if (!lists.has(q)) lists.set(q,[])
    lists.get(q).push(b)
  })
  return (q,colour)=>{
    const c=[...colour].map(screen), list=lists.get(q) ?? []
    return list.reduce((t,b)=>t+Math.min(1,Math.max(0,([0,1,2].reduce((m,k)=>m+Math.abs(screen(ink[3*b+k])-c[k]),0)-20)/45)),0)/(list.length || 1)
  }
}
