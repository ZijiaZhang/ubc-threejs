// What stands on the campus today, as triangles for the scripts beside this one.
//   node dump.mjs ground <out> [public folder]   the ground as the page shows it
//   node dump.mjs things <out> <places.json> [public folder]   level faces of objects and buildings near the places [[x,z,r],..]
// <out>.f32: nine numbers per triangle. ground: <out>.k kind. things: <out>.i32 file number, colour, finish tag; <out>.json file names
import fs from 'node:fs'
import { root, open, ground } from '../codec.mjs'
import { files } from '../area.mjs'
import { shape } from '../shape.mjs'
const [what, out, ...rest] = process.argv.slice(2), ALL = [-1300, -1600, 2400, 3400]
if (what === 'ground') {
  const from = (rest[0] ?? root + 'public').replace(/\/?$/, '/'), f = fs.openSync(out + '.f32', 'w'), g = fs.openSync(out + '.k', 'w')
  let n = 0
  for (const c of files(ALL).ground) {
    const cell = shape(c, ground.decode(open(c.path, from).raw)), m = (cell.index.length - cell.paint) / 3
    const v = new Float32Array(9 * m), k = new Uint8Array(m)
    let q = 0
    for (let t = 0; t < m; t++) {
      const kind = cell.finish[2 * cell.index[3 * t]]
      if (kind === 20) continue                          // upright kerb faces
      for (let j = 0; j < 3; j++) for (let a = 0; a < 3; a++) v[9 * q + 3 * j + a] = cell.xyz[3 * cell.index[3 * t + j] + a]
      k[q++] = kind
    }
    fs.writeSync(f, Buffer.from(v.buffer, 0, 36 * q)); fs.writeSync(g, Buffer.from(k.buffer, 0, q)); n += q
  }
  console.log(n, 'triangles')
} else {
  const { restoreTile } = await import('../../../src/tile-codec.js')
  const at = JSON.parse(fs.readFileSync(rest[0])), from = (rest[1] ?? root + 'public').replace(/\/?$/, '/')
  // places in squares of 16 m
  const near = new Map()
  for (const [x, z, r] of at) for (let i = Math.floor((x - r) / 16); i <= (x + r) / 16; i++) for (let j = Math.floor((z - r) / 16); j <= (z + r) / 16; j++) {
    const k = i + 4096 * j; if (!near.has(k)) near.set(k, []); near.get(k).push([x, z, r]) }
  const close = (x, z) => near.get(Math.floor(x / 16) + 4096 * Math.floor(z / 16))?.some(p => Math.abs(p[0] - x) < p[2] && Math.abs(p[1] - z) < p[2])
  const L = files(ALL), names = [], f = fs.openSync(out + '.f32', 'w'), g = fs.openSync(out + '.i32', 'w')
  let n = 0
  for (const [layer, list] of [['prop', L.props.filter(q => q.tier < 2)], ['building', L.buildings]]) for (const c of list) {
    if (!at.some(p => p[0] + p[2] > c.box[0] && p[0] - p[2] < c.box[2] && p[1] + p[2] > c.box[1] && p[1] - p[2] < c.box[3])) continue
    const raw = open(c.path, from).raw, d = restoreTile(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length)), [N, m] = new Uint32Array(d, 0, 2)
    const p = new Float32Array(d, 8, 3 * N), ink = new Uint8Array(d, 8 + 12 * N, 4 * N), idx = new (N < 65536 ? Uint16Array : Uint32Array)(d, 8 + 19 * N + N % 4, m)
    const o = c.origin ?? [0, 0, 0], id = names.push([layer, c.path, c.tier ?? -1]) - 1, F = new Float32Array(3 * m), I = new Int32Array(m)
    let q = 0
    for (let t = 0; t < m; t += 3) {
      const [a, b, e] = [0, 1, 2].map(j => 3 * idx[t + j]), x = (p[a] + p[b] + p[e]) / 3 + o[0], z = (p[a + 2] + p[b + 2] + p[e + 2]) / 3 + o[2]
      if (!close(x, z)) continue
      const u = [0, 1, 2].map(j => p[b + j] - p[a + j]), w = [0, 1, 2].map(j => p[e + j] - p[a + j])
      const ny = u[2] * w[0] - u[0] * w[2], nx = u[1] * w[2] - u[2] * w[1], nz = u[0] * w[1] - u[1] * w[0], l = Math.hypot(nx, ny, nz)
      if (l < 1e-5 || Math.abs(ny) < .7 * l) continue
      ;[a, b, e].forEach((v, j) => { for (let i = 0; i < 3; i++) F[9 * q + 3 * j + i] = p[v + i] + o[i] })
      const v = 4 * idx[t]; I[3 * q] = id; I[3 * q + 1] = ink[v] * 65536 + ink[v + 1] * 256 + ink[v + 2]; I[3 * q + 2] = ink[v + 3]; q++
    }
    fs.writeSync(f, Buffer.from(F.buffer, 0, 36 * q)); fs.writeSync(g, Buffer.from(I.buffer, 0, 12 * q)); n += q
  }
  fs.writeFileSync(out + '.json', JSON.stringify(names))
  console.log(names.length, 'files', n, 'triangles')
}
