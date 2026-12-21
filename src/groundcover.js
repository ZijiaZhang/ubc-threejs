import { BufferAttribute, Vector3 } from 'three'

// ScienceStudies_Imaging.py builds the TRF29 border with a low crown and
// fourteen triangular blades per plant. Only the blades have this 48 mm
// horizontal base aligned with the building. Coordinates are in campus metres.
const colours = new Set([0x2e472d00, 0x4a633a00, 0x606b3100, 0x71654500])

function isBlade(p, ink, i, j, k) {
  const a = 3*i, b = 3*j, c = 3*k
  if (p[a] < 1841.7 || p[a] > 1864.8 || p[a+2] < 2220.6 || p[a+2] > 2225.4 ||
      p[a+1] < 57.6 || p[a+1] > 58.14 || p[a+1] !== p[b+1] ||
      Math.abs(p[b]-p[a]-.04736) > .0003 || Math.abs(p[b+2]-p[a+2]+.00805) > .0003) return false
  const h = p[c+1]-p[a+1]
  const r = Math.hypot(p[c]-(p[a]+p[b])*.5, p[c+2]-(p[a+2]+p[b+2])*.5)
  if (h < .1678 || h > .3392 || r < .0627 || r > .2263) return false
  const t = 4*i
  const colour = ink[t]*0x1000000 + ink[t+1]*0x10000 + ink[t+2]*0x100 + ink[t+3]
  if (!colours.has(colour)) return false
  for (let q = 0; q < 4; q++) {
    if (ink[t+q] !== ink[4*j+q] || ink[t+q] !== ink[4*k+q]) return false
  }
  return true
}

// Root, two three-point cross sections and the original tip. The two
// outside edges sit below the vein and roll slightly towards the tip.
const triangles = [0,2,1, 0,3,2, 1,2,4, 2,5,4, 2,3,5, 3,6,5, 4,5,7, 5,6,7]

export function foldGroundcover(g) {
  const { position, normal, finish } = g.attributes
  const index = g.index.array, p = position.array, ink = finish.array
  const matches = []
  for (let t = 0; t < index.length; t += 3) {
    if (isBlade(p, ink, index[t], index[t+1], index[t+2])) matches.push(t)
  }
  if (!matches.length) return g

  // TRF29 exports separate hard-edge vertices. Avoid changing any shared
  // crown vertex if a future exporter welds the leaves to their neighbours.
  const used = new Uint32Array(position.count)
  for (const i of index) used[i]++
  const blades = matches.filter(t => used[index[t]] === 1 &&
    used[index[t+1]] === 1 && used[index[t+2]] === 1)
  if (!blades.length) return g

  const n = position.count + 5 * blades.length
  function extend(src) {
    const array = new src.array.constructor(n * src.itemSize)
    array.set(src.array)
    return new BufferAttribute(array, src.itemSize, src.normalized)
  }
  const pos = extend(position), ns = extend(normal), colour = extend(finish)
  const Index = n < 65536 ? Uint16Array : Uint32Array
  const faces = new Index(index.length + 21 * blades.length)
  faces.set(index)
  let v = position.count, tail = index.length
  const xyz = Array.from({ length: 8 }, () => new Vector3())
  const normals = xyz.map(() => new Vector3())
  const across = new Vector3(), up = new Vector3(), edge = new Vector3(), cross = new Vector3()
  for (const t of blades) {
    const a = index[t], b = index[t+1], c = index[t+2]
    const ids = [a, b, c, v, v+1, v+2, v+3, v+4]
    v += 5
    const base = xyz[0].fromBufferAttribute(position,a)
    base.lerp(edge.fromBufferAttribute(position,b), .5)
    const tip = xyz[7].fromBufferAttribute(position,c)
    const dx = tip.x-base.x, dz = tip.z-base.z, h = tip.y-base.y
    const span = Math.hypot(dx,dz)
    across.set(-dz/span, 0, dx/span)
    const width = .014 + .029*h
    const twist = .18 * (dx-dz) / span
    for (const section of [0,1]) {
      const j = 2 + 3*section
      const run = section ? .64 : .28, rise = section ? .83 : .47
      const mid = xyz[j].set(base.x+run*dx, base.y+rise*h, base.z+run*dz)
      const w = section ? width*.74 : width
      up.set(-h*dx/span, span*(section ? 1.65 : .68), -h*dz/span).normalize()
      const roll = section ? twist : -twist*.5
      xyz[j-1].copy(mid).addScaledVector(across,-w).addScaledVector(up,w*(-.26+roll))
      xyz[j+1].copy(mid).addScaledVector(across, w).addScaledVector(up,w*(-.26-roll))
    }
    for (const normal of normals) normal.set(0,0,0)
    for (let q = 0; q < triangles.length; q += 3) {
      const i = triangles[q], j = triangles[q+1], k = triangles[q+2]
      const start = q === 0 ? t : tail
      if (q) tail += 3
      faces[start] = ids[i]
      faces[start+1] = ids[j]
      faces[start+2] = ids[k]
      cross.subVectors(xyz[j],xyz[i]).cross(edge.subVectors(xyz[k],xyz[i]))
      normals[i].add(cross)
      normals[j].add(cross)
      normals[k].add(cross)
    }
    for (let q = 0; q < ids.length; q++) {
      const i = ids[q], point = xyz[q], normal = normals[q].normalize()
      pos.setXYZ(i,point.x,point.y,point.z)
      ns.setXYZ(i,normal.x,normal.y,normal.z)
      colour.array.set(ink.subarray(4*a,4*a+4),4*i)
    }
  }
  g.setAttribute('position',pos)
  g.setAttribute('normal',ns)
  g.setAttribute('finish',colour)
  g.setIndex(new BufferAttribute(faces,1))
  g.boundingBox = g.boundingSphere = null
  return g
}
