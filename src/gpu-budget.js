import { mobile } from './device.js'
import { lod } from './lod.js'
import { lap } from './frame-notes.js'

// Measure the work of each pass without changing LOD on shadow redraws.
export function gpuBudget(renderer,scene,shadow) {
  const pipeline=renderer.drawingPipeline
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
    lap('before a pass')
    if (drawing && sunView(view)) beforeShadow=render.triangles
  }
  scene.onAfterRender=(_r,_s,view)=>{
    lap(sunView(view) ? 'shadow pass' : 'main pass')
    if (drawing && sunView(view)) frame.shadow+=render.triangles-beforeShadow
  }
  return function draw(post,display) {
    frame.shadow=0
    frame.reflection=render.triangles
    drawing=true
    lap('preparing')
    try {post.draw()} finally {drawing=false}
    lap('effects')
    frame.main=Math.max(0,render.triangles-frame.reflection-frame.shadow)
    display.triangles=frame
    display.lod=lod
  }
}
