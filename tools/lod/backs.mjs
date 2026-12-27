// A thin plate or a pane has two faces, and the page draws both sides of each: one of
// them is enough. The one that is seen less goes, if the picture stays as it is.
import {dot} from './raster.mjs'
import {sets} from './mesh.mjs'

// mesh and its lists as pack in shell.mjs makes them, shown: how many pixels show each
// triangle. Returns those that may go. Panes one sees through keep both faces, they
// would be half as dense.
export function backs({position:p,normal,finish,index,clear},shown,thick) {
  const T=index.length/3, up=sets(T), owner=new Map(), face=new Float32Array(3*T), parts=new Map(), out=new Uint8Array(T)
  for (let t=0;t<T;t++) {
    const [a,b,c]=[0,1,2].map(k=>3*index[3*t+k]), u=[0,1,2].map(k=>p[b+k]-p[a+k]), v=[0,1,2].map(k=>p[c+k]-p[a+k])
    const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], turn=dot(n,normal.subarray(a,a+3))<0 ? -1 : 1, l=turn*Math.hypot(...n) || 1
    face.set(n.map(x=>x/l),3*t)
    for (let k=0;k<3;k++) {
      const v=index[3*t+k]
      if (owner.has(v)) up.join(t,owner.get(v))
      else owner.set(v,t)
    }
  }
  for (let t=0;t<T;t++) if (!clear[t]) {
    const q=up.find(t)
    if (!parts.has(q)) parts.set(q,[])
    parts.get(q).push(t)
  }
  const list=[]
  for (const some of parts.values()) {
    const n=face.subarray(3*some[0],3*some[0]+3), v=4*index[3*some[0]]
    if (some.length>4 || some.some(t=>dot(n,face.subarray(3*t,3*t+3))<.99)) continue
    const lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity]
    for (const t of some) for (let k=0;k<3;k++) for (let c=0;c<3;c++) {
      const x=p[3*index[3*t+k]+c]
      lo[c]=Math.min(lo[c],x)
      hi[c]=Math.max(hi[c],x)
    }
    list.push({some,n,lo,hi,look:finish[v]*16777216+finish[v+1]*65536+finish[v+2]*256+finish[v+3],seen:some.reduce((s,t)=>s+shown[t],0),stays:true})
  }
  list.sort((a,b)=>a.lo[0]-b.lo[0])
  list.forEach((a,i)=>{
    for (let j=i+1;j<list.length && a.stays && list[j].lo[0]-a.lo[0]<=thick+.03;j++) {
      const b=list[j]
      if (!b.stays || a.look!==b.look || dot(a.n,b.n)>-.99) continue
      const d=[0,1,2].map(k=>(b.lo[k]+b.hi[k]-a.lo[k]-a.hi[k])/2), off=dot(d,a.n)
      if (Math.abs(off)>thick || Math.hypot(...d.map((x,k)=>x-off*a.n[k]))>.04 || [0,1,2].some(k=>Math.abs(b.hi[k]-b.lo[k]-a.hi[k]+a.lo[k])>.08)) continue
      const less=a.seen<b.seen ? a : b
      less.stays=false
      for (const t of less.some) out[t]=1
    }
  })
  return out
}
