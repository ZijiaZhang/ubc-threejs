import { bakedReflections } from './features.js';
import * as T from 'three';
import { mobile } from './device.js';
import { gpuMode } from './gpu-mode.js';
import { renderCapture } from './atlas-light.js';

// Eight corners of the actual water face in props/0_0_-1.bin, in campus metres.
const height = 86.636962890625;
const rim = [
  [28.835,-51.625], [25.038,-49.607], [24.236,-47.708], [28.508,-39.673],
  [30.531,-39.276], [34.328,-41.295], [35.130,-43.194], [30.858,-51.229]
].map(([x,z]) => new T.Vector3(x,height,z));
const bounds = new T.Box3().setFromPoints(rim);
const center = bounds.getCenter(new T.Vector3());
const mirrorReach = 78;

export function createFountain(scene,renderer,drawMirror) {
  if (bakedReflections || (gpuMode && !drawMirror)) return {uniforms:{basinHeight:{value:height}}};
  const supported = drawMirror || renderer.extensions.has('EXT_color_buffer_float');
  const mirror = new T.PerspectiveCamera();
  const frustum = new T.Frustum(), viewProjection = new T.Matrix4();
  const eye = new T.Vector3(), point = new T.Vector3(), last = new T.Vector3();
  const plane = new T.Plane(), clip = new T.Vector4(), corner = new T.Vector4();
  const uniforms = {
    basinHeight:{value:height}, basinView:{value:new T.Matrix4()},
    basinMap:{value:null}, basinWeight:{value:0}
  };
  let target, lastTime = -Infinity, lastGold, lastAspect, lastFov;
  const lastRotation = new T.Quaternion();

  function frame(camera) {
    mirror.coordinateSystem=camera.coordinateSystem;
    const gpuDepth=mirror.coordinateSystem===T.WebGPUCoordinateSystem;
    mirror.position.copy(eye);
    mirror.position.y = 2*height-eye.y;
    mirror.up.setFromMatrixColumn(camera.matrixWorld,1);
    mirror.up.y *= -1;
    point.setFromMatrixColumn(camera.matrixWorld,2).negate();
    point.y *= -1;
    mirror.lookAt(point.add(mirror.position));
    mirror.updateMatrixWorld();
    mirror.near = camera.near;
    mirror.far = camera.far;
    if (mobile) mirror.layers.set(2);
    else mirror.layers.mask = camera.layers.mask;
    const projection = mirror.projectionMatrix.copy(camera.projectionMatrix);
    const m = projection.elements;
    m[8] *= -1;

    // Spend the texture on the visible part of the pool. Leave a margin for
    // ripple displacement and for head motion between successive captures.
    viewProjection.multiplyMatrices(projection,mirror.matrixWorldInverse);
    let l=1, r=-1, b=1, t=-1;
    for (const p of rim) {
      point.copy(p).applyMatrix4(viewProjection);
      if (point.z < (gpuDepth?0:-1) || point.z > 1) {
        // At the lip the near plane can pass through the octagon.
        l=b=-1; r=t=1;
        break;
      }
      l=Math.min(l,point.x); r=Math.max(r,point.x);
      b=Math.min(b,point.y); t=Math.max(t,point.y);
    }
    if (l>=r || b>=t) return false;
    const sx=2/(r-l+.18), sy=2/(t-b+.18);
    m[0] *= sx; m[8] = (m[8]+(l+r)*.5)*sx;
    m[5] *= sy; m[9] = (m[9]+(b+t)*.5)*sy;

    // Oblique near-plane clipping (Lengyel). Cut just above the highest
    // modelled wave crest so the water never draws into its own reflection.
    plane.setComponents(0,1,0,-height-.016).applyMatrix4(mirror.matrixWorldInverse);
    clip.set(plane.normal.x,plane.normal.y,plane.normal.z,plane.constant);
    const inverse = mirror.projectionMatrixInverse.copy(projection).invert();
    corner.set(Math.sign(clip.x),Math.sign(clip.y),1,1).applyMatrix4(inverse);
    const denom = clip.dot(corner);
    if (denom < .0001) return false;
    // The near plane is z=0 on WebGPU, z=-w on WebGL.
    clip.multiplyScalar((gpuDepth?1:2)/denom);
    m[2]=clip.x; m[6]=clip.y; m[10]=clip.z+(gpuDepth?0:1); m[14]=clip.w;
    inverse.copy(projection).invert();
    return true;
  }

  function capture() {
    const Target=drawMirror?T.RenderTarget:T.WebGLRenderTarget;
    target ??= new Target(mobile?384:576,mobile?192:288,{
      type:T.HalfFloatType, generateMipmaps:true, minFilter:T.LinearMipmapLinearFilter
    });
    const prior = renderer.getRenderTarget();
    const face = renderer.getActiveCubeFace(), level = renderer.getActiveMipmapLevel();
    const shadows = renderer.shadowMap;
    const { autoUpdate,needsUpdate } = shadows;
    const autoClear = renderer.autoClear;
    // All site finishes share a program. Even a disabled branch must unbind
    // its sampler before that texture can become the framebuffer attachment.
    uniforms.basinMap.value = null;
    uniforms.basinWeight.value = 0;
    try {
      shadows.autoUpdate = shadows.needsUpdate = false;
      renderer.autoClear = true;
      renderer.setRenderTarget(target);
      if (drawMirror) drawMirror(mirror);
      else renderCapture(renderer,scene,mirror);
    } finally {
      renderer.setRenderTarget(prior,face,level);
      renderer.autoClear = autoClear;
      shadows.autoUpdate = autoUpdate;
      shadows.needsUpdate = needsUpdate;
    }
    uniforms.basinView.value.multiplyMatrices(mirror.projectionMatrix,mirror.matrixWorldInverse);
    uniforms.basinMap.value = target.texture;
  }

  function reflect(camera,high,gold,defer) {
    uniforms.basinWeight.value = 0;
    if (!high || !supported) {
      if (mobile && target) {
        target.dispose();
        target=uniforms.basinMap.value=null;
        lastTime=-Infinity;
      }
      return;
    }
    camera.updateWorldMatrix(true,false);
    eye.setFromMatrixPosition(camera.matrixWorld);
    const distance = eye.distanceTo(center);
    if (distance>mirrorReach || eye.y<=height+.1) return;
    viewProjection.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
    if (!frustum.setFromProjectionMatrix(viewProjection,camera.coordinateSystem,camera.reversedDepth).intersectsBox(bounds)) return;
    // The first main draw owns creation of the sun's shadow atlas.
    if (!target && scene.children.some(o => o.isSunLight && o.castShadow && !o.shadow.map)) return;
    const now = performance.now(), age = now-lastTime;
    const travel = last.distanceToSquared(eye), turn = lastRotation.angleTo(camera.quaternion);
    const moved = travel>.0001 || turn>.01;
    const changed=!target || gold!==lastGold || lastAspect!==camera.aspect || lastFov!==camera.fov;
    let captured=false;
    // Reproject the previous capture while the sun atlas is being drawn.
    // Use local environment reflections after a camera cut or a sky swap.
    if (mobile && (defer || renderer.shadowMap.needsUpdate || age<110)) {
      if (changed || travel>4 || turn>.45) return;
    } else if (changed ||
        travel>.25 || turn>.11 || age>(moved ? (distance>35 ? 96 : 44) : 400)) {
      if (!frame(camera)) return;
      capture();
      captured=true;
      lastTime=now; lastGold=gold; lastAspect=camera.aspect; lastFov=camera.fov;
      last.copy(eye);
      lastRotation.copy(camera.quaternion);
    }
    uniforms.basinWeight.value = 1-T.MathUtils.smoothstep(distance,48,mirrorReach);
    return captured;
  }
  return {uniforms,reflect};
}
