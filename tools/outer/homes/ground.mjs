// node ground.mjs <houses.json> <out.json>
// The page's own ground round every home: a .5 m grid over its box and 9 m
// beyond, so that floors, steps, plinths and windows sit on what the
// visitor walks on and not on the 1 m survey.
import {readFileSync, writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {decodeTerrain} from '../../../src/terrain-codec.js'

const [list,out]=process.argv.slice(2)
const PUBLIC=process.env.PAGE_PUBLIC ?? 'D:/UBC/ubc-threejs/public/', cells=PUBLIC+'ground/cells/', C=8, STEP=.5, ROOM=9
const homes=JSON.parse(readFileSync(list,'utf8'))
const boxes=homes.map(b=>{
  const x=b.corners.map(q=>q[0]), z=b.corners.map(q=>q[1])
  return {id:b.id,x0:Math.floor(Math.min(...x)-ROOM),z0:Math.floor(Math.min(...z)-ROOM),
    x1:Math.ceil(Math.max(...x)+ROOM),z1:Math.ceil(Math.max(...z)+ROOM)}
})
const wanted=(a,b,c,d)=>boxes.some(q=>q.x0<=c && q.x1>=a && q.z0<=d && q.z1>=b)
const grid=new Map()
for (const [name,tiles] of JSON.parse(readFileSync(cells+'index.json','utf8'))) for (let i=0;i<tiles.length;i++) {
  if (!wanted(...tiles[i].slice(0,4))) continue
  const q=decodeTerrain(gunzipSync(readFileSync(`${cells}${name}.${i}.bin`)))
  for (let t=0;t<q.index.length-q.paint;t+=3) {
    if (q.finish[2*q.index[t]]===20) continue
    const p=[0,1,2].map(j=>{const v=3*q.index[t+j]; return [q.xyz[v],q.xyz[v+1],q.xyz[v+2]]})
    const xs=p.map(v=>v[0]), zs=p.map(v=>v[2])
    const [x0,x1,z0,z1]=[Math.min(...xs),Math.max(...xs),Math.min(...zs),Math.max(...zs)]
    if (!wanted(x0,z0,x1,z1)) continue
    for (let a=Math.floor(x0/C);a<=x1/C;a++) for (let b=Math.floor(z0/C);b<=z1/C;b++) {
      const k=a+','+b
      if (!grid.has(k)) grid.set(k,[])
      grid.get(k).push(p)
    }
  }
}
function height(x,z) {
  let best=null
  for (const [a,b,c] of grid.get(Math.floor(x/C)+','+Math.floor(z/C))??[]) {
    const u=b[0]-a[0],v=b[2]-a[2],s=c[0]-a[0],t=c[2]-a[2],d=u*t-v*s
    if (Math.abs(d)<1e-9) continue
    const dx=x-a[0],dz=z-a[2],w=(dx*t-dz*s)/d,r=(dz*u-dx*v)/d
    if (w<-1e-6||r<-1e-6||w+r>1+1e-6) continue
    const y=a[1]+w*(b[1]-a[1])+r*(c[1]-a[1])
    if (best===null || y>best) best=y
  }
  return best
}
const result={}
let holes=0
for (const {id,x0,z0,x1,z1} of boxes) {
  const nx=(x1-x0)/STEP+1, nz=(z1-z0)/STEP+1, h=[]
  for (let j=0;j<nz;j++) for (let i=0;i<nx;i++) {
    const y=height(x0+i*STEP,z0+j*STEP)
    if (y===null) holes++
    h.push(y===null?null:+y.toFixed(3))
  }
  result[id]={x0,z0,nx,nz,step:STEP,h}
}
writeFileSync(out,JSON.stringify(result))
console.log('ground of',boxes.length,'homes,',holes,'points without ground')
