// The colour of a face as one sees it from a distance, and where it takes more
// than one: stone below and plaster above, brick between bands of concrete.
import {screen} from './look.mjs'
import {clip,fans} from './plane.mjs'

const smallest=.12, deepest=10, blur=.09

// pixels: a picture of the plane. colour(id) gives [r,g,b,kind], or null where
// one cannot tell. pieces: convex parts of the face. unit: the share of a square
// metre that counts. The answer cuts the face for a given price of a triangle
// and returns [{pieces,ink,kind}], one entry for a face of one colour, kind null
// where nothing tells it.
export function regions(pixels,pieces,colour,unit) {
  const {ids,W,H,texel,x0,y0}=pixels, N=W*H, linear=[0,1,2].map(()=>new Float32Array(N)), eye=new Uint8Array(3*N), known=new Uint8Array(N), kinds=new Uint8Array(N)
  const inks=new Map()
  for (let k=0;k<N;k++) if (ids[k]>=0) {
    let c=inks.get(ids[k])
    if (c===undefined) inks.set(ids[k],c=colour(ids[k]))
    if (!c) continue
    known[k]=1
    kinds[k]=c[3]
    for (let i=0;i<3;i++) linear[i][k]=c[i]
  }
  // Bricks and joints run together, what is larger stays apart.
  const reach=Math.max(1,Math.round(blur/texel)), line=new Float64Array(Math.max(W,H)+1), number=new Float64Array(Math.max(W,H)+1), weight=new Float32Array(N)
  for (let i=0;i<3;i++) {
    const a=linear[i], w=new Float32Array(N)
    for (const [n,m,d,e] of [[H,W,1,W],[W,H,W,1]]) for (let y=0;y<n;y++) {
      for (let x=0,k=y*e;x<m;x++,k+=d) {
        const c=d===1 ? known[k] : w[k]
        line[x+1]=line[x]+(d===1 ? a[k]*c : a[k])
        number[x+1]=number[x]+c
      }
      for (let x=0,k=y*e;x<m;x++,k+=d) {
        const p=Math.max(0,x-reach), q=Math.min(m,x+reach+1)
        a[k]=line[q]-line[p]
        w[k]=number[q]-number[p]
      }
    }
    for (let k=0;k<N;k++) {
      if (w[k]>0) a[k]/=w[k]
      eye[3*k+i]=screen(a[k])
    }
  }
  const apart=(k,c)=>Math.abs(eye[3*k]-c[0])+Math.abs(eye[3*k+1]-c[1])+Math.abs(eye[3*k+2]-c[2])
  // The colour most of an area has. Trims around windows do not tint the wall.
  function typical([a,b,c,d]) {
    let number=0
    for (let y=b;y<d;y++) for (let k=y*W+a, end=y*W+c;k<end;k++) number+=known[k]
    if (!number) return null
    // Every so many of the pixels that tell something, however few these are.
    const some=[], step=Math.max(1,number/1500)
    let next=step/2, i=0
    for (let y=b;y<d;y++) for (let k=y*W+a, end=y*W+c;k<end;k++) if (known[k] && i++>=next) {
      some.push(k)
      next+=step*(.6+.8*((.7549*some.length)%1))
    }
    if (!some.length) return null
    let m=[0,1,2].map(i=>some.reduce((t,k)=>t+eye[3*k+i],0)/some.length), ink
    for (let round=0;round<6;round++) {
      let sum=0
      ink=[0,0,0]
      for (const k of some) {
        const far=apart(k,m), w=far<60 ? 1 : (60/far)**2
        sum+=w
        for (let i=0;i<3;i++) ink[i]+=w*linear[i][k]
      }
      ink=ink.map(x=>x/sum)
      m=ink.map(screen)
    }
    return {ink,eye:m,some}
  }
  const wrong=([a,b,c,d],m)=>{
    let sum=0
    const step=(c-a)*(d-b)>20000 ? 2 : 1
    for (let y=b;y<d;y+=step) for (let x=a;x<c;x+=step) {
      const k=y*W+x
      if (known[k]) sum+=Math.min(1,Math.max(0,(apart(k,m)-20)/45))
    }
    return sum*step*step*texel*texel*unit
  }
  function grow(cell,parts,above,depth) {
    const own=typical(cell), m=own ?? above, node={cell,parts,ink:m.ink,cost:fans(parts),error:own ? wrong(cell,m.eye) : 0}
    if (!own || depth>=deepest || node.error*8<.0002) return node
    // Two colours, and the straight cut that parts them best.
    const {some}=own
    let one=own.eye, two=null, most=30
    for (const k of some) {const d=apart(k,one); if (d>most) {most=d; two=[eye[3*k],eye[3*k+1],eye[3*k+2]]}}
    if (!two) return node
    for (let round=0;round<5;round++) {
      const p=[0,0,0,0], q=[0,0,0,0]
      for (const k of some) {
        const s=apart(k,one)<=apart(k,two) ? p : q
        for (let i=0;i<3;i++) s[i]+=eye[3*k+i]
        s[3]++
      }
      if (!p[3] || !q[3]) return node
      one=p.slice(0,3).map(x=>x/p[3])
      two=q.slice(0,3).map(x=>x/q[3])
    }
    if (one.reduce((t,x,i)=>t+Math.abs(x-two[i]),0)<22) return node
    const [a,b,c,d]=cell, w=c-a, h=d-b, columns=[new Float64Array(w),new Float64Array(w)], lines=[new Float64Array(h),new Float64Array(h)]
    for (let y=0;y<h;y++) for (let x=0;x<w;x++) {
      const k=(y+b)*W+x+a
      if (!known[k]) continue
      const s=apart(k,one)<=apart(k,two) ? 0 : 1
      columns[s][x]++
      lines[s][y]++
    }
    const edge=Math.max(1,Math.round(smallest/texel)), impure=(p,q)=>p+q ? p*q/(p+q) : 0
    const p=lines[0].reduce((x,y)=>x+y,0), q=lines[1].reduce((x,y)=>x+y,0)
    let best=.02*impure(p,q), cut
    for (const [axis,[u,v],length] of [[0,columns,w],[1,lines,h]]) for (let i=1,r=0,s=0;i<=length-edge;i++) {
      r+=u[i-1]
      s+=v[i-1]
      if (i<edge) continue
      const gain=impure(p,q)-impure(r,s)-impure(p-r,q-s)
      if (gain>best) {best=gain; cut=[axis,i+(axis ? b : a)]}
    }
    if (!cut) return node
    const [axis,at]=cut, where=(axis ? y0 : x0)+at*texel
    const low=parts.map(z=>clip(z,axis,where,-1)).filter(Boolean), high=parts.map(z=>clip(z,axis,where,1)).filter(Boolean)
    if (!low.length || !high.length) return node
    node.children=[grow(axis ? [a,b,c,at] : [a,b,at,d],low,m,depth+1),grow(axis ? [a,at,c,d] : [at,b,c,d],high,m,depth+1)]
    return node
  }
  const all=[0,0,W,H], root=grow(all,pieces,{ink:null,eye:[0,0,0]},0)
  if (!root.ink) return null
  // From the leaves up: does what lies below a cut mend enough for its triangles?
  const settle=(node,price)=>{
    if (!node.children) return {error:node.error,cost:node.cost,leaves:[node]}
    const [a,b]=node.children.map(c=>settle(c,price)), error=a.error+b.error, cost=a.cost+b.cost
    return node.error-error<price*(cost-node.cost) ? {error:node.error,cost:node.cost,leaves:[node]} : {error,cost,leaves:[...a.leaves,...b.leaves]}
  }
  return price=>settle(root,price).leaves.map(({cell:[a,b,c,d],parts,ink})=>{
    const votes=new Uint32Array(256)
    for (let y=b;y<d;y+=2) for (let x=a;x<c;x+=2) if (known[y*W+x]) votes[kinds[y*W+x]]++
    let kind=null
    votes.forEach((v,i)=>{if (v && (kind===null || v>votes[kind])) kind=i})
    return {pieces:parts,ink,kind}
  })
}
