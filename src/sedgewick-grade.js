// Garden coordinates in metres. The whole granite landing between wells
// 725 and 5254 is level, 70 mm below the coping. Include every triangle
// supporting the landing so interpolation stays flat right to its edges.
// The same points feed the visible paving and the walking sampler.
const wells = [[-64.92976, 19.90005, 4.69], [-64.66566, 2.59301, 5.26061]]
const landing = 89.34
const deltas = new Map(), waiting = new Set()
// Group local faces by metre, so each blade tests only the triangles below it.
const bin = (x, z) => Math.floor(x) + 256 * Math.floor(z)

function smooth(t) {
  t = Math.max(0, Math.min(1, t))
  return t * t * (3 - 2 * t)
}

export function gradeSedgewick({ xyz, ns, finish, index }, name) {
  const curb = new Map(), points = []
  for (let i = 0; i < xyz.length; i += 3) {
    const x = xyz[i], z = xyz[i + 2]
    if (x < -75 || x > -46 || z < -46 || z > -16) continue
    const u = .88294759 * (x - 10.44009164) - .46947156 * (z + 55.54872128)
    const v = -.46947156 * (x - 10.44009164) - .88294759 * (z + 55.54872128)
    // Transition only off the landing, at the approach and beyond the wells.
    let w = smooth((u + 83.9) / 6) * smooth((-64.6 - u) / .6) *
            smooth((v - .75) / 5.3) * smooth((22.2 - v) / 5.3)
    if (!w) continue
    for (const [a, b, r] of wells) w *= smooth((Math.hypot(u - a, v - b) - r + 1.2) / .95)
    if (!w) continue
    const kind = finish[i / 3 * 2]
    // The 15 mm curb is a separate, vertical mesh. Its two edges share XZ
    // but must follow the top of the walk and the soil respectively.
    const key = x + ',' + z
    if (kind === 20) curb.set(key, Math.min(curb.get(key) ?? Infinity, xyz[i+1]))
    // Behind the coping the buried substrate follows the planted roof.
    const level = landing - .188 * Math.max(0, u + 66.27)
    points.push({ i, w, level, key, kind })
  }

  const normals = new Map(), offsets = new Map(), triangles = new Map()
  for (const { i, w, level, key, kind } of points) {
    const y = xyz[i+1]
    const upper = kind === 17 || (kind === 20 && y - curb.get(key) > .0075)
    const target = upper ? level : level - .015
    xyz[i+1] = y + (target - y) * w
    offsets.set(i, xyz[i+1] - y)
    if (kind !== 20) normals.set(i, [0, 0, 0])
  }
  if (!normals.size) return

  // Only replace normals on moved surfaces. Use area-weighted incident
  // faces, keeping vertical curb normals and material boundaries intact.
  for (let i = 0; i < index.length; i += 3) {
    const a = 3 * index[i], b = 3 * index[i+1], c = 3 * index[i+2]
    if (!normals.has(a) && !normals.has(b) && !normals.has(c)) continue
    const ux = xyz[b] - xyz[a], uy = xyz[b+1] - xyz[a+1], uz = xyz[b+2] - xyz[a+2]
    const vx = xyz[c] - xyz[a], vy = xyz[c+1] - xyz[a+1], vz = xyz[c+2] - xyz[a+2]
    const nx = uy*vz - uz*vy, ny = uz*vx - ux*vz, nz = ux*vy - uy*vx
    const sign = ny < 0 ? -1 : 1
    // Retain the change in height, not the streamed mesh. The little blades
    // and fallen leaves at the feet of the planters arrive independently.
    if (Math.abs(ny) > 1e-8 && Math.max(xyz[a], xyz[b], xyz[c]) >= -62) {
      const face = [xyz[a], xyz[a+2], ux, uz, vx, vz, -ny,
        offsets.get(a) ?? 0, offsets.get(b) ?? 0, offsets.get(c) ?? 0]
      const x0 = Math.floor(Math.min(xyz[a], xyz[b], xyz[c])), x1 = Math.max(xyz[a], xyz[b], xyz[c])
      const z0 = Math.floor(Math.min(xyz[a+2], xyz[b+2], xyz[c+2])), z1 = Math.max(xyz[a+2], xyz[b+2], xyz[c+2])
      for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) {
        const key = bin(x, z)
        if (!triangles.has(key)) triangles.set(key, [])
        triangles.get(key).push(face)
      }
    }
    for (const id of [a, b, c]) {
      const n = normals.get(id)
      if (!n) continue
      n[0] += sign*nx
      n[1] += sign*ny
      n[2] += sign*nz
    }
  }
  for (const [i, n] of normals) {
    const length = Math.hypot(...n)
    if (length < 1e-10) continue
    for (let j = 0; j < 3; j++) ns[i+j] = Math.round(127 * n[j] / length)
  }
  deltas.set(name, triangles)
  for (const settle of waiting) settle()
}

export function settleSedgewick(geometry) {
  const { position, finish } = geometry.attributes
  const p = position.array
  let pending = []
  for (let i = 0; i < position.count; i++) {
    if (finish.array[4*i+3] !== 8) continue
    const j = 3*i, x = p[j] - 10.44009164, y = p[j+1], z = p[j+2] + 55.54872128
    if (y < 89.20 || y > 89.62) continue
    const u = .88294759*x - .46947156*z, v = -.46947156*x - .88294759*z
    if (u > -66.58 || v < .75 || v > 22.2) continue
    const edge = Math.min(...wells.map(([a,b,r]) => Math.hypot(u-a,v-b)-r))
    if (edge >= -.1 && edge < .41) pending.push(j)
  }
  if (!pending.length) return
  function release() {
    waiting.delete(settle)
    geometry.removeEventListener('dispose', release)
  }
  function settle() {
    const before = pending.length
    const bounds = geometry.boundingBox
    pending = pending.filter(j => {
      const key = bin(p[j], p[j+2])
      for (const cells of deltas.values()) {
        const faces = cells.get(key)
        if (!faces) continue
        for (const [x,z,ux,uz,vx,vz,det,a,b,c] of faces) {
          const dx = p[j]-x, dz = p[j+2]-z
          const u = (dx*vz - dz*vx)/det, v = (dz*ux - dx*uz)/det
          if (u < -1e-6 || v < -1e-6 || u+v > 1.000001) continue
          p[j+1] += a + u*(b-a) + v*(c-a)
          // If props arrived before the ground, their bounds already exist.
          if (bounds) {
            bounds.min.y = Math.min(bounds.min.y, p[j+1])
            bounds.max.y = Math.max(bounds.max.y, p[j+1])
          }
          return false
        }
      }
      return true
    })
    if (pending.length !== before) {
      position.needsUpdate = true
      if (bounds && geometry.boundingSphere) bounds.getBoundingSphere(geometry.boundingSphere)
    }
    if (!pending.length) release()
  }
  waiting.add(settle)
  geometry.addEventListener('dispose', release)
  settle()
}
