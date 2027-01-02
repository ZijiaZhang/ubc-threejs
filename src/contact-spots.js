import { putMatrix } from './plant-geometry.js'
import * as T from 'three'
import { footprint } from './oak-floor.js'
import { plantUsage } from './plant-geometry.js'

// Little light from the sky reaches the soil below a bush. A soft dark spot under
// each plant near the walker sets it on the ground. The spots are the footprint
// that lies under the fallen leaves of Main Mall, so they need no shader of
// their own, and all of them are one draw call.
export const SPOTS=18
export function contactSpots(group,limit=700) {
  // Where bushes stand close their spots lie on top of each other: two take less than
  // half of the light, three less than two thirds, and the bark between them can still be seen.
  const {geo,mat}=footprint(0x040302,.25)
  mat.userData.stain=true
  const mesh=new T.InstancedMesh(geo,mat,limit), up=new T.Vector3(0,1,0), normal=new T.Vector3()
  const pose=new T.Object3D(), turn=new T.Quaternion(), slopes=new Map()
  mesh.instanceMatrix.setUsage(plantUsage)
  mesh.name='Contact spots'
  mesh.visible=false
  mesh.count=0
  group.add(mesh)
  // The ground is not level: the feet of the neighbours tell its slope.
  function slope(at,list) {
    let xx=.02,xz=0,zz=.02,xy=0,zy=0
    for(const other of list) {
      const a=other.x-at.x,b=other.z-at.z,h=other.y-at.y
      if(a*a+b*b>4 || Math.abs(h)>.35) continue
      xx+=a*a;xz+=a*b;zz+=b*b;xy+=a*h;zy+=b*h
    }
    const det=xx*zz-xz*xz
    return [(xy*zz-zy*xz)/det,(zy*xx-xy*xz)/det]
  }
  // list: {key,x,y,z,size,turn}, size being how wide the plant is.
  return function update(list,eye) {
    if(slopes.size>4000) slopes.clear()
    mesh.count=Math.min(list.length,limit)
    mesh.visible=mesh.count>0
    if(!mesh.visible) return
    for(let i=0;i<mesh.count;i++) {
      const at=list[i], {key,x,y,z}=at
      let tilt=slopes.get(key)
      if(!tilt) slopes.set(key,tilt=slope(at,list))
      const size=at.size*(1-T.MathUtils.smoothstep(Math.hypot(x-eye.x,z-eye.z),.66*SPOTS,SPOTS))
      pose.position.set(x,y+.012,z)
      pose.quaternion.setFromUnitVectors(up,normal.set(-tilt[0],1,-tilt[1]).normalize()).multiply(turn.setFromAxisAngle(up,at.turn))
      pose.scale.set(size,1,size)
      pose.updateMatrix()
      putMatrix(mesh,i,pose.matrix)
    }
    mesh.instanceMatrix.clearUpdateRanges()
    mesh.instanceMatrix.addUpdateRange(0,16*mesh.count)
    mesh.instanceMatrix.needsUpdate=true
    mesh.computeBoundingSphere()
  }
}
