// Where the beaches and the outer map stand on the ground of the campus: every triangle, tree
// and lamp of public/outer and the woods and buildings of public/shore, seen from above.
//   node tools/ground25/map/outer.mjs <out> x0 z0 x1 z1 step    -> one byte a cell, 1 = something is there
import fs from 'node:fs'
import { registerHooks } from 'node:module'
import { open, json, root } from '../codec.mjs'

registerHooks({ load(url, context, next) {
  const out = next(url, context)
  if (url.endsWith('/outer-ground.js')) out.source = String(out.source) + '\nexport { decode }'
  return out
} })
const { decodeTile, outlineRings } = await import('../../../src/outer-codec.js')
const { decode } = await import('../../../src/outer-ground.js')
const { decodeRows } = await import('../../../src/shore-codec.js')
const [out, ...n] = process.argv.slice(2), [x0, z0, x1, z1, step] = n.map(Number)
const w = Math.round((x1 - x0) / step), h = Math.round((z1 - z0) / step), map = new Uint8Array(w * h), count = {}
const own = b => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)
const put = (x, z, what) => { const i = Math.floor((x - x0) / step), j = Math.floor((z - z0) / step); if (i >= 0 && j >= 0 && i < w && j < h) { map[j * w + i] |= what; count[what] = (count[what] ?? 0) + 1 } }
function faces(xyz, index, m, what) {
  for (let t = 0; t < m; t += 3) {
    const [a, b, c] = [3 * index[t], 3 * index[t + 1], 3 * index[t + 2]]
    const most = Math.max(Math.hypot(xyz[a] - xyz[b], xyz[a + 2] - xyz[b + 2]), Math.hypot(xyz[a] - xyz[c], xyz[a + 2] - xyz[c + 2]), Math.hypot(xyz[c] - xyz[b], xyz[c + 2] - xyz[b + 2]))
    const k = Math.max(1, Math.ceil(most / step / .7))
    for (let i = 0; i <= k; i++) for (let j = 0; i + j <= k; j++) {
      const u = i / k, v = j / k
      put(xyz[a] + u * (xyz[b] - xyz[a]) + v * (xyz[c] - xyz[a]), xyz[a + 2] + u * (xyz[b + 2] - xyz[a + 2]) + v * (xyz[c + 2] - xyz[a + 2]), what)
    }
  }
}
const walk = (dir, f) => fs.readdirSync(root + 'public/' + dir, { withFileTypes: true }).forEach(e => e.isDirectory() ? walk(dir + '/' + e.name, f) : f(dir + '/' + e.name))
walk('outer/tiles/near', p => { const b = open(p).raw, d = decodeTile(own(b)); faces(d.position, d.index, d.index.length, 1) })
for (const ring of outlineRings(json.decode(open('outer/index.json').raw))) for (let k = 0; k < ring.length; k++) {
  const [a, b] = [ring[k], ring[(k + 1) % ring.length]], l = Math.hypot(a[0] - b[0], a[1] - b[1]) / step * 2
  for (let i = 0; i <= l; i++) put(a[0] + (b[0] - a[0]) * i / l, a[1] + (b[1] - a[1]) * i / l, 1)
}
let bad = 0
walk('outer/ground/near', p => {
  const g = decode(own(open(p).raw), 0); let r
  do r = g.next(); while (!r.done)
  const d = r.value; if (!d) { bad++; return }
  const P = d.position ?? d.geometry?.attributes?.position?.array, I = d.index?.array ?? d.index
  if (!P || !I) { if (!bad++) console.log(p, Object.keys(d)); return }
  faces(P, I, I.length, 2)
})
for (const p of ['outer/props/rows.bin', 'outer/woods/rows.bin', 'shore/things/rows.bin']) {
  try { const r = decodeRows(own(open(p).raw)); for (let i = 0; i < r.n; i++) put(r.x[i], r.z[i], p.startsWith('shore') ? 8 : 4); console.log(p, r.n) } catch (e) { console.log(p, String(e)) }
}
fs.writeFileSync(out, map)
console.log(count, 'files not read', bad)
