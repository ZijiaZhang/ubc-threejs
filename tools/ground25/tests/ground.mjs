// The ground as the page draws it: heights typed for Sedgewick, lawns lowered at
// walks, openings under buildings, lawn and earth laid again beside new steps, by
// the page's own modules (the last only if the sources know it).
//   node ground.mjs <before|run folder> <out> "[x0,z0,x1,z1]"
// writes <out>.v (three corners of every triangle, f32), <out>.n (their normals,
// i8), .k (surface kind), .p (1: road paint), .c (cell, u16), .s (number of the face
// in its file, u32) and <out>.json.
import fs from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { registerHooks } from 'node:module'
import { layered, state } from './site.mjs'

const [name, out, box] = process.argv.slice(2), [l, t, r, b] = JSON.parse(box)
const { code, src, layers } = state(name === 'before' ? name : 'after', name), data = layered(layers)
registerHooks({ load(url, context, next) {
  if (!url.startsWith('file:')) return next(url, context)
  let file = fileURLToPath(url).replaceAll('\\', '/')
  const own = src && src + file.slice(code.length + 4)
  if (own && file.startsWith(code + '/src/') && fs.existsSync(own)) file = own
  else if (!file.endsWith('.json')) return next(url, context)
  const text = fs.readFileSync(file, 'utf8')
  return { format: 'module', shortCircuit: true, source: file.endsWith('.json') ? 'export default ' + text : text }
} })
globalThis.self ??= globalThis
const get = f => import(pathToFileURL(code + '/src/' + f))
const { decodeTerrain } = await get('terrain-codec.js'), { gradeSedgewick, touchesSedgewick } = await get('sedgewick-grade.js')
const { edgeIndex, shapeLawn } = await get('lawn-edge.js'), { openGround, laidIndex } = await get('open-ground.js')
const read = p => {
  const f = data.find(p)
  data.check()
  const b = fs.readFileSync(f), raw = b[0] === 31 && b[1] === 139 ? gunzipSync(b) : b
  return raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length)
}
const edges = edgeIndex(read('ground/cells/lawn-edge.bin')), rows = JSON.parse(Buffer.from(read('ground/cells/index.json')))
const laid = laidIndex && data.roots.some(r => fs.existsSync(r + 'ground/cells/laid.bin')) ? laidIndex(read('ground/cells/laid.bin')) : new Map()
const V = [], N = [], K = [], P = [], C = [], F = [], names = []
for (const [sector, tiles] of rows) tiles.forEach(([x0, z0, x1, z1], i) => {
  if (x1 < l || x0 > r || z1 < t || z0 > b) return
  const cell = sector + '.' + i, d = decodeTerrain(read('ground/cells/' + cell + '.bin'))
  if (touchesSedgewick({ x0, z0, x1, z1 })) gradeSedgewick(d, cell)
  shapeLawn(d, edges.get(cell))
  openGround(d, cell, undefined, laid.get(cell))
  const m = d.index.length / 3, paint = (d.index.length - d.paint) / 3, v = new Float32Array(9 * m), n = new Int8Array(9 * m), k = new Uint8Array(m), p = new Uint8Array(m)
  for (let j = 0; j < 3 * m; j++) for (let a = 0; a < 3; a++) { v[3 * j + a] = d.xyz[3 * d.index[j] + a]; n[3 * j + a] = d.ns[3 * d.index[j] + a] }
  for (let j = 0; j < m; j++) { k[j] = d.finish[2 * d.index[3 * j]]; p[j] = j >= paint ? 1 : 0 }
  V.push(v); N.push(n); K.push(k); P.push(p); C.push(new Uint16Array(m).fill(names.length)); F.push(d.sources ? Uint32Array.from(d.sources) : Uint32Array.from({ length: m }, (_, j) => j)); names.push(cell)
})
const write = (end, parts) => fs.writeFileSync(out + end, Buffer.concat(parts.map(a => Buffer.from(a.buffer))))
write('.v', V); write('.n', N); write('.k', K); write('.p', P); write('.c', C); write('.s', F)
fs.writeFileSync(out + '.json', JSON.stringify({ names, used: data.asked.map(q => q.size) }))
