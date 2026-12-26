// node tools/ground25/inventory/roundtrip.mjs      second half of roundtrip.py
//   raised    files raised in Python, read with the decoders of the site: only y differs
//   shared    floors under roofs, barriers, lawn edges, lamp depth: decode and encode give the bytes back
//   json      edit() without a change gives the bytes back; with other heights only these numbers differ
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
import { fileURLToPath } from 'node:url'
import * as c from '../codec.mjs'

const here = path.dirname(fileURLToPath(import.meta.url))
const local = JSON.parse(fs.readFileSync(process.env.GROUND25_LOCAL ?? here + '/../local.json', 'utf8'))
const out = local.data + '/inventory/', start = out + 'w/start/', base = start + 'public/'
const at = p => p.startsWith('../') ? start + p.slice(3) : base + p
const report = {}
const add = (kind, n = 1) => report[kind] = (report[kind] ?? 0) + n

for (const name of fs.existsSync(out + 'w/raised') ? fs.readdirSync(out + 'w/raised') : []) {
  const [kind, ...rest] = name.split('~'), k = { ground: c.ground, props: c.tile, plants: c.plants }[kind]
  const a = k.decode(c.open(at(rest.join('/'))).raw), b = k.decode(fs.readFileSync(out + 'w/raised/' + name))
  for (const key of Object.keys(a)) if (key !== 'data' && key !== 'xyz') {
    if (ArrayBuffer.isView(a[key])) assert(c.same(a[key], b[key]), name + ' ' + key)
    else assert.deepEqual(a[key], b[key], name + ' ' + key)
  }
  assert.equal(a.xyz.length, b.xyz.length)
  for (let i = 0; i < a.xyz.length; i++)
    if (i % 3 !== 1) assert(Object.is(a.xyz[i], b.xyz[i]), name)
    else assert(Math.abs(a.xyz[i] - b.xyz[i]) < .3002, name)
  add(kind + ' files read by the site'); add(kind + ' corners', a.xyz.length / 3)
}

const files = JSON.parse(fs.readFileSync(out + 'files.json', 'utf8'))
const codec = p => p.endsWith('lawn-edge.bin') ? c.lawnEdge : p.endsWith('covered.bin') ? c.covered : p.endsWith('barriers.bin') ? c.barriers
  : p.endsWith('lamp-depth.bin') ? c.lampDepth : p.endsWith('base.bin') ? c.standIn : null
// Heights inside the JSON files that a run may write
const height = {
  'finishes/street-lamps.json': q => q.length === 2 && q[1] === 1, '../src/receivers.json': q => q.at(-1) === 1 && q.at(-3) === 'corners',
  'props/index.json': q => q.length === 2 && q[1] === 8, 'props/cells/index.json': q => q.at(-1) === 4, 'ground/cells/index.json': q => q.length === 4 && q[3] === 4,
}
for (const p of [...files.shared, ...files.rooms.map(f => f.path)]) {
  if (!fs.existsSync(at(p))) { add('light of the walls, not written: ' + p); continue }
  const f = c.open(at(p)), k = codec(p)
  if (k) { assert(c.same(Buffer.from(k.encode(k.decode(f.raw))), f.raw), p); add('binary: ' + p); continue }
  let old
  try { old = JSON.parse(f.raw.toString('utf8')) } catch { add('no JSON, not written: ' + p); continue }
  assert(c.json.edit(f.raw, () => undefined).equals(f.raw), p)
  const h = height[p]
  if (!h) { add('JSON the same without a change'); continue }
  let n = 0
  const now = JSON.parse(c.json.edit(f.raw, (q, v) => { if (h(q)) { n++; return v + 7 } }).toString('utf8')), q = []
  let seen = 0
  const walk = (a, b) => {
    if (a && typeof a === 'object') { assert.deepEqual(Object.keys(a), Object.keys(b)); for (const i of Object.keys(a)) { q.push(Array.isArray(a) ? +i : i); walk(a[i], b[i]); q.pop() } }
    else if (typeof a === 'number' && h(q)) { seen++; assert(Math.abs(b - a - 7) < 1e-9) } else assert.equal(a, b)
  }
  walk(old, now)
  assert.equal(seen, n); assert(n > 0)
  add('JSON ' + p + ': numbers changed alone', n)
}
console.log(report)
const file = out + 'roundtrip.json', r = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {}
r.site = report
fs.writeFileSync(file, JSON.stringify(r, null, 1))
