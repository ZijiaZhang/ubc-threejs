// Streets of the homes: worn asphalt, curbs, verges, walks, drives and garden
// paths, a finger above the page's own ground. And the state of the lawns
// round the houses, which the page's ground reads: how green, how littered,
// how worn, and how much sky the new houses and hedges leave it.
// Tools: tools/outer/ground (plan, fields, mesh, states, pack).
import { spanOf } from './far-view.js'
import { BufferAttribute, BufferGeometry, Mesh, Sphere, Vector3 } from 'three'
import { mobile } from './device.js'
import { streetMaterial } from './ground.js'
import { standIn } from './kinds.js'

const MAGIC=0x3152474F, CELL=64
// Metres to a near cell and how much further it stays; metres to the curbs,
// drives and verges of the far ones, and to their roads and walks.
const NEAR=mobile ? 0 : 112, PLAY=14, REST=mobile ? 56 : 260, END=mobile ? 300 : Infinity, STEPS=[5,6,12]
const surfaces={5:'grass',30:'asphalt',33:'asphalt',34:'stone',35:'gravel',37:'gravel',39:'grass',43:'asphalt'}

// Profile of a curb: metres away from the road and height over its top, then
// the lean of the face, and how dirty it is. As sweep() in mesh.py.
const PROFILE=[[[-.004,-.035,-1,.12,.3],[.02,0,-.4,.9,.15],[.15,0,0,1,.15]],
  [[-.004,-.035,-1,.05,1],[.004,-.020,-.96,.28,.6],[.020,-.002,-.30,.95,.15],[.135,0,0,1,.35],[.150,-.07,.6,.8,1]]]
const KERB=.11

// One mesh of tools/outer/ground/pack.py. Curbs come as sections along a line
// and are swept here, the faces of every 64 m cell lie together.
// A generator: it stops now and then, so that no frame waits for a whole tile.
function* decode(buffer,start) {
  const head=new DataView(buffer,start), u=at=>head.getUint32(at,true)
  if (u(0)!==MAGIC) throw Error('Not a street file')
  const flat=u(4), faces=u(8), parts=u(12), sections=u(16), lines=u(20), near=u(24), olds=u(28), signs=u(44), origin=[32,36,40].map(at=>head.getFloat32(at,true)), bytes=new Uint8Array(buffer)
  const cells=new Map(), runs=[], profile=PROFILE[near]
  let at=start+48
  const cell=(i,j)=>{
    const id=i+'_'+j
    if (!cells.has(id)) cells.set(id,{id,i,j,first:0,faces:0,core:0,curbs:[]})
    return cells.get(id)
  }
  for (let k=0;k<parts;k++,at+=16) {
    const v=new DataView(buffer,at,16), c=cell(v.getInt16(0,true),v.getInt16(2,true))
    c.first=v.getUint32(4,true)
    c.faces=v.getUint32(8,true)
    c.core=v.getUint32(12,true)
  }
  for (let k=0;k<lines;k++,at+=8) {
    const v=new DataView(buffer,at,8)
    runs.push([v.getUint32(0,true),v.getFloat32(4,true)])
  }
  // The faces, from one to the next over their common edge: see walk() in pack.py.
  const flats=new Uint32Array(3*faces), from=new Uint32Array(3*flat)
  {
    let sign=at, back=at+signs, top=0, face=0
    const fresh=(a,b,c)=>{
      from.set([a,b,c],3*top)
      return top++
    }
    const older=()=>{
      const steps=bytes[back]|bytes[back+olds]<<8
      back++
      return top-steps
    }
    const open=[]
    const part=count=>{
      const end=3*(face+count)
      let f=3*face
      face+=count
      while (f<end) {
        const v=[0,0,0]
        for (let k=0;k<3;k++) {
          const last=Math.max(0,top-1)
          v[k]=bytes[sign++]===1 ? fresh(last,last,last) : older()
        }
        flats.set(v,f)
        f+=3
        const [p,q,r]=v
        open.push(p,q,r,r,p,q,q,r,p)
        while (open.length) {
          const o=open.pop(), b=open.pop(), a=open.pop(), what=bytes[sign++]
          if (!what) continue
          const n=open.length, c=what===1 ? fresh(a,b,o) : what===2 ? open[n-3] : what===4 ? open[n-2] : what===5 ? open[n-6] : what===6 ? open[n-5] : older()
          flats[f]=b
          flats[f+1]=a
          flats[f+2]=c
          f+=3
          open.push(c,b,a,a,c,b)
        }
      }
    }
    for (const c of cells.values()) {
      if (c.core) part(c.core)
      if (c.faces>c.core) part(c.faces-c.core)
    }
    at+=signs+2*olds
  }
  yield
  const n=flat+PROFILE[near].length*sections, P=profile.length
  const position=new Float32Array(3*n), normal=new Int8Array(4*n), finish=new Uint8Array(2*n), way=new Float32Array(2*n), state=new Uint8Array(4*n)
  const place=(c,q)=>origin[c]+q*(c===1 ? .005 : .01)
  // Differences of two bytes, small ones first; and of one byte to the corner before.
  const words=(count,put)=>{
    for (let i=0;i<count;i++) {
      const z=bytes[at+i]|bytes[at+count+i]<<8
      put(i,z>>>1^-(z&1))
    }
    at+=2*count
  }
  const plane=(target,step,offset)=>{
    for (let i=0;i<flat;i++) target[step*i+offset]=(i ? target[step*from[3*i]+offset] : 0)+bytes[at+i]&255
    at+=flat
  }
  const X=new Int32Array(flat), Z=new Int32Array(flat), Y=new Int32Array(flat)
  for (const V of [X,Z]) words(flat,(i,d)=>{V[i]=d+(i ? V[from[3*i]]+V[from[3*i+1]]-V[from[3*i+2]] : 0)&65535})
  // What the plane of the triangle before says about a corner.
  const guess=(V,i)=>{
    if (!i) return 0
    const a=from[3*i], b=from[3*i+1], o=from[3*i+2], bx=X[b]-X[a], bz=Z[b]-Z[a], ox=X[o]-X[a], oz=Z[o]-Z[a], cx=X[i]-X[a], cz=Z[i]-Z[a]
    const det=bx*oz-ox*bz
    if (Math.abs(det)>=9) {
      const p=(cx*oz-ox*cz)/det, q=(bx*cz-cx*bz)/det
      if (Math.abs(p)<4 && Math.abs(q)<4) return Math.floor(V[a]+p*(V[b]-V[a])+q*(V[o]-V[a])+.5)
    }
    return Math.floor((V[a]+V[b])/2+.5)
  }
  yield
  words(flat,(i,d)=>{Y[i]=d+guess(Y,i)&65535})
  for (let i=0;i<flat;i++) {
    position[3*i]=place(0,X[i])
    position[3*i+1]=place(1,Y[i])
    position[3*i+2]=place(2,Z[i])
  }
  plane(finish,2,0)
  plane(finish,2,1)
  yield
  const hard=[]
  for (let i=0;i<flat;i++) if (finish[2*i]!==5) hard.push(i)
  // Metres along begin a little below nought, across they go both ways.
  for (const [c,least] of [[0,4096],[1,32768]]) {
    const V=new Int32Array(flat)
    words(hard.length,(k,d)=>{
      const i=hard[k]
      V[i]=(d+guess(V,i)+least&65535)-least
      way[2*i+c]=V[i]/64
    })
  }
  for (let c=1;c<4;c++) plane(state,4,c)
  const S=new Float32Array(4*sections)
  for (const [k,c] of [[0,0],[1,2],[2,1],[3,1]]) {
    let q=0
    words(sections,(i,d)=>{S[4*i+k]=place(c,q+=d)})
  }
  yield
  const normals=new Float32Array(3*flat)
  for (let c=0;c<flats.length;c+=3) {
    const [a,b,d]=[3*flats[c],3*flats[c+1],3*flats[c+2]]
    const ux=position[b]-position[a], uy=position[b+1]-position[a+1], uz=position[b+2]-position[a+2]
    const vx=position[d]-position[a], vy=position[d+1]-position[a+1], vz=position[d+2]-position[a+2]
    const x=uy*vz-uz*vy, y=uz*vx-ux*vz, z=ux*vy-uy*vx, turn=y<0 ? -1 : 1
    for (const v of [a,b,d]) {
      normals[v]+=x*turn
      normals[v+1]+=y*turn
      normals[v+2]+=z*turn
    }
  }
  for (let i=0;i<flat;i++) {
    const [x,y,z]=[normals[3*i],normals[3*i+1],normals[3*i+2]], l=127/(Math.hypot(x,y,z)||1)
    normal[4*i]=Math.round(x*l)
    normal[4*i+1]=l===127 && !y ? 127 : Math.round(y*l)
    normal[4*i+2]=Math.round(z*l)
  }
  yield
  const climb=[0]
  for (let k=1;k<P;k++) climb[k]=k===1 ? KERB : climb[k-1]+Math.hypot(profile[k][0]-profile[k-1][0],profile[k][1]-profile[k-1][1])
  let past=0
  for (const [count,metres] of runs) {
    let run=metres
    for (let i=0;i<count;i++) {
      const s=past+i, a=4*(i ? s-1 : s), b=4*(i<count-1 ? s+1 : s), l=Math.hypot(S[b]-S[a],S[b+1]-S[a+1])||1
      const dx=(S[b]-S[a])/l, dz=(S[b+1]-S[a+1])/l, [x,z,foot,top]=S.subarray(4*s,4*s+4)
      let miter=1
      if (i && i<count-1) {
        const e=Math.hypot(S[b]-x,S[b+1]-z)||1
        miter=1/Math.min(1,Math.max(.6,(dx*(S[b]-x)+dz*(S[b+1]-z))/e))
      }
      if (i) run+=Math.hypot(x-S[4*s-4],z-S[4*s-3])
      profile.forEach(([out,up,lean,rise,rim],k)=>{
        const v=flat+P*s+k, w=out*miter, r=127/Math.hypot(lean,rise)
        position[3*v]=x-dz*w
        position[3*v+1]=k===0 ? foot-.03 : k===1 ? Math.max(top+up,foot-.03) : top+up
        position[3*v+2]=z+dx*w
        normal[4*v]=Math.round(-dz*lean*r)
        normal[4*v+1]=Math.round(rise*r)
        normal[4*v+2]=Math.round(dx*lean*r)
        finish[2*v]=31
        finish[2*v+1]=255*rim
        way[2*v]=run
        way[2*v+1]=climb[k]
        state.set([0,128,90,107],4*v)
      })
      if (i) cell(Math.floor((x+S[4*s-4])/2/CELL),Math.floor((z+S[4*s-3])/2/CELL)).curbs.push(flat+P*(s-1))
    }
    past+=count
  }
  const total=3*faces+6*(P-1)*[...cells.values()].reduce((sum,c)=>sum+c.curbs.length,0)
  const index=n<65536 ? new Uint16Array(total) : new Uint32Array(total), ranges=[]
  let to=0
  for (const c of cells.values()) {
    const first=to
    index.set(flats.subarray(3*c.first,3*(c.first+c.faces)),to)
    to+=3*c.faces
    for (const v of c.curbs) for (let k=v;k<v+P-1;k++) {
      index.set([k,k+1,k+P,k+1,k+P+1,k+P],to)
      to+=6
    }
    ranges.push({id:c.id,i:c.i,j:c.j,first,core:3*c.core,count:to-first})
  }
  return {n,position,normal,finish,way,state,index,ranges,end:at+(-(at-start)&3)}
}

async function unhurried(work) {
  for (;;) {
    const {done,value}=work.next()
    if (done) return value
    await new Promise(resolve=>setTimeout(resolve,0))
  }
}

// Light on the streets, traced on a grid of 2 m in blocks of 32 m.
const BLOCK=16, first={sun:1,gold:4,night:7}
function lamplight(buffer) {
  const head=new DataView(buffer), count=head.getUint32(4,true), bytes=new Uint8Array(buffer)
  if (head.getUint32(0,true)!==0x31474C4F) throw Error('Not the light of the streets')
  const blocks=new Map(), size=BLOCK*BLOCK, start=8+4*count, data=new Uint8Array(10*size*count), [a,b,c]=STEPS
  for (let k=0;k<count;k++) blocks.set(head.getInt16(8+4*k,true)+','+head.getInt16(10+4*k,true),k)
  for (let p=0;p<10;p++) for (let k=0,corner=0;k<count;k++) {
    const from=start+(p*count+k)*size
    for (let j=0,row=0;j<BLOCK;j++) {
      row=j ? row+bytes[from+j*BLOCK]&255 : (corner=corner+bytes[from]&255)
      for (let i=0,value=row;i<BLOCK;i++) {
        if (i) value=value+bytes[from+j*BLOCK+i]&255
        data[10*(k*size+j*BLOCK+i)+p]=value
      }
    }
  }
  for (let i=0;i<data.length;i+=10) {
    data[i]*=a
    for (let k=1;k<10;k+=3) {
      const g=data[i+k+1]*b
      data[i+k+1]=g
      for (const q of [k,k+2]) data[i+q]=Math.min(255,Math.max(0,g+(data[i+q]<<24>>24)*c))
    }
  }
  // Curbs that face sideways see about half of the sky.
  return ({n,position,normal},key,target=new Uint8Array(4*n))=>{
    const from=first[key] ?? 1
    let last='', here=-1
    const at=(i,j)=>{
      const id=(i>>4)+','+(j>>4)
      if (id!==last) {
        last=id
        here=blocks.get(id) ?? -1
      }
      return here<0 ? -1 : 10*(here*size+(j&15)*BLOCK+(i&15))
    }
    for (let v=0;v<n;v++) {
      const u=position[3*v]/2-.5, s=position[3*v+2]/2-.5, i=Math.floor(u), j=Math.floor(s), x=u-i, z=s-j
      let sky=0, r=0, g=0, l=0, sum=0
      for (const [p,q,w] of [[i,j,(1-x)*(1-z)],[i+1,j,x*(1-z)],[i,j+1,(1-x)*z],[i+1,j+1,x*z]]) {
        const k=at(p,q)
        if (k<0) continue
        sky+=w*data[k]
        r+=w*data[k+from]
        g+=w*data[k+from+1]
        l+=w*data[k+from+2]
        sum+=w
      }
      if (sum<1e-3) target.set([50,50,40,205],4*v)
      else target.set([r/sum,g/sum,l/sum,sky/sum*(.45+.55*Math.max(0,normal[4*v+1]/127))],4*v)
    }
    return target
  }
}

// Height and surface under a point, in squares of two metres.
function sampler({position:p,normal,finish,index},[x0,z0,x1,z1]) {
  const STEP=2, W=Math.ceil((x1-x0)/STEP)+1, H=Math.ceil((z1-z0)/STEP)+1
  let starts, list
  function bins() {
    starts=new Uint32Array(W*H+1)
    const clamp=(v,n)=>Math.max(0,Math.min(n-1,Math.floor(v/STEP)))
    for (const pass of [0,1]) {
      for (let t=0;t<index.length;t+=3) {
        const a=3*index[t], b=3*index[t+1], c=3*index[t+2]
        if (normal[4*index[t]+1]<60 && normal[4*index[t+1]+1]<60) continue
        const i0=clamp(Math.min(p[a],p[b],p[c])-x0,W), i1=clamp(Math.max(p[a],p[b],p[c])-x0,W)
        const j0=clamp(Math.min(p[a+2],p[b+2],p[c+2])-z0,H), j1=clamp(Math.max(p[a+2],p[b+2],p[c+2])-z0,H)
        for (let j=j0;j<=j1;j++) for (let i=i0;i<=i1;i++) {
          if (pass) list[--starts[j*W+i]]=t
          else starts[j*W+i]++
        }
      }
      if (pass) break
      for (let k=1;k<starts.length;k++) starts[k]+=starts[k-1]
      list=new Uint32Array(starts[starts.length-1])
    }
  }
  return (x,z)=>{
    if (x<x0 || z<z0 || x>x1 || z>z1) return null
    if (!starts) bins()
    const slot=Math.floor((z-z0)/STEP)*W+Math.floor((x-x0)/STEP)
    let best=null
    for (let k=starts[slot];k<starts[slot+1];k++) {
      const t=list[k], a=3*index[t], b=3*index[t+1], c=3*index[t+2]
      const dx=x-p[a], dz=z-p[a+2], abx=p[b]-p[a], abz=p[b+2]-p[a+2], acx=p[c]-p[a], acz=p[c+2]-p[a+2]
      const det=abx*acz-acx*abz
      if (Math.abs(det)<1e-9) continue
      const wb=(dx*acz-dz*acx)/det, wc=(dz*abx-dx*abz)/det, wa=1-wb-wc
      if (wa<-1e-5 || wb<-1e-5 || wc<-1e-5) continue
      const y=p[a+1]*wa+p[b+1]*wb+p[c+1]*wc
      if (best && best.y>=y) continue
      const [q,r,s]=[index[t],index[t+1],index[t+2]], kind=finish[2*q]
      const rim=(finish[2*q+1]*wa+finish[2*r+1]*wb+finish[2*s+1]*wc)/255, turn=c=>(normal[4*q+c]*wa+normal[4*r+c]*wb+normal[4*s+c]*wc)/127
      best={y,kind,surface:surfaces[kind] ?? 'stone',order:-1,street:true,edgeDistance:rim>0 ? .2*(1-rim) : Infinity,verge:0,nx:turn(0),nz:turn(2)}
    }
    return best
  }
}

// The state of the lawns: four bytes on a grid of a few metres.
// Beyond it the grass beside the two big roads in the south is mown and green,
// and in the north only the asphalt of the road along the beaches is worn.
function raster(buffer,verges=[],shore=[]) {
  const head=new DataView(buffer), [w,h]=[4,6].map(at=>head.getUint16(at,true)), [x0,z0]=[8,10].map(at=>head.getInt16(at,true)), step=head.getUint8(12)
  if (head.getUint32(0,true)!==0x31534C4F) throw Error('Not a map of lawns')
  const bytes=new Uint8Array(buffer,16), data=new Uint8Array(4*w*h)
  for (let c=0,at=0;c<4;c++) for (let j=0;j<h;j++) for (let i=0,value=0;i<w;i++) data[4*(j*w+i)+c]=value=value+bytes[at++]&255
  const south=z0+h*step, MOWN=[255,150,0,28], WIDE=24, ROAD=9
  function verge(x,z,lines=verges,wide=WIDE,fade=6) {
    let far=wide*wide
    for (const line of lines) for (let i=0;i+3<line.length;i+=2) {
      const a=line[i], b=line[i+1], u=line[i+2]-a, v=line[i+3]-b, t=Math.max(0,Math.min(1,((x-a)*u+(z-b)*v)/(u*u+v*v)))
      far=Math.min(far,(x-a-t*u)**2+(z-b-t*v)**2)
    }
    return Math.min(1,(wide-Math.sqrt(far))/fade)
  }
  const beside=(x,z)=>z<z0 ? verge(x,z,shore,ROAD,3) : verge(x,z), beyond=z=>z>south || z<z0
  const meets=(b,lines,wide)=>lines.some(line=>line.some((x,i)=>i%2===0 && i+3<line.length && Math.min(x,line[i+2])<b.x1+wide && Math.max(x,line[i+2])>b.x0-wide &&
    Math.min(line[i+1],line[i+3])<b.z1+wide && Math.max(line[i+1],line[i+3])>b.z0-wide))
  return {
    // Does the map say anything about this piece of ground?
    knows(b) {
      if (b.x1>=x0 && b.x0<=x0+w*step && b.z1>=z0 && b.z0<=south) return true
      return b.z0>south && meets(b,verges,WIDE) || b.z1<z0 && meets(b,shore,ROAD)
    },
    // Four bytes for every corner; null where all of them keep the campus as it was.
    fill(position,target,offset=0) {
      const n=position.length/3
      let any=false
      target??=new Uint8Array(4*n)
      for (let v=0;v<n;v++) {
        if (beyond(position[3*v+2])) {
          const near=beside(position[3*v],position[3*v+2])
          for (let c=offset;c<4;c++) target[4*v+c]=c ? Math.round(MOWN[c]*near) : 255
          any||=near>0
          continue
        }
        const u=Math.max(0,Math.min(w-1.001,(position[3*v]-x0)/step-.5)), s=Math.max(0,Math.min(h-1.001,(position[3*v+2]-z0)/step-.5))
        const i=Math.floor(u), j=Math.floor(s), a=u-i, b=s-j, k=4*(j*w+i)
        for (let c=offset;c<4;c++) {
          const value=(data[k+c]*(1-a)+data[k+4+c]*a)*(1-b)+(data[k+4*w+c]*(1-a)+data[k+4*w+4+c]*a)*b
          // No sky at all is the mark of the campus in ground.js.
          target[4*v+c]=c ? Math.round(value) : Math.max(1,Math.round(value))
          if (c ? value>1 : value<254) any=true
        }
      }
      return any ? target : null
    },
    // Blades of grass on a mown lawn: few and short, less where it is dry.
    thin(x,z) {
      if (beyond(z)) return 1-.97*Math.max(0,beside(x,z))
      const i=Math.floor((x-x0)/step), j=Math.floor((z-z0)/step), k=4*(j*w+i)
      if (i<0 || j<0 || i>=w || j>=h || x<480 && z>-640 && !data[k+2] && data[k+1]<110) return 1   // the last: only the grey of the Mall, see ground.js
      return 1-Math.min(1,(data[k+1]+data[k+2]+data[k+3])/85)*(.965-.035*data[k+1]/255)
    },
  }
}

let streets
const skinOf=ground=>streets??=streetMaterial(ground.material)
// With ?fast=1, see kinds.js: a street before any of them is there.
export const streetKind=ground=>standIn('Outer street',skinOf(ground),
  {position:'f32x3',normal:'i8x4n',finish:'u8x2',way:'f32x2',state:'u8x4n',bakedLight:'u8x4n'})

export function createOuterGround(scene,ctx) {
  const {ground,load,manifest}=ctx, material=skinOf(ground)
  const near=new Map(), far=[]
  let sky='sun', lawns=null, light=null, started=null, eye=null, dirty=false, running=0
  const away=(b,x,z)=>Math.hypot(Math.max(0,b[0]-x,x-b[2]),Math.max(0,b[1]-z,z-b[3]))
  for (const [i,j,x0,y0,z0,x1,y1,z1] of manifest?.near ?? [])
    near.set(i+'_'+j,{i,j,box:[x0,z0,x1,z1],y0,y1,file:`ground/near/${i}_${j}.bin`,sheet:null,retry:0})

  function build(record,{box:[x0,z0,x1,z1],y0,y1},name) {
    const g=new BufferGeometry(), set=(key,array,size,normalised)=>g.setAttribute(key,new BufferAttribute(array,size,normalised))
    // Grass takes its state from the map of lawns, all else brings its own.
    const {finish,state,position}=record, own=lawns?.fill(position)
    for (let v=0;v<record.n;v++) {
      const lawn=finish[2*v]===5
      state[4*v]=255
      if (lawn) for (let c=1;c<4;c++) state[4*v+c]=own ? own[4*v+c] : [0,170,40,20][c]
    }
    set('position',position,3)
    set('normal',record.normal,4,true)
    set('finish',finish,2)
    set('way',record.way,2)
    set('state',state,4,true)
    set('bakedLight',light(record,sky),4,true)
    g.setIndex(new BufferAttribute(record.index.slice(),1))
    const low=new Vector3(x0,y0,z0), high=new Vector3(x1,y1,z1)
    g.boundingSphere=new Sphere(low.clone().add(high).multiplyScalar(.5),low.distanceTo(high)/2+1)
    const mesh=new Mesh(g,material)
    mesh.name=name
    mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    mesh.visible=false
    scene.add(mesh)
    const sheet={record,mesh,cut:null,sky,sample:null}
    return sheet
  }
  // Only some of its cells of 64 m are drawn, some of them only in part.
  function draw(sheet,wanted) {
    const cut=[]
    let key=''
    for (const r of sheet.record.ranges) {
      const much=wanted(r)
      if (!much) continue
      cut.push({first:r.first,count:much===1 ? r.core : r.count})
      key+=r.id+(much===1 ? '-' : '+')
    }
    if (key===sheet.cut) return
    sheet.cut=key
    const {geometry}=sheet.mesh, whole=sheet.record.index, {array}=geometry.index
    let n=0
    for (const {first,count} of cut) {
      array.set(whole.subarray(first,first+count),n)
      n+=count
    }
    geometry.setDrawRange(0,n)
    geometry.index.needsUpdate=true
    sheet.mesh.visible=n>0
    sheet.triangles=n/3
  }
  function relight(sheet) {
    if (sheet.sky===sky) return
    sheet.sky=sky
    const a=sheet.mesh.geometry.attributes.bakedLight
    light(sheet.record,sky,a.array)
    a.needsUpdate=true
  }
  function drop(tile) {
    scene.remove(tile.sheet.mesh)
    tile.sheet.mesh.geometry.dispose()
    tile.sheet.mesh.dispatchEvent({type:'dispose'})
    tile.sheet=null
  }

  function start() {
    return started??=(async()=>{
      const [map,all,lit]=await Promise.all([
        lawns ?? load('ground/lawns.bin',0).then(buffer=>raster(buffer,manifest.verges,manifest.shore)).catch(error=>{console.warn('The lawns stay dry',error)}),
        load('ground/far.bin',0),light ?? load('ground/light.bin',0).then(lamplight),
      ])
      light=lit
      if (map && !lawns) {
        lawns=map
        ground.states((box,position)=>map.knows(box) ? map.fill(position) : null,map.thin)
      }
      let at=0
      for (const [size,x0,y0,z0,x1,y1,z1] of manifest.far) {
        const row={box:[x0,z0,x1,z1],y0,y1}
        row.sheet=build(await unhurried(decode(all,at)),row,'Streets far')
        row.sheet.sample=sampler(row.sheet.record,row.box)
        far.push(row)
        at+=size
      }
      ground.layer(sample)
      dirty=true
    })().catch(error=>{
      started=null
      throw error
    })
  }
  function fine(tile,priority) {
    if (tile.sheet) return Promise.resolve()
    return tile.wait??=(running++,load(tile.file,priority)).then(buffer=>unhurried(decode(buffer,0))).then(record=>{
      if (!eye || away(tile.box,eye.x,eye.z)>NEAR+40) return
      tile.sheet=build(record,tile,'Streets '+tile.i+' '+tile.j)
      tile.sheet.sample=sampler(tile.sheet.record,tile.box)
      dirty=true
    }).catch(error=>{
      tile.retry=performance.now()+8000
      throw error
    }).finally(()=>{
      running--
      tile.wait=null
    })
  }

  const cell=(r,x,z)=>Math.hypot(Math.max(0,r.i*CELL-x,x-(r.i+1)*CELL),Math.max(0,r.j*CELL-z,z-(r.j+1)*CELL))
  const close=new Set()
  function show() {
    if (!eye) return
    const {x,z}=eye, end=Math.min(END,spanOf(eye.distant,745,555))
    close.clear()
    for (const tile of near.values()) {
      if (!tile.sheet) continue
      draw(tile.sheet,r=>{
        r.on=cell(r,x,z)<NEAR+(r.on ? PLAY : 0)
        if (r.on) close.add(r.id)
        return r.on ? 2 : 0
      })
    }
    for (const row of far) draw(row.sheet,r=>{
      if (close.has(r.id)) return 0
      const d=cell(r,x,z)
      r.whole=d<REST+(r.whole ? PLAY : 0)
      return r.whole ? 2 : d<end ? 1 : 0
    })
  }
  function sample(x,z) {
    const tile=near.get(Math.floor(x/128)+'_'+Math.floor(z/128))
    let hit=null
    // Corners of the neighbours reach over the line.
    const ask=t=>{
      const h=t?.sheet?.sample?.(x,z)
      if (h && (!hit || h.y>hit.y)) hit=h
    }
    ask(tile)
    if (hit) return hit
    for (const t of near.values()) if (t!==tile && t.sheet && x>=t.box[0] && x<=t.box[2] && z>=t.box[1] && z<=t.box[3]) ask(t)
    if (hit || near.size && tile?.sheet) return hit
    for (const row of far) ask(row)
    return hit
  }

  return {
    async update(point,distant) {
      if (!manifest?.far) return
      eye={x:point.x,z:point.z,distant}
      await start()
      const wanted=[]
      for (const tile of near.values()) {
        const d=away(tile.box,point.x,point.z)
        if (tile.sheet && d>NEAR+50) drop(tile)
        else if (d<Math.min(60,NEAR)) wanted.push(fine(tile,0).catch(error=>console.warn('A street stays coarse',error)))
      }
      await Promise.all(wanted)
      show()
    },
    stream(camera,distant,turning) {
      if (!eye || !far.length) return false
      const {x,z}=camera.position, now=performance.now()
      eye={x,z,distant}
      if (!turning && running<2) {
        let best=null, cost=NEAR
        for (const tile of near.values()) {
          if (tile.sheet || tile.wait || now<tile.retry) continue
          const d=away(tile.box,x,z)
          if (d<cost) {
            best=tile
            cost=d
          }
        }
        if (best) fine(best,1).catch(error=>console.warn('A street will be asked for again',error))
      }
      show()
      // Nothing here throws a shadow worth drawing again.
      dirty=false
      return false
    },
    setSky(key) {
      sky=key
      for (const row of [...near.values(),...far]) if (row.sheet) relight(row.sheet)
    },
    sample,
    count() {
      let draws=0, triangles=0
      for (const row of [...near.values(),...far]) if (row.sheet?.mesh.visible) {
        draws++
        triangles+=row.sheet.triangles
      }
      return {draws,triangles}
    },
  }
}
