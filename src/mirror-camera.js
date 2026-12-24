import * as T from 'three'

const point=new T.Vector3(), plane=new T.Plane(), clip=new T.Vector4(), corner=new T.Vector4()

// The camera below a level surface that sees what the surface mirrors.
export function reflectCamera(mirror,camera,eye,height) {
  mirror.coordinateSystem=camera.coordinateSystem
  mirror.position.set(eye.x,2*height-eye.y,eye.z)
  mirror.up.setFromMatrixColumn(camera.matrixWorld,1)
  mirror.up.y*=-1
  point.setFromMatrixColumn(camera.matrixWorld,2).negate()
  point.y*=-1
  mirror.lookAt(point.add(mirror.position))
  mirror.updateMatrixWorld()
  mirror.near=camera.near
  mirror.far=camera.far
  mirror.projectionMatrix.copy(camera.projectionMatrix)
  mirror.projectionMatrix.elements[8]*=-1
}

// Spend the texture on a part of the picture, plus a margin for ripples and
// blur at its edges.
export function cropCamera({projectionMatrix:{elements:m}},l,r,b,t,margin) {
  const sx=2/(r-l+margin), sy=2/(t-b+margin)
  m[0]*=sx; m[8]=(m[8]+(l+r)*.5)*sx
  m[5]*=sy; m[9]=(m[9]+(b+t)*.5)*sy
}

// Oblique near-plane clipping (Lengyel), so that nothing below the height
// shows in the mirror.
export function clipCamera(mirror,height) {
  const gpuDepth=mirror.coordinateSystem===T.WebGPUCoordinateSystem
  const projection=mirror.projectionMatrix, m=projection.elements
  plane.setComponents(0,1,0,-height).applyMatrix4(mirror.matrixWorldInverse)
  clip.set(plane.normal.x,plane.normal.y,plane.normal.z,plane.constant)
  const inverse=mirror.projectionMatrixInverse.copy(projection).invert()
  corner.set(Math.sign(clip.x),Math.sign(clip.y),1,1).applyMatrix4(inverse)
  const denom=clip.dot(corner)
  if (denom<.0001) return false
  // The near plane is z=0 on WebGPU, z=-w on WebGL.
  clip.multiplyScalar((gpuDepth?1:2)/denom)
  m[2]=clip.x; m[6]=clip.y; m[10]=clip.z+(gpuDepth?0:1); m[14]=clip.w
  inverse.copy(projection).invert()
  return true
}
