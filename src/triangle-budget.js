import { DoubleSide } from 'three'

// The same mesh can be submitted in two cascades, in a reflection and in
// the main view. Count actual GPU submissions, including instancing, rather
// than the size of the resident geometry bank.
const target=4_000_000

export function triangleBudget(renderer,scene,camera) {
  const info=renderer.info.render
  const frame={main:0,shadow:0,reflection:0}
  const lawns=[]
  let lastShadow=0
  function fitGrass() {
    // r187 has finished frustum culling and sorting before rendering shadows.
    // Read, but never mutate, the render list. Keep a reserve for post FX.
    const list=renderer.renderLists.get(scene,0)
    let available=target-128-Math.max(lastShadow,info.triangles)
    lawns.length=0
    for (const items of [list.opaque,list.transparent,list.transmissive]) {
      for (const {object,geometry,group,material} of items) {
        if (!object.isMesh) continue
        const turf=object.userData.turf
        if (turf) {
          turf.limit=turf.select(camera)
          if (!turf.limit) continue
          turf.distance=turf.box.distanceToPoint(camera.position)
          lawns.push(turf)
          available-=turf.limit/3*turf.count
        } else {
          const size=group?.count ?? geometry.index?.count ?? geometry.attributes.position.count
          const passes=material.transparent && material.side===DoubleSide && !material.forceSinglePass ? 2 : 1
          available-=size/3*(object.isInstancedMesh ? object.count : 1)*passes
        }
      }
    }
    if (available>=0) return
    // Release whole blade layers, farthest first. Keep the base blades
    // and never truncate a surface mesh or a blade part-way through.
    lawns.sort((a,b)=>b.distance-a.distance)
    for (const turf of lawns) {
      for (let j=turf.cuts.length-1;j>0;j--) {
        const cut=turf.cuts[j-1].count
        if (cut>=turf.limit) continue
        available+=(turf.limit-cut)/3*turf.count
        turf.limit=cut
        if (available>=0) return
      }
    }
  }
  const shadows=renderer.shadowMap, render=shadows.render
  shadows.render=function(lights,world,view) {
    if (world!==scene || view!==camera) return render.apply(this,arguments)
    const before=info.triangles, refresh=this.needsUpdate
    render.apply(this,arguments)
    frame.shadow=info.triangles-before
    // Keep the last cost when using cached shadows, otherwise grass density
    // would change every time a shadow refresh was skipped.
    if (refresh) lastShadow=frame.shadow
    fitGrass()
  }
  return {
    begin(){ frame.shadow=0 },
    finish(primary) {
      frame.main=primary-frame.shadow
      frame.reflection=info.triangles-primary
      return frame
    }
  }
}
