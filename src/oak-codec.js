import {unpack} from './assets.js'
import {mobile} from './device.js'

export const oakParts = ['positions', 'surface', 'branches', 'foliage']

// Transpose the byte planes back into interleaved components. Both index
// widths use modular deltas, with a separate accumulator per position axis.
function readPlanes(bytes, target, stride, delta) {
  const n = target.length / stride
  const width = target.BYTES_PER_ELEMENT
  for (let axis=0; axis<stride; axis++) {
    let prev=0
    for (let i=0, j=axis*width*n; i<n; i++, j++) {
      let v = bytes[j] | bytes[j+n]<<8
      if (width===4) v |= bytes[j+2*n]<<16 | bytes[j+3*n]<<24
      const at = i*stride+axis
      target[at] = delta ? prev+((v>>>1)^-(v&1)) : v
      prev = target[at]
    }
  }
}

// The smaller leaf meshes use enlarged copies of selected quads. Predict
// their corners from the original and apply the exact quantization residual.
export function leafCorner(p, i, scale) {
  const k = i-i%12+i%3
  const center = (p[k]+p[k+3]+p[k+6]+p[k+9])*.25
  return Math.round(center+(p[i]-center)*scale)
}

export function restoreOak(parts) {
  const streams = parts.map(part=>new Uint8Array(part))
  const head = streams[0]
  const end = head.indexOf(10)
  const meta = JSON.parse(new TextDecoder().decode(head.subarray(0,end)))
  const out = new ArrayBuffer(meta.bytes)
  let stream=0, offset=end+1
  function take(n) {
    if (offset===streams[stream].length) {
      stream++
      offset=0
    }
    const bytes = streams[stream].subarray(offset,offset+n)
    if (bytes.length!==n) throw Error('Incomplete oak model')
    offset+=n
    return bytes
  }
  for (const levels of [meta.branches, meta.foliage]) {
    const step = levels===meta.foliage ? 4 : 1
    const base = levels[0]
    const p = new Int16Array(out,base.p,3*base.n)
    const normal = new Uint8Array(out,base.norm,3*base.n)
    const uv = new Uint16Array(out,base.uv,2*base.n)
    const rgb = new Uint8Array(out,base.rgb,3*base.n)
    readPlanes(take(p.byteLength),p,3,true)
    normal.set(take(normal.length))
    readPlanes(take(uv.byteLength),uv,2,false)
    rgb.set(take(rgb.length))
    const mask = take(base.n/step)
    for (const [level,s] of levels.entries()) {
      if (level) {
        const pos = new Int16Array(out,s.p,3*s.n)
        const norms = new Uint8Array(out,s.norm,3*s.n)
        const tex = new Uint16Array(out,s.uv,2*s.n)
        const tint = new Uint8Array(out,s.rgb,3*s.n)
        const errors = s.scale && take(pos.length)
        let at = 0
        for (let i=0; i<mask.length; i++) {
          if (!(mask[i] & (1<<level))) continue
          for (let j=0; j<step*3; j++) {
            const from = i*step*3+j, to = at*3+j
            pos[to] = errors ? leafCorner(p,from,s.scale)+((errors[to]<<24)>>24) : p[from]
            norms[to] = normal[from]
            tint[to] = rgb[from]
          }
          for (let j=0; j<step*2; j++) tex[at*2+j] = uv[i*step*2+j]
          at+=step
        }
        if (at!==s.n) throw Error('Oak LOD vertex count mismatch')
      }
      const Index = s.n<65536 ? Uint16Array : Uint32Array
      const indices = new Index(out,s.idx,s.count)
      readPlanes(take(indices.byteLength),indices,1,true)
    }
  }
  if (stream!==streams.length-1 || offset!==streams[stream].length) throw Error('Unexpected oak data')
  return out
}

export async function unpackOak() {
  const parts = await Promise.all(oakParts.map(name=>unpack('./trees/red-oak/model/'+name+'.bin?v=lean')))
  const model=restoreOak(parts)
  if (mobile) for (const part of parts) part.transfer?.(0)
  return model
}
