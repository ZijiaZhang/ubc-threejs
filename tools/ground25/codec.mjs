// Read and write every placed or height-bearing file of the campus without
// losing a bit. Decoding and encoding are the project's own codecs where the
// project has an encoder. The rest mirrors its decoders.
//
//   import { open, save, ground, tile } from './codec.mjs'
//   const file = open('ground/cells/SEC_005_013.3.bin'), cell = ground.decode(file.raw)
//   cell.xyz[1] += .1
//   save(file, ground.encode(cell))
//
// save() returns the original bytes when nothing changed, so that untouched
// files stay identical on disk. test.mjs checks the round trip.
import fs from 'node:fs'
import { gunzipSync, gzipSync } from 'node:zlib'
import { registerHooks } from 'node:module'
import { fileURLToPath } from 'node:url'

export const root = fileURLToPath(new URL('../../', import.meta.url)).replaceAll('\\', '/')
globalThis.self ??= globalThis
globalThis.matchMedia ??= () => ({ matches: false, addEventListener() {} })
registerHooks({ load(url, context, next) {
  return url.endsWith('.json')
    ? { format: 'module', shortCircuit: true, source: 'export default ' + fs.readFileSync(fileURLToPath(url), 'utf8') }
    : next(url, context)
} })
const { encodeTerrain, decodeTerrain } = await import('../../src/terrain-codec.js')
const { restoreTile } = await import('../../src/tile-codec.js')
const { laidIndex } = await import('../../src/open-ground.js')

const own = b => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)
export const same = (a, b) => Buffer.from(a.buffer ?? a, a.byteOffset ?? 0, a.byteLength)
  .equals(Buffer.from(b.buffer ?? b, b.byteOffset ?? 0, b.byteLength))

// ---- Files. `path` is relative to public/ (or absolute for src/ files).
// raw is the payload after gzip, zipped tells whether there was any.
export function open(path, base = root + 'public/') {
  const file = /^(\/|[A-Za-z]:)/.test(path) ? path : base + path
  const bytes = fs.readFileSync(file)
  const zipped = bytes[0] === 31 && bytes[1] === 139
  return { path, file, bytes, zipped, raw: zipped ? gunzipSync(bytes) : bytes }
}
export const exists = (path, base = root + 'public/') => fs.existsSync(base + path)

// Compression level per kind of file: the one that reproduces the published
// file where there is one (see test.mjs), else 9.
export const levels = [
  [/^ground\/cells\/SEC_/, 8], [/^ground\/cells\//, 9], [/^props\//, 7], [/^buildings\/horizon\//, 9], [/^buildings\//, 7],
  [/^trees\/cells\//, 9], [/^beds\//, 9],
]
export function pack(raw, path, like) {
  const buffer = Buffer.from(raw.buffer ?? raw, raw.byteOffset ?? 0, raw.byteLength)
  if (like && like.raw.equals(buffer)) return like.bytes
  if (like && !like.zipped) return buffer
  return gzipSync(buffer, { level: levels.find(([r]) => r.test(path))?.[1] ?? 9 })
}
// Writes only a changed payload. Returns the number of bytes on disk, which
// the caller has to copy into the index file of that kind.
export function save(file, raw, target = file.file) {
  const bytes = pack(raw, file.path, file)
  if (bytes !== file.bytes || target !== file.file) fs.writeFileSync(target, bytes)
  return bytes.length
}

// ---- Ground cells: {xyz Float32 3n, ns Int8 3n, finish Uint8 2n (kind, verge),
// index, paint (count of last indices that are road paint), sources}
export const ground = {
  decode: raw => decodeTerrain(raw),
  encode: cell => encodeTerrain(cell),
}

// ---- public/ground/cells/lawn-edge.bin: Map cell name -> Uint8Array (a code
// per corner, then 8-byte patches). Same order as the file.
export const lawnEdge = {
  decode(raw) {
    const cells = new Map(), pad = x => String(x).padStart(3, '0')
    for (let i = 0; i < raw.length;) {
      const n = raw.readUInt32LE(i + 4)
      cells.set('SEC_' + pad(raw[i]) + '_' + pad(raw[i + 1]) + '.' + raw.readUInt16LE(i + 2), new Uint8Array(raw.subarray(i + 8, i + 8 + n)))
      i += 8 + n
    }
    return cells
  },
  encode(cells) {
    return Buffer.concat([...cells].flatMap(([name, bytes]) => {
      const [, col, row, tile] = name.match(/^SEC_(\d+)_(\d+)\.(\d+)$/).map(Number)
      const head = Buffer.alloc(8)
      head[0] = col; head[1] = row; head.writeUInt16LE(tile, 2); head.writeUInt32LE(bytes.length, 4)
      return [head, bytes]
    }))
  },
}

// ---- public/ground/cells/laid.bin, lawn and earth laid again beside new steps
// and walls: Map cell name -> {rows Uint32 [triangle of the file, its three
// corners, pieces + surface << 24], xyz Float32, nine for every piece}. The page
// lays them into the cell (src/open-ground.js).
export const laid = {
  decode: raw => laidIndex(own(raw)),
  encode(cells) {
    return Buffer.concat([...cells].flatMap(([name, { rows, xyz }]) => {
      const [, col, row, tile] = name.match(/^SEC_(\d+)_(\d+)\.(\d+)$/).map(Number)
      const head = Buffer.alloc(12)
      head[0] = col; head[1] = row; head.writeUInt16LE(tile, 2); head.writeUInt32LE(rows.length / 5, 4); head.writeUInt32LE(xyz.length / 9, 8)
      return [head, Buffer.from(Uint32Array.from(rows).buffer), Buffer.from(Float32Array.from(xyz).buffer)]
    }))
  },
}

// ---- Stand-in ground, ground/cells/base.bin and shore/ground/base.bin.
// corners and centres are heights in 5 mm steps on a grid of w x h points
// every 8 m from (x0,z0); a centre lies 4 m further in x and z. The page
// draws them .4 m lower. The last row and column of centres are unused.
export const standIn = {
  decode(raw) {
    const [left, top, nx, nz] = raw, w = nx * 32 + 1, h = nz * 32 + 1, size = w * h
    const corners = new Int16Array(size), centres = new Int16Array(size)
    const get = (p, k) => { const c = raw[p + k] | raw[p + size + k] << 8; return (c >>> 1) ^ -(c & 1) }
    for (let k = 0; k < size; k++)
      corners[k] = get(4, k) + (corners[k - 1] || 0) + (corners[k - w] || 0) - (corners[k - w - 1] || 0)
    for (let k = 0; k < size; k++) centres[k] = get(4 + 2 * size, k) + mean(corners, k, w)
    return { left, top, nx, nz, w, h, size, x0: (left - 5) * 256, z0: (12 - top) * 256, step: 8, unit: .005,
      corners, centres, kinds: new Uint8Array(raw.subarray(4 + 4 * size)) }
  },
  encode({ left, top, nx, nz, w, size, corners, centres, kinds }) {
    const raw = Buffer.alloc(4 + 8 * size)
    raw.set([left, top, nx, nz])
    const put = (p, k, v) => { const d = v << 16 >> 16, c = d << 1 ^ d >> 31; raw[p + k] = c; raw[p + size + k] = c >>> 8 }
    for (let k = 0; k < size; k++) {
      put(4, k, corners[k] - (corners[k - 1] || 0) - (corners[k - w] || 0) + (corners[k - w - 1] || 0))
      put(4 + 2 * size, k, centres[k] - mean(corners, k, w))
    }
    raw.set(kinds, 4 + 4 * size)
    return raw
  },
}
// Written like cornerMean in src/terrain-fallback.js, NaN past the end included
function mean(q, k, w) { return Math.round((q[k] + q[k + 1] + q[k + w] + q[k + w + 1]) / 4) }

// ---- Props, building shells and the slices of the horizon blocks:
// {n, m, xyz Float32 3n, rgba Uint8 4n, ns Int8 3n, index}. All are views on
// data, so writing into them changes what encode() packs. xyz must hold
// multiples of 1/8192 m: snap() rounds, keeping signed zeros of untouched ones.
export const tile = {
  decode(raw) {
    const data = restoreTile(own(raw)), [n, m] = new Uint32Array(data, 0, 2)
    return { data, n, m, xyz: new Float32Array(data, 8, 3 * n), rgba: new Uint8Array(data, 8 + 12 * n, 4 * n),
      ns: new Int8Array(data, 8 + 16 * n, 3 * n), index: new (n < 65536 ? Uint16Array : Uint32Array)(data, 8 + 19 * n + n % 4, m) }
  },
  // The packing half of tools/prop-codec.mjs, without gzip
  encode({ data, n, m, xyz, index }) {
    const bytes = Buffer.from(data.slice(0)), at = 8 + 19 * n + n % 4
    for (let a = 0; a < 3; a++) for (let i = 0, prev = 0, p = 8 + 4 * n * a; i < n; i++, p++) {
      const f = xyz[3 * i + a], v = f * 8192 - (f < 0 || Object.is(f, -0) ? 1 : 0)
      if (!Number.isInteger(v)) throw new Error('Corner off the 1/8192 m grid: ' + f)
      const d = v - prev | 0, z = d << 1 ^ d >> 31
      bytes[p] = z; bytes[p + n] = z >>> 8; bytes[p + 2 * n] = z >>> 16; bytes[p + 3 * n] = z >>> 24
      prev = v
    }
    for (let i = 0, prev = 0, wide = n >= 65536; i < m; i++) {
      const d = wide ? index[i] - prev | 0 : (index[i] - prev) << 16 >> 16, z = d << 1 ^ d >> 31
      bytes[at + i] = z; bytes[at + m + i] = z >>> 8
      if (wide) { bytes[at + 2 * m + i] = z >>> 16; bytes[at + 3 * m + i] = z >>> 24 }
      prev = index[i]
    }
    return bytes
  },
}
export const snap = y => Math.round(y * 8192) / 8192

// ---- Plants, trees/cells/*.bin except model-*: {n, id Uint32 (already summed),
// species Uint8, xyz Float32 3n absolute, axes Int16 9n in 1/2048}
export const plants = {
  decode(raw) {
    const n = raw.length / 35, id = new Uint32Array(n), species = new Uint8Array(raw.subarray(4 * n, 5 * n))
    if (!Number.isInteger(n)) throw new Error('Not a file of plant rows')
    const xyz = new Uint8Array(12 * n), axes = new Uint8Array(18 * n)
    for (let i = 0, sum = 0; i < n; i++) {
      id[i] = sum = sum + (raw[i] | raw[n + i] << 8 | raw[2 * n + i] << 16 | raw[3 * n + i] << 24) >>> 0
      for (let b = 0; b < 12; b++) xyz[12 * i + b] = raw[(5 + b) * n + i]
      for (let b = 0; b < 18; b++) axes[18 * i + b] = raw[(17 + b) * n + i]
    }
    return { n, id, species, xyz: new Float32Array(xyz.buffer), axes: new Int16Array(axes.buffer) }
  },
  encode({ n, id, species, xyz, axes }) {
    const raw = Buffer.alloc(35 * n), p = new Uint8Array(xyz.buffer, xyz.byteOffset, 12 * n), a = new Uint8Array(axes.buffer, axes.byteOffset, 18 * n)
    for (let i = 0, prev = 0; i < n; i++) {
      for (let b = 0; b < 4; b++) raw[b * n + i] = id[i] - prev >>> 8 * b
      prev = id[i]
      raw[4 * n + i] = species[i]
      for (let b = 0; b < 12; b++) raw[(5 + b) * n + i] = p[12 * i + b]
      for (let b = 0; b < 18; b++) raw[(17 + b) * n + i] = a[18 * i + b]
    }
    return raw
  },
}

// ---- Garden beds, beds/c<x0>_<z0>.bin: rows of 8 u16. x and z are offsets in
// the 64 m cell in 1/1024 m, y is absolute in 1/512 m.
export const beds = {
  decode: raw => ({ rows: new Uint16Array(own(raw)) }),
  encode: ({ rows }) => Buffer.from(rows.buffer, rows.byteOffset, rows.byteLength),
  place: (rows, i, x0, z0) => [x0 + (rows[8 * i + 1] + .5) / 1024, rows[8 * i + 2] / 512, z0 + (rows[8 * i + 3] + .5) / 1024],
}

// ---- ground/covered.bin: blocks [{i, j, base, cells Uint8Array(1024)}] of
// 32 x 32 cells of .2 m; a cell v > 0 is a floor at base + .1 * (v - 1).
export const covered = {
  decode(raw) {
    const n = raw.readUInt32LE(0), at = 4 + 12 * n
    return Array.from({ length: n }, (_, b) => ({ i: raw.readFloatLE(4 + 12 * b), j: raw.readFloatLE(8 + 12 * b),
      base: raw.readFloatLE(12 + 12 * b), cells: new Uint8Array(raw.subarray(at + 1024 * b, at + 1024 * (b + 1))) }))
  },
  encode(blocks) {
    const n = blocks.length, raw = Buffer.alloc(4 + 12 * n + 1024 * n)
    raw.writeUInt32LE(n)
    blocks.forEach(({ i, j, base, cells }, b) => {
      raw.writeFloatLE(i, 4 + 12 * b); raw.writeFloatLE(j, 8 + 12 * b); raw.writeFloatLE(base, 12 + 12 * b)
      raw.set(cells, 4 + 12 * n + 1024 * b)
    })
    return raw
  },
}
// ---- ground/barriers.bin: blocks [{i, j, base, cells [[cell 0..63, open, level]]}]
// of 8 x 8 cells of .2 m; a level stands at .1 * (base + level). open 0 = shut.
export const barriers = {
  decode(raw) {
    const n = raw.readUInt32LE(0), total = raw.readUInt32LE(4), at = 8 + 8 * n, blocks = []
    for (let b = 0, e = 0; b < n; b++) {
      const [i, j, base, count] = [0, 1, 2, 3].map(k => raw.readInt16LE(8 + 2 * (k * n + b))), cells = []
      for (const end = e + count; e < end; e++) cells.push([raw[at + e] & 63, raw[at + e] >> 6 & 1, (raw[at + e] >> 7 << 8) + raw[at + total + e]])
      blocks.push({ i, j, base, cells })
    }
    if (raw.length !== at + 2 * total) throw new Error('Unexpected length of barriers.bin')
    return blocks
  },
  encode(blocks) {
    const n = blocks.length, total = blocks.reduce((s, b) => s + b.cells.length, 0), at = 8 + 8 * n, raw = Buffer.alloc(at + 2 * total)
    raw.writeUInt32LE(n); raw.writeUInt32LE(total, 4)
    let e = 0
    blocks.forEach(({ i, j, base, cells }, b) => {
      [i, j, base, cells.length].forEach((v, k) => raw.writeInt16LE(v, 8 + 2 * (k * n + b)))
      for (const [cell, open, level] of cells) { raw[at + e] = cell | open << 6 | level >> 8 << 7; raw[at + total + e++] = level }
    })
    return raw
  },
}

// ---- finishes/lamp-depth.bin: 128 x 128 bytes per lamp in the order of
// street-lamps.json. Distances from the lamp, so a lamp that moves together
// with what stands around it keeps its bytes.
export const lampDepth = {
  decode: raw => Array.from({ length: raw.length / 16384 }, (_, i) => new Uint8Array(raw.subarray(16384 * i, 16384 * (i + 1)))),
  encode: maps => Buffer.concat(maps),
}

// ---- JSON. The files come from Python and from Node, which print some
// numbers differently (1.0, 1e-05). edit() replaces single numbers in the
// text, so all others keep their spelling: change(path, value) returns the
// new number or undefined to keep the old text.
export const json = {
  decode: raw => JSON.parse(raw.toString('utf8')),
  edit(raw, change) {
    const text = raw.toString('utf8'), out = [], at = []
    let i = 0, last = 0
    const space = () => { while (' \n\r\t'.includes(text[i])) i++ }
    const string = () => { const s = i++; while (text[i] !== '"') i += text[i] === '\\' ? 2 : 1; return JSON.parse(text.slice(s, ++i)) }
    const value = () => {
      space()
      const c = text[i]
      if (c === '{' || c === '[') {
        const end = c === '{' ? '}' : ']'
        i++; space()
        for (let k = 0; text[i] !== end; k++) {
          if (c === '{') { space(); k = string(); space(); i++ }
          at.push(k); value(); at.pop(); space()
          if (text[i] === ',') { i++; space() }
          if (c === '{') k = 0
        }
        i++
      } else if (c === '"') string()
      else {
        const s = i
        while (i < text.length && !',]} \n\r\t'.includes(text[i])) i++
        const old = JSON.parse(text.slice(s, i))
        const now = typeof old === 'number' ? change(at, old) : undefined
        if (now !== undefined && now !== old) { out.push(text.slice(last, s), String(now)); last = i }
      }
    }
    value()
    return Buffer.from(out.join('') + text.slice(last), 'utf8')
  },
}
