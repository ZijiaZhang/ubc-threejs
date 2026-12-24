// The skin of the houses is a large program: Direct3D needs seconds for it.
// Compile it on the driver's own threads before the first house appears, so
// that nobody stands still in the middle of a walk. Until it is there the
// houses stay out of the picture. Only the classic renderer needs this; the
// other two compile in gpu-post.js.
import { BufferAttribute, BufferGeometry, HalfFloatType, Mesh, WebGLRenderTarget } from 'three'

export function outerWarm(scene,{material,renderer,camera,attach,toScreen},done) {
  if (!renderer.isWebGLRenderer) return {wait:()=>Promise.resolve(),start(){}}
  // The same attributes as a tile, or the program would be another one.
  const g=new BufferGeometry()
  g.setAttribute('position',new BufferAttribute(new Float32Array(9),3))
  g.setAttribute('normal',new BufferAttribute(new Int8Array(12),4,true))
  g.setAttribute('finish',new BufferAttribute(new Uint8Array(12),4,true))
  g.setAttribute('bakedLight',new BufferAttribute(new Uint8Array(12),4,true))
  const probe=new Mesh(g,material), jobs=new Map()
  probe.castShadow=probe.receiveShadow=true
  let small, active=false
  // What the program depends on besides the material: the screen wants tone
  // mapping, a target does not, and the shadow filter changes with quality.
  const key=target=>[target ? 1 : 0,renderer.shadowMap.enabled,renderer.shadowMap.type,material.version].join()
  function compile(target) {
    const id=key(target)
    if (jobs.has(id)) return jobs.get(id).promise
    const job={ready:false}
    jobs.set(id,job)
    const before=renderer.getRenderTarget(), face=renderer.getActiveCubeFace(), level=renderer.getActiveMipmapLevel()
    try {
      attach?.(material)
      renderer.setRenderTarget(target ? small??=new WebGLRenderTarget(1,1,{type:HalfFloatType}) : null)
      job.promise=renderer.compileAsync(probe,camera,scene).catch(()=>{}).then(()=>{
        job.ready=true
        done?.()
      })
    } catch (error) {
      // Then it is compiled at the first draw, as everything else.
      console.warn('The houses are compiled late',error)
      job.ready=true
      job.promise=Promise.resolve()
    } finally {renderer.setRenderTarget(before,face,level)}
    return job.promise
  }
  const hook=scene.onBeforeRender
  scene.onBeforeRender=function(r,s,view,target) {
    hook?.apply(this,arguments)
    if (r!==renderer || !active || !view.isPerspectiveCamera) return
    const ready=jobs.get(key(target))?.ready ?? false
    material.visible=ready
    if (!ready) setTimeout(()=>compile(!!target),0)
  }
  return {
    // From the first tile on, so that a walk elsewhere pays nothing.
    start() {active=true},
    // For a landing, behind the loading screen: the program of the picture that
    // comes next. A phone in the lower quality draws straight to the screen.
    wait() {
      active=true
      return compile(!toScreen?.())
    },
  }
}
