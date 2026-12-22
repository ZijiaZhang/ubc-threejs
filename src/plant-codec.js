// Each library and planting cell writes to its original offsets. Keeping the
// original row numbers preserves the oak lookup and the LOD variation seed.
export function *fields(models) {
  for (const model of models) for (const s of model.meshes) {
    yield [s.p, s.n, 3, Uint16Array, true]
    yield [s.norm, s.n, 3, Uint8Array, true]
    yield [s.uv, s.n, 2, Uint16Array, false]
    yield [s.rgb, s.n, 3, Uint8Array, false]
    yield [s.idx, s.count, 1, s.n < 65536 ? Uint16Array : Uint32Array, true]
  }
}

// Reverse the byte-plane shuffle and signed deltas using the original integer
// widths. Half-float UVs are copied as bit strings, never rounded.
export function restoreMeshes(data, models, encoded, offset=0, length=encoded.byteLength-offset) {
  let start = 0
  const src = new Uint8Array(encoded,offset,length)
  for (const [offset, count, components, Type, delta] of fields(models)) {
    const dst = new Type(data, offset, components * count)
    const width = Type.BYTES_PER_ELEMENT
    for (let c = 0; c < components; c++) {
      let prev = 0
      for (let i = 0; i < count; i++) {
        const p = start + i
        let v = src[p]
        if (width >= 2) v |= src[p + count] << 8
        if (width === 4) v |= src[p + 2 * count] << 16 | src[p + 3 * count] << 24
        prev = dst[i * components + c] = delta ? prev + ((v >>> 1) ^ -(v & 1)) : v
      }
      start += count * width
    }
  }
  if (start !== src.length) throw Error('Incomplete vegetation mesh data')
}

// A compact destination keeps the source IDs for LOD seeds and history.
export function restoreRows(data, manifest, encoded, first) {
  // A 4-byte ID delta, species byte, 3 floats and 9 signed shorts per row.
  const src = new Uint8Array(encoded), n = src.length / 35
  if (!Number.isInteger(n)) throw Error('Incomplete vegetation position data')
  const dst = new Uint8Array(data)
  const rows = new Uint32Array(n)
  let id = 0
  for (let i = 0; i < n; i++) {
    id += src[i] | src[n+i] << 8 | src[2*n+i] << 16 | src[3*n+i] << 24
    if (id < 0 || id >= manifest.count) throw Error('Tree index is outside the manifest range')
    rows[i] = id
    const row = first == null ? id : first + i
    dst[manifest.species + row] = src[4*n+i]
    for (let b = 0; b < 12; b++) dst[manifest.roots + 12*row + b] = src[(5+b)*n + i]
    for (let b = 0; b < 18; b++) dst[manifest.axes + 18*row + b] = src[(17+b)*n + i]
  }
  return rows
}
