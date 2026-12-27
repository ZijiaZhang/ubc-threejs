import * as T from 'three'
import { texture } from './assets.js'
import { features } from './features.js'

let atlas
export function paverWear(renderer) {
  return atlas ??= texture('./ground/PaverWear.png').then(map=>{
    map.wrapS=map.wrapT=T.RepeatWrapping
    map.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy())
    return map
  })
}

// The three library courts were triangulated against the terrain, then
// split again for streaming. A cut through a stone is not a joint. Check
// the surviving edges against the actual courses in Plaza_Paving_GIS.py
// and Street_Court_GIS.py. Each tuple contains setting-out origin, pitches,
// cap inset (half-joint + bevel) and whether the bond is staggered.
const mall = [-66.97,-17.69,.60,.60,.0075,0]
const plaza = [12.25,-17.95,.116,.232,.00405,1]
const pond = [-42.4,-20.41,.45,.45,.0075,0]
const C=.88294759, S=.46947156

function court(x,z) {
  if(x>=-85 && x<=-66 && z>=-35 && z<=0) return mall
  if(x>=-7 && x<=43 && z>=-36 && z<=8) return plaza
  if(x>=-49 && x<=-36 && z>=-25 && z<=-10) return pond
}

// Recover top-face connectivity in one work array. Positive values are
// parent index + 1, -1 is a root, and zero is a non-paving vertex.
function root(link,i) {
  if(!link[i]) link[i]=-1
  while(link[i]>0) {
    const r=link[i]-1
    if(link[r]>0) link[i]=link[r]
    i=r
  }
  return i
}

export function paverEdges(g) {
  foundEdges(g)
  // Stones that are one flat face each bring theirs with them, see gpu-joints.js.
  const {first,edges}=g.userData.joints ?? {}
  if (!edges?.length || !features.paverEdges) return
  if (!g.attributes.paverEdge) g.setAttribute('paverEdge', edgeAttribute(new Uint16Array(4*g.attributes.position.count)))
  const all=g.attributes.paverEdge.array
  for (let i=0;i<edges.length;i+=4) {
    if (edges[i] || edges[i+1] || edges[i+2] || edges[i+3]) for (let c=0;c<4;c++) all[4*first+i+c]=edges[i+c]
  }
}
const edgeAttribute=array=>new T.BufferAttribute(array,4).onUpload(function(){this.array=null})

function foundEdges(g) {
  // Covers initial geometry and any rebuild for a baked UV seam. The
  // material already uses zero distances when no edge attribute exists.
  if (!features.paverEdges) return
  const ink=g.attributes.finish.array, p=g.attributes.position.array, idx=g.index.array
  let first=3
  while(first<ink.length && ink[first]!==9 && ink[first]!==11) first+=4
  if(first>=ink.length) return
  const n=p.length/3, link=new Int32Array(n)
  const start=first>>2
  let last=-1
  for(let i=0;i<idx.length;i+=3) {
    const a=idx[i], tag=ink[a*4+3]
    if(tag!==9 && tag!==11) continue
    const b=idx[i+1], c=idx[i+2]
    const x=p[3*b]-p[3*a], z=p[3*b+2]-p[3*a+2], y=p[3*b+1]-p[3*a+1]
    const u=p[3*c]-p[3*a], v=p[3*c+2]-p[3*a+2], h=p[3*c+1]-p[3*a+1]
    const up=z*u-x*v
    if(Math.abs(up)<1e-6 || (y*v-z*h)**2+(x*h-y*u)**2 > .21*up*up) continue
    const r=root(link,a), s=root(link,b), t=root(link,c)
    if(s!==r) link[s]=r+1
    if(t!==r) link[t]=r+1
    last=Math.max(last,a,b,c)
  }
  if(last<0) return
  // Flatten the parents first. Reuse the links as a chain of vertices per
  // root. Negative values on roots store -(first member + 2), -1 means end.
  for(let i=start;i<=last;i++) if(link[i]>0) link[i]=root(link,i)+1
  for(let i=start;i<=last;i++) if(link[i]>0) {
    const r=link[i]-1
    link[i]=-link[r]-1
    link[r]=-i-2
  }
  let edges
  for(let a=start;a<=last;a++) {
    if(link[a]>=-1) continue
    const x=p[3*a],z=p[3*a+2]
    const gx=C*(x-10.44009164)-S*(z+55.54872128)
    const gy=-S*(x-10.44009164)-C*(z+55.54872128)
    const pattern=ink[a*4+3]===9 && court(gx,gy)
    const head=-link[a]-2
    let u=C,v=-S
    if(!pattern) {
      // Other site meshes have arbitrary orientation. Infer the short axis
      // only on a compact rectangular top or a single right triangle.
      let best=Infinity, count=1
      for(let i=head;i>=0;i=link[i]-1) {
        const dx=p[3*i]-x, dz=p[3*i+2]-z, d=dx*dx+dz*dz
        if(d>1e-8 && d<best) {best=d;u=dx;v=dz}
        count++
      }
      if(count<3 || count>8 || best<.0003 || best>4) continue
      const scale=1/Math.sqrt(best)
      u*=scale
      v*=scale
    }
    let x0=0,x1=0,y0=0,y1=0
    for(let i=head;i>=0;i=link[i]-1) {
      const dx=p[3*i]-x,dz=p[3*i+2]-z
      const s=dx*u+dz*v,t=dx*v-dz*u
      x0=Math.min(x0,s); x1=Math.max(x1,s)
      y0=Math.min(y0,t); y1=Math.max(y1,t)
    }
    if(pattern) {
      // Some narrow borders are cut from a separate square module. Never
      // continue a running bond through one, even when only a sliver remains.
      let score=0, left,right,bottom,top
      for(let border=0;border<=1;border++) {
        const trim=border && pattern===plaza
        const w=trim ? .60 : pattern[2], h=trim ? .60 : pattern[3]
        const dx=gx-pattern[0]+border*.27*w
        const row=Math.floor((dx+.5*(x0+x1))/w)
        const dy=gy-pattern[1]+border*.19*h-(!border && pattern[5] && (row&1) ? .5*h : 0)
        const col=Math.floor((dy+.5*(y0+y1))/h)
        const inset=trim ? .0052 : pattern[4]
        const l=row*w-dx+inset, r=l+w-2*inset
        const b=col*h-dy+inset, t=b+h-2*inset
        const tolerance=.00055
        if(x0<l-tolerance || y0<b-tolerance || x1>r+tolerance || y1>t+tolerance) continue
        const hits=(x0-l<tolerance)+(r-x1<tolerance)+(y0-b<tolerance)+(t-y1<tolerance)
        if(hits>score) {score=hits; left=l;right=r;bottom=b;top=t}
      }
      if(!score) continue
      x0=left;x1=right;y0=bottom;y1=top
    } else {
      if(x1-x0>3.2 || y1-y0>3.2 || Math.min(x1-x0,y1-y0)<.032) continue
      let complete=true
      for(let i=a;i>=0;i=i===a?head:link[i]-1) {
        const dx=p[3*i]-x,dz=p[3*i+2]-z
        const s=dx*u+dz*v,t=dx*v-dz*u
        if(Math.min(s-x0,x1-s)>.004 || Math.min(t-y0,y1-t)>.004) {complete=false;break}
      }
      if(!complete) continue
    }
    edges ??= new Uint16Array(4*n)
    for(let i=a;i>=0;i=i===a?head:link[i]-1) {
      const dx=p[3*i]-x,dz=p[3*i+2]-z
      const s=dx*u+dz*v,t=dx*v-dz*u
      edges[4*i]=Math.max(0,Math.round((s-x0)*10000))
      edges[4*i+1]=Math.max(0,Math.round((x1-s)*10000))
      edges[4*i+2]=Math.max(0,Math.round((t-y0)*10000))
      edges[4*i+3]=Math.max(0,Math.round((y1-t)*10000))
    }
  }
  if(edges) g.setAttribute('paverEdge', edgeAttribute(edges))
}
