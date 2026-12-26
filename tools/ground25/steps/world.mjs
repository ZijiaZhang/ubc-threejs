// The files of the site around new steps and walls.
//   node world.mjs out <public> <x0,z0,x1,z1> <work>    ground corners of the box for build.py
//   node world.mjs size <public> <work>                 packed bytes of the objects in new.json
//   node world.mjs in <public> <work> <overlay public>  writes the changed ground cells, the lawn
//       and earth laid into them, the new objects with their rows in the index files and the bed plants
// Public files are only read; everything written goes to the overlay folder.
import fs from 'node:fs'
import path from 'node:path'
import { gunzipSync, gzipSync } from 'node:zlib'
import { open, exists, ground, laid, pack } from '../codec.mjs'
import { files } from '../area.mjs'
import { encode } from '../../prop-codec.mjs'
const [what, from_, a, b] = process.argv.slice(2), from = from_.replace(/\/?$/, '/')
// small files come out of a shared buffer of node: only their own bytes
const bytes_ = p => { const q = fs.readFileSync(p); return q.buffer.slice(q.byteOffset, q.byteOffset + q.length) }
const buf = x => Buffer.from(x.buffer, x.byteOffset, x.byteLength)
// one object file: count, corners, colours with the kind in the last byte, normals, triangles
const tile = (t, f32, work) => {
  const p = f32(t.name + '.p.f32'), c = fs.readFileSync(work + '/' + t.name + '.c.u8'), m = fs.readFileSync(work + '/' + t.name + '.n.i8'), i = fs.readFileSync(work + '/' + t.name + '.i.u32')
  const n = p.length / 3, len = i.length / 4, wide = n >= 65536, at = 8 + 19 * n + n % 4, data = new ArrayBuffer(at + len * (wide ? 4 : 2))
  new Uint32Array(data, 0, 2).set([n, len]); new Float32Array(data, 8, 3 * n).set(p)
  new Uint8Array(data, 8 + 12 * n, 4 * n).set(c); new Uint8Array(data, 8 + 16 * n, 3 * n).set(m)
  new (wide ? Uint32Array : Uint16Array)(data, at, len).set(new Uint32Array(i.buffer.slice(i.byteOffset, i.byteOffset + i.length)))
  return data
}
const reader = work => p => { const q = fs.readFileSync(work + '/' + p); return new Float32Array(q.buffer.slice(q.byteOffset, q.byteOffset + q.length)) }
if (what === 'size') {
  const spec = JSON.parse(fs.readFileSync(a + '/new.json')), sum = {}
  for (const t of spec.tiles) {
    const k = t.name.split('_')[0], q = sum[k] ??= { files: 0, triangles: 0, bytes: 0 }
    t.bytes = encode(tile(t, reader(a), a)).length; q.files++; q.triangles += t.triangles; q.bytes += t.bytes
  }
  fs.writeFileSync(a + '/sizes.json', JSON.stringify(spec.tiles.map(t => [t.name, t.triangles, t.bytes])))
  console.log(JSON.stringify(sum))
} else if (what === 'out') {
  const list = files(a.split(',').map(Number)).ground, xyz = [], fin = [], idx = [], out = []
  let n = 0
  for (const f of list) {
    const c = ground.decode(open(f.path, from).raw), m = c.xyz.length / 3, k = c.index.length - (c.paint ?? 0)
    out.push({ path: f.path, first: n, corners: m, faces: k / 3 })
    xyz.push(buf(new Float32Array(c.xyz))); fin.push(buf(new Uint8Array(c.finish))); idx.push(buf(Uint32Array.from(c.index.subarray(0, k), i => i + n)))
    n += m
  }
  fs.mkdirSync(b, { recursive: true })
  fs.writeFileSync(b + '/xyz.f32', Buffer.concat(xyz)); fs.writeFileSync(b + '/finish.u8', Buffer.concat(fin)); fs.writeFileSync(b + '/index.u32', Buffer.concat(idx))
  fs.writeFileSync(b + '/files.json', JSON.stringify(out))
  console.log(out.length, 'cells', n, 'corners')
} else {
  const work = a, over = b.replace(/\/?$/, '/'), spec = JSON.parse(fs.readFileSync(work + '/new.json')), sizes = {}
  const put = (p, bytes) => { fs.mkdirSync(path.dirname(over + p), { recursive: true }); fs.writeFileSync(over + p, bytes); sizes[p] = bytes.length }
  const f32 = reader(work)
  // ground
  const y = f32('y.f32'), old = f32('xyz.f32'), ns = new Int8Array(bytes_(work + '/ns.i8'))
  const flat = new Uint8Array(fs.readFileSync(work + '/flat.u8'))
  // lawn and earth laid into the ground (lib.Sod): rows of [triangle in index.u32, surface], nine numbers each
  const sod = fs.existsSync(work + '/laid.u32') ? new Uint32Array(bytes_(work + '/laid.u32')) : [], turf = sod.length ? f32('laid.f32') : []
  const pieces = new Map(), all = sod.length ? new Uint32Array(bytes_(work + '/index.u32')) : []
  for (let i = 0; i < sod.length; i += 2) pieces.get(sod[i])?.push(i / 2) ?? pieces.set(sod[i], [i / 2])
  const lawns = exists('ground/cells/laid.bin', from) ? laid.decode(open('ground/cells/laid.bin', from).raw) : new Map()
  let cells = 0, face = 0
  for (const f of JSON.parse(fs.readFileSync(work + '/files.json'))) {
    const mine = [...pieces.keys()].filter(t => t >= face && t < face + f.faces).sort((a, b) => a - b), first = face
    face += f.faces
    if (mine.length) {
      // the areas built before keep theirs; a triangle is named as the page knows it, by its place in the file's order
      const name = f.path.match(/SEC_[\d_.]+(?=\.bin)/)[0], was = lawns.get(name), rows = [...was?.rows ?? []], xyz = [...was?.xyz ?? []]
      const sources = ground.decode(open(f.path, from).raw).sources
      for (const t of mine) for (const kind of new Set(pieces.get(t).map(k => sod[2 * k + 1]))) {
        const of = pieces.get(t).filter(k => sod[2 * k + 1] === kind)
        rows.push(sources ? sources[t - first] : t - first, ...[0, 1, 2].map(k => all[3 * t + k] - f.first), of.length + kind * 2 ** 24)
        for (const k of of) xyz.push(...turf.subarray(9 * k, 9 * k + 9))
      }
      lawns.set(name, { rows, xyz })
    }
    let hit = false
    for (let i = f.first; i < f.first + f.corners; i++) if (y[i] !== old[3 * i + 1]) { hit = true; break }
    if (!hit) continue
    const o = open(f.path, from), c = ground.decode(o.raw)
    for (let i = 0; i < f.corners; i++) {
      c.xyz[3 * i + 1] = y[f.first + i]
      if (flat[f.first + i]) for (let k = 0; k < 3; k++) c.ns[3 * i + k] = ns[3 * (f.first + i) + k]
    }
    const raw = ground.encode(c), back = ground.decode(raw)
    for (let i = 0; i < f.corners; i++) if (Math.abs(back.xyz[3 * i + 1] - c.xyz[3 * i + 1]) > .003) throw new Error('height lost in ' + f.path)
    put(f.path, pack(raw, f.path, o)); cells++
  }
  if (sod.length) put('ground/cells/laid.bin', pack(laid.encode(new Map([...lawns].sort(([a], [b]) => a < b ? -1 : 1))), 'ground/cells/laid.bin'))
  // new objects
  const rows = JSON.parse(fs.readFileSync(from + 'props/index.json')), spans = JSON.parse(fs.readFileSync(from + 'props/cells/heights.json'))
  for (const t of spec.tiles) {
    const data = tile(t, f32, work)
    const bytes = encode(data), [tier, u, v] = t.key
    if (rows.some(r => r[0] === tier && r[1] === u && r[2] === v)) {
      // MORE=1: a few new things on the finished site; their files get the next free numbers of the column
      if (!process.env.MORE) throw new Error('taken ' + t.key)
      t.key[2] = Math.max(...rows.filter(r => r[0] === tier && r[1] === u).map(r => r[2])) + 1
    }
    put(`props/${t.key.join('_')}.bin`, bytes)
    rows.push([...t.key, ...t.box, t.triangles, bytes.length])
    if (tier < 2) spans.push(Math.ceil(t.span))
  }
  if (process.env.MORE) fs.writeFileSync(work + '/new.json', JSON.stringify(spec))
  if (spec.tiles.length) { put('props/index.json', JSON.stringify(rows)); put('props/cells/heights.json', JSON.stringify(spans)) }
  // bed plants: rows of [model, x, y, z, turn, three sizes] in 64 m cells
  const beds = JSON.parse(fs.readFileSync(from + 'beds/index.json')), by = new Map()
  for (const q of spec.plants) {
    const x0 = Math.floor(q.x / 64) * 64, z0 = Math.floor(q.z / 64) * 64, name = `c${x0}_${z0}`
    if (!by.has(name)) by.set(name, { x0, z0, list: [] })
    by.get(name).list.push([q.model, Math.floor((q.x - x0) * 1024), Math.round(q.y * 512), Math.floor((q.z - z0) * 1024), Math.floor(q.turn * 65536), ...q.size.map(s => Math.round(s * 16384))])
    beds.models[q.model].count++
  }
  for (const [name, { x0, z0, list }] of by) {
    const p = `beds/${name}.bin`, there = beds.cells.some(c => c[0] === name)
    let was = Buffer.alloc(0)
    if (there) { const r = fs.readFileSync(from + p); was = r[0] === 31 ? gunzipSync(r) : r } else beds.cells.push([name, x0, z0])
    put(p, gzipSync(Buffer.concat([was, buf(Uint16Array.from(list.flat()))]), { level: 9 }))
  }
  if (by.size) put('beds/index.json', JSON.stringify(beds))
  fs.writeFileSync(work + '/sizes.json', JSON.stringify(sizes, null, 1))
  console.log(cells, 'ground cells;', sod.length / 2, 'pieces of lawn and earth in', lawns.size, 'cells;', spec.tiles.map(t => `props/${t.key.join('_')}.bin ${sizes[`props/${t.key.join('_')}.bin`]} bytes`).join(', '), '; plants', spec.plants.length)
}
