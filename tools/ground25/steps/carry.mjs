// What changes on the finished site when one thing is taken away or built in another way:
//   node tools/ground25/steps/carry.mjs <with> <without> <site[;site]> <overlay> x0,z0,x1,z1
// <with> and <without> are two OUT folders of area.sh for the same area, on the same ground: with the thing as it is on
// the site, and as it shall be. Their difference inside the box is laid into the files of the site (public folders, of
// several the first one that has a file counts; they are only read), the overlay gets the changed files. Everything
// that came later, such as the small things, stays. It stops when the site is no longer as <with> says, or when ground
// or lawn outside the box would change; files of objects whose box lies outside, or of the time before the steps, are
// named and left alone.
import fs from 'node:fs'
import path from 'node:path'
import { open, exists, ground, laid, pack } from '../codec.mjs'
const [A, B, live, over, box] = process.argv.slice(2), [x0, z0, x1, z1] = box.split(',').map(Number)
const stop = t => { throw new Error(t) }
const a = A + '/built/', b = B + '/built/', run = B + '/run/public/', sites = live.split(';').map(s => s + '/')
const on = p => sites.find(s => fs.existsSync(s + p)) ?? stop('not on the site: ' + p), other = p => open(p, exists(p, b) ? b : run)
const inside = (x, z) => x >= x0 && x <= x1 && z >= z0 && z <= z1, out = {}, skipped = []
const put = (p, d) => { fs.mkdirSync(path.dirname(over + '/' + p), { recursive: true }); fs.writeFileSync(over + '/' + p, d); out[p] = d.length }
const list = d => fs.readdirSync(d, { recursive: true }).map(f => f.replaceAll('\\', '/')).filter(f => fs.statSync(d + f).isFile())
const json = (p, d) => JSON.parse(fs.readFileSync(d + p))
// the pieces of one cell of laid.bin, each as text: its row | its corners
const pieces = m => { const g = []; for (let i = 0, at = 0; i < m.rows.length; i += 5) { const n = m.rows[i + 4] & 0xffffff; g.push(m.rows.slice(i, i + 5).join() + '|' + m.xyz.slice(9 * at, 9 * (at += n)).join()) } return g }
const numbers = t => t ? t.split(',').map(Number) : []
for (const p of new Set([...list(a), ...list(b)])) {
  if (!p.endsWith('.bin')) continue
  if (!exists(p, a)) stop('only in the second build: ' + p)
  const q = open(p, a), r = other(p), o = open(p, on(p))
  if (q.bytes.equals(r.bytes)) continue
  if (p === 'ground/cells/laid.bin') {
    const [Q, R, O] = [q, r, o].map(f => laid.decode(f.raw))
    let gone = 0, more = 0
    for (const [name, m] of Q) {
      const g = pieces(m), h = R.has(name) ? pieces(R.get(name)) : [], had = new Set(g), has = new Set(h), kill = new Set(g.filter(k => !has.has(k))), add = [...new Set(h.filter(k => !had.has(k)))]
      if (!kill.size && !add.length) continue
      const rows = [], xyz = [], take = k => { const [s, t] = k.split('|'), v = numbers(t); rows.push(...numbers(s)); for (const c of v) xyz.push(c); return v }
      for (const k of pieces(O.get(name))) if (kill.delete(k)) gone++; else take(k)
      for (const k of add) { const v = take(k); if (!inside(v[0], v[2])) stop('laid outside the box ' + name); more++ }
      if (kill.size) stop('laid ground of the site was changed since ' + name)
      rows.length ? O.set(name, { rows, xyz }) : O.delete(name)
    }
    console.log(p, 'pieces gone', gone, 'new', more); put(p, pack(laid.encode(O), p, o))
  } else if (p.startsWith('ground/')) {
    const [Q, R, O] = [q, r, o].map(f => ground.decode(f.raw)), n = Q.xyz.length; let k = 0
    if (n !== R.xyz.length || n !== O.xyz.length) stop('other corners ' + p)
    for (let i = 0; i < n; i += 3) {
      if (Q.xyz[i + 1] === R.xyz[i + 1] && [0, 1, 2].every(j => Q.ns[i + j] === R.ns[i + j])) continue
      if (!inside(Q.xyz[i], Q.xyz[i + 2])) stop('ground outside the box ' + p)
      if (O.xyz[i + 1] !== Q.xyz[i + 1]) stop('ground of the site was changed since ' + p)
      O.xyz[i + 1] = R.xyz[i + 1]; for (let j = 0; j < 3; j++) O.ns[i + j] = R.ns[i + j]; k++
    }
    console.log(p, 'corners', k); put(p, pack(ground.encode(O), p, o))
  } else if (p.startsWith('trees/')) {
    if (q.raw.length !== r.raw.length || q.raw.length !== o.raw.length) stop('other plants ' + p)
    const raw = Buffer.from(o.raw); let k = 0
    for (let i = 0; i < raw.length; i++) if (q.raw[i] !== r.raw[i]) { if (o.raw[i] !== q.raw[i]) stop('plants of the site were changed since ' + p); raw[i] = r.raw[i]; k++ }
    console.log(p, 'bytes', k); put(p, pack(raw, p, o))
  } else if (p.startsWith('props/')) {
    const t = json('props/index.json', a).find(t => `props/${t[0]}_${t[1]}_${t[2]}.bin` === p)
    if (t[3] > x1 || t[5] < x0 || t[4] > z1 || t[6] < z0 || !(t[1] >= 900 && t[1] < 950)) { skipped.push(p); continue }
    if (!o.bytes.equals(q.bytes)) stop('objects of the site were changed since ' + p)
    console.log(p, 'exchanged'); put(p, r.bytes)
  } else stop('what is ' + p)
}
// The lists of files. heights.json has one number for every piece of a file (props/cells/index.json), tiers 0 and 1 only
const mine = p => json(p, on(p)), parts = mine('props/cells/index.json'), at = (R, k) => R.slice(0, R.findIndex(k)).reduce((s, r) => s + (r[0] < 2 ? parts[r.slice(0, 3).join('_')]?.length ?? 1 : 0), 0)
const cells = mine('ground/cells/index.json'), rows = mine('props/index.json'), spans = mine('props/cells/heights.json'), rows2 = json('props/index.json', b), spans2 = json('props/cells/heights.json', b)
for (const p of Object.keys(out)) {
  const c = p.match(/ground\/cells\/(SEC_\d+_\d+)\.(\d+)\.bin/), m = p.match(/props\/(\d+_-?\d+_-?\d+)\.bin/)
  if (c) cells.find(r => r[0] === c[1])[1][+c[2]][4] = out[p]
  if (!m) continue
  const k = r => r.slice(0, 3).join('_') === m[1], n = rows2.find(k)
  rows[rows.findIndex(k)] = n
  if (n[0] < 2) spans[at(rows, k)] = spans2[at(rows2, k)]
}
for (const [p, v] of [['ground/cells/index.json', cells], ['props/index.json', rows], ['props/cells/heights.json', spans]]) { const t = JSON.stringify(v); if (t !== fs.readFileSync(on(p) + p, 'utf8')) put(p, Buffer.from(t)) }
console.log(Object.entries(out).map(([p, n]) => `${p} ${n}`).join('\n') + (skipped.length ? '\ndiffer, but were left alone: ' + skipped.join(' ') : ''))
