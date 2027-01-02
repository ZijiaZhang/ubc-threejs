// The rows of the things on the shore, without three.js, so that a worker can read them (beside-worker.js).
export const TILE=128, ROWS=0x31494853

export function head(buffer,offset,magic,what) {
  const view=new DataView(buffer,offset)
  if (view.byteLength<16 || view.getUint32(0,true)!==magic) throw Error('Not a shore '+what)
  return view
}

export function table(view,magicSize=16) {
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
