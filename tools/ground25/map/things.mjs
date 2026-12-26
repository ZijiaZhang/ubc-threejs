// Faces one could stand on, of objects and buildings, near the ground, for a list of tiles.
//   node tools/ground25/map/things.mjs <folder> <list.json>     list: [[name, x0, z0, x1, z1], ...]
// writes <folder>/<name>.f32 (three corners) and <name>.k (0 object, 1 building) per tile. Only faces that
// lie more or less level and reach below the ground + 6 m count; the ground comes as <folder>/top.f32,
// highest ground per 16 m cell of the frame in <folder>/top.json.
import fs from 'node:fs'
import { files } from '../area.mjs'
import { open, root } from '../codec.mjs'

const { restoreTile } = await import('../../../src/tile-codec.js')
const [folder, list] = process.argv.slice(2), tiles = JSON.parse(fs.readFileSync(list))
const top = new Float32Array(fs.readFileSync(folder + '/top.f32').buffer.slice(0)), { x0: tx, z0: tz, nx, nz, step } = JSON.parse(fs.readFileSync(folder + '/top.json'))
const above = (x, z) => top[Math.min(nz - 1, Math.max(0, Math.floor((z - tz) / step))) * nx + Math.min(nx - 1, Math.max(0, Math.floor((x - tx) / step)))]
function load(path) {
  const b = open(path).raw, d = restoreTile(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)), [n, m] = new Uint32Array(d, 0, 2)
  return { n, m, p: new Float32Array(d, 8, 3 * n), index: new (n < 65536 ? Uint16Array : Uint32Array)(d, 8 + 19 * n + n % 4, m) }
}
for (const [name, x0, z0, x1, z1] of tiles) {
  const box = [x0, z0, x1, z1], f = files(box)
  let F = new Float32Array(9 * 2 ** 20), K = new Uint8Array(2 ** 20), q = 0
  const add = (path, layer, [ox, oy, oz], least, level) => {
    const { m, p, index } = load(path)
    for (let t = 0; t < m; t += 3) {
      const a = 3 * index[t], b = 3 * index[t + 1], c = 3 * index[t + 2]
      const ax = p[a] + ox, ay = p[a + 1] + oy, az = p[a + 2] + oz, bx = p[b] + ox, by = p[b + 1] + oy, bz = p[b + 2] + oz, cx = p[c] + ox, cy = p[c + 1] + oy, cz = p[c + 2] + oz
      if (Math.max(ax, bx, cx) < x0 || Math.min(ax, bx, cx) > x1 || Math.max(az, bz, cz) < z0 || Math.min(az, bz, cz) > z1) continue
      if (Math.min(ay, by, cy) > above((ax + bx + cx) / 3, (az + bz + cz) / 3) + 6) continue
      const ux = bx - ax, uy = by - ay, uz = bz - az, vx = cx - ax, vy = cy - ay, vz = cz - az
      const nx_ = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz_ = ux * vy - uy * vx, l = Math.hypot(nx_, ny, nz_)
      if (l / 2 < least || Math.abs(ny) / l < level) continue
      if (q === K.length) { const G = new Float32Array(2 * F.length), H = new Uint8Array(2 * q); G.set(F); H.set(K); F = G; K = H }
      F.set([ax, ay, az, bx, by, bz, cx, cy, cz], 9 * q); K[q++] = layer
    }
  }
  for (const r of f.props) add(r.path, 0, [0, 0, 0], 4e-4, .8)
  for (const r of f.buildings) add(r.path, 1, r.origin, .004, .8)
  fs.writeFileSync(`${folder}/${name}.f32`, new Uint8Array(F.buffer, 0, 36 * q))
  fs.writeFileSync(`${folder}/${name}.k`, K.subarray(0, q))
  console.log(name, f.props.length + f.buildings.length, 'files', q, 'faces')
}
