// Which files hold something inside a rectangle of the web coordinates
// (x east, z south, metres), from the index files alone.
//   const list = files([-175, -175, 125, 125])
import { open, json } from './codec.mjs'

export const AREA = [-175, -175, 125, 125]
const read = path => json.decode(open(path).raw)

export function files([l, t, r, b] = AREA) {
  const hit = (x0, z0, x1, z1) => x0 < r && x1 > l && z0 < b && z1 > t
  const inside = (x0, z0, x1, z1) => x0 >= l && x1 <= r && z0 >= t && z1 <= b
  const row = (path, box, extra) => ({ path, box, whole: inside(...box), ...extra })
  const out = { ground: [], props: [], buildings: [], horizon: [], plants: [], beds: [], rooms: [] }

  // at: where the row of this file sits in its index, for the byte column
  read('ground/cells/index.json').forEach(([name, tiles], s) => tiles.forEach((q, i) => {
    if (hit(...q)) out.ground.push(row(`ground/cells/${name}.${i}.bin`, q.slice(0, 4), { name: name + '.' + i, at: [s, 1, i, 4] }))
  }))
  const cells = read('props/cells/index.json')
  read('props/index.json').forEach(([tier, i, j, ...box], k) => {
    const key = [tier, i, j].join('_')
    if (!hit(...box)) return
    if (!cells[key]) out.props.push(row(`props/${key}.bin`, box.slice(0, 4), { name: key, tier, at: [k, 8], index: 'props/index.json' }))
    else cells[key].forEach((q, n) => {
      if (hit(...q)) out.props.push(row(`props/cells/${key}_${n}.bin`, q.slice(0, 4), { name: key + '_' + n, tier, at: [key, n, 4], index: 'props/cells/index.json' }))
    })
  })
  const blocks = read('buildings/horizon/index.json'), far = new Map()
  read('buildings/index.json').forEach(({ uid, code, origin: [x, y, z], bounds: q }, k) => {
    const box = [x + q[0], z + q[2], x + q[3], z + q[5]]
    if (!hit(...box)) return
    out.buildings.push(row(`buildings/${uid}.bin`, box, { name: uid, code, origin: [x, y, z], at: [k, 'sizes'] }))
    const [key, start, end] = blocks[uid]
    if (!far.has(key)) far.set(key, [])
    far.get(key).push({ uid, start, end })
  })
  for (const [key, parts] of far) {
    const all = Object.entries(blocks).filter(([, v]) => v[0] === key).map(([uid, v]) => ({ uid, start: v[1], end: v[2] }))
    out.horizon.push({ path: `buildings/horizon/${key}.bin`, name: key, parts, all, whole: all.length === parts.length })
  }
  for (const { name, kind, x0, z0, x1, z1 } of read('trees/cells/index.json').cells)
    if (hit(x0, z0, x1, z1)) out.plants.push(row(`trees/cells/${name}.bin`, [x0, z0, x1, z1], { name, kind }))
  out.plants.push({ path: 'trees/cells/trunks.bin', name: 'trunks', kind: 'tree', whole: false })
  for (const [name, x, z] of read('beds/index.json').cells)
    if (hit(x, z, x + 64, z + 64)) out.beds.push(row(`beds/${name}.bin`, [x, z, x + 64, z + 64], { name, x0: x, z0: z }))
  const rooms = json.decode(open('../src/rooms.json').raw)
  for (const { name, code } of out.buildings) if (rooms[code] === name)
    out.rooms.push({ path: `rooms/${code.toLowerCase()}/index.json`, name: code, whole: true })
  return out
}

// Files of the whole campus in which the area has a share
export const shared = ['ground/cells/lawn-edge.bin', 'ground/cells/base.bin', 'shore/ground/base.bin',
  'ground/covered.bin', 'ground/barriers.bin', 'finishes/lamp-depth.bin', 'finishes/street-lamps.json',
  'places.json', 'trees/mall.json', 'props/paving.bin', 'props/index.json', 'props/cells/index.json',
  'props/cells/heights.json', 'ground/cells/index.json', 'buildings/index.json', 'buildings/horizon/index.json',
  'beds/index.json', 'trees/cells/index.json', 'finishes/walls/index.bin', 'finishes/walls.json',
  '../src/receivers.json', '../src/open-ground.json', '../src/rooms.json', '../src/starts.json']
