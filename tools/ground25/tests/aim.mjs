// Finds places to stand for each target of a picture: on a way, 5 to 14 m off,
// nothing in between, by the page's own walking code on the present state.
//   node aim.mjs <targets.json> <out.json>
import fs from 'node:fs'
import { state, world } from './site.mjs'

const [list, out] = process.argv.slice(2), S = await world(state('before')), v = S.make(), R = []
for (const t of JSON.parse(fs.readFileSync(list))) {
  await S.world.around(t.x, t.z)
  const at = v.floorAt(t.x, t.z, undefined)?.y ?? S.world.ground.sample(t.x, t.z)?.y
  if (at == null) { R.push({ ...t, bad: 'no ground' }); continue }
  const L = []
  for (const d of t.far ?? [7, 5, 9, 11, 14]) for (let k = 0; k < 24; k++) {
    // A door is looked at from its front
    const turn = k * Math.PI / 12, dx = Math.cos(turn), dz = Math.sin(turn)
    if (t.out && dx * t.out[0] + dz * t.out[1] < .75) continue
    const x = t.x + d * dx, z = t.z + d * dz, f = v.floorAt(x, z, undefined)
    if (!f || f.indoors) continue
    // Room to stand, not on a wall or a bench
    const g = S.world.ground.sample(x, z)
    if (!g || f.y - g.y > .35 && !t.out) continue
    let hidden = 0
    for (let s = .6; s < d - .8; s += .3) {
      const px = x - dx * s, pz = z - dz * s, eye = f.y + 1.66 + (at + .3 - f.y - 1.66) * s / d
      // What reaches the line of sight: ground, a building, an object as high as the body
      const h = S.world.ground.sample(px, pz)?.y
      if (h > eye - .1) hidden += 3
      if (S.walls(px, pz, 0) && !S.covered(px, pz)) hidden += 4
      if (h != null && S.world.props.blocked(px, pz, h)) hidden += s < 2.5 ? 2 : 1
    }
    const paved = g.surface === 'stone' || g.surface === 'asphalt'
    // Rather from below than from above, rather with the sun in the back (south, z grows)
    const score = -hidden * 1.2 - (paved ? 0 : 1.2) - Math.abs(d - (t.far?.[0] ?? 7)) * .12 + Math.max(-.4, Math.min(.4, (at - f.y) * .3)) + .25 * dz
    L.push({ score, x, z, y: f.y, d })
  }
  if (!L.length) { R.push({ ...t, bad: 'nowhere to stand' }); continue }
  // views.py tries them in this order against the triangles of the site
  R.push({ ...t, tries: L.sort((a, b) => b.score - a.score).slice(0, 40).map(q => {
    const yaw = Math.atan2(q.x - t.x, q.z - t.z), pitch = Math.atan2(at + .4 - q.y - 1.66, q.d)
    return { view: [+q.x.toFixed(2), +q.z.toFixed(2), +yaw.toFixed(4), +Math.max(-.5, Math.min(.15, pitch)).toFixed(3)], score: +q.score.toFixed(2), eye: +(q.y + 1.66).toFixed(3), at: +(at + .4).toFixed(3) }
  }) })
}
fs.writeFileSync(out, JSON.stringify(R))
console.log(R.length, 'targets', R.filter(r => r.bad).length, 'without a place to stand')
process.exit(0)
