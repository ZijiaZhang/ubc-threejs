import { mobile } from './device.js'
import { detail, triangleTarget } from './detail-budget.js'

// Consume Three's already culled draw list. Only the walking camera may
// adjust LOD. A shadow redraw or a cube face must not thin the next frame.
export function gpuBudget(renderer,scene,camera,shadow) {
  const lawns=[]
  const pipeline=renderer.drawingPipeline
  const finish=pipeline.finishRenderList
  let drawing=false, beforeShadow=0
  const frame={main:0,shadow:0,reflection:0}
  const render=renderer.info.render
  const sunView=view=>view===shadow.getCamera(0)||view===shadow.getCamera(1)
  if (mobile) {
    // r187 uses one scratch frustum for every pass. Our building budgets
    // and street-furniture ranges identify the two sun frustums by identity.
    const cull=pipeline.isCulled
    pipeline.isCulled=function(object,view) {
      if (drawing && object.frustumCulled && sunView(view)) {
        return !object.intersectsFrustum(shadow.getFrustum(view===shadow.getCamera(0)?0:1))
      }
      return cull.call(this,object,view)
    }
  }
  scene.onBeforeRender=(_r,_s,view)=>{
    if (drawing && sunView(view)) beforeShadow=render.triangles
  }
  scene.onAfterRender=(_r,_s,view)=>{
    if (drawing && sunView(view)) frame.shadow+=render.triangles-beforeShadow
  }
  pipeline.finishRenderList=function(list) {
    finish.call(this,list)
    if (!drawing || list.scene!==scene || list.camera!==camera) return
    let left=triangleTarget*1e6
    lawns.length=0
    for (const items of [list.opaque,list.transparent,list.transparentDoublePass]) {
      for (const {object,geometry,group} of items) {
        if (!object.isMesh) continue
        const turf=object.userData.turf
        if (!turf) {
          const vertices=group?.count??geometry.index?.count??geometry.attributes.position.count
          left-=vertices/3*(object.isInstancedMesh ? object.count : 1)
          continue
        }
        turf.limit=turf.select(camera)
        if (!turf.limit) continue
        const base=mobile ? (turf.cell===16 ? .44 : .64) : 1
        const fraction=detail<0 ? base*(1+.5*detail) : base+(1-base)*detail
        turf.instances=turf.cell===4 ? turf.count : Math.ceil(fraction*turf.count)
        turf.distance=turf.box.distanceToPoint(camera.position)
        left-=turf.limit/3*turf.instances
        lawns.push(turf)
      }
    }
    if (left>=0) return
    lawns.sort((a,b)=>b.distance-a.distance)
    for (const turf of lawns) {
      for (let j=turf.cuts.length-2;j>=0;j--) {
        const cut=turf.cuts[j].count
        if (cut>=turf.limit) continue
        left+=(turf.limit-cut)/3*turf.instances
        turf.limit=cut
        if (left>=0) return
      }
    }
  }
  return function draw(post,display) {
    frame.shadow=0
    frame.reflection=render.triangles
    drawing=true
    try {post.draw()} finally {drawing=false}
    frame.main=Math.max(0,render.triangles-frame.reflection-frame.shadow)
    display.triangles=frame
    display.triangleTarget=triangleTarget
  }
}
