// Paired renderer test. Only the backend varies between these two routes.
// Keep WebGL-only GLSL, probes, light atlases and post passes out of both.
import * as T from 'three/webgpu'
import { engine } from './gpu-mode.js'
import { mobile } from './device.js'
import { sizeFor } from './display.js'
import { panorama } from './light.js'
import { json } from './assets.js'
import { gpuGround } from './gpu-ground.js'
import { gpuPlants } from './gpu-plants.js'
import { gpuArchitecture } from './gpu-architecture.js'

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
      light:state.light,range:state.range,quality:state.high?'high':'low',scale:state.scale
    })
    for (const key of ['inspect','v']) if (params.has(key)) query.set(key,params.get(key))
    location.replace('?'+query)
  }
}

function sceneMaterials() {
  const ground=gpuGround(), plants=gpuPlants(), architecture=gpuArchitecture()
  function convert(mesh,source) {
    if (!source || source.isNodeMaterial) return source
    return ground(mesh,source) ?? architecture(mesh,source) ?? plants(mesh,source) ?? source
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
  renderer.capabilities={getMaxAnisotropy:()=>Math.min(8,renderer.getMaxAnisotropy())}
  renderer.toneMapping=T.ACESFilmicToneMapping
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFShadowMap
  camera.coordinateSystem=renderer.coordinateSystem
  const sun=new T.DirectionalLight(), fill=new T.HemisphereLight(0xb1d7ff,0xf4cda2)
  sun.castShadow=true
  const shadow=sun.shadow
  shadow.autoUpdate=false
  shadow.normalBias=.032
  shadow.bias=-.00015
  Object.assign(shadow.camera,{left:-38,right:38,bottom:-38,top:38,near:1,far:245})
  if (mobile) shadow.camera.layers.enable(1)
  shadow.camera.updateProjectionMatrix()
  scene.add(sun,sun.target,fill)
  scene.fog=new T.Fog(0xc6dae3,48,745)
  const direction=new T.Vector3(), prepareMaterial=sceneMaterials()
  const reflection={uniforms:{},evening:{value:0},night:{value:0},walls:null}
  const field=json('./finishes/field/index.json?layout=ground16-v1')
  let high,scale,display
  function invalidate() {shadow.needsUpdate=true}
  function resize() {
    if (!innerWidth || !innerHeight) return
    const {width,height,limited}=sizeFor(high,scale,8192)
    camera.aspect=innerWidth/innerHeight
    camera.fov=camera.aspect<.9 ? 72 : T.MathUtils.clamp(T.MathUtils.radToDeg(2*Math.atan(1.58/camera.aspect)),48,62)
    camera.updateProjectionMatrix()
    if (canvas.width!==width || canvas.height!==height) renderer.setDrawingBufferSize(width,height,1)
    display={width,height,limited,aa:'off',effects:{},effectsSupported:false}
    invalidate()
  }
  const noop=()=>{}
  const light={
    reflection, resize, invalidate, display:()=>display,
    attach:noop, bind:noop, prepare:noop, bake:noop, refreshProbes:noop, configurePost:noop, stream:()=>false,
    quality(detail,distant,aa,next=scale) {
      high=detail
      scene.fog.near=distant?48:39
      scene.fog.far=distant?745:555
      const size=high?2048:1024
      shadow.mapSize.set(size,size)
      this.graphics(aa,next)
    },
    graphics(aa,next) {scale=next;resize()},
    async setSky(key) {
      const [azimuth,elevation]=(await field).gi.lights[key].map(T.MathUtils.degToRad)
      const {texture,angle}=await panorama(key,{azimuth,elevation})
      const night=key==='night', gold=key==='gold'
      scene.background?.dispose()
      scene.environment=scene.background=texture
      scene.environmentRotation.y=scene.backgroundRotation.y=angle-azimuth
      scene.backgroundIntensity=night ? .048 : gold ? .59 : .69
      scene.environmentIntensity=night ? .057 : gold ? .16 : .265
      scene.fog.color.set(night?0x243651:gold?0xeabda1:0xb8d1dd)
      renderer.toneMappingExposure=night?2.34:gold?1.08:1.04
      direction.set(Math.cos(azimuth)*Math.cos(elevation),Math.sin(elevation),Math.sin(azimuth)*Math.cos(elevation))
      if (night) sun.color.setRGB(.38,.60,1)
      else if (gold) sun.color.setRGB(1,.361,.104)
      else sun.color.set(0xffe3ba)
      sun.intensity=night ? .145 : gold ? 7.6 : 6.6
      fill.color.set(night?0xa2c5ff:gold?0xb1d7ff:0xbfdfff)
      fill.groundColor.set(night?0x8d8176:0xf4cda2)
      fill.intensity=night ? .16 : gold ? .88 : 1.04
      reflection.evening.value=night ? 1 : gold ? .53 : 0
      reflection.night.value=Number(night)
      invalidate()
    },
    draw(reflect,key) {
      reflect(camera,false,key,true)
      scene.traverse(prepareMaterial)
      if (sun.target.position.distanceToSquared(camera.position)>16) invalidate()
      if (shadow.needsUpdate) {
        sun.target.position.copy(camera.position)
        sun.position.copy(camera.position).addScaledVector(direction,120)
      }
      display.shadowUpdated=shadow.needsUpdate
      renderer.render(scene,camera)
    }
  }
  return {renderer,light,enableSwap}
}
