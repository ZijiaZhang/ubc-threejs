// Lays lawn at its old height where the ground beside new steps went down and the pieces of flights.py and walls.py end:
//   node tools/ground25/steps/lawn.mjs <site[;site]> <overlay>
// lawns.json: corners = [x, z, height] that the ground had there before, all of them corners of its triangles; at = the
// edge up to which the lawn is missing and the line on its other side, both with the same number of points, [x, z].
// Every triangle of lawn with such a corner that has no pieces yet gets them between the two lines, in the plane its
// corners had. The site (public folders, of several the first one that has a file counts) is only read; the overlay
// gets ground/cells/laid.bin. A second run on the result changes nothing.
import fs from 'node:fs'
import path from 'node:path'
import { open, ground, laid, pack } from '../codec.mjs'
const [live, over] = process.argv.slice(2), sites = live.split(';').map(s => s.replace(/\/?$/, '/')), LAID = 'ground/cells/laid.bin', LAWN = 5
const on = p => open(p, sites.find(s => fs.existsSync(s + p)) ?? sites[0])
// what of the convex outline p lies in the convex outline q, both [x, z]
const cut = (p, q) => {
  const turn = Math.sign(q.reduce((s, a, i) => { const b = q[(i + 1) % q.length]; return s + a[0] * b[1] - b[0] * a[1] }, 0))
  q.forEach((a, i) => {
    const b = q[(i + 1) % q.length], d = p.map(c => turn * ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])))
    p = p.flatMap((c, k) => { const n = (k + 1) % p.length, t = d[k] / (d[k] - d[n]); return [...d[k] >= 0 ? [c] : [], ...d[k] * d[n] < 0 ? [[0, 1].map(j => c[j] + t * (p[n][j] - c[j]))] : []] })
  })
  return p
}
const area = p => Math.abs(p.reduce((s, a, i) => { const b = p[(i + 1) % p.length]; return s + a[0] * b[1] - b[0] * a[1] }, 0)) / 2
const file = on(LAID), lawns = laid.decode(file.raw), cells = JSON.parse(on('ground/cells/index.json').raw)
for (const l of JSON.parse(fs.readFileSync(new URL('lawns.json', import.meta.url)))) {
  const quads = l.at[0].slice(1).map((b, i) => [l.at[0][i], b, l.at[1][i + 1], l.at[1][i]]), xz = l.at.flat(), X = xz.map(p => p[0]), Z = xz.map(p => p[1]), seen = new Set()
  let m2 = 0, n = 0
  for (const [name, tiles] of cells) tiles.forEach(([x0, z0, x1, z1], k) => {
    if (x0 > Math.max(...X) || x1 < Math.min(...X) || z0 > Math.max(...Z) || z1 < Math.min(...Z)) return
    const key = name + '.' + k, { xyz, index, finish, sources } = ground.decode(on('ground/cells/' + key + '.bin').raw), was = lawns.get(key), rows = [...was?.rows ?? []], turf = [...was?.xyz ?? []], had = new Set(rows.filter((_, i) => i % 5 === 0))
    for (let t = 0; t < index.length; t += 3) {
      const ids = [...index.subarray(t, t + 3)], p = ids.map(i => [...xyz.subarray(3 * i, 3 * i + 3)]), old = p.map(c => l.corners.find(q => Math.hypot(q[0] - c[0], q[1] - c[2]) < .01))
      old.forEach(q => q && seen.add(q))
      const id = sources ? sources[t / 3] : t / 3
      if (!old.some(Boolean) || finish[2 * ids[0]] !== LAWN || had.has(id)) continue
      const [a, b, c] = p, y = p.map((q, i) => old[i]?.[2] ?? q[1]), det = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
      if (Math.abs(det) < 1e-6) continue
      const at = ([x, z]) => { const v = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / det, w = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / det; return [x, y[0] + v * (y[1] - y[0]) + w * (y[2] - y[0]), z] }
      const mine = []
      for (const q of quads) {
        const r = cut(p.map(q => [q[0], q[2]]), q)
        if (r.length < 3 || area(r) < 1e-3) continue
        m2 += area(r)
        for (let i = 1; i + 1 < r.length; i++) mine.push([r[0], r[i], r[i + 1]].map(at))
      }
      if (!mine.length) continue
      rows.push(id, ...ids, mine.length + 255 * 2 ** 24), n += mine.length
      for (const f of mine) {                               // seen from above
        const [u, v, w] = f, up = (v[2] - u[2]) * (w[0] - u[0]) - (v[0] - u[0]) * (w[2] - u[2]) > 0
        turf.push(...(up ? f : [u, w, v]).flat())
      }
    }
    if (rows.length > (was?.rows.length ?? 0)) lawns.set(key, { rows, xyz: turf })
  })
  if (seen.size !== l.corners.length) throw new Error('no such corner of the ground: ' + l.name)
  console.log(l.name + ':', n, 'pieces,', m2.toFixed(1), 'm2')
}
const bytes = pack(laid.encode(new Map([...lawns].sort(([a], [b]) => a < b ? -1 : 1))), LAID, file)
if (bytes !== file.bytes) { fs.mkdirSync(path.dirname(over + '/' + LAID), { recursive: true }); fs.writeFileSync(over + '/' + LAID, bytes) }
console.log(LAID, file.bytes.length, '->', bytes.length)
