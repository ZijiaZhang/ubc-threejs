// Trees from small files (made by pack.py): a list of twigs, which one, where and how turned, is spread out into leaves here.
const MM=.0015
export async function unpack(data) {
  const raw=new Uint8Array(await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())
  const size=new DataView(raw.buffer).getUint32(0,true), head=JSON.parse(new TextDecoder().decode(raw.subarray(4,4+size))), base=4+size
  // Whole numbers: bytes sorted by weight, signs folded in, differences to the row `step` before.
  const column=([at,n,w,k,step])=>{
    const out=new Int32Array(n*w)
    for (let c=0;c<w;c++) for (let i=0,s=base+at+c*k*n;i<n;i++) {
      let z=raw[s+i]
      if (k>1) z|=raw[s+n+i]<<8
      if (k>2) z|=raw[s+2*n+i]<<16
      out[i*w+c]=((z>>>1)^-(z&1))+(step&&i>=step?out[(i-step)*w+c]:0)
    }
    return out
  }
  return {head,column}
}
function corners(e,column) {
  if (!e.walk) return column(e.index)
  const c=column(e.walk)
  for (let i=0,high=-1;i<c.length;i+=3) {
    const a=high+1-c[i]
    if (a>high) high=a
    c[i]=a;c[i+1]=a-c[i+1];c[i+2]=a-c[i+2]
  }
  return c
}
// Room for a mesh; leaves keep brightness, green and the cell of their picture in one colour.
function room(n,i,leaf) {
  return {n:0,i:0,position:new Float32Array(3*n),normal:new Int8Array(4*n),uv:leaf?new Uint16Array(2*n):new Float32Array(2*n),color:leaf?new Uint8Array(4*n):null,index:new Uint32Array(i)}
}
function lay(to,e,column) {
  const P=column(e.p), N=column(e.v), U=column(e.u), I=corners(e,column), v=to.n
  for (let i=0;i<P.length;i++) to.position[3*v+i]=P[i]*MM
  for (let i=0;i<e.n;i++) {
    const [x,y,z]=[N[3*i],N[3*i+1],N[3*i+2]], l=127/(Math.sqrt(x*x+y*y+z*z)||1)
    to.normal[4*(v+i)]=x*l;to.normal[4*(v+i)+1]=y*l;to.normal[4*(v+i)+2]=z*l
  }
  const s=to.color?65535/1024:1/1024
  for (let i=0;i<U.length;i++) to.uv[2*v+i]=to.color?Math.min(65535,Math.max(0,U[i]*s)):U[i]*s
  if (to.color) {
    const C=column(e.c), D=column(e.d)
    for (let i=0;i<e.n;i++) { const o=4*(v+i);to.color[o]=Math.min(255,2*C[2*i]);to.color[o+1]=Math.min(255,2*C[2*i+1]);to.color[o+2]=D[i]&1;to.color[o+3]=D[i]>>1 }
  }
  for (let i=0;i<I.length;i++) to.index[to.i+i]=I[i]+v
  // The wood of the Nitobe garden has a tone, one for all or one for each corner.
  if (e.tone) to.tone=e.tone
  if (e.tones) to.tones=Uint8Array.from(column(e.tones))
  to.n+=e.n;to.i+=I.length
}
export function library({head,column}) {
  return head.twigs.map(e=>({n:e.n,...(e.n?{q:column(e.q),u:column(e.u),v:column(e.v)}:{}),stem:e.stem&&{p:column(e.stem.p),v:column(e.stem.v),u:column(e.stem.u),index:column(e.stem.index)}}))
}
function spread(e,lib,column,leaf,wood) {
  const kind=column(e.kind), at=column(e.at), turn=column(e.turn), size=column(e.size), out=column(e.out), tone=column(e.tone)
  const L=leaf.position, LN=leaf.normal, LU=leaf.uv, LC=leaf.color, LI=leaf.index, W=wood.position, WN=wood.normal, WU=wood.uv, WI=wood.index
  for (let t=0;t<e.n;t++) {
    const k=lib[kind[t]&15], s=size[t]/100, S=s/10000, px=at[3*t]*MM, py=at[3*t+1]*MM, pz=at[3*t+2]*MM
    const unit=1/Math.hypot(turn[4*t],turn[4*t+1],turn[4*t+2],turn[4*t+3]), x=turn[4*t]*unit, y=turn[4*t+1]*unit, z=turn[4*t+2]*unit, w=turn[4*t+3]*unit
    const a=1-2*(y*y+z*z), b=2*(x*y-z*w), c=2*(x*z+y*w), d=2*(x*y+z*w), f=1-2*(x*x+z*z), g=2*(y*z-x*w), h=2*(x*z-y*w), i=2*(y*z+x*w), j=1-2*(x*x+y*y)
    let ox=out[3*t], oy=out[3*t+1], oz=out[3*t+2]
    const ol=Math.sqrt(ox*ox+oy*oy+oz*oz)||1
    ox/=ol;oy/=ol;oz/=ol
    const bright=tone[2*t]*2, green=1+tone[2*t+1]/100
    for (let m=0;m<k.n;m++) {
      const v=leaf.n
      for (let q=0;q<4;q++) {
        const X=k.q[12*m+3*q]*S, Y=k.q[12*m+3*q+1]*S, Z=k.q[12*m+3*q+2]*S, o=3*(v+q)
        L[o]=px+a*X+b*Y+c*Z;L[o+1]=py+d*X+f*Y+g*Z;L[o+2]=pz+h*X+i*Y+j*Z
        LU[2*(v+q)]=k.u[8*m+2*q]*65535/4096;LU[2*(v+q)+1]=k.u[8*m+2*q+1]*65535/4096
      }
      const X=k.v[3*m]/127, Y=k.v[3*m+1]/127, Z=k.v[3*m+2]/127
      let nx=a*X+b*Y+c*Z, ny=d*X+f*Y+g*Z, nz=h*X+i*Y+j*Z
      const side=nx*ox+ny*oy+nz*oz<0?-.78:.78
      nx=nx*side+ox*.22;ny=ny*side+oy*.22;nz=nz*side+oz*.22
      const l=127/(Math.sqrt(nx*nx+ny*ny+nz*nz)||1)
      let r=(Math.imul(t,73856093)^Math.imul(m,19349663))>>>0
      r^=r>>>13;r=Math.imul(r,0x5bd1e995)>>>0;r=(r^r>>>15)>>>0
      const shade=bright*(.86+.28*r/4294967296), c0=Math.min(255,shade), c1=Math.min(255,Math.max(0,shade*green))
      for (let q=0;q<4;q++) { const o=4*(v+q);LN[o]=nx*l;LN[o+1]=ny*l;LN[o+2]=nz*l;LC[o]=c0;LC[o+1]=c1;LC[o+2]=LC[o+3]=1 }
      const I=leaf.i
      LI[I]=v;LI[I+1]=v+1;LI[I+2]=v+2;LI[I+3]=v+1;LI[I+4]=v+3;LI[I+5]=v+2
      leaf.n+=4;leaf.i+=6
    }
    const g1=kind[t]&16&&k.stem
    if (!g1) continue
    const v=wood.n, n=g1.p.length/3
    for (let q=0;q<n;q++) {
      const X=g1.p[3*q]*S, Y=g1.p[3*q+1]*S, Z=g1.p[3*q+2]*S, o=3*(v+q), A=g1.v[3*q], B=g1.v[3*q+1], C=g1.v[3*q+2]
      W[o]=px+a*X+b*Y+c*Z;W[o+1]=py+d*X+f*Y+g*Z;W[o+2]=pz+h*X+i*Y+j*Z
      WN[4*(v+q)]=a*A+b*B+c*C;WN[4*(v+q)+1]=d*A+f*B+g*C;WN[4*(v+q)+2]=h*A+i*B+j*C
      WU[2*(v+q)]=g1.u[2*q]/1024;WU[2*(v+q)+1]=g1.u[2*q+1]/1024
    }
    for (let q=0;q<g1.index.length;q++) WI[wood.i+q]=g1.index[q]+v
    wood.n+=n;wood.i+=g1.index.length
  }
}
export function tree({head,column},lib) {
  return head.levels.map(e=>{
    let ln=e.leaf?.n||0, li=e.leaf?.i||0, wn=e.wood?.n||0, wi=e.wood?.i||0
    if (e.twigs) for (const v of column(e.twigs.kind)) { const k=lib[v&15];ln+=4*k.n;li+=6*k.n;if (v&16&&k.stem) { wn+=k.stem.p.length/3;wi+=k.stem.index.length } }
    const level={}
    if (wi) { level.wood=room(wn,wi,false);if (e.wood) lay(level.wood,e.wood,column) }
    if (li) level.leaf=room(ln,li,true)
    if (e.twigs) spread(e.twigs,lib,column,level.leaf,level.wood)
    if (e.leaf) lay(level.leaf,e.leaf,column)
    for (const m of Object.values(level)) {
      const P=m.position, lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9]
      for (let i=0;i<P.length;i++) { const c=i%3, v=P[i];if (v<lo[c]) lo[c]=v;if (v>hi[c]) hi[c]=v }
      m.ball=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,(lo[2]+hi[2])/2,Math.hypot(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2])/2]
    }
    return level
  })
}
