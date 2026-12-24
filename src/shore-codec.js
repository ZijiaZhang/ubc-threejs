// Meshes, instance rows and walking rows of the shore. The files are written by
// tools/shore/load/codec.py and arrive here unpacked. Section 3 of the plan.
import { BufferAttribute, BufferGeometry, Vector3, Sphere } from 'three'

const MESH=0x314d4853, ROWS=0x31494853, WALK=0x31574853
export const TILE=128
export const MATERIALS=['driftwood','bark','cut','timber','rubble','stone','concrete','painted',
  'rust','metal','plain','rope','canvas','grit','lamp','weed']

function head(buffer,offset,magic,what) {
  const view=new DataView(buffer,offset)
  if (view.byteLength<16 || view.getUint32(0,true)!==magic) throw Error('Not a shore '+what)
  return view
}

// One SHM1 record. light is n x 10 bytes in the file's order: sky, then the
// bounce of day, dusk and night.
export function decodeMesh(buffer,offset=0) {
  const view=head(buffer,offset,MESH,'mesh')
  const n=view.getUint32(4,true), m=view.getUint32(8,true), flags=view.getUint32(12,true)
  const units=view.getUint32(16,true), origin=[20,24,28].map(at=>view.getFloat32(at,true))
  const size=32+n*(12+(flags&1?10:0)+(flags&2?4:0))+3*m
  if (offset+size>buffer.byteLength) throw Error('Shore mesh is cut short')
  const data=new Uint8Array(buffer,offset+32,size-32)
  let at=0
  const position=new Float32Array(3*n), normal=new Int8Array(4*n), ink=new Uint8Array(4*n)
  function words(target,k,stride,scale,start) {
    let value=0
    for (let i=0;i<n;i++) {
      const z=data[at+i]|data[at+n+i]<<8
      value=value+(z>>>1^-(z&1))&65535
      target[stride*i+k]=start+value*scale
    }
    at+=2*n
  }
  function bytes(target,k,stride) {
    let value=0
    for (let i=0;i<n;i++) target[stride*i+k]=value=value+data[at+i]&255
    at+=n
  }
  for (let k=0;k<3;k++) words(position,k,3,1/units,origin[k])
  const oct=new Int8Array(2*n)
  bytes(oct,0,2)
  bytes(oct,1,2)
  for (let i=0;i<n;i++) {
    // Octahedron over the ground plane: x and z in the file, y from both.
    let x=oct[2*i]/127, z=oct[2*i+1]/127
    const y=1-Math.abs(x)-Math.abs(z)
    if (y<0) {
      const u=x
      x=(1-Math.abs(z))*(u<0?-1:1)
      z=(1-Math.abs(u))*(z<0?-1:1)
    }
    const s=127/Math.hypot(x,y,z)
    normal[4*i]=Math.round(x*s)
    normal[4*i+1]=Math.round(y*s)
    normal[4*i+2]=Math.round(z*s)
  }
  for (let k=0;k<4;k++) bytes(ink,k,4)
  let light=null, uv=null
  if (flags&1) {
    light=new Uint8Array(10*n)
    for (let k=0;k<10;k++) bytes(light,k,10)
  }
  if (flags&2) {
    uv=new Float32Array(2*n)
    words(uv,0,2,1/1024,0)
    words(uv,1,2,1/1024,0)
  }
  const index=n<65536 ? new Uint16Array(m) : new Uint32Array(m)
  for (let i=0,value=0;i<m;i++) {
    const z=data[at+i]|data[at+m+i]<<8|data[at+2*m+i]<<16
    index[i]=value+=z>>>1^-(z&1)
  }
  return {n,m,origin,position,normal,ink,light,uv,index,bytes:size}
}

// The page's own vertex light: rgb is the bounce of one time of day, a the sky.
const first={sun:1,gold:4,night:7}
export function bakedLight(light,key,target) {
  const n=light.length/10, start=first[key] ?? 1
  target??=new Uint8Array(4*n)
  for (let i=0,a=0,b=0;i<n;i++,a+=4,b+=10) {
    target[a]=light[b+start]
    target[a+1]=light[b+start+1]
    target[a+2]=light[b+start+2]
    target[a+3]=light[b]
  }
  return target
}

// A geometry from one record. geometry.userData.setSky(key) swaps the light.
export function meshGeometry(record,key='sun') {
  const g=new BufferGeometry()
  g.setAttribute('position',new BufferAttribute(record.position,3))
  g.setAttribute('normal',new BufferAttribute(record.normal,4,true))
  g.setAttribute('ink',new BufferAttribute(record.ink,4,true))
  if (record.uv) g.setAttribute('uv',new BufferAttribute(record.uv,2))
  if (record.light) {
    const attribute=new BufferAttribute(bakedLight(record.light,key),4,true)
    g.setAttribute('bakedLight',attribute)
    let now=key
    g.userData.setSky=next=>{
      if (next===now) return
      now=next
      bakedLight(record.light,next,attribute.array)
      attribute.needsUpdate=true
    }
  }
  g.setIndex(new BufferAttribute(record.index,1))
  g.boundingSphere=bounds(record.position)
  return g
}
function bounds(p) {
  const low=new Vector3(Infinity,Infinity,Infinity), high=new Vector3(-Infinity,-Infinity,-Infinity)
  for (let i=0;i<p.length;i+=3) {
    low.x=Math.min(low.x,p[i]); high.x=Math.max(high.x,p[i])
    low.y=Math.min(low.y,p[i+1]); high.y=Math.max(high.y,p[i+1])
    low.z=Math.min(low.z,p[i+2]); high.z=Math.max(high.z,p[i+2])
  }
  const center=low.add(high).multiplyScalar(.5)
  let r=0
  for (let i=0;i<p.length;i+=3)
    r=Math.max(r,(p[i]-center.x)**2+(p[i+1]-center.y)**2+(p[i+2]-center.z)**2)
  return new Sphere(center,Math.sqrt(r))
}

function table(view,magicSize=16) {
  const rows=view.getUint32(4,true), count=view.getUint32(8,true), tiles=[]
  for (let k=0;k<count;k++) {
    const at=magicSize+12*k
    tiles.push({i:view.getInt16(at,true),j:view.getInt16(at+2,true),
      first:view.getUint32(at+4,true),count:view.getUint32(at+8,true)})
  }
  return {rows,tiles,start:magicSize+12*count}
}

// SHI1. x, y, z in metres on the map, scale as factors, light and tint as they
// come. quaternion is i8 x 4 (x, y, z, w).
export function decodeRows(buffer) {
  const view=head(buffer,0,ROWS,'instance file')
  const {rows:n,tiles,start}=table(view)
  if (buffer.byteLength<start+28*n) throw Error('Shore rows are cut short')
  const data=new Uint8Array(buffer,start)
  const plane=k=>data.subarray(k*n,(k+1)*n)
  const word=k=>{const a=plane(k),b=plane(k+1);return i=>a[i]|b[i]<<8}
  const u=word(0), v=word(2), w=word(4)
  const x=new Float32Array(n), y=new Float32Array(n), z=new Float32Array(n)
  for (const t of tiles) for (let i=t.first;i<t.first+t.count;i++) {
    x[i]=t.i*TILE+u(i)*.002
    z[i]=t.j*TILE+v(i)*.002
    y[i]=(w(i)<<16>>16)*.005
  }
  const mix=(from,k,T=Uint8Array)=>{
    const out=new T(k*n)
    for (let c=0;c<k;c++) for (let i=0,p=plane(from+c);i<n;i++) out[k*i+c]=p[i]
    return out
  }
  const quaternion=mix(6,4,Int8Array), size=mix(10,3), scale=new Float32Array(3*n)
  for (let i=0;i<3*n;i++) scale[i]=size[i]/50
  return {n,tiles,x,y,z,quaternion,scale,part:plane(13).slice(),tint:mix(14,3),flags:plane(17).slice(),light:mix(18,10)}
}

// Column-major matrix of a row, as InstancedMesh.instanceMatrix wants it.
export function rowMatrix(rows,i,out,at=0) {
  const q=rows.quaternion, s=rows.scale
  let a=q[4*i], b=q[4*i+1], c=q[4*i+2], d=q[4*i+3]
  const l=1/(Math.hypot(a,b,c,d)||1)
  a*=l; b*=l; c*=l; d*=l
  const sx=s[3*i], sy=s[3*i+1], sz=s[3*i+2]
  out[at]=(1-2*(b*b+c*c))*sx; out[at+1]=2*(a*b+c*d)*sx; out[at+2]=2*(a*c-b*d)*sx; out[at+3]=0
  out[at+4]=2*(a*b-c*d)*sy; out[at+5]=(1-2*(a*a+c*c))*sy; out[at+6]=2*(b*c+a*d)*sy; out[at+7]=0
  out[at+8]=2*(a*c+b*d)*sz; out[at+9]=2*(b*c-a*d)*sz; out[at+10]=(1-2*(a*a+b*b))*sz; out[at+11]=0
  out[at+12]=rows.x[i]; out[at+13]=rows.y[i]; out[at+14]=rows.z[i]; out[at+15]=1
  return out
}

// SHW1: posts, logs, blocks and ramps to walk around or on. Metres on the map.
export function decodeWalk(buffer) {
  const view=head(buffer,0,WALK,'walking file')
  const {rows:n,tiles,start}=table(view)
  if (buffer.byteLength<start+16*n) throw Error('Shore walking rows are cut short')
  const data=new Uint8Array(buffer,start)
  const word=(k,i)=>(data[k*n+i]|data[(k+1)*n+i]<<8)<<16>>16
  const type=data.slice(0,n), floor=data.slice(n,2*n), line=new Float32Array(6*n)
  const r=new Float32Array(n), h=new Float32Array(n)
  for (const t of tiles) for (let i=t.first;i<t.first+t.count;i++) {
    for (let k=0;k<6;k++) line[6*i+k]=word(2+2*k,i)*.01+(k%3===0 ? t.i*TILE : k%3===1 ? t.j*TILE : 0)
    r[i]=data[14*n+i]*.02
    h[i]=data[15*n+i]*.04
  }
  return {n,tiles,type,floor,line,r,h}
}
