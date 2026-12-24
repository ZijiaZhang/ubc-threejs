// Where homes, drives and roads of the outer map lie in the woods of the
// beach. Those woods were planted before there was a house: with the outer map
// on, their undergrowth keeps off lawns and hard ground, and no tree stands in
// a living room. Written by tools/outer/ground/clear.py.
import { outerOn, outerLoad } from './outer-files.js'

function read(buffer) {
  const head=new DataView(buffer)
  if (head.getUint32(0,true)!==0x314C434F) throw Error('Not the clearings')
  const w=head.getUint32(4,true), h=head.getUint32(8,true), x0=head.getInt32(12,true), z0=head.getInt32(16,true)
  const bits=new Uint8Array(buffer,20), row=w+7>>3, plane=row*h
  return (x,z)=>{
    const i=Math.floor(x-x0), j=Math.floor(z-z0)
    if (i<0 || j<0 || i>=w || j>=h) return 0
    const at=j*row+(i>>3), bit=i&7
    return bits[at]>>bit&1 | (bits[plane+at]>>bit&1)<<1
  }
}

let open
// 0 woods, 1 lawn, 2 road, walk or drive, 3 house. null without the outer map.
export function clearings() {
  if (!outerOn) return Promise.resolve(null)
  return open??=outerLoad('ground/clear.bin',0).then(read).catch(error=>{
    open=null
    console.warn('The undergrowth of the beach keeps no distance',error)
    return null
  })
}
