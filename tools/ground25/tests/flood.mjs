// Every place a visitor can stand and every step between neighbours, by the
// page's own walking code, square by square.
//   node flood.mjs <before|run folder> <squares.json> <out>
// squares.json: [[i, j, fine], ...], squares of 12.8 m; fine ones in steps of
// 0.2 m, the others 0.8 m. Out, gzip: u32 number of squares, then for each
// i32 i, j, fine, nodes, further steps, f64 base; then all nodes as cell u16
// (row z * n + column x), height i16 in mm over the base, flags u8 (1 east,
// 2 west, 4 south, 8 north: one can go there; 16: the level found first in this
// column); then all further steps as node u32 (in its square), direction u8,
// height i16. A step leads to the level found first in the next column, unless a
// further step gives another height. An upper floor that goes on in the next
// square without a stair of its own there is carried over: such a square is done
// again with [column, row, height] as further starts, also given as the fourth
// entry of a square in the list.
import fs from 'node:fs'
import { gzipSync } from 'node:zlib'
import { state, world } from './site.mjs'

const [name, list, out] = process.argv.slice(2), t0 = performance.now()
const S = await world(state(name === 'before' ? name : 'after', name)), v = S.make(), SIDE = 12.8
const squares = JSON.parse(fs.readFileSync(list))
const done = new Map()
let calls = 0, count = 0, again = 0
const D = [[1, 0], [-1, 0], [0, 1], [0, -1]]
async function flood(bi, bj, fine, starts) {
  const cells = [], heights = [], flags = [], more = [[], [], []], exits = []
  const N = fine ? 64 : 16, H = SIDE / N, X0 = bi * SIDE + H / 2, Z0 = bj * SIDE + H / 2, W = N + 2
  await S.world.around(X0 + SIDE / 2, Z0 + SIDE / 2)
  const levels = new Array(W * W), memo = new Array(W * W), queue = []
  const key = (i, j) => (i + 1) + W * (j + 1), own = (i, j) => i >= 0 && i < N && j >= 0 && j < N
  // The level a visitor finds coming from the height prev. Only heights well
  // above the ground can lead to another answer than none.
  const floor = (i, j, prev) => {
    const k = key(i, j), x = X0 + i * H, z = Z0 + j * H
    let m = memo[k]
    if (!m) { calls++; const f = v.floorAt(x, z, undefined); m = memo[k] = [[null, f ? f.y : null, S.world.ground.sample(x, z)?.y ?? -1e9]] }
    if (prev == null) return m[0][1]
    const g = Math.max(0, Math.ceil((prev - m[0][2]) / .08))
    if (!g) return m[0][1]
    for (const e of m) if (e[0] === g) return e[1]
    calls++
    const f = v.floorAt(x, z, prev), y = f ? f.y : null
    m.push([g, y])
    return y
  }
  const add = (i, j, y, first) => {
    const k = key(i, j), l = levels[k] ??= []
    for (const n of l) if (Math.abs(n.y - y) < .03) return
    const n = { i, j, y, first }
    l.push(n)
    if (own(i, j)) queue.push(n)
  }
  for (let j = -1; j <= N; j++) for (let i = -1; i <= N; i++) { const y = floor(i, j, null); if (y != null) add(i, j, y, true) }
  for (const [i, j, y] of starts) { const f = floor(i, j, y); if (f != null && Math.abs(f - y) < .05) add(i, j, f, false) }
  let base = null, nodes = 0, further = 0
  while (queue.length) {
    const { i, j, y, first } = queue.pop()
    base ??= Math.round(y)
    let bits = first ? 16 : 0
    for (let d = 0; d < 4; d++) {
      const [di, dj] = D[d]
      let y2 = floor(i + di, j + dj, y)
      if (y2 == null) continue
      if (y2 - y > .36 || y - y2 > .54) {
        // Not in one go: in steps of 0.1 m, as the walker moves
        const n = Math.round(H / .1)
        let at = y
        for (let s = 1; s <= n && at != null; s++) { calls++; at = v.stepAt(X0 + (i + di * s / n) * H, Z0 + (j + dj * s / n) * H, at)?.y }
        if (at == null) continue
        y2 = at
      }
      add(i + di, j + dj, y2, false)
      bits |= 1 << d
      if (Math.abs(y2 - (memo[key(i + di, j + dj)][0][1] ?? 1e9)) > .0015) { further++; more[0].push(nodes); more[1].push(d); more[2].push(Math.round((y2 - base) * 1000))
        if (fine && !own(i + di, j + dj)) exits.push([bi + di, bj + dj, (i + di + N) % N, (j + dj + N) % N, y2]) }
    }
    cells.push(j * N + i); heights.push(Math.max(-32768, Math.min(32767, Math.round((y - base) * 1000)))); flags.push(bits)
    nodes++
  }
  const at = new Map()
  cells.forEach((c, k) => { if (!at.has(c)) at.set(c, []); at.get(c).push((base ?? 0) + heights[k] / 1000) })
  done.set(bi + ',' + bj, { head: [bi, bj, fine, nodes, further, base ?? 0], cells, heights, flags, more, exits, at, starts })
}
for (const [i, j, fine, starts] of squares) await flood(i, j, fine, starts ?? [])
for (let round = 0; round < 40; round++) {
  const todo = new Map()
  for (const { exits } of done.values()) for (const [i, j, a, b, y] of exits) {
    const k = i + ',' + j, next = done.get(k)
    if (!next || !next.head[2] || next.at.get(b * 64 + a)?.some(q => Math.abs(q - y) < .05) || next.starts.some(q => q[0] === a && q[1] === b && Math.abs(q[2] - y) < .05)) continue
    if (!todo.has(k)) todo.set(k, [...next.starts])
    todo.get(k).push([a, b, y])
  }
  if (!todo.size) break
  for (const [k, starts] of todo) { again++; await flood(...done.get(k).head.slice(0, 3), starts) }
}
const all = [...done.values()], heads = all.map(q => q.head), join = f => all.flatMap(f)
count = heads.reduce((q, h) => q + h[3], 0)
const b = n => Buffer.alloc(n), head = b(4 + 28 * heads.length)
head.writeUInt32LE(heads.length, 0)
heads.forEach((h, k) => { for (let a = 0; a < 5; a++) head.writeInt32LE(h[a], 4 + 28 * k + 4 * a); head.writeDoubleLE(h[5], 4 + 28 * k + 20) })
const bytes = (T, a) => Buffer.from(T.from(a).buffer)
fs.writeFileSync(out, gzipSync(Buffer.concat([head, bytes(Uint16Array, join(q => q.cells)), bytes(Int16Array, join(q => q.heights)), bytes(Uint8Array, join(q => q.flags)),
  ...[Uint32Array, Uint8Array, Int16Array].map((t, k) => bytes(t, join(q => q.more[k])))]), { level: 5 }))
console.log(name === 'before' ? name : 'after', squares.length, 'squares', count, 'places', heads.reduce((q, h) => q + h[4], 0), 'further steps', again, 'squares again', calls, 'calls', ((performance.now() - t0) / 1000).toFixed(0) + ' s', (process.memoryUsage().rss / 1e9).toFixed(1) + ' GB')
process.exit(0)
