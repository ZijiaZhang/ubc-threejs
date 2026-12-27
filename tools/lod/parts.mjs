// Take a building apart: pieces (what hangs together and has one finish), without
// bevels and other detail below a few centimetres, and their sides.
import {MeshoptSimplifier} from '../../node_modules/three/examples/jsm/libs/meshopt_simplifier.module.js'
import {sets,weld} from './mesh.mjs'

await MeshoptSimplifier.ready

const flat=Math.cos(1.5*Math.PI/180), smooth=Math.cos(34*Math.PI/180)

function normalOf(p,a,b,c,out) {
  const ux=p[3*b]-p[3*a], uy=p[3*b+1]-p[3*a+1], uz=p[3*b+2]-p[3*a+2]
  const vx=p[3*c]-p[3*a], vy=p[3*c+1]-p[3*a+1], vz=p[3*c+2]-p[3*a+2]
  const x=uy*vz-uz*vy, y=uz*vx-ux*vz, z=ux*vy-uy*vx, l=Math.hypot(x,y,z)
  out[0]=x/(l||1); out[1]=y/(l||1); out[2]=z/(l||1)
  return l/2
}

// How much of a piece there is, and how thin its plates are: the least distance of
// two large triangles that look away from each other.
function solid(ids,at,limit) {
  let sum=0, thin=limit
  const large=[]
  for (let t=0;t<ids.length;t+=3) {
    const n=[], size=normalOf(at,ids[t],ids[t+1],ids[t+2],n), v=3*ids[t]
    sum+=size
    if (size>.4) large.push([...n,n[0]*at[v]+n[1]*at[v+1]+n[2]*at[v+2]])
  }
  if (large.length<600) for (const a of large) for (const b of large) if (a[0]*b[0]+a[1]*b[1]+a[2]*b[2]<-.999 && a[3]+b[3]>.0005) thin=Math.min(thin,a[3]+b[3])
  return [sum,thin]
}

// A large face that stands for a relief of ribs or boards lies as far out as they do,
// or else it may fall behind the wall they are on.
function outward(less,at,limit,move) {
  const count=at.length/3, moved=new Float32Array(at.length)
  for (let t=0;t<less.length;t+=3) {
    const n=[], [a,b,c]=[3*less[t],3*less[t+1],3*less[t+2]]
    if (normalOf(at,a/3,b/3,c/3,n)<1) continue
    const u=[0,1,2].map(k=>at[b+k]-at[a+k]), v=[0,1,2].map(k=>at[c+k]-at[a+k]), uu=u[0]*u[0]+u[1]*u[1]+u[2]*u[2], vv=v[0]*v[0]+v[1]*v[1]+v[2]*v[2], uv=u[0]*v[0]+u[1]*v[1]+u[2]*v[2], det=uu*vv-uv*uv
    let most=0
    for (let i=0;i<3*count;i+=3) {
      const x=at[i]-at[a], y=at[i+1]-at[a+1], z=at[i+2]-at[a+2], h=x*n[0]+y*n[1]+z*n[2]
      if (h<=most || h>limit) continue
      const xu=x*u[0]+y*u[1]+z*u[2], xv=x*v[0]+y*v[1]+z*v[2], p=(xu*vv-xv*uv)/det, q=(xv*uu-xu*uv)/det
      if (p>=-.01 && q>=-.01 && p+q<=1.01) most=h
    }
    if (most>.001) for (const i of [a,b,c]) {
      const rest=most-moved[i]*n[0]-moved[i+1]*n[1]-moved[i+2]*n[2]
      if (rest>0) for (let k=0;k<3;k++) moved[i+k]+=rest*n[k]
    }
  }
  for (let i=0;i<count;i++) if (moved[3*i] || moved[3*i+1] || moved[3*i+2]) move(i,moved.subarray(3*i,3*i+3))
}

// error in metres. Returns triangles as corners of the original vertices, with
// their source triangle where nothing was simplified (-1 elsewhere).
export function takeApart(g,error) {
  const {position:p,finish:f,index,count}=g, T=count/3
  const {to,places}=weld(p), pieces=sets(T)
  // Triangles meet at a vertex of the same finish. Stained granite varies a little.
  const seen=new Map()
  for (let t=0;t<T;t++) for (let k=0;k<3;k++) {
    const v=index[3*t+k], ink=f[4*v+3]===1 || f[4*v+3]===0 ? f[4*v]*65536+f[4*v+1]*256+f[4*v+2] : (f[4*v]>>3)*65536+(f[4*v+1]>>3)*256+(f[4*v+2]>>3)
    const key=to[v]*4294967296+ink*16+f[4*v+3], u=seen.get(key)
    if (u===undefined) seen.set(key,t)
    else pieces.join(u,t)
  }
  seen.clear()
  const order=new Int32Array(T).map((_,i)=>i), root=order.map(t=>pieces.find(t))
  order.sort((a,b)=>root[a]-root[b] || a-b)
  const corners=[], piece=[], source=[], outer=p.slice()
  const local=new Int32Array(places.length).fill(-1)
  let number=0
  for (let i=0;i<T;number++) {
    let j=i+1
    while (j<T && root[order[j]]===root[order[i]]) j++
    if (j-i>12 && f[4*index[3*order[i]]+3]!==1) {
      const xyz=[], back=[], ids=new Uint32Array(3*(j-i))
      for (let q=i,w=0;q<j;q++) for (let k=0;k<3;k++,w++) {
        const v=index[3*order[q]+k], u=to[v]
        if (local[u]<0) {
          local[u]=back.length
          back.push(v)
          xyz.push(p[3*v],p[3*v+1],p[3*v+2])
        }
        ids[w]=local[u]
      }
      for (const v of back) local[to[v]]=-1
      // A plate thinner than that must not fold onto itself and vanish.
      const at=new Float32Array(xyz), [all,thin]=solid(ids,at,4*error)
      let less=ids
      for (const e of [thin/4,thin/20]) {
        less=MeshoptSimplifier.simplify(ids,at,3,0,e,['ErrorAbsolute'])[0]
        if (solid(less,at,0)[0]>Math.min(.8*all,all-.3)) break
        less=ids
      }
      if (less.length<.8*ids.length) {
        outward(less,at,2*error,(i,by)=>{for (let k=0;k<3;k++) outer[3*back[i]+k]+=by[k]})
        for (let q=0;q<less.length;q+=3) {
          corners.push(back[less[q]],back[less[q+1]],back[less[q+2]])
          piece.push(number)
          source.push(-1)
        }
        i=j
        continue
      }
    }
    for (;i<j;i++) {
      const t=order[i]
      corners.push(index[3*t],index[3*t+1],index[3*t+2])
      piece.push(number)
      source.push(t)
    }
  }
  const n=piece.length, face=new Float32Array(3*n), area=new Float32Array(n), q=[0,0,0]
  for (let t=0;t<n;t++) {
    area[t]=normalOf(p,corners[3*t],corners[3*t+1],corners[3*t+2],q)
    face.set(q,3*t)
  }
  // Sides: a plane, or a surface that bends gently. Panes stay single.
  const side=sets(n), bent=new Uint8Array(n), edges=new Map()
  for (let t=0;t<n;t++) for (let k=0;k<3;k++) {
    const a=to[corners[3*t+k]], b=to[corners[3*t+(k+1)%3]], key=(Math.min(a,b)*4294967296+Math.max(a,b))
    const list=edges.get(key)
    if (list) list.push(t)
    else edges.set(key,[t])
  }
  // Wide walls with a hard edge between them are two, however blunt the corner.
  const wide=t=>{
    let long=0
    for (let k=0;k<3;k++) {
      const a=3*corners[3*t+k], b=3*corners[3*t+(k+1)%3]
      long=Math.max(long,Math.hypot(p[a]-p[b],p[a+1]-p[b+1],p[a+2]-p[b+2]))
    }
    return 2*area[t]/long>1.2
  }
  const hard=t=>[0,1,2].every(k=>{
    const v=3*corners[3*t+k], x=g.normal[v], y=g.normal[v+1], z=g.normal[v+2]
    return x*face[3*t]+y*face[3*t+1]+z*face[3*t+2]>.9985*Math.hypot(x,y,z)
  })
  for (const list of edges.values()) for (let i=0;i<list.length;i++) for (let j=0;j<i;j++) {
    const a=list[i], b=list[j]
    if (piece[a]!==piece[b]) continue
    const d=face[3*a]*face[3*b]+face[3*a+1]*face[3*b+1]+face[3*a+2]*face[3*b+2]
    if (d>smooth && !(d<flat && wide(a) && wide(b) && hard(a) && hard(b))) {
      side.join(a,b)
      if (d<flat) bent[a]=bent[b]=1
    }
  }
  const sideOf=new Int32Array(n), numbers=new Map()
  for (let t=0;t<n;t++) {
    const r=side.find(t)
    if (!numbers.has(r)) numbers.set(r,numbers.size)
    sideOf[t]=numbers.get(r)
  }
  return {corners:Int32Array.from(corners),piece:Int32Array.from(piece),source:Int32Array.from(source),
          side:sideOf,sides:numbers.size,pieces:number,face,area,bent,place:to,position:outer,n}
}
