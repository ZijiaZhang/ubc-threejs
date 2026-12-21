// Both renderers use the same TSL scene, streaming data and display settings.
import * as T from 'three/webgpu'
import { engine } from './gpu-mode.js'
import { mobile } from './device.js'
import { sizeFor } from './display.js'
import { panorama } from './light.js'
import { gpuField } from './gpu-field.js'
import { gpuAtlas } from './gpu-atlas.js'
import { gpuReflections } from './gpu-reflections.js'
import { gpuStreet } from './gpu-street.js'
import { gpuHorizon } from './gpu-horizon.js'
import { gpuGround } from './gpu-ground.js'
import { gpuPlants } from './gpu-plants.js'
import { gpuArchitecture } from './gpu-architecture.js'
import { gpuPost } from './gpu-post.js'
import { features, disabled, enabledEffects } from './features.js'

// Reload into a fresh canvas and resource pool. Retain only the walking
// position (including the floor in stacked spaces), lens direction and settings.
function enableSwap(state,view,first,params) {
  const values=params.get('pose')?.split(',')
  if (!params.has('menu') && values?.length===5 && values.every(v=>v && Number.isFinite(Number(v)))) {
    const [x,landing,z,yaw,pitch]=values.map(Number)
    if (Math.max(Math.abs(x),Math.abs(landing),Math.abs(z))<5000 && Math.abs(pitch)<=Math.PI/2)
      Object.assign(first,{x,landing,z,yaw,pitch})
  }
  const button=document.getElementById('swap-renderer')
  button.parentElement.hidden=false
  button.textContent=engine==='webgpu'?'切到 WebGL 2':'切到 WebGPU'
  button.onclick=()=>{
    if (state.busy) return
    const {x,y,z}=view.position
    const query=new URLSearchParams({
      renderer:engine==='webgpu'?'webgl2':'webgpu',
      place:state.place,pose:[x,y,z,view.yaw,view.pitch].join(','),debug:Number(state.debug),
      light:state.light,range:state.range,quality:state.high?'high':'low',scale:state.scale,
      aa:state.aa,reflection:state.reflection,bake:state.baked?'on':'off',
      off:disabled(state.features).join(','),on:enabledEffects(state.features).join(',')
    })
    for (const key of ['inspect','v']) if (params.has(key)) query.set(key,params.get(key))
    location.replace('?'+query)
  }
}

function sceneMaterials(field,street,reflection,atlas) {
  const ground=gpuGround(), plants=gpuPlants(), architecture=gpuArchitecture(reflection,atlas,field)
  function convert(mesh,source) {
    if (!source || source.isNodeMaterial) return source
    const material=ground(mesh,source) ?? architecture(mesh,source) ?? plants(mesh,source) ?? source
    field.apply(material,source,mesh)
    street.apply(material,source)
    return material
  }
  const converted=new WeakMap()
  return mesh=>{
    if (!mesh.isMesh || converted.get(mesh)===mesh.material) return
    mesh.material=Array.isArray(mesh.material) ? mesh.material.map(m=>convert(mesh,m)) : convert(mesh,mesh.material)
    converted.set(mesh,mesh.material)
  }
}

export async function comparisonView(canvas,scene,camera,fail) {
  const native=engine==='webgpu'
  if (native && !navigator.gpu) throw new Error('当前浏览器没有提供 WebGPU，请使用支持 WebGPU 的浏览器和 HTTPS')
  const renderer=new T.WebGPURenderer({
    canvas,forceWebGL:!native,antialias:false,powerPreference:'high-performance'
  })
  await renderer.init()
  if (native ? !renderer.backend.isWebGPUBackend : !renderer.backend.isWebGLBackend) {
    renderer.dispose()
    throw new Error('无法启动所选渲染器 '+(native?'WebGPU':'WebGL 2'))
  }
  renderer.onDeviceLost=()=>{
    renderer.setAnimationLoop(null)
    fail(new Error('图形设备已断开，请重新载入'))
  }
  // All campus texture loaders use the same small capabilities interface.
  renderer.capabilities={getMaxAnisotropy:()=>Math.min(16,renderer.getMaxAnisotropy())}
  renderer.toneMapping=T.ACESFilmicToneMapping
  renderer.shadowMap.enabled=features.shadows
  renderer.shadowMap.type=T.PCFShadowMap
  camera.coordinateSystem=renderer.coordinateSystem
  const sun=new T.DirectionalLight(), fill=new T.HemisphereLight(0xb1d7ff,0xf4cda2)
  sun.castShadow=features.shadows
  const shadow=sun.shadow
  shadow.autoUpdate=false
  shadow.normalBias=.032
  shadow.bias=-.00015
  Object.assign(shadow.camera,{left:-38,right:38,bottom:-38,top:38,near:1,far:245})
  if (mobile) {
    shadow.camera.layers.enable(1)
    sun.layers.enable(2)
    fill.layers.enable(2)
  }
  shadow.camera.updateProjectionMatrix()
  scene.add(sun,sun.target,fill)
  scene.fog=new T.Fog(0xc6dae3,48,745)
  const direction=new T.Vector3(), horizon=gpuHorizon(scene)
  // The light moves with the viewer. Shadow-caster streaming needs the
  // direction toward the sun, independent of the camera-relative origin.
  sun.userData.campusDirection=direction
  const reflection=gpuReflections(renderer,scene,camera)
  const field=gpuField(scene,renderer), street=gpuStreet(scene)
  const atlas=gpuAtlas(scene,renderer,field)
  const prepareMaterial=sceneMaterials(field,street,reflection,atlas)
  const post=gpuPost(renderer,scene,camera,sun)
  let high,scale,display,aa='auto'
  function invalidate(probes=false) {
    shadow.needsUpdate=sun.castShadow
    if (probes) {
      post.reset()
      reflection.invalidate()
    }
  }
  function configurePost() {
    post.configure(high,aa,display)
    renderer.toneMappingExposure=sun.userData.night ? (display.effects.exposure?1.72:2.34) : sun.userData.gold?1.08:1.04
  }
  function resize() {
    if (!innerWidth || !innerHeight) return
    const {width,height,limited}=sizeFor(high,scale,8192)
    camera.aspect=innerWidth/innerHeight
    camera.fov=camera.aspect<.9 ? 72 : T.MathUtils.clamp(T.MathUtils.radToDeg(2*Math.atan(1.58/camera.aspect)),48,62)
    camera.updateProjectionMatrix()
    if (canvas.width!==width || canvas.height!==height) renderer.setDrawingBufferSize(width,height,1)
    display={width,height,limited}
    configurePost()
    invalidate()
  }
  const light={
    reflection, resize, invalidate, display:()=>display,
    // Per-mesh inputs become available when the streamed geometry joins the
    // scene. Attach the lighting nodes once there, before its first draw.
    attach(){},bind:atlas.bind,refreshProbes:reflection.invalidate,configurePost,
    prepare(point,distant) {
      atlas.update(point)
      return field.update(point,distant)
    },
    stream(view,distant) {
      const changed=atlas.stream(view)
      return field.stream(view,distant) || changed
    },
    bake(value){field.enabled(value);atlas.enabled(value);invalidate(true)},
    quality(detail,distant,mode=aa,next=scale) {
      high=detail
      scene.fog.near=distant?48:39
      scene.fog.far=distant?745:555
      const size=high ? mobile?2048:4096 : mobile?1024:2048
      shadow.mapSize.set(size,size)
      this.graphics(mode,next)
    },
    graphics(mode,next) {aa=mode;scale=next;resize()},
    async setSky(key,point,distant) {
      const gi=field.select(key,point,distant)
      const [{texture,angle}, {azimuth,elevation}]=await Promise.all([panorama(key,gi),gi,street.select(key)])
      atlas.select(key,point)
      reflection.select(key)
      const night=key==='night', gold=key==='gold'
      scene.background?.dispose()
      scene.environment=scene.background=texture
      scene.environmentRotation.y=scene.backgroundRotation.y=angle-azimuth
      scene.backgroundIntensity=night ? .048 : gold ? .59 : .69
      scene.environmentIntensity=night ? .057 : gold ? .16 : .265
      scene.fog.color.set(night?0x243651:gold?0xeabda1:0xb8d1dd)
      sun.userData.night=night
      sun.userData.gold=gold
      configurePost()
      direction.set(Math.cos(azimuth)*Math.cos(elevation),Math.sin(elevation),Math.sin(azimuth)*Math.cos(elevation))
      if (night) sun.color.setRGB(.38,.60,1)
      else if (gold) sun.color.setRGB(1,.361,.104)
      else sun.color.set(0xffe3ba)
      sun.intensity=night ? .145 : gold ? 7.6 : 6.6
      fill.color.set(night?0xa2c5ff:gold?0xb1d7ff:0xbfdfff)
      fill.groundColor.set(night?0x8d8176:0xf4cda2)
      fill.intensity=night ? .09 : gold ? .425 : .42
      reflection.evening.value=night ? 1 : gold ? .53 : 0
      reflection.night.value=Number(night)
      invalidate(true)
    },
    async compile(reflect,key) {
      horizon.update(camera.position,key)
      reflect(camera,false,key,true)
      scene.traverse(prepareMaterial)
      sun.target.position.copy(camera.position)
      sun.position.copy(camera.position).addScaledVector(direction,120)
      scene.updateMatrixWorld()
      camera.updateMatrixWorld()
      await post.compile()
      invalidate()
    },
    draw(reflect,key) {
      horizon.update(camera.position,key)
      reflect(camera,false,key,true)
      scene.traverse(prepareMaterial)
      if (sun.target.position.distanceToSquared(camera.position)>16) invalidate()
      if (shadow.needsUpdate || !sun.castShadow) {
        sun.target.position.copy(camera.position)
        sun.position.copy(camera.position).addScaledVector(direction,120)
      }
      display.shadowUpdated=shadow.needsUpdate
      reflection.draw(high,key,shadow.needsUpdate)
      display.glassWalls=reflection.walls?.uniforms.wallCount.value ?? 0
      post.draw()
    }
  }
  return {renderer,light,enableSwap}
}
