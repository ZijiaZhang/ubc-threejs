import { DoubleSide, Vector2 } from 'three'
import { MeshBasicNodeMaterial } from 'three/webgpu'
import { interleavedGradientNoise, screenCoordinate } from 'three/tsl'
import { ofObject } from './gpu-uniform.js'

// Depth alone, in the pixels of the pattern that share, of an object's userData, gives it:
// [t, 1] all that are at least t, [t, -1] all below. See crossing.js.
export function shield() {
  const m=new MeshBasicNodeMaterial({side:DoubleSide,colorWrite:false,fog:false}), none=new Vector2(0,1)
  const share=ofObject(new Vector2(0,1)).onObjectUpdate(({object})=>object.userData.share ?? none)
  m.name='GPU shield'
  m.maskNode=interleavedGradientNoise(screenCoordinate.xy).sub(share.x).mul(share.y).greaterThanEqual(0)
  return m
}
