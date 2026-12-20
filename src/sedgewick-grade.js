// Match the Sedgewick terrace grade in the Garden frame (metres). The
// existing walk dips underneath the coping between tree wells 725 and 5254.
// Regrade its original vertices before either the mesh or the walking
// sampler takes them. Cell boundaries may contain copies of the same point.
const wells = [[-64.92976, 19.90005, 4.69], [-64.66566, 2.59301, 5.26061]]

function smooth(t) {
  t = Math.max(0, Math.min(1, t))
  return t * t * (3 - 2 * t)
}

export function gradeSedgewick({ xyz, ns, finish, index }) {
  const curb = new Map(), points = []
  for (let i = 0; i < xyz.length; i += 3) {
    const x = xyz[i], z = xyz[i + 2]
    if (x < -61 || x > -49 || z < -42 || z > -26) continue
    const u = .88294759 * (x - 10.44009164) - .46947156 * (z + 55.54872128)
    const v = -.46947156 * (x - 10.44009164) - .88294759 * (z + 55.54872128)
    let w = smooth((u + 70.8) / .8) * smooth((-64.6 - u) / .6) *
            smooth((v - 5.8) / .9) * smooth((17.8 - v) / .9)
    if (!w) continue
    for (const [a, b, r] of wells) w *= smooth((Math.hypot(u - a, v - b) - r + 1.2) / .95)
    if (!w) continue
    const kind = finish[i / 3 * 2]
    // The 15 mm curb is a separate, vertical mesh. Its two edges share XZ
    // but must follow the top of the walk and the soil respectively.
    const key = x + ',' + z
    if (kind === 20) curb.set(key, Math.min(curb.get(key) ?? Infinity, xyz[i+1]))
    const level = 89.46 - .03 * (u + 70.6) - .158 * Math.max(0, u + 66.6)
    points.push({ i, w, level, key, kind })
  }

  const normals = new Map()
  for (const { i, w, level, key, kind } of points) {
    const y = xyz[i+1]
    const upper = kind === 17 || (kind === 20 && y - curb.get(key) > .0075)
    const target = upper ? level : level - .015
    if (y >= target) continue
    xyz[i+1] = y + (target - y) * w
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
}
