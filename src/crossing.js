// A building changes between its far and its near version while the visitor walks. For
// most of a second both stand there, each in pixels of its own, and nothing jumps.
//
// The shader of a facade is the largest of the campus. One more of its kind that can
// leave out pixels would cost a phone about a second of its start for each layout, and
// the discard in all facades would cost it speed in every picture. So the facades
// stay as they are, and something else holds the pixels: the shield, the same corners a
// hair nearer to the eye, without colour, with a small shader that leaves out more and more
// (or fewer and fewer) pixels of a fixed pattern. Behind it the depth test does the rest.
//
//   first half    the old version, the shield of the new one, the new one:
//                 it comes in where its shield has gone
//   second half   the new version, the shield of the old one, the old one:
//                 what still stands out of the new one goes where the shield has come
//
// Whatever stood there before both is drawn before both, so no pixel is empty.
import * as T from 'three'
import { inView } from './assets.js'
import { gpuMode } from './gpu-mode.js'
import { offer, standIn } from './kinds.js'
import { decodePosition } from './position-pack.js'

// Milliseconds for the two halves. Shares of the distance from the eye: the old version
// steps back so that equal walls belong to the new one, the shield steps forward.
const COME=460, GO=260, BACK=1.0006, FRONT=.9994
const alive=new Set(), eye=new T.Vector3(Infinity,0,0), scaled=new T.Matrix4()
let last=-Infinity, camera=null, material
// Asked for early: the page waits for nothing.
const gpu=gpuMode ? import('./gpu-shield.js') : null

export async function createCrossing(scene) {
  if (gpu) material=(await gpu).shield()
  else {
    material=new T.MeshBasicMaterial({side:T.DoubleSide,colorWrite:false,fog:false})
    material.defaultAttributeValues={positionBits:[0]}
    const share={value:new T.Vector2()}
    material.onBeforeCompile=shader=>{
      decodePosition(shader)
      shader.uniforms.share=share
      shader.fragmentShader='uniform vec2 share;\n'+shader.fragmentShader.replace('#include <clipping_planes_fragment>',`
        if ((fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-share.x)*share.y<0.) discard;`)
    }
    material.userData.share=share
  }
  offer('shield',()=>[standIn('Shield',material,{position:'f32x3'},{receives:false})])

  function guard(mesh) {
    const from=mesh.geometry, g=new T.BufferGeometry()
    for (const key of ['position','positionBits']) if (from.attributes[key]) g.setAttribute(key,from.attributes[key])
    g.setIndex(from.index)
    g.boundingSphere=from.boundingSphere
    const {start,count}=from.drawRange
    g.setDrawRange(start,count)
    const shield=new T.Mesh(g,material)
    shield.name='Shield '+mesh.name
    shield.matrixAutoUpdate=false
    shield.renderOrder=1
    if (Object.hasOwn(mesh,'intersectsFrustum')) shield.intersectsFrustum=mesh.intersectsFrustum
    // [share, side], see gpu-shield.js.
    const share=shield.userData.share=new T.Vector2(0,1)
    if (!gpuMode) shield.onBeforeRender=()=>{
      material.userData.share.value.copy(share)
      material.uniformsNeedUpdate=true
    }
    scene.add(shield)
    return shield
  }
  function drop(row) {
    if (!row.shield) return
    scene.remove(row.shield)
    // Its corners belong to the building, and a phone has no copy of them. The mesh lets go
    // first: the renderer would delete the corners with a geometry that is still in use.
    row.shield.dispatchEvent({type:'dispose'})
    row.shield.geometry.attributes={}
    row.shield.geometry.index=null
    row.shield.geometry.dispose()
    row.shield=null
  }
  function finish(row) {
    if (!alive.delete(row)) return
    drop(row)
    for (const mesh of [row.old,row.fresh]) {
      mesh.renderOrder=0
      mesh.updateMatrix()
      mesh.matrixWorldNeedsUpdate=true
    }
    row.done()
  }
  function step(row,now,jump) {
    const {old,fresh,box:{min,max}}=row, age=now-row.since
    if (jump || age>=COME+GO || !inView(camera,min.x,min.z,max.x,max.z,2)) return finish(row)
    const going=age>=COME, held=going ? old : fresh
    if (!row.shield || row.going!==going) {
      drop(row)
      row.shield=guard(held)
      row.going=going
      old.renderOrder=going ? 2 : 0
      fresh.renderOrder=going ? 0 : 2
    }
    row.shield.userData.share.set(T.MathUtils.smootherstep(going ? (age-COME)/GO : age/COME,0,1),going ? -1 : 1)
    place(old,old,BACK)
    place(row.shield,held,going ? BACK*FRONT : FRONT)
  }
  // The same picture from this eye, a little farther or nearer.
  function place(mesh,like,share) {
    scaled.makeScale(share,share,share).setPosition(eye.x*(1-share),eye.y*(1-share),eye.z*(1-share))
    like.updateMatrix()
    mesh.matrix.multiplyMatrices(scaled,like.matrix)
    mesh.matrixWorldNeedsUpdate=true
  }
  crossings.step=(now,jump)=>{for (const row of [...alive]) step(row,now,jump)}
  return {
    // Both are in the scene. done() takes the old one away, at once if nobody sees it.
    begin(old,fresh,box,done) {
      if (!old) return
      this.end(old)
      this.end(fresh)
      const row={old,fresh,box,done,since:performance.now(),shield:null,going:null}
      alive.add(row)
      if (!camera || row.since-last>250) return finish(row)
      step(row,row.since,false)
    },
    // Whether it stands there beside another version of itself.
    has(mesh) {
      for (const row of alive) if (row.old===mesh || row.fresh===mesh) return true
      return false
    },
    // One of the two is about to go or to serve for something else.
    end(mesh) {
      if (mesh) for (const row of [...alive]) if (row.old===mesh || row.fresh===mesh) finish(row)
    },
  }
}
// At the start of every picture. still: behind the loading screen.
export function crossings(view,still) {
  const now=performance.now(), jump=still || view.position.distanceToSquared(eye)>9
  camera=view
  eye.copy(view.position)
  last=still ? -Infinity : now
  crossings.step?.(now,jump)
}
