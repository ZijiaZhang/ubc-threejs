// Unpacks and shapes ground cells beside the walk: on a phone a large one stopped the picture for up to .4 s.
import { decodeTerrain } from './terrain-codec.js'
import { plainer, shapeForAtlas } from './terrain-shape.js'
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js'

// As three.js measures them: the box, and the sphere round its middle.
function boundsOf(xyz) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity]
  for (let i = 0; i < xyz.length; i += 3) for (let k = 0; k < 3; k++) {
    const v = xyz[i + k]
    if (v < min[k]) min[k] = v
    if (v > max[k]) max[k] = v
  }
  const at = min.map((v, k) => (v + max[k]) / 2)
  let far = 0
  for (let i = 0; i < xyz.length; i += 3) far = Math.max(far, (xyz[i] - at[0]) ** 2 + (xyz[i + 1] - at[1]) ** 2 + (xyz[i + 2] - at[2]) ** 2)
  return { min, max, at, radius: Math.sqrt(far) }
}

onmessage = async ({ data: { id, bytes, how, where } }) => {
  try {
    if (where.plain) await MeshoptSimplifier.ready
    const data = decodeTerrain(bytes), options = shapeForAtlas(data, how, where), all = new Set()
    data.bounds = boundsOf(data.xyz)
    if (where.plain) {
      data.far = plainer(data, MeshoptSimplifier)
      if (data.far) data.far.bounds = boundsOf(data.far.xyz)
    }
    for (const x of [...Object.values(data), ...Object.values(data.far ?? {}), ...Object.values(options?.opened ?? {})]) if (ArrayBuffer.isView(x)) all.add(x.buffer)
    postMessage({ id, data, options }, [...all])
  } catch (error) { postMessage({ id, error: error.message }) }
}
