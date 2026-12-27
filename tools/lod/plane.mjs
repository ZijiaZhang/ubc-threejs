// Work in the plane of a flat side: a picture of what lies on it, seen along its
// normal, and convex pieces of it that can be cut.
import {paint} from './raster.mjs'

// Axes in the plane: level and upwards on a wall. A deck or a flat roof takes the
// direction of its longest edge.
export function frameOf(n,edge) {
  let a=[n[2],0,-n[0]]
  if (Math.hypot(...a)<.3) a=edge ?? [1,0,0]
  const l=Math.hypot(...a), r=a.map(x=>x/l)
  // Take out what is left along the normal.
  const d=r[0]*n[0]+r[1]*n[1]+r[2]*n[2], q=r.map((x,k)=>x-d*n[k]), m=Math.hypot(...q)
  const right=q.map(x=>x/m)
  return {n,right,up:[n[1]*right[2]-n[2]*right[1],n[2]*right[0]-n[0]*right[2],n[0]*right[1]-n[1]*right[0]]}
}

const X=new Float64Array(3), Y=new Float64Array(3), S=new Float64Array(3), one=Uint32Array.of(0,1,2)

// Triangles that lie close together, in blocks with a common box.
export function blocksOf({n,bounds}) {
  const key=new Float64Array(n), spread=v=>{v&=1023; v=(v|v<<16)&0x30000ff; v=(v|v<<8)&0x300f00f; v=(v|v<<4)&0x30c30c3; return (v|v<<2)&0x9249249}
  const least=[0,1,2].map(c=>{let m=Infinity; for (let t=0;t<n;t++) m=Math.min(m,bounds[6*t+c]); return m})
  for (let t=0;t<n;t++) key[t]=[0,1,2].reduce((k,c)=>k+spread(((bounds[6*t+c]+bounds[6*t+3+c])/2-least[c])*3)*2**c,0)
  const order=Int32Array.from({length:n},(_,t)=>t).sort((a,b)=>key[a]-key[b]), boxes=[]
  for (let i=0;i<n;i+=48) {
    const box=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]
    for (const t of order.subarray(i,i+48)) for (let c=0;c<3;c++) {
      box[c]=Math.min(box[c],bounds[6*t+c])
      box[c+3]=Math.max(box[c+3],bounds[6*t+c+3])
    }
    boxes.push(box)
  }
  return {order,boxes}
}

// Which triangle lies on top at each point of a rectangle [x0,y0,x1,y1] of the
// plane at height at along the normal, looking down from top above it.
export function picture(s,{n,right,up},at,[x0,y0,x1,y1],texel,top,under=.02,choose) {
  const W=Math.max(1,Math.ceil((x1-x0)/texel)), H=Math.max(1,Math.ceil((y1-y0)/texel)), ids=new Int32Array(W*H).fill(-1), depth=new Float32Array(W*H).fill(-1e9)
  const {position:p,corners,bounds,face}=s
  // The box of the block of space in question, in the building's axes.
  const lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity]
  for (const x of [x0,x1]) for (const y of [y0,y1]) for (const z of [at-under,at+top]) for (let c=0;c<3;c++) {
    const v=x*right[c]+y*up[c]+z*n[c]
    lo[c]=Math.min(lo[c],v)
    hi[c]=Math.max(hi[c],v)
  }
  s.blocks??=blocksOf(s)
  for (let i=0;i<s.blocks.order.length;i++) {
    if (i%48===0) {
      const b=s.blocks.boxes[i/48]
      if (b[0]>hi[0] || b[3]<lo[0] || b[1]>hi[1] || b[4]<lo[1] || b[2]>hi[2] || b[5]<lo[2]) {i+=47; continue}
    }
    const t=s.blocks.order[i], b=6*t
    if (bounds[b]>hi[0] || bounds[b+3]<lo[0] || bounds[b+1]>hi[1] || bounds[b+4]<lo[1] || bounds[b+2]>hi[2] || bounds[b+5]<lo[2]) continue
    if (Math.abs(face[3*t]*n[0]+face[3*t+1]*n[1]+face[3*t+2]*n[2])<.15 || choose && !choose(t)) continue
    let inside=true
    for (let k=0;k<3;k++) {
      const j=3*corners[3*t+k], x=p[j], y=p[j+1], z=p[j+2], h=x*n[0]+y*n[1]+z*n[2]-at
      if (h<-under || h>top) {inside=false; break}
      X[k]=(x*right[0]+y*right[1]+z*right[2]-x0)/texel
      Y[k]=(x*up[0]+y*up[1]+z*up[2]-y0)/texel
      S[k]=h
    }
    if (inside) paint(X,Y,S,one,0,1,W,H,depth,ids,t)
  }
  return {ids,depth,W,H,texel,x0,y0}
}

// Triangles of one plane as convex pieces, each a list of points [x,y].
export function convex(triangles) {
  const key=q=>Math.round(q[0]*4096)+','+Math.round(q[1]*4096), turn=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
  const list=triangles.map(t=>turn(...t)<0 ? [t[0],t[2],t[1]] : t).filter(t=>turn(...t)>1e-7)
  const edges=new Map(), owner=list.map((_,i)=>i), find=i=>{while (owner[i]!==i) i=owner[i]; return i}
  list.forEach((t,i)=>t.forEach((a,k)=>edges.set(key(a)+'/'+key(t[(k+1)%t.length]),i)))
  for (let i=0;i<list.length;i++) {
    if (find(i)!==i) continue
    for (let again=true;again;) {
      again=false
      const a=list[i]
      for (let k=0;k<a.length;k++) {
        const from=a[k], to=a[(k+1)%a.length], other=edges.get(key(to)+'/'+key(from))
        if (other===undefined) continue
        const j=find(other), b=list[j]
        if (j===i || !b) continue
        const m=b.findIndex((q,z)=>key(q)===key(to) && key(b[(z+1)%b.length])===key(from))
        if (m<0) continue
        const rest=[...Array(b.length-2).keys()].map(z=>b[(m+2+z)%b.length]), next=[...a.slice(0,k+1),...rest,...a.slice(k+1)], L=next.length
        // Convex at the two places where the pieces meet?
        const ok=z=>turn(next[(z+L-1)%L],next[z%L],next[(z+1)%L])>-1e-7
        if (!ok(k) || !ok(k+rest.length+1)) continue
        list[i]=next
        owner[j]=i
        list[j]=null
        again=true
        break
      }
    }
  }
  return list.filter(Boolean)
}

// Keep the part of a convex piece where side*(q[axis]-at) is positive.
export function clip(points,axis,at,side) {
  const out=[]
  for (let i=0;i<points.length;i++) {
    const a=points[i], b=points[(i+1)%points.length], da=side*(a[axis]-at), db=side*(b[axis]-at)
    if (da>=0) out.push(a)
    if (da>1e-6 && db<-1e-6 || da<-1e-6 && db>1e-6) {
      // From the lower end always, so that both neighbours get the same point.
      const [p,q]=a[1-axis]<b[1-axis] || a[1-axis]===b[1-axis] && a[axis]<b[axis] ? [a,b] : [b,a], f=(at-p[axis])/(q[axis]-p[axis]), r=[0,0]
      r[axis]=at
      r[1-axis]=p[1-axis]+f*(q[1-axis]-p[1-axis])
      out.push(r)
    }
  }
  // Points on a straight line cost triangles.
  const slim=out.filter((q,i)=>{const o=out[(i+out.length-1)%out.length]; return Math.abs(o[0]-q[0])+Math.abs(o[1]-q[1])>2e-4})
  let size=0
  for (let i=2;i<slim.length;i++) size+=(slim[i-1][0]-slim[0][0])*(slim[i][1]-slim[0][1])-(slim[i-1][1]-slim[0][1])*(slim[i][0]-slim[0][0])
  return slim.length>2 && Math.abs(size)>1e-5 ? slim : null
}

export const fans=pieces=>pieces.reduce((t,q)=>t+q.length-2,0)
