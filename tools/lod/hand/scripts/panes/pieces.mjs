// The connected pieces of a mesh with their box along their own axes.
import {sets,weld} from '../../../mesh.mjs'
export const classes=['plaster','glass','metal','roof','masonry','timber','granite','brick']
export function pieces(g) {
  const {position:p,index,finish,count}=g, T=count/3, {to,places}=weld(p), S=sets(places.length), key=new Map(), ink=t=>{const v=4*index[3*t]; return (finish[v]<<24|finish[v+1]<<16|finish[v+2]<<8|finish[v+3])>>>0}
  for (let t=0;t<T;t++) {S.join(to[index[3*t]],to[index[3*t+1]]); S.join(to[index[3*t]],to[index[3*t+2]])}
  const of=new Int32Array(T), list=[]
  for (let t=0;t<T;t++) {
    const k=S.find(to[index[3*t]])+':'+ink(t)
    if (!key.has(k)) {key.set(k,list.length); list.push({t:[],code:ink(t)})}
    of[t]=key.get(k)
    list[of[t]].t.push(t)
  }
  for (const q of list) {
    let best=0, n=[0,1,0], long=0, e=[1,0,0]
    for (const t of q.t) {
      const [a,b,c]=[0,1,2].map(k=>3*index[3*t+k]), u=[0,1,2].map(k=>p[b+k]-p[a+k]), v=[0,1,2].map(k=>p[c+k]-p[a+k])
      const m=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...m)
      if (l>best) {best=l; n=m.map(x=>x/l)}
    }
    for (const t of q.t) for (let k=0;k<3;k++) {
      const a=3*index[3*t+k], b=3*index[3*t+(k+1)%3], d=[0,1,2].map(k=>p[b+k]-p[a+k]), l=Math.hypot(...d), s=Math.abs(d[0]*n[0]+d[1]*n[1]+d[2]*n[2])
      if (s<.01*l && l>long+1e-4) {
        // Not the diagonal: another edge of the same triangle stands square on it.
        const c=3*index[3*t+(k+2)%3], f=[0,1,2].map(k=>p[c+k]-p[a+k]), g2=[0,1,2].map(k=>p[c+k]-p[b+k]), sq=v=>Math.abs(v[0]*d[0]+v[1]*d[1]+v[2]*d[2])<.02*l*Math.hypot(...v)
        if (sq(f) || sq(g2) || !long) {long=l; e=d.map(x=>x/l)}
      }
    }
    const w=[n[1]*e[2]-n[2]*e[1],n[2]*e[0]-n[0]*e[2],n[0]*e[1]-n[1]*e[0]], lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9]
    for (const t of q.t) for (let k=0;k<3;k++) {const a=3*index[3*t+k]; [n,w,e].forEach((d,i)=>{const x=p[a]*d[0]+p[a+1]*d[1]+p[a+2]*d[2]; lo[i]=Math.min(lo[i],x); hi[i]=Math.max(hi[i],x)})}
    Object.assign(q,{axes:[n,w,e],lo,hi,size:lo.map((x,i)=>hi[i]-x),tris:q.t.length,ink:classes[q.code&255]+' '+(q.code>>>8).toString(16).padStart(6,'0')})
  }
  return {n:list.length,of,list}
}
