// Binary layout before gzip: four little-endian u32 counts, XOR planes of
// Float32 bits, signed normals, two finish planes, one back-reference byte
// per index and four delta planes for indices outside the recent window.
const HEADER = 16
const WINDOW = 32

function put(data, i, stride, word) {
  data[i] = word
  data[i + stride] = word >>> 8
  data[i + 2 * stride] = word >>> 16
  data[i + 3 * stride] = word >>> 24
}

function get(data, i, stride) {
  return data[i] | data[i + stride] << 8 | data[i + 2 * stride] << 16 | data[i + 3 * stride] << 24
}

export function encodeTerrain({ xyz, ns, finish, index, paint, sources }) {
  const n = xyz.length / 3, count = index.length
  if (!Number.isInteger(n) || ns.length !== 3 * n || finish.length !== 2 * n ||
      !Number.isInteger(paint) || paint < 0 || paint > count) throw new Error('Invalid terrain attributes')
  const tags = HEADER + 17 * n
  const data = new Uint8Array(tags + 5 * count)
  const header = new DataView(data.buffer)
  header.setUint32(0, n, true)
  header.setUint32(4, count, true)
  header.setUint32(8, paint, true)

  // Terrain coordinates are not snapped to a common grid. Working with
  // the bit patterns preserves surveyed heights, signed zeros and seams.
  const bits = new Uint32Array(xyz.buffer, xyz.byteOffset, xyz.length)
  for (let axis = 0; axis < 3; axis++) {
    let prev = 0
    for (let i = 0; i < n; i++) {
      const value = bits[3 * i + axis]
      put(data, HEADER + 4 * axis * n + i, n, value ^ prev)
      prev = value
    }
  }
  data.set(ns, HEADER + 12 * n)
  for (let i = 0; i < n; i++) {
    data[tags - 2 * n + i] = finish[2 * i]
    data[tags - n + i] = finish[2 * i + 1]
  }

  // Adjacent triangles tend to reuse corners even when their vertex IDs
  // are far apart. Keep the reference stream separate from new IDs.
  const last = new Int32Array(n).fill(-WINDOW - 1)
  const deltas = new Uint32Array(count)
  let prev = 0, used = 0
  for (let i = 0; i < count; i++) {
    const v = index[i]
    if (v >= n) throw new Error('Terrain index out of range')
    const back = i - last[v]
    last[v] = i
    if (back <= WINDOW) {
      data[tags + i] = back
    } else {
      const d = v - prev
      deltas[used++] = (d << 1) ^ (d >> 31)
      prev = v
    }
  }
  header.setUint32(12, used, true)
  for (let i = 0; i < used; i++) put(data, tags + count + i, used, deltas[i])
  // Split cells keep original triangle ordinals. At overlapping surfaces
  // and boundary ties the sampler must still honour the source face order.
  const end = tags + count + 4 * used
  if (!sources) return data.slice(0, end)
  const out = new Uint8Array(end + 5 * sources.length)
  out.set(data.subarray(0, end))
  let cursor = end, previous = 0
  for (const face of sources) {
    let delta = face - previous
    while (delta >= 128) {
      out[cursor++] = 128 | (delta & 127)
      delta >>>= 7
    }
    out[cursor++] = delta
    previous = face
  }
  return out.slice(0, cursor)
}

export function decodeTerrain(arrayBuffer) {
  const data = ArrayBuffer.isView(arrayBuffer)
    ? new Uint8Array(arrayBuffer.buffer, arrayBuffer.byteOffset, arrayBuffer.byteLength)
    : new Uint8Array(arrayBuffer)
  const header = new DataView(data.buffer, data.byteOffset, data.byteLength)
  const n = header.getUint32(0, true), count = header.getUint32(4, true)
  const paint = header.getUint32(8, true), used = header.getUint32(12, true)
  const tags = HEADER + 17 * n
  if (paint > count || used > count || data.length < tags + count + 4 * used) {
    throw new Error('Invalid terrain payload')
  }
  const xyz = new Float32Array(3 * n)
  const bits = new Uint32Array(xyz.buffer)
  for (let axis = 0; axis < 3; axis++) {
    let prev = 0
    for (let i = 0; i < n; i++) {
      prev ^= get(data, HEADER + 4 * axis * n + i, n)
      bits[3 * i + axis] = prev
    }
  }
  const ns = new Int8Array(3 * n)
  ns.set(data.subarray(HEADER + 12 * n, HEADER + 15 * n))
  const finish = new Uint8Array(2 * n)
  for (let i = 0; i < n; i++) {
    finish[2 * i] = data[tags - 2 * n + i]
    finish[2 * i + 1] = data[tags - n + i]
  }

  const Index = n < 65536 ? Uint16Array : Uint32Array
  const index = new Index(count)
  let prev = 0, cursor = 0
  for (let i = 0; i < count; i++) {
    const back = data[tags + i]
    if (back) {
      if (back > WINDOW || back > i) throw new Error('Invalid terrain reference')
      index[i] = index[i - back]
    } else {
      const z = get(data, tags + count + cursor++, used)
      prev = (prev + ((z >>> 1) ^ -(z & 1))) >>> 0
      if (prev >= n) throw new Error('Terrain index out of range')
      index[i] = prev
    }
  }
  if (cursor !== used) throw new Error('Invalid terrain delta count')
  const result = { xyz, ns, finish, index, paint }
  let at = tags + count + 4 * used
  if (at < data.length) {
    const sources = new Uint32Array(count / 3)
    let face = 0
    for (let i = 0; i < sources.length; i++) {
      let shift = 0, b
      do {
        if (at >= data.length || shift > 28) throw new Error('Invalid terrain face order')
        b = data[at++]
        face += (b & 127) << shift
        shift += 7
      } while (b & 128)
      sources[i] = face
    }
    if (at !== data.length) throw new Error('Invalid terrain length')
    result.sources = sources
  }
  return result
}
