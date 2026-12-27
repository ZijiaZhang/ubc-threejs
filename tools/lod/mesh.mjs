// Read and write the packed meshes of the buildings.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {restoreTile} from '../../src/tile-codec.js'

const own=data=>data.buffer.slice(data.byteOffset,data.byteOffset+data.length)

// position, finish (sRGB and the class of the surface), normal, index.
export function decode(data) {
  const buffer=restoreTile(own(data)), [n,count]=new Uint32Array(buffer,0,2)
  return {
    n, count,
    position:new Float32Array(buffer,8,3*n),
    finish:new Uint8Array(buffer,8+12*n,4*n),
    normal:new Int8Array(buffer,8+16*n,3*n),
    index:new (n<65536 ? Uint16Array : Uint32Array)(buffer,8+19*n+n%4,count),
  }
}

export const open=file=>decode(gunzipSync(readFileSync(file)))

const packets=new Map()
export function openFar(folder,[block,start,end]) {
  const file=folder+'horizon/'+block+'.bin'
  if (!packets.has(file)) {
    if (packets.size>3) packets.delete(packets.keys().next().value)
    packets.set(file,gunzipSync(readFileSync(file)))
  }
  return decode(packets.get(file).subarray(start,end))
}

// The byte planes that src/tile-codec.js puts together again.
export function encode({position,finish,normal,index}) {
  const n=position.length/3, count=index.length, wide=n<65536 ? 2 : 4, off=8+19*n+n%4
  const out=Buffer.alloc(off+wide*count)
  out.writeUInt32LE(n,0)
  out.writeUInt32LE(count,4)
  for (let a=0;a<3;a++) for (let i=0,p=8+4*n*a,prev=0;i<n;i++,p++) {
    const v=Math.round(position[3*i+a]*8192), d=v-prev, z=(d<<1)^(d>>31)
    prev=v
    for (let k=0;k<4;k++) out[p+k*n]=z>>>(8*k)
  }
  out.set(finish,8+12*n)
  out.set(new Uint8Array(normal.buffer,normal.byteOffset,3*n),8+16*n)
  for (let i=0,prev=0;i<count;i++) {
    const diff=index[i]-prev, d=wide===2 ? (diff<<16)>>16 : diff, z=(d<<1)^(d>>31)
    prev=index[i]
    for (let k=0;k<wide;k++) out[off+k*count+i]=z>>>(8*k)
  }
  return out
}

export function sets(size) {
  const up=new Int32Array(size).map((_,i)=>i)
  const find=x=>{
    while (up[x]!==x) x=up[x]=up[up[x]]
    return x
  }
  return {find,join(a,b) {
    a=find(a); b=find(b)
    if (a!==b) up[Math.max(a,b)]=Math.min(a,b)
  }}
}

// One number per place, for vertices that were split for their normals.
export function weld(position,step=4096) {
  const n=position.length/3, out=new Int32Array(n)
  let size=1024
  while (size<2.5*n) size*=2
  const table=new Int32Array(size).fill(-1), places=[]
  for (let i=0;i<n;i++) {
    const x=Math.round(position[3*i]*step), y=Math.round(position[3*i+1]*step), z=Math.round(position[3*i+2]*step)
    let h=(Math.imul(x,73856093)^Math.imul(y,19349663)^Math.imul(z,83492791))
    h=(h^(h>>>15))&(size-1)
    for (;;h=(h+1)&(size-1)) {
      const k=table[h]
      if (k<0) {
        table[h]=out[i]=places.length
        places.push(i)
        break
      }
      const j=places[k]
      if (Math.round(position[3*j]*step)===x && Math.round(position[3*j+1]*step)===y && Math.round(position[3*j+2]*step)===z) {
        out[i]=k
        break
      }
    }
  }
  return {to:out,places}
}
