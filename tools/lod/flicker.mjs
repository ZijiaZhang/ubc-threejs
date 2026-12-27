// Of what one sees of a mesh, the share with another colour less than so many metres below it.
import {dot,paint,parallel,project} from './raster.mjs'

const gap=.015
export function flicker({position,index,finish},bounds,skip) {
  const n=position.length/3, T=index.length/3, face=new Float32Array(3*T), pixel=Math.max(.06,Math.sqrt((bounds[3]-bounds[0]+bounds[5]-bounds[2])*(bounds[4]-bounds[1]+3)/200000))
  for (let t=0;t<T;t++) {
    const [a,b,c]=[0,1,2].map(k=>position.subarray(3*index[3*t+k],3*index[3*t+k]+3)), u=[0,1,2].map(k=>b[k]-a[k]), v=[0,1,2].map(k=>c[k]-a[k])
    const m=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...m) || 1
    face.set(m.map(x=>x/l),3*t)
  }
  const glass=i=>finish[i+3]===1 || finish[i+3]>15
  let all=0, bad=0
  for (let i=0;i<10;i++) {
    const v=parallel(bounds,i*.785+.2,i<8 ? .1 : .9,pixel), size=v.W*v.H, first=new Float32Array(size).fill(-1e9), ids=new Int32Array(size).fill(-1)
    const [X,Y,S]=project(v,position,n)
    paint(X,Y,S,index,0,T,v.W,v.H,first,ids,0,skip)
    // The second layer: whatever is not the first one.
    const below=new Float32Array(size).fill(-1e9), under=new Int32Array(size).fill(-1), one=new Float32Array(size), id=new Int32Array(size)
    for (let t=0;t<T;t++) if (!skip[t]) {
      const p=[0,1,2].map(k=>index[3*t+k]), x0=Math.max(0,Math.floor(Math.min(...p.map(k=>X[k])))), x1=Math.min(v.W-1,Math.ceil(Math.max(...p.map(k=>X[k]))))
      const y0=Math.max(0,Math.floor(Math.min(...p.map(k=>Y[k])))), y1=Math.min(v.H-1,Math.ceil(Math.max(...p.map(k=>Y[k]))))
      for (let y=y0;y<=y1;y++) for (let k=y*v.W+x0;k<=y*v.W+x1;k++) {one[k]=-1e9; id[k]=-1}
      paint(X,Y,S,index,t,t+1,v.W,v.H,one,id)
      for (let y=y0;y<=y1;y++) for (let k=y*v.W+x0;k<=y*v.W+x1;k++) if (id[k]===t && ids[k]!==t && one[k]>below[k]) {below[k]=one[k]; under[k]=t}
    }
    for (let k=0;k<size;k++) if (ids[k]>=0) {
      all++
      if (under[k]<0) continue
      const a=ids[k], b=under[k], m=face.subarray(3*a,3*a+3), cos=Math.abs(dot(m,v.to))
      if ((first[k]-below[k])*cos>gap || cos<.05 || Math.abs(dot(m,face.subarray(3*b,3*b+3)))<.99) continue
      const c=4*index[3*a], d=4*index[3*b]
      if ([0,1,2].reduce((s,q)=>s+Math.abs(finish[c+q]-finish[d+q]),0)>24 || glass(c)!==glass(d)) bad++
    }
  }
  return bad/all
}
