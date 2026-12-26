import * as T from 'three'
import { offer, standIn } from './kinds.js'

const grass = hit => hit?.kind === 5 || hit?.kind === 2
const TAU = Math.PI * 2

// Sweep a flared ridge from inside the stem into the soil. Bark U runs
// around the ridge and V follows the grain out along the root.
function rootGeometry(site, sampleGround) {
  const { x, y, z, radius: r, id } = site
  const positions = [], colors = [], uv = [], indices = []
  let seed = Math.imul(id, 0x9e3779b1)
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    return seed / 4294967296
  }
  const brightness = .94 + .09 * Math.sin(id * 1.97)
  const hue = .078 * Math.cos(id * 4.145)
  const steps = 15, sides = 14
  function ridge(angle, strength) {
    const dx = Math.cos(angle), dz = Math.sin(angle)
    const length = 1.74 + random() * 1.05 + .54 * strength
    const bend = (random() - .5) * 1.55
    const width = (.28 + .18 * random()) * strength
    const phase = TAU * random()
    const u = random(), v = random()
    const start = positions.length / 3
    for (let k = 0; k <= steps; k++) {
      const t = k / steps
      const run = .60 + length * t
      const sway = t * (bend * t + .14 * Math.sin(t * 7 + phase))
      const cx = r * (dx * run - dz * sway)
      const cz = r * (dz * run + dx * sway)
      const w = r * width * (1.16 - .98 * t) * (1 + .1 * Math.sin(11 * t + phase))
      const rise = r * strength * (1.65 * (1-t) ** 3.4 + .25 * (1-t))
      // Reject roots crossing a curb or edging. Sample both flanks so the
      // buried sides also track sloped lawns, even where the grade changes.
      const left = sampleGround(x + cx + dz*w, z + cz - dx*w)
      const right = sampleGround(x + cx - dz*w, z + cz + dx*w)
      const center = sampleGround(x + cx, z + cz)
      if (!grass(left) || !grass(right) || !grass(center)) {
        positions.length = colors.length = 3 * start
        uv.length = 2 * start
        return
      }
      for (let j = 0; j <= sides; j++) {
        const a = (j / sides - .5) * Math.PI
        const side = Math.sin(a)
        const terrain = T.MathUtils.lerp(center.y, side < 0 ? left.y : right.y, Math.abs(side))
        const fluting = 1 + .055 * Math.sin(7*a + phase + 4*t) + .032 * Math.sin(11*a - 5*t)
        const height = rise * Math.cos(a) ** 1.35 * fluting - r * (.065 + .07*t*t)
        positions.push(cx - dz*w*side, terrain - y + height, cz + dx*w*side)
        uv.push(u + a * width * .29, v + t * length * .18 + .025 * side)
        // Match the trunk's linear vertex tint, darkening creases at grade.
        const light = .24 + .28 * T.MathUtils.smoothstep(height / r, -.06, .42)
        colors.push(light * (brightness + hue), light * brightness, light * (brightness - .76*hue))
      }
    }
    for (let k = 0; k < steps; k++) for (let j = 0; j < sides; j++) {
      const a = start + k * (sides+1) + j, b = a + sides + 1
      indices.push(a, a+1, b, a+1, b+1, b)
    }
  }

  // An uneven set of intervals makes both clustered and solitary buttresses.
  const count = 5 + Math.floor(3*r + 2*random())
  const gaps = Array.from({length: count}, () => .43 + 1.25*random())
  const total = gaps.reduce((sum, gap) => sum + gap, 0)
  let angle = TAU * random()
  for (const gap of gaps) {
    angle += TAU * gap / total
    ridge(angle, .68 + .52 * random())
    if (gap > 1.2 && random() < .4) ridge(angle - .29, .58 + .17*random())
  }
  if (!indices.length) return null
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3))
  geometry.setAttribute('color', new T.Float32BufferAttribute(colors, 3))
  geometry.setAttribute('uv', new T.Float32BufferAttribute(uv, 2))
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  return geometry
}

export function createRoots(scene, bark, relief, sites) {
  offer('oak-roots', () => [standIn('Oak roots ', material, {position:'f32x3',color:'f32x3',uv:'f32x2',normal:'f32x3'}, {casts:true})])
  const material = new T.MeshStandardMaterial({
    map: bark, normalMap: relief, normalScale: new T.Vector2(.85, .85),
    roughness: .93, vertexColors: true, shadowSide: T.DoubleSide,
  })
  const active = new Map()
  const group = new T.Group()
  group.name = 'Main Mall · oak roots'
  scene.add(group)
  return (position, sampleGround) => {
    let changed = false
    for (const site of sites) {
      const d2 = (site.x - position.x) ** 2 + (site.z - position.z) ** 2
      let mesh = active.get(site)
      if (d2 > 58*58) {
        if (mesh) {
          if (mesh.visible) changed = true
          group.remove(mesh)
          mesh.geometry.dispose()
          mesh.dispose()
        }
        if (mesh !== undefined) active.delete(site)
        continue
      }
      if (mesh === undefined && d2 < 54*54) {
        const hit = sampleGround(site.x, site.z)
        if (!hit) continue
        const geometry = grass(hit) && rootGeometry(site, sampleGround)
        if (!geometry) {
          active.set(site, null)
          continue
        }
        mesh = new T.Mesh(geometry, material)
        mesh.name = 'Oak roots ' + site.id
        mesh.castShadow = mesh.receiveShadow = true
        mesh.position.set(site.x, site.y, site.z)
        changed = true
        group.add(mesh)
        active.set(site, mesh)
      }
      if (mesh) {
        const sink = T.MathUtils.smoothstep(Math.sqrt(d2), 44, 54)
        const y = site.y - site.radius * 1.15 * sink
        if (mesh.position.y !== y || mesh.visible !== (sink < 1)) changed = true
        mesh.position.y = y
        mesh.visible = sink < 1
      }
    }
    return changed
  }
}
