// Reassemble a campus mesh exactly after gzip. The Blender exporters use
// 1/4096 or 1/8192 metre fixed-point coordinates. Keep signed zero as well.
export function restoreTile(data) {
  return decode(data,new ArrayBuffer(data.byteLength))
}

// Browser-only fast path for a private packet. Positions and indices are
// separate byte planes, so each needs staging only while it is interleaved.
// Decode is synchronous. Don't pin the largest landmark's scratch for life.
let scratch = new Uint8Array(0)
export function restoreOwnedTile(data) {
  const [n,count] = new Uint32Array(data,0,2)
  const size = Math.max(12*n,count*(n<65536 ? 2 : 4))
  if (size>data.byteLength) throw new RangeError('Invalid tile length')
  if (size>2*1024*1024) return decode(data,data,new Uint8Array(size))
  if (size>scratch.length) scratch = new Uint8Array(2**Math.ceil(Math.log2(size)))
  return decode(data,data,scratch)
}

function decode(data,out,staging) {
  const [n,count] = new Uint32Array(data,0,2)
  const Index = n < 65536 ? Uint16Array : Uint32Array
  const bytes = new Uint8Array(data)
  const offset = 8+19*n+n%4
  const pos = new Float32Array(out,8,3*n)
  const idx = new Index(out,offset,count)
  let src = bytes.subarray(8,8+pos.byteLength)
  if (staging) {
    staging.set(src)
    src = staging
  } else {
    const dst = new Uint8Array(out)
    dst.set(bytes.subarray(0,8))
    dst.set(bytes.subarray(8+12*n,offset),8+12*n)
  }
  for(let axis=0;axis<3;axis++){
    let prev=0
    for(let i=0,p=4*n*axis;i<n;i++,p++){
      const z = src[p] | src[p+n]<<8 | src[p+2*n]<<16 | src[p+3*n]<<24
      prev += (z>>>1)^-(z&1)
      pos[3*i+axis] = (prev < 0 ? -(-prev-1) : prev) / 8192
    }
  }
  src = bytes.subarray(offset,offset+idx.byteLength)
  if (staging) {
    staging.set(src)
    src = staging
  }
  if (!staging) new Uint8Array(out).set(bytes.subarray(offset+idx.byteLength),offset+idx.byteLength)
  let prev = 0
  for(let i=0;i<count;i++){
    let z = src[i] | src[i+count]<<8
    if (n>=65536) z |= src[i+2*count]<<16 | src[i+3*count]<<24
    prev = idx[i] = prev+((z>>>1)^-(z&1))
  }
  return out
}

// What tools/campus/fewer adds behind the indices of a tile whose corners it
// changed: which light coordinates belong to it (0: those of the bake) and, for
// `edges.length/4` corners from `first` on, the four distances of paver-edges.js.
export function tileExtra(buffer) {
  const [n,count] = new Uint32Array(buffer,0,2)
  let at = 8+19*n+n%4+count*(n<65536 ? 2 : 4)
  at += (4-at%4)%4
  if (at+20>buffer.byteLength) return null
  const [magic,first,m,light,files] = new Uint32Array(buffer,at,5)
  if (magic!==0x544e494a || at+20+8*m>buffer.byteLength || first+m>n) return null
  const bytes = new Uint8Array(buffer,at+20,8*m), edges = new Uint16Array(4*m)
  for (let c=0;c<4;c++) for (let i=0,v=0,p=2*c*m;i<m;i++,p++) {
    v = v+(bytes[p] | bytes[p+m]<<8)&65535
    edges[4*i+c] = v
  }
  return {first,edges,light:light ? {name:light.toString(16).padStart(8,'0'),files} : null}
}
