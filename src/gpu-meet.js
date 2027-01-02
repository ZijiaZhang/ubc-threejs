// Only while a film gets its way ready behind the title card (film.js survey()).
// A mesh costs most in the picture that first draws it: its buffers go to the
// graphics card, its record is made. Here each mesh is drawn once for the camera
// and once for each level of the sun wherever it stands, and what was drawn
// before is left out, so that such a picture takes no longer than what is new in
// it. Nobody sees these pictures.
//
// It stands before the culling of three.js, as gpu-budget.js does on a phone.
const MOST=300                      // new meshes in one picture of a view
export function firstMeeting(renderer,camera,shadow) {
  const pipeline=renderer.drawingPipeline
  if (typeof pipeline?.isCulled!=='function') return null
  let cull=null                     // what stood there when the film took over, the test of gpu-hidden.js with it
  let met=new WeakMap(), left=0, count=[0,0,0]
  function isCulled(object,view) {
    const v=view===camera ? 0 : view===shadow.getCamera(0) ? 1 : view===shadow.getCamera(1) ? 2 : -1
    if (v<0) return cull.call(this,object,view)
    const {geometry}=object, corners=geometry.attributes.atlasUV ?? geometry.attributes.position
    let row=met.get(object)
    if (row?.corners!==corners) met.set(object,row={corners,views:0})
    if (row.views&1<<v) return true
    if (count[v]>=MOST) {
      left++
      return true
    }
    count[v]++
    row.views|=1<<v
    return false
  }
  return {
    on(value) {
      if (value && !cull) {cull=pipeline.isCulled;pipeline.isCulled=isCulled}
      else if (!value && cull) {pipeline.isCulled=cull;cull=null}
      left=0
      count=[0,0,0]
    },
    // Before each picture. Returns how much the last one had that was new or had to leave out.
    next() {
      const news=left+count[0]+count[1]+count[2]
      left=0
      count=[0,0,0]
      return news
    },
  }
}
