import { mobile } from './device.js'
import { has, r187, usual } from './gpu-internals.js'

// Only with ?fast=1, see fast.js. The common renderer of three never calls
// onUpload, so on a phone every packet stayed in script memory beside its copy
// on the graphics card. Its memory counter is told of each new buffer right
// after the upload. Later three reads no more than the type of the array, so an
// empty one of that type takes the place.
//
// What is let go here is the same as the original renderer lets go on a phone:
// the attributes that were given a function with onUpload(). Whoever reads one
// of these arrays after the first picture of its mesh finds it empty.
export function releaseUploads(renderer) {
  if (!mobile) return false
  const {info}=renderer
  if (!r187 || !has(info,'createAttribute','createIndexAttribute')) return usual('the release of uploaded meshes')
  for (const name of ['createAttribute','createIndexAttribute']) {
    const made=info[name]
    info[name]=function(attribute) {
      made.call(this,attribute)
      if (!attribute.isBufferAttribute || !attribute.array || !Object.hasOwn(attribute,'onUploadCallback')) return
      const Type=attribute.array.constructor
      attribute.onUploadCallback()
      attribute.array??=new Type(0)
    }
  }
  return true
}

// A function made beside the pixels would keep them after they are let go.
const release=texture=>{texture.image.data=null}
export const onceUploaded=texture=>{texture.onUpdate=release}
