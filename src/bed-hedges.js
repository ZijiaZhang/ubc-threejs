// Clipped hedges of the beds, local trial: a closed body with the leaf skin of the hedges round the houses, lit like the
// new trees. Lines, widths and heights were estimated by eye from street view (zone/hedges.bin, made by beds/hedges.py).
import * as T from 'three/webgpu'
import { attribute, cameraPosition, cameraViewMatrix, float, normalWorld, positionWorld, smoothstep, varying, vec3, vec4 } from 'three/tsl'
import { LeafLight } from './gpu-plants.js'
import { gpuLeaf } from './gpu-outer-leaf.js'
import { bedsOn } from './beds.js'

export async function createBedHedges(scene) {
  if (!bedsOn) return
  const r=await fetch('./zone/hedges.bin')
  if (!r.ok) return
  const raw=await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), [cells]=new Uint32Array(raw,0,1)
  const m=new T.MeshLambertNodeMaterial()
  m.name='Bed hedges'
  // own: height above the ground as a share, tone of the hedge, how yellow it is
  const own=varying(attribute('own','vec3')), away=positionWorld.sub(cameraPosition).length()
  const base=vec3(.068,.115,.032).mul(own.y.mul(.7).add(.65)).mul(vec3(1.5,1.18,.85).sub(1).mul(own.z).add(1))
  const skin=gpuLeaf({mask:float(1),base,n:normalWorld,P:positionWorld,distance:away})
  m.colorNode=skin.color.mul(smoothstep(-.05,.45,own.x).mul(.5).add(.5))
  m.normalNode=cameraViewMatrix.mul(vec4(normalWorld.add(skin.bump).normalize(),0)).xyz.normalize()
  const open=smoothstep(0,.8,own.x)
  m.setupLightingModel=()=>new LeafLight(vec3(open.mul(.75).add(.45)),float(.45),null,float(.05),{open:open.mul(.2).add(.8),glow:float(.12),skin:.018})
  let at=4
  for (let c=0;c<cells;c++) {
    const [n,k]=new Uint32Array(raw,at,2), g=new T.BufferGeometry()
    at+=8
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('own',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,at,k),1));at+=4*k
    g.computeVertexNormals()
    g.computeBoundingSphere()
    const mesh=new T.Mesh(g,m)
    mesh.name='Bed hedges '+c
    mesh.castShadow=mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    scene.add(mesh)
  }
}
