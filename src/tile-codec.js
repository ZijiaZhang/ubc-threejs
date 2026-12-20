// Reassemble a campus mesh exactly after gzip. The Blender exporters use
// 1/4096 or 1/8192 metre fixed-point coordinates. Keep signed zero as well.
export function restoreTile(data) {
  const [n,count] = new Uint32Array(data,0,2)
  const Index = n < 65536 ? Uint16Array : Uint32Array
  const src = new Uint8Array(data)
  const out = new ArrayBuffer(data.byteLength)
  const dst = new Uint8Array(out)
  dst.set(src.subarray(0,8))
  const pos = new Float32Array(out,8,3*n)
  for(let axis=0;axis<3;axis++){
    let prev=0
    for(let i=0,p=8+4*n*axis;i<n;i++,p++){
      const z = src[p] | src[p+n]<<8 | src[p+2*n]<<16 | src[p+3*n]<<24
      prev += (z>>>1)^-(z&1)
      pos[3*i+axis] = (prev < 0 ? -(-prev-1) : prev) / 8192
    }
  }
  const offset = 8+19*n+n%4
  dst.set(src.subarray(8+12*n,offset),8+12*n)
  const idx = new Index(out,offset,count)
  let prev = 0
  for(let i=0,p=offset;i<count;i++,p++){
    let z = src[p] | src[p+count]<<8
    if (n>=65536) z |= src[p+2*count]<<16 | src[p+3*count]<<24
    prev = idx[i] = prev+((z>>>1)^-(z&1))
  }
  return out
}
