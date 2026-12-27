// The ball fence of NSDC in the near version.
//
//   node near.mjs <public/buildings/VBL10091.bin> <out.bin>
//
// The net was 336 upright and 25 level wires, each a box one centimetre thick: from a
// few steps away thinner than a pixel, so that only black crosses and dashes were left
// of it. Every second one stays and becomes about twice as wide, as much
// black in all; the others shrink to a point. All corners and triangles keep their
// number, because the light atlas finds its places by them.
import {readFileSync,writeFileSync} from 'node:fs'
import {gzipSync} from 'node:zlib'
import {encode,open,sets,weld} from '../../../mesh.mjs'

const [from,to]=process.argv.slice(2), mesh=open(from), {position:p,finish,index,n}=mesh, wire=0x393d40
const {to:first}=weld(p,1024), parts=sets(n), list=new Map()
for (let t=0;t<index.length;t+=3) for (let k=1;k<3;k++) parts.join(first[index[t]],first[index[t+k]])
const own=new Set(index)
for (const i of own) {
  if ((finish[4*i]<<16|finish[4*i+1]<<8|finish[4*i+2])!==wire) continue
  const key=parts.find(first[i])
  if (!list.has(key)) list.set(key,{corners:[],lo:[1e9,1e9,1e9],hi:[-1e9,-1e9,-1e9]})
  const g=list.get(key)
  g.corners.push(i)
  for (let a=0;a<3;a++) {
    g.lo[a]=Math.min(g.lo[a],p[3*i+a])
    g.hi[a]=Math.max(g.hi[a],p[3*i+a])
  }
}
const size=g=>g.hi.map((v,a)=>v-g.lo[a]), wide=.018
const upright=[...list.values()].filter(g=>{const s=size(g); return s[1]>5 && s[1]<6.1 && s[0]<.05 && s[2]<.05}).sort((a,b)=>a.lo[0]-b.lo[0])
const level=[...list.values()].filter(g=>{const s=size(g); return s[0]>60 && s[1]<1 && g.corners.length>300}).sort((a,b)=>a.lo[1]-b.lo[1])
console.log(upright.length,'upright wires',level.length,'level')
if (upright.length!==336 || level.length!==25) throw Error('Not the net this was made for')

const point=g=>{for (const i of g.corners) for (let a=0;a<3;a++) p[3*i+a]=p[3*g.corners[0]+a]}
const a=upright[0], b=upright.at(-1), l=Math.hypot(b.lo[0]-a.lo[0],b.lo[2]-a.lo[2]), u=[(b.lo[0]-a.lo[0])/l,(b.lo[2]-a.lo[2])/l]
let was=0
upright.forEach((g,k)=>{
  if (k%2) return point(g)
  const x=(g.lo[0]+g.hi[0])/2, z=(g.lo[2]+g.hi[2])/2, along=i=>(p[3*i]-x)*u[0]+(p[3*i+2]-z)*u[1], most=Math.max(...g.corners.map(along))
  was=2*most
  for (const i of g.corners) {
    const more=along(i)*(wide/2/most-1)
    p[3*i]+=more*u[0]
    p[3*i+2]+=more*u[1]
  }
})
level.forEach((g,k)=>{
  if (k%2) return point(g)
  // It sags: each corner has its partner right above or below it.
  const y=g.corners.map(i=>p[3*i+1]), x=g.corners.map(i=>p[3*i]), z=g.corners.map(i=>p[3*i+2])
  g.corners.forEach((i,c)=>{
    let lo=Infinity, hi=-Infinity
    for (let d=0;d<y.length;d++) if (Math.abs(x[d]-x[c])<.02 && Math.abs(z[d]-z[c])<.02) {lo=Math.min(lo,y[d]); hi=Math.max(hi,y[d])}
    if (hi-lo>.03) throw Error('Two wires in one')
    p[3*i+1]+=Math.sign(y[c]-(lo+hi)/2)*(wide-hi+lo)/2
  })
})
for (let i=0;i<p.length;i++) p[i]=Math.round(8192*p[i])/8192
const data=gzipSync(encode(mesh),{level:9})
writeFileSync(to,data)
console.log('width',was.toFixed(4),'->',wide+', bytes',readFileSync(from).length,'->',data.length)
