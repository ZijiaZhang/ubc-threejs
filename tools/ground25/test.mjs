// node tools/ground25/test.mjs [part] [of]     round trip of every file of the area
//   payload   decode and encode give the bytes after gzip back
//   file      packing them again gives the file back, with the level found
// Writes nothing. The report goes to stdout, or as JSON to the path in OUT.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import { gzipSync } from 'node:zlib'
import * as c from './codec.mjs'
import { files, shared, AREA } from './area.mjs'

const part = +(process.argv[2] ?? 0), of = +(process.argv[3] ?? 1)
const list = files(AREA), report = {}
const codec = path => path.endsWith('lawn-edge.bin') ? c.lawnEdge : path.endsWith('laid.bin') ? c.laid : path.endsWith('base.bin') ? c.standIn : path.endsWith('covered.bin') ? c.covered
  : path.endsWith('barriers.bin') ? c.barriers : path.endsWith('lamp-depth.bin') ? c.lampDepth : { decode: b => b, encode: b => c.json.edit(b, () => undefined) }
const jobs = [
  ...list.ground.map(f => ['ground cells', f, c.ground]), ...list.props.map(f => ['props tier ' + f.tier, f, c.tile]),
  ...list.buildings.map(f => ['building shells', f, c.tile]), ...list.horizon.map(f => ['horizon blocks', f, null]),
  ...list.plants.map(f => ['plant rows', f, c.plants]), ...list.beds.map(f => ['bed rows', f, c.beds]),
  ...list.rooms.map(f => ['room index', f, codec('')]), ...shared.map(path => ['shared: ' + path, { path }, codec(path)]),
  // only a site with new steps and walls has laid ground
  ...['ground/cells/laid.bin'].filter(path => c.exists(path)).map(path => ['shared: ' + path, { path }, codec(path)]),
]
jobs.forEach(([kind, { path, all }, k], i) => {
  if (i % of !== part) return
  const f = c.open(path)
  let out
  if (k) out = k.encode(k.decode(f.raw))
  else {
    // A horizon block is several shells one after another
    out = Buffer.from(f.raw)
    let end = 0
    for (const q of all.toSorted((a, b) => a.start - b.start)) {
      assert.equal(q.start, end); end = q.end
      c.tile.encode(c.tile.decode(f.raw.subarray(q.start, q.end))).copy(out, q.start)
    }
    assert.equal(end, f.raw.length)
  }
  const r = report[kind] ??= { files: 0, bytes: 0, payload: 0, file: 0, levels: {}, bad: [] }
  r.files++; r.bytes += f.bytes.length
  if (f.raw.equals(Buffer.from(out.buffer ?? out, out.byteOffset, out.byteLength))) r.payload++; else r.bad.push(path)
  assert(c.pack(out, path, f).equals(f.bytes), path)
  const level = !f.zipped ? 'plain' : [8, 7, 9, 6, 5, 3].find(level => gzipSync(f.raw, { level }).equals(f.bytes)) ?? 'other writer, header ' + f.bytes.subarray(8, 10).toString('hex')
  r.levels[level] = (r.levels[level] ?? 0) + 1
  if (level === 'plain' || typeof level === 'number') r.file++
})
if (process.env.OUT) fs.writeFileSync(process.env.OUT, JSON.stringify(report))
else console.table(Object.fromEntries(Object.entries(report).map(([k, r]) => [k, { ...r, levels: JSON.stringify(r.levels), bad: r.bad.length }])))
