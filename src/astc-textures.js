import * as T from 'three'
import { mobile } from './device.js'
import { smallTextures } from './detail-size.js'
import { astcMaps } from './astc-maps.js'

let enabled=false, arrays=false, fallback=false
export const materialCompression=()=>enabled ? (arrays && !fallback ? 'ASTC' : 'ASTC+RGBA') : 'RGBA'

// Probe both of Three's upload paths once, before creating scene resources.
// Some implementations support compressed 2D images but reject array layers.
function supported(gl, format, array=false) {
  const target=array ? gl.TEXTURE_2D_ARRAY : gl.TEXTURE_2D
  const old=gl.getParameter(array ? gl.TEXTURE_BINDING_2D_ARRAY : gl.TEXTURE_BINDING_2D)
  const texture=gl.createTexture()
  if (!texture) return false
  const block=new Uint8Array([252,253,255,255,255,255,255,255,0,0,0,0,0,0,255,255])
  try {
    gl.bindTexture(target,texture)
    if (array) gl.texStorage3D(target,1,format,4,4,1)
    else gl.texStorage2D(target,1,format,4,4)
    if (gl.getError()!==gl.NO_ERROR) return false
    if (array) gl.compressedTexSubImage3D(target,0,0,0,0,4,4,1,format,block)
    else gl.compressedTexSubImage2D(target,0,0,0,4,4,format,block)
    return gl.getError()===gl.NO_ERROR
  } catch {
    return false
  } finally {
    gl.bindTexture(target,old)
    gl.deleteTexture(texture)
  }
}

export function configureASTC(renderer) {
  // Every ASTC file is one of the small pictures. A computer has the memory
  // for the plain ones.
  if (!mobile || !smallTextures) return
  const gl=renderer.getContext()
  const ext=gl.getExtension('WEBGL_compressed_texture_astc')
  enabled=!!ext && supported(gl,ext.COMPRESSED_RGBA_ASTC_4x4_KHR) &&
    supported(gl,ext.COMPRESSED_SRGB8_ALPHA8_ASTC_4x4_KHR)
  arrays=enabled && supported(gl,ext.COMPRESSED_RGBA_ASTC_4x4_KHR,true)
  fallback=false
}

function uploaded(texture) {
  // The original packets can be discarded as soon as this immutable map
  // reaches the GPU. Lost contexts already restart the mobile scene.
  texture.mipmaps[0].data.buffer.transfer?.(0)
  for (const mip of texture.mipmaps) mip.data=null
}

export async function loadPacked(key,priority,unpack) {
  return Object.hasOwn(astcMaps,key) ? packedTexture(key,astcMaps[key],priority,unpack) : null
}
// block: pixels along the side of a block, 4 or 8. All sizes belong to the same extension.
export async function packedTexture(key,[width,height,depth,files,block=4],priority,unpack) {
  if (!enabled) return null
  if (depth>1 && !arrays) return null
  try {
    const mips=[]
    let size=0
    for (let w=width,h=height;;w=Math.max(1,w>>1),h=Math.max(1,h>>1)) {
      mips.push({width:w,height:h,offset:size})
      size+=Math.ceil(w/block)*Math.ceil(h/block)*16*depth
      if (w===1 && h===1) break
    }
    let bytes=files.length>1 ? new Uint8Array(size) : null
    let offset=0
    for (const path of files) {
      const data=new Uint8Array(await unpack(path,priority))
      if (bytes) {
        bytes.set(data,offset)
        offset+=data.byteLength
        data.buffer.transfer?.(0)
      } else {
        bytes=data
        offset=data.byteLength
      }
    }
    if (offset!==size) throw Error('Invalid ASTC texture data length')
    for (let i=0;i<mips.length;i++) mips[i].data=bytes.subarray(mips[i].offset,mips[i+1]?.offset)
    const format=block===8 ? T.RGBA_ASTC_8x8_Format : T.RGBA_ASTC_4x4_Format
    const texture=depth===1 ? new T.CompressedTexture(mips,width,height,format) :
      new T.CompressedArrayTexture(mips,width,height,depth,format)
    texture.minFilter=T.LinearMipmapLinearFilter
    texture.magFilter=T.LinearFilter
    texture.onUpdate=uploaded
    texture.needsUpdate=true
    return texture
  } catch (error) {
    fallback=true
    console.warn('Could not load the ASTC texture. Using the original texture instead.',key,error)
    return null
  }
}
