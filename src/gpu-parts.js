// One mesh, many draws. A forest of ninety kinds at five distances was eight hundred
// meshes, and three.js spends about twenty microseconds on each of them. Here all
// kinds that share their pictures are one mesh with one set of corners, and
// `mesh.userData.parts` says what to draw of it: [corners, trees, first corner,
// first tree, throws a shadow (true, or on phones a sum: 1 into the near map of the sun, 2 into the far one, 4 into them alone), sphere, corners in the shadow,
// square of ground, see gpu-hidden.js, a buffer of its own for its rows (the lawn)]. A sphere may be a box as well. Neighbours in the list that follow on each other are one call. The pipeline, the textures and the buffers are set
// once by three.js; every further part is a single call on the same pass.
// WebGPU only: the first tree reaches the shader as part of instanceIndex.
import { Frustum, Matrix4 } from 'three/webgpu'
import { has, r187, usual } from './gpu-internals.js'
import { squares } from './gpu-hidden.js'
import { isLean } from './lean.js'

let ready=false
// Whether meshes in parts can be drawn at all.
export const inParts=()=>ready && !new URLSearchParams(location.search).has('apart')

// Is any part of this mesh to be drawn by this camera? Asked before three.js sets the mesh up (gpu-steady.js): most
// kinds of tree have none in the picture, and each of them cost as much as one that has.
export let drawsAny=()=>true

export function partDraws(renderer) {
  const {backend,info}=renderer, whole=backend._draw
  if (!r187 || !has(backend,'_draw') || !has(info,'update')) return usual('draws in parts')
  const frustum=new Frustum(), both=new Matrix4()
  let seenBy=null, seenAt=-1, mark=0
  // Many kinds stand on one square and share its ball, which is asked once for each camera.
  const out=ball=>{
    if (ball.askedIn===mark) return ball.outside
    ball.askedIn=mark
    return ball.outside=!(ball.isBox3 ? frustum.intersectsBox(ball) : frustum.intersectsSphere(ball))
  }
  const look=camera=>{
    if (seenBy===camera && seenAt===info.calls) return
    frustum.setFromProjectionMatrix(both.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse),camera.coordinateSystem,camera.reversedDepth)
    seenBy=camera
    seenAt=info.calls
    mark++
  }
  drawsAny=(parts,camera,shadow)=>{
    if (camera.isArrayCamera) return true
    look(camera)
    const into=shadow&&camera.right-camera.left>200?2:1
    for (let i=0;i<parts.length;i++) {
      const p=parts[i], sphere=p[5], casts=p[4]
      if (sphere && (sphere.askedIn===mark ? sphere.outside : out(sphere))) continue
      if (shadow ? casts!==true && !(casts&into) : casts!==true && casts&4) continue
      if (p[7] && !shadow && squares.hides(p[7],camera)) continue
      return true
    }
    return false
  }
  const nothing={vertexCount:3,firstVertex:0,instanceCount:0,firstInstance:0}      // three.js only sets the pass up
  backend._draw=function(ro,count,data,pipeline,bindings,buffers,params,pass,...more) {
    const {parts}=ro.object.userData
    if (!parts) return whole.call(this,ro,count,data,pipeline,bindings,buffers,params,pass,...more)
    const {camera}=ro, shadow=!!ro.material.isShadowPassMaterial, few=shadow||isLean(), cull=!camera.isArrayCamera
    const into=shadow&&camera.right-camera.left>200?2:1      // the two maps of the sun: 90 to 120 m and 320 to 440 m wide
    if (cull) look(camera)
    let own=-1, held=null, begun=false, run=0, first=0, begins=0, faces=0
    const flush=()=>{if (run) pass.drawIndexed(faces,run,begins,0,first);run=0}
    for (let i=0;i<parts.length;i++) {
      // Most of them are elsewhere: the place is asked before the rest is read.
      const p=parts[i], sphere=p[5]
      if (cull && sphere && (sphere.askedIn===mark ? sphere.outside : out(sphere))) continue
      const casts=p[4]
      if (shadow ? casts!==true && !(casts&into) : casts!==true && casts&4) continue
      const square=p[7]
      if (square && !shadow && squares.hides(square,camera)) continue
      const all=p[0], trees=p[1], start=p[2], from=p[3], dark=p[6], rows=p[8], corners=few&&dark!==undefined?Math.min(dark,all):all
      if (!begun) {
        begun=true
        whole.call(this,ro,count,data,pipeline,bindings,buffers,nothing,pass,...more)
      }
      if (rows) {
        if (own<0) own=buffers.findIndex(b=>b===ro.object.instanceMatrix || b.array===ro.object.instanceMatrix.array)
        if (held!==rows) {flush();pass.setVertexBuffer(own,held=rows)}
      }
      if (run && faces===corners && begins===start && first+run===from) run+=trees
      else {
        flush()
        run=trees;first=from;begins=start;faces=corners
      }
      info.render.triangles+=corners/3*trees
    }
    flush()
    if (held) more[0].attributes[own]=null      // three.js remembers which buffers are set
  }
  return ready=true
}
