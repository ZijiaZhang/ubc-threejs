// What is done to the arrays of a ground cell before it becomes a mesh. No three.js and no page: terrain-worker.js runs this too.
import { shapeLawn } from './lawn-edge.js'
import { openGround } from './cut-ground.js'
import { closeFaces } from './close-faces.js'

// A plainer mesh of the same ground for cells some way off (Low on a phone): nothing moves more than 2 cm, the outline stays, so cells still
// meet; road paint stays as it is. simplifier: MeshoptSimplifier, ready. Nobody walks on it and no page of light lies on it.
export function plainer({ xyz, ns, finish, index, paint }, simplifier) {
  const n = xyz.length / 3, attrs = new Float32Array(3 * n), body = index.length - paint, whole = i => index[i] !== index[i+1] && index[i+1] !== index[i+2] && index[i] !== index[i+2]
  for (let i = 0; i < n; i++) { attrs[3*i] = ns[3*i] / 127; attrs[3*i+1] = ns[3*i+2] / 127; attrs[3*i+2] = finish[2*i+1] / 255 }
  const faces = []
  for (let i = 0; i < body; i += 3) if (whole(i)) faces.push(index[i], index[i+1], index[i+2])
  // A cell that gave all its ground away (the new beach) has nothing to make plainer.
  if (!faces.length) return null
  const kept = [...simplifier.simplifyWithAttributes(new Uint32Array(faces), xyz, 3, attrs, 3, [.02, .02, .05], null, 3, .02 / simplifier.getScale(xyz, 3), ['LockBorder'])[0]]
  for (let i = body; i < index.length; i += 3) if (whole(i)) kept.push(index[i], index[i+1], index[i+2])
  const now = new Map(), order = []
  for (let i = 0; i < kept.length; i++) {
    let k = now.get(kept[i])
    if (k === undefined) { now.set(kept[i], k = order.length); order.push(kept[i]) }
    kept[i] = k
  }
  const m = order.length, far = { xyz: new Float32Array(3 * m), ns: new Int8Array(3 * m), finish: new Uint8Array(2 * m), grassMargin: new Float32Array(m), index: new (m < 65536 ? Uint16Array : Uint32Array)(kept) }
  order.forEach((v, i) => {
    for (let k = 0; k < 3; k++) { far.xyz[3*i+k] = xyz[3*v+k]; far.ns[3*i+k] = ns[3*v+k] }
    far.finish[2*i] = finish[2*v]
    far.finish[2*i+1] = finish[2*v+1]
  })
  return far
}

// Source ordinals are nondecreasing, including the repeated ordinals of
// lawn splits. Store their low words and one boundary per 65536 source
// faces. Preserve the full order across cells and at survey seams.
function compactSources(data) {
  const { sources } = data
  if (!sources?.length) return
  const boundaries = new Uint32Array(sources[sources.length - 1] >>> 16)
  for (let i = 0, next = 0; i < sources.length && next < boundaries.length; i++) {
    while (next < (sources[i] >>> 16)) boundaries[next++] = i
  }
  data.orderBoundaries = boundaries
  data.sources = new Uint16Array(sources)
}

// Sparse provenance for the extra triangles along a lawn edge, around open
// ground floors and of lawn laid again beside new steps. The source face IDs of
// a split form one run, even in cells with nonlocal numbering.
export function shapeForAtlas(data, { codes, open, cut, laid }, { mobile, atlas }) {
  const { index } = data
  const count = data.xyz.length/3
  shapeLawn(data,codes)
  const opened = openGround(data,open,laid)
  if (cut) closeFaces(data,cut)
  // The iOS atlas masks seams without rewriting vertex or index arrays.
  // Only the original vertex count is needed to validate its UV packet.
  if (mobile) {
    compactSources(data)
    return atlas ? {count,opened} : null
  }
  if (!atlas) return null
  if (data.index===index) return {count}
  const changes = []
  for (let t=0,i=0; i<index.length; i+=3) {
    const start = t, source = data.sources[t/3]
    do { t+=3 } while (t<data.index.length && data.sources[t/3]===source)
    if (t-start>3 || index[i]!==data.index[start] || index[i+1]!==data.index[start+1] || index[i+2]!==data.index[start+2])
      changes.push(start,t,index[i],index[i+1],index[i+2])
  }
  return {count,splits:Uint32Array.from(changes)}
}
