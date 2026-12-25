import { has, r187, usual } from './gpu-internals.js'

// Only with ?fast=1 and WebGPU, see fast.js. A vertex buffer must have a whole
// number of four bytes for each corner. Normals (three signed bytes) and the
// places in the light maps (three shorts) do not, and three.js widens them in
// the picture that first draws the mesh, with one small array made for every
// corner: for a street tile of 110,000 corners 6 to 10 ms on a computer and
// 17 to 48 ms on a phone, for each such attribute. Here the same bytes are
// written by a plain loop, in a tenth of the time, and three.js is given the
// widened array, which it uploads as it is. Afterwards the attribute is as it
// was, and three.js knows both widths for later changes as it would by itself.
export function quickPadding(renderer) {
  const utils=renderer.backend?.attributeUtils
  if (!r187 || !has(utils,'createAttribute') || !has(renderer.backend,'get','getBufferAttribute')) return usual('the quick widening of vertex data')
  const create=utils.createAttribute
  utils.createAttribute=function(attribute,usage) {
    const array=attribute.array, size=attribute.itemSize
    if (attribute.normalized!==true || attribute.isBufferAttribute!==true || attribute.isInterleavedBufferAttribute ||
        attribute.isStorageBufferAttribute || attribute.isStorageInstancedBufferAttribute || !ArrayBuffer.isView(array) ||
        size<2 || size*array.BYTES_PER_ELEMENT%4===0 || this.backend.getBufferAttribute(attribute)!==attribute) return create.call(this,attribute,usage)
    const data=this.backend.get(attribute)
    if (data.buffer!==undefined) return create.call(this,attribute,usage)
    const bytes=array.BYTES_PER_ELEMENT, wide=Math.floor((size*bytes+3)/4)*4/bytes, count=attribute.count
    const padded=new array.constructor(count*wide)
    for (let i=0,from=0,to=0;i<count;i++,to+=wide) for (let k=0;k<size;k++) padded[to+k]=array[from++]
    attribute.array=padded
    attribute.itemSize=wide
    try {create.call(this,attribute,usage)} finally {
      attribute.array=array
      attribute.itemSize=size
    }
    data._itemSize=size
    data._paddedItemSize=wide
  }
  return true
}
