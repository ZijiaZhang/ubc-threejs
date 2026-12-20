import * as THREE from 'three'

// Packed Y-up meshes shared by the campus planting and Main Mall oaks.
export function geometry(data, s) {
  const g = new THREE.BufferGeometry()
  const packed = new Int16Array(data, s.p, 3 * s.n)
  const position = new Float32Array(packed.length)
  for (let i = 0; i < packed.length; i++) position[i] = packed[i] / 1024
  g.setAttribute('position', new THREE.BufferAttribute(position, 3))
  g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(data, s.norm, 3 * s.n), 3, true))
  g.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(data, s.rgb, 3 * s.n), 3, true))
  g.setAttribute('uv', new THREE.Float16BufferAttribute(new Uint16Array(data, s.uv, 2 * s.n), 2))
  const Index = s.n < 65536 ? Uint16Array : Uint32Array
  g.setIndex(new THREE.BufferAttribute(new Index(data, s.idx, s.count), 1))
  return g
}
