// The bytes of one pack of plant models, as src/plant-codec.js reads them.
import {fields} from '../src/plant-codec.js'

export function packMeshes(data, models) {
  const parts = []
  for (const [offset, n, components, Type, delta] of fields(models)) {
    const values = new Type(data, offset, n * components)
    const width = Type.BYTES_PER_ELEMENT
    const shift = 32 - 8 * width
    const encoded = Buffer.alloc(values.byteLength)
    for (let c = 0; c < components; c++) {
      let prev = 0
      for (let i = 0; i < n; i++) {
        const v = values[i * components + c]
        const diff = ((v - prev) << shift) >> shift
        const z = delta ? (diff << 1) ^ (diff >> 31) : v
        prev = v
        for (let b = 0; b < width; b++) encoded[(c*width+b)*n+i] = z >>> (8*b)
      }
    }
    parts.push(encoded)
  }
  return Buffer.concat(parts)
}
