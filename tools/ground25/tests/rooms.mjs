// The doors of the open ground floors in a box, in and out, by tryDoors of the
// project, and its start places.   node rooms.mjs <before|run folder> "[x0,z0,x1,z1]"
import { state, world } from './site.mjs'

const [name, box] = process.argv.slice(2), [l, t, r, b] = JSON.parse(box), inside = p => p.x >= l && p.x < r && p.z >= t && p.z < b
const S = await world(state(name === 'before' ? name : 'after', name)), v = S.make(), doors = [], starts = []
const { tryDoors } = await S.get('tools/room-doors.mjs')
for (const [room, { index, floor }] of Object.entries(S.rooms)) {
  if (!inside({ x: index.origin[0], z: index.origin[2] })) continue
  for (const d of await tryDoors(index, floor)) doors.push({ room, name: d.name, z: d.z, ground: d.ground, inward: d.inward ?? null, outward: d.outward ?? null })
}
const { lightingViews } = await S.get('src/lighting-views.js')
const list = [...S.places.places.map(p => [p.name, p]), ...Object.entries(lightingViews).map(([n, p]) => ['view ' + n, p])]
for (const [n, p] of list) {
  if (!inside(p)) continue
  await S.world.around(p.x, p.z)
  const ok = v.enter({ yaw: 0, pitch: 0, ...p })
  starts.push({ name: n, moved: ok ? +Math.hypot(v.position.x - p.x, v.position.z - p.z).toFixed(2) : null, level: ok ? +v.level().toFixed(3) : null })
}
S.data.check()
console.log(JSON.stringify({ doors, starts }))
process.exit(0)
