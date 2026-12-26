// The packed mesh splits identical world points by normal, material,
// sector and cell. tools/pack-lawn-edge.mjs joins them before classifying.
export const EDGE = { far:248, rim:249, cut:250, top:251, base:252, toe:253 }
export const lawn = k => k <= 8 && k !== 1 && k !== 6
export const walk = k => k === 12 || k === 16 || k === 17
export const bed = k => k === 1 || k === 6

export function edgeIndex(bytes) {
  const view = new DataView(bytes), cells = new Map()
  const pad = x => String(x).padStart(3,'0')
  for (let i = 0; i < view.byteLength;) {
    const name = 'SEC_' + pad(view.getUint8(i)) + '_' + pad(view.getUint8(i+1))
    const tile = view.getUint16(i+2,true), count = view.getUint32(i+4,true)
    cells.set(name + '.' + tile, new Uint8Array(bytes,i+8,count))
    i += 8 + count
  }
  return cells
}

export const DISTANCE = Float32Array.from({length:256}, (_,k) =>
  k > EDGE.far ? 0 : k ? 8 * (k / EDGE.far) ** 2 : 8)
const BAND = .20, RISE = .11

// World coordinates, also used by the Blender sculpt. Both the grass and
// the adjacent vertical return move by the same amount, even across cells.
function depth(x,z) {
  return .014 + .0035 * Math.sin(3.7*x + 2.3*z) + .002 * Math.sin(11.1*z - 8.3*x)
}

// The incenter is equidistant from the three sides. At a corner where
// two of those sides are curbs this preserves a metre of falloff per
// metre on both sides, even when one side is much longer than the other.
export function incenter(xyz,a,b,c) {
  const dx = xyz[3*b]-xyz[3*a], dz = xyz[3*b+2]-xyz[3*a+2]
  const ex = xyz[3*c]-xyz[3*a], ez = xyz[3*c+2]-xyz[3*a+2]
  const u = Math.sqrt((dx-ex)**2+(dz-ez)**2)
  const v = Math.sqrt(ex*ex+ez*ez), w = Math.sqrt(dx*dx+dz*dz)
  const p = u+v+w
  return [u/p,v/p,w/p]
}

// A triangle crossing an inside corner can have all three vertices on
// the curb. Interpolating those alone would paint the whole triangle as
// soil. The sparse suffix supplies true distances at the middle of each
// crossing diagonal and at the centre of the face. Adjacent triangles
// share diagonal samples. All new points start in the source plane.
function corners(data, records) {
  const { xyz, ns, finish, index, sources } = data
  const n = xyz.length/3
  const patches = new DataView(records.buffer, records.byteOffset+n, records.length-n)
  const joins = new Map()
  const key = (a,b) => Math.min(a,b)*n + Math.max(a,b)
  let extra = patches.byteLength/4
  for (let p = 0; p < patches.byteLength; p += 8) {
    const t = patches.getUint32(p,true)*3
    for (let j = 0; j < 3; j++) {
      if (!patches.getUint8(p+4+j)) continue
      const id = key(index[t+j],index[t+(j+1)%3])
      if (!joins.has(id)) joins.set(id,n+joins.size)
      extra++
    }
  }
  const count = n + joins.size + patches.byteLength/8
  const codes = new Uint8Array(count), positions = new Float32Array(3*count)
  const normals = new Int8Array(3*count), attrs = new Uint8Array(2*count)
  const Index = count < 65536 ? Uint16Array : Uint32Array
  const faces = new Index(index.length + 3*extra)
  const order = new Uint32Array(faces.length/3)
  codes.set(records.subarray(0,n))
  positions.set(xyz)
  normals.set(ns)
  attrs.set(finish)
  function point(i,d,a,b,c) {
    const [u,v,w] = c == null ? [.5,.5,0] : incenter(xyz,a,b,c)
    c ??= a
    for (let j = 0; j < 3; j++) {
      positions[3*i+j] = xyz[3*a+j]*u + xyz[3*b+j]*v + xyz[3*c+j]*w
      normals[3*i+j] = Math.round(ns[3*a+j]*u + ns[3*b+j]*v + ns[3*c+j]*w)
    }
    codes[i] = d
    attrs[2*i] = finish[2*a]
    const width = lawn(attrs[2*i]) ? .247 : .13
    attrs[2*i+1] = Math.round(255*Math.max(0,1-DISTANCE[d]/width))
  }
  let next = 0, source, p = 0
  function face(a,b,c) {
    order[next/3] = source
    faces[next++] = a
    faces[next++] = b
    faces[next++] = c
  }
  for (let t = 0; t < index.length; t += 3) {
    source = sources ? sources[t/3] : t/3
    if (p === patches.byteLength || patches.getUint32(p,true)*3 !== t) {
      face(index[t],index[t+1],index[t+2])
      continue
    }
    const centre = n+joins.size+p/8
    point(centre,patches.getUint8(p+7),index[t],index[t+1],index[t+2])
    for (let j = 0; j < 3; j++) {
      const a = index[t+j], b = index[t+(j+1)%3], d = patches.getUint8(p+4+j)
      if (d) {
        const mid = joins.get(key(a,b))
        point(mid,d,a,b)
        face(a,mid,centre)
        face(mid,b,centre)
      } else face(a,b,centre)
    }
    p += 8
  }
  Object.assign(data,{xyz:positions, ns:normals, finish:attrs, index:faces, sources:order})
  return codes
}

export function shapeLawn(data, codes) {
  const size = data.xyz.length/3
  if (!codes || codes.length < size || (codes.length-size)%8) throw new Error('Mismatched lawn edge data')
  if (codes.length > size) codes = corners(data,codes)
  const { xyz, ns, finish, index, paint, sources } = data
  const n = xyz.length / 3
  const count = index.length - paint
  // Bisect only edges spanning the 11 cm recovery line. In particular, a
  // 4 m lawn triangle should not become a 4 m ramp, and the paved top and
  // painted triangles must keep their original surveyed coordinates.
  const splits = new Map()
  let extra = 0
  function reserve(a,b) {
    const key = a*n+b
    if (!splits.has(key)) splits.set(key,n+splits.size)
    extra++
  }
  if (codes.includes(EDGE.cut)) {
    for (let t = 0; t < count; t += 3) {
      const a = index[t], b = index[t+1], c = index[t+2]
      if (codes[a] !== EDGE.cut && codes[b] !== EDGE.cut && codes[c] !== EDGE.cut) continue
      for (let j = 0; j < 3; j++) {
        const u = index[t+j], v = index[t+(j+1)%3]
        if (codes[u] === EDGE.cut && DISTANCE[codes[v]] > RISE) reserve(u,v)
        if (codes[v] === EDGE.cut && DISTANCE[codes[u]] > RISE) reserve(v,u)
      }
    }
  }

  const vertices = n + splits.size
  const margin = new Float32Array(vertices)
  data.grassMargin = margin
  const moved = splits.size ? new Float32Array(3*vertices) : xyz
  if (moved !== xyz) moved.set(xyz)
  for (let i = 0; i < n; i++) {
    const k = codes[i]
    margin[i] = 1 - DISTANCE[k]/BAND
    if (k === EDGE.toe || k === EDGE.cut) {
      moved[3*i+1] -= depth(xyz[3*i],xyz[3*i+2])
    }
    if (k === EDGE.top) finish[2*i+1] = 0
    if (k === EDGE.base || k === EDGE.toe) finish[2*i+1] = 255
  }
  if (!splits.size) return

  const normals = new Int8Array(3*vertices), attrs = new Uint8Array(2*vertices)
  normals.set(ns)
  attrs.set(finish)
  for (const [key, i] of splits) {
    const a = Math.floor(key/n), b = key - a*n
    const f = RISE / DISTANCE[codes[b]]
    for (let j = 0; j < 3; j++) {
      moved[3*i+j] = xyz[3*a+j]*(1-f) + xyz[3*b+j]*f
      normals[3*i+j] = Math.round(ns[3*a+j]*(1-f) + ns[3*b+j]*f)
    }
    attrs[2*i] = finish[2*a]
    attrs[2*i+1] = Math.round(finish[2*a+1]*(1-f) + finish[2*b+1]*f)
    margin[i] = 1 - RISE/BAND
  }

  const Index = vertices < 65536 ? Uint16Array : Uint32Array
  const faces = new Index(index.length + 3*extra)
  const order = new Uint32Array(faces.length/3)
  let next = 0, source
  function face(a,b,c) {
    order[next/3] = source
    faces[next++] = a
    faces[next++] = b
    faces[next++] = c
  }
  for (let t = 0; t < index.length; t += 3) {
    source = sources ? sources[t/3] : t/3
    let a = index[t], b = index[t+1], c = index[t+2]
    const x = codes[a] === EDGE.cut, y = codes[b] === EDGE.cut, z = codes[c] === EDGE.cut
    if (x === y && y === z) {
      face(a,b,c)
      continue
    }
    // Rotate so that the unique inside (or outside) point is A. Endpoints
    // that taper into a crossing can have only one split instead of two.
    if (x === y) { a = index[t+2]; b = index[t]; c = index[t+1] }
    else if (x === z) { a = index[t+1]; b = index[t+2]; c = index[t] }
    const cut = codes[a] === EDGE.cut
    const u = splits.get(cut ? a*n+b : b*n+a)
    const v = splits.get(cut ? a*n+c : c*n+a)
    face(a,u ?? b,v ?? c)
    if (u) face(u,b,c)
    if (v) face(u ?? b,c,v)
  }
  Object.assign(data,{xyz:moved, ns:normals, finish:attrs, index:faces, sources:order})
}
