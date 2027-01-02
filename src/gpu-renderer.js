// The WebGPU renderer: TSL scene, streaming data and display settings.
import { limits } from './power.js'
import { card } from './shoot-table.js'
import { dawnSun, dawnStrength } from './dawn.js'
import { spanOf } from './far-view.js'
import { wholePictures } from './gpu-views.js'
import { packPictures } from './pack-pictures.js'
import { packOnCard } from './gpu-bc7.js'
import { cardIs } from './squeeze.js'
import * as T from 'three/webgpu'
import { Fn, acesFilmicToneMapping, uniform, vec3 } from 'three/tsl'
import { SunLight } from 'three/addons/lights/SunLight.js'
import { SunLightNode } from 'three/addons/lights/SunLightNode.js'
import { gpuBudget } from './gpu-budget.js'
import { partDraws } from './gpu-parts.js'
import { swiftDraws } from './gpu-swift.js'
import { steadyDraws } from './gpu-steady.js'
import { shaderWriter } from './gpu-writer.js'
import { firstMeeting } from './gpu-meet.js'
import { releaseUploads } from './gpu-release.js'
import { campusSun } from './gpu-sun.js'
import { drawFarSun, selectFarSun } from './gpu-sun-far.js'
import { selectAir } from './tree-air.js'
import { pipelineSamples } from './gpu-warmup.js'
import { gpuGate } from './gpu-gate.js'
import { quickPadding } from './gpu-pad.js'
import { plainShadows } from './gpu-shadow-plain.js'
import { keepPipelines, steadyFunctions, steadyOrder } from './gpu-keep.js'
import { countPipelines } from './gpu-made.js'
import { pictured, setGate } from './arrival.js'
import { mobile } from './device.js'
import { rough, sparing, startLook } from './tier.js'
import { fixedSize, shadowSize, sizeFor } from './display.js'
import { lodParam } from './lod.js'
import { compileProgress } from './loading.js'
import { floorPass, panorama } from './light.js'
import { breathe } from './air.js'
import { airNode } from './gpu-air.js'
import { gpuField } from './gpu-field.js'
import { gpuAtlas } from './gpu-atlas.js'
import { gpuReflections } from './gpu-reflections.js'
import { gpuMirrorPass } from './gpu-room-mirror.js'
import { patientPipelines } from './gpu-patience.js'
import { gpuStreet } from './gpu-street.js'
import { gpuHorizon } from './gpu-horizon.js'
import { gpuGround } from './gpu-ground.js'
import { gpuShoreSkins } from './gpu-shore-skins.js'
import { gpuPlants } from './gpu-plants.js'
import { gpuArchitecture } from './gpu-architecture.js'
import { gpuPost } from './gpu-post.js'
import { hiddenObjects } from './gpu-hidden.js'
import { openEye } from './gpu-effects.js'
import { oneKind, shareEmpty } from './gpu-one-kind.js'
import { sunFilter } from './gpu-penumbra.js'
import { features, featureLists, bakedReflections } from './features.js'
import { adaptEyes, eyes, SHORT } from './eyes.js'
import { fast, whole, keepFast, leavesLast, tilePairs, solidTiles } from './fast.js'

// Reload into a fresh canvas and resource pool. Retain only the walking
// position (including the floor in stacked spaces), lens direction and settings.
export function reloadView(state,view) {
    const params=new URLSearchParams(location.search)
    const {x,y,z}=view.free && view.left || view.position, {off,on}=featureLists(state.features)
    const query=new URLSearchParams({
      place:state.place,pose:[x,y,z,view.yaw,view.pitch].join(','),debug:Number(state.debug),
      light:state.light,range:state.range,quality:state.high?'high':'low',scale:state.scale,
      aa:state.aa,pixels:state.pixels,shadow:state.shadow,lod:lodParam(state.lod),reach:state.reach,textures:state.textures,reflection:state.reflection,bake:state.baked?'on':'off',
      off,on
    })
    for (const key of ['inspect','v']) if (params.has(key)) query.set(key,params.get(key))
    location.replace('?'+keepFast(query))
}

// The order of three.js, with the plants in `late` behind everything else of
// their group and render order. Among themselves both halves keep their order.
const leavesBehind=late=>(a,b)=>{
  if (a.groupOrder!==b.groupOrder) return a.groupOrder-b.groupOrder
  if (a.renderOrder!==b.renderOrder) return a.renderOrder-b.renderOrder
  const wait=late ? late.has(a.material)-late.has(b.material) : 0
  if (wait) return wait
  // The trees behind the walls, which hide much of them.
  const planted=!!a.object.userData.parts-!!b.object.userData.parts
  if (planted) return planted
  const far=(a.object.userData.behind??0)-(b.object.userData.behind??0)
  if (far) return far
  if (a.z!==b.z) return a.z-b.z
  return a.id-b.id
}

// late: with ?fast=1 on a phone, the set that collects the plant materials
// that can discard, else null.
function sceneMaterials(field,street,reflection,late) {
  const ground=gpuGround(), plants=gpuPlants(), architecture=gpuArchitecture(reflection)
  const shore=gpuShoreSkins()
  // With ?fast=1 on a phone: a street material and its copy without the
  // distance fade. Both know the pair. A material made while mirrors were
  // live has none (null) and keeps its fade.
  const twins=new WeakMap()
  function convert(mesh,source) {
    if (!source || source.isNodeMaterial) {
      // The new trees bring their own shaders.
      if (late && source && (source.alphaTest>0 || source.maskNode)) late.add(source)
      if (source?.userData.campusLight) { field.apply(source,source,mesh);street.apply(source,source) }
      return source
    }
    let material=ground(mesh,source) ?? shore(mesh,source) ?? architecture(mesh,source)
    if (material==null) {
      material=plants(mesh,source) ?? source
      if (late && material!==source && (material.alphaTest>0 || material.maskNode)) late.add(material)
    }
    field.apply(material,source,mesh)
    street.apply(material,source)
    if (tilePairs && material.name==='GPU site' && !material.transparent && !twins.has(material)) {
      // The copy is made in the same call and from the same source as the
      // first, so the baked light of both is the same, or never.
      let pair=null
      if (solidTiles()) {
        const solid=architecture(mesh,source,true)
        field.apply(solid,source,mesh)
        street.apply(solid,source)
        pair={masked:material,solid}
        twins.set(solid,pair)
      }
      twins.set(material,pair)
    }
    return material
  }
  // props.js says for each street tile whether all of it lies inside the start
  // of its fade. There the copy without the discard gives the same pixels.
  function choose(mesh) {
    const solid=mesh.userData.solidSite
    if (solid===undefined) return
    const now=mesh.material
    if (Array.isArray(now)) {
      for (let i=0;i<now.length;i++) {
        const pair=twins.get(now[i])
        if (pair) now[i]=solid ? pair.solid : pair.masked
      }
    } else {
      const pair=twins.get(now)
      if (!pair) return
      mesh.material=solid ? pair.solid : pair.masked
      converted.set(mesh,mesh.material)
    }
  }
  const converted=new WeakMap()
  function prepare(mesh) {
    if (!mesh.isMesh) return
    if (converted.get(mesh)!==mesh.material) {
      mesh.material=Array.isArray(mesh.material) ? mesh.material.map(m=>convert(mesh,m)) : convert(mesh,mesh.material)
      converted.set(mesh,mesh.material)
    }
    if (tilePairs) choose(mesh)
    oneKind(mesh)
  }
  prepare.twin=material=>{
    const pair=twins.get(material)
    return pair && (pair.masked===material ? pair.solid : pair.masked)
  }
  return prepare
}

// A layer with the two lights in it and nothing to draw.
const LIGHTS=9
export async function comparisonView(canvas,scene,camera,lost) {
  if (!navigator.gpu) throw new Error('This browser has no WebGPU. Please update it, or open the walk in a recent Chrome, Edge or Safari.')
  // The TSL scene pass calls compileAsync internally with its own render
  // target. Forward the renderer's work counts without a second compile.
  class WalkRenderer extends T.WebGPURenderer {
    compileAsync(scene,camera,target=null,progress=compileProgress) {
      return super.compileAsync(scene,camera,target,progress)
    }
  }
  const renderer=new WalkRenderer({
    canvas,antialias:false,powerPreference:'high-performance',requiredLimits:limits
  })
  // Without a graphics adapter three.js would go on with WebGL 2, which the
  // materials of the campus are not made for.
  await renderer.init()
  cardIs(renderer.backend.device)
  card.backend=renderer.backend
  await wholePictures(renderer.backend.device)
  if (!renderer.backend.isWebGPUBackend) {
    renderer.dispose()
    throw new Error('Could not start WebGPU on this device.')
  }
  // For the debug overlay: the pipelines that are asked for, see frame-notes.js.
  countPipelines(renderer.backend,fast && (()=>renderer._pipelines?.caches))
  // Trees of many kinds as one mesh.
  partDraws(renderer)
  // With ?fast=1 and WebGPU: fewer questions before each draw call.
  if (fast) swiftDraws(renderer)
  // And hardly any for what is as it was in the last picture.
  const writer=fast ? shaderWriter(renderer,camera,scene) : null
  const steady=fast ? steadyDraws(renderer,writer) : null
  globalThis.drawCounts=steady?.counts
  // With ?fast=1 and WebGPU: vertex data is widened for the card in less time.
  if (fast) quickPadding(renderer)
  // With ?fast=1: the shadow shader of an opaque wall or paving without its colour.
  if (fast) plainShadows(renderer)
  // With ?fast=1 and WebGPU: what was compiled stays for the visit.
  if (fast) {
    steadyOrder(renderer)
    steadyFunctions(renderer)
    keepPipelines(renderer)
  }
  // With ?fast=1 on a phone: meshes leave script memory once they are uploaded.
  if (fast) releaseUploads(renderer)
  if (fast) shareEmpty(renderer)
  // On a phone: pictures at a quarter of their memory.
  packPictures(renderer)
  // On a computer the same, by the card itself.
  await packOnCard(renderer)
  renderer.onDeviceLost=()=>{
    renderer.setAnimationLoop(null)
    lost()
  }
  // All campus texture loaders use the same small capabilities interface.
  renderer.capabilities={getMaxAnisotropy:()=>Math.min(16,renderer.getMaxAnisotropy())}
  // Without the meter the eye opens inside the display curve: gain, how much
  // blue it adds and how far it is used to the dark, see coolWhite and openEye of
  // eyes.js. A gain of zero says that the meter has opened the eye before.
  const bare=uniform(new T.Vector3(0,0,0))
  renderer.library.addToneMapping(Fn(([color,exposure])=>{
    const {x:gain,y:cool,z:awake}=bare
    const seen=openEye(color,gain,vec3(cool.mul(-.42).add(1),cool.mul(.08).add(1),cool.add(1)),awake)
    return acesFilmicToneMapping(gain.greaterThan(0).select(seen,color),exposure)
  }),T.CustomToneMapping)
  renderer.toneMapping=T.CustomToneMapping
  renderer.shadowMap.enabled=features.shadows
  renderer.shadowMap.type=T.PCFShadowMap
  camera.coordinateSystem=renderer.coordinateSystem
  // With ?fast=1 a sun whose shaders do not keep their builders, and with
  // WebGPU a shadow map without the colour picture nothing reads.
  SunLight.registerNode(fast ? campusSun() : SunLightNode)
  const sun=new SunLight(), fill=new T.HemisphereLight(0xb1d7ff,0xf4cda2)
  sun.castShadow=features.shadows
  const shadow=sun.shadow
  shadow.autoUpdate=false
  shadow.normalBias=.034
  shadow.bias=-.000048
  shadow.filterNode=sunFilter
  if (mobile) {
    shadow.camera.layers.enable(1)
    shadow.getCamera(0).layers.enable(1)
    shadow.getCamera(1).layers.enable(1)
    sun.layers.enable(2)
    fill.layers.enable(2)
  }
  sun.layers.enable(LIGHTS)
  fill.layers.enable(LIGHTS)
  shadow.camera.updateProjectionMatrix()
  scene.add(sun,fill)
  scene.fog=new T.Fog(0xc6dae3,48,745)
  scene.fogNode=airNode(scene.fog)
  const direction=sun.position, horizon=gpuHorizon(scene)
  const shadowEye=new T.Vector3(), shadowRotation=new T.Quaternion()
  const budgetDraw=gpuBudget(renderer,scene,shadow), meeting=mobile ? null : firstMeeting(renderer,camera,shadow)
  // With ?fast=1 and WebGPU the live cube has its pipelines made beside the walk.
  const reflection=gpuReflections(renderer,scene,camera,fast)
  reflection.floor=bakedReflections ? null : floorPass(gpuMirrorPass(renderer))
  const field=gpuField(scene,renderer), street=gpuStreet(scene)
  const atlas=gpuAtlas(scene,renderer,field)
  const late=leavesLast ? new WeakSet() : null
  if (late || fast) renderer.setOpaqueSort(leavesBehind(late))
  if (late) (globalThis.benchSort={on:()=>renderer.setOpaqueSort(leavesBehind(late)),off:()=>renderer.setOpaqueSort(null)})
  const prepareMaterial=sceneMaterials(field,street,reflection,late)
  // The shadows and mirrors that were drawn without the room come again.
  const patience=patientPipelines(renderer.backend,scene,camera,()=>invalidate())
  // What stands behind buildings is not drawn (computers; ?hide=0 draws it).
  const hidden=!mobile && new URLSearchParams(location.search).get('hide')!=='0' ? hiddenObjects(renderer,scene,camera) : null
  const post=gpuPost(renderer,scene,camera,sun,{trial:patience?.trial,changed(){configurePost();invalidate()}})
  // With ?fast=1 and WebGPU: what arrives in the walk waits for its shaders,
  // which are made beside it, see arrival.js. sampled: what has a sample.
  const sampled=new Map()
  const gate=fast && patience ? gpuGate(scene,prepareMaterial,sampled,camera) : null
  if (gate) setGate(gate.open,gate.release)
  // And every kind that can arrive is made behind the loading screen.
  // Its mirror is the bare one: floorPass() would take the sample of the backdrop,
  // which only the mirror sees, for a caster of the sun.
  const ahead=gate && (await import('./gpu-prepare.js')).preparation({renderer,scene,camera,sun,patience,prepare:prepareMaterial,sampled,
    view:post.view,compile:post.compile,mirrors:reflection.rehearse,floor:reflection.floor ? gpuMirrorPass(renderer) : null})
  // Points along a side of the cube the sky is drawn from; ?skycube=0: the one of three.js.
  const wishedSide=new URLSearchParams(location.search).get('skycube'), skySide=wishedSide!==null?+wishedSide:sparing(startLook())?rough()?192:256:384
  let cube=null
  let scale,display,samples,aa='auto',pixels='auto',range=175,indoor=false,texels=2048,chosen=false
  // Only ever true with ?fast=1: the picture that nobody sees is being drawn, see compile().
  let rehearsal=false
  function invalidate(probes=false) {
    shadow.needsUpdate=sun.castShadow
    if (probes) {
      steady?.()
      post.reset()
      reflection.invalidate()
    }
  }
  // A fast flight (more than 14 m/s, the free camera): every picture is some metres on, and each asked for both maps of the sun, half of
  // what a picture costs. There the maps reach 6 m farther, lie half a stretch ahead, and last for the way of a ninth of a second.
  // Away from that: the far level a picture after the near one, and while the camera only goes on, every second time.
  // Its points are far larger, and the prepared shadows take over along its border. ?halves=0: both together as before.
  const halves=fast && new URLSearchParams(location.search).get('halves')!=='0'
  const farEye=new T.Vector3(), farRotation=new T.Quaternion()
  let farDue=false, farLeft=false, farAt=0, mapSide=0       // farLeft: something changed, and only the near level has it
  function levels() {
    shadow.parts=3
    const wanted=shadow.needsUpdate, far=shadow.getCamera(1).layers.isEnabled(0), now=performance.now()
    const jumped=shadowEye.distanceToSquared(camera.position)>36 || farEye.distanceToSquared(camera.position)>100 || shadowRotation.angleTo(camera.quaternion)>.35
    if (!halves || !far || rehearsal || rush.on || jumped || mapSide!==shadow.mapSize.x) {
      if (wanted) farDue=false
    } else if (wanted) {
      // Both wanted for the second time in a row: the far one is not put off for ever.
      if (!farDue || now-farAt<400) {
        shadow.parts=1
        farDue ||= farEye.distanceToSquared(camera.position)>10 || farRotation.angleTo(camera.quaternion)>.06 || now-farAt>300
        farLeft=!farDue
      } else farDue=false
    } else if (farDue || farLeft && now-farAt>300) {
      shadow.parts=2
      shadow.needsUpdate=true
      farDue=false
    }
    if (shadow.needsUpdate && shadow.parts&2) {
      farEye.copy(camera.position)
      farRotation.copy(camera.quaternion)
      farAt=now
      farLeft=false
      mapSide=shadow.mapSize.x
    }
  }
  let owed=false
  const rush={on:false,rate:0,at:0,from:new T.Vector3(),ahead:new T.Vector3()}, RUSH=8, fitted=shadow.updateMatrices, placeOf=new T.Vector3(), turnOf=new T.Quaternion()
  const rushing=typeof shadow._updateMatrix==='function' && new URLSearchParams(location.search).get('rush')!=='0'
  if (rushing) shadow.updateMatrices=function(sunlight,eye) {
    fitted.call(this,sunlight,eye)
    // three.js moves the maps by whole texels, but takes the size of a texel from the view, and that trembles in the fourth digit
    // (the picture is shifted by parts of a pixel, a film zooms). The grid slid by centimetres with it, and the light through a slit of
    // one texel came and went. In steps of half a metre the grid lies still.
    const more=rush.on ? RUSH : 0
    for (let i=0;i<this.getViewportCount();i++) {
      const c=this.getCamera(i), wide=Math.ceil(2*c.right+.2)/2+more, step=2*wide/(this.mapSize.x*this._viewports[i].z)
      turnOf.copy(c.quaternion).invert()
      placeOf.copy(c.position)
      if (more) placeOf.add(rush.ahead)
      placeOf.applyQuaternion(turnOf)
      placeOf.x=Math.round(placeOf.x/step)*step
      placeOf.y=Math.round(placeOf.y/step)*step
      c.position.copy(placeOf).applyQuaternion(c.quaternion)
      c.left=c.bottom=-wide
      c.right=c.top=wide
      c.far+=2*more
      c.updateProjectionMatrix()
      c.updateMatrixWorld()
      this._updateMatrix(c,this._matrices[i],this._frustums[i],this._viewports[i])
    }
  }
  function hurry() {
    const now=performance.now(), dt=(now-rush.at)/1000, way=camera.position.distanceTo(rush.from)
    rush.ahead.subVectors(camera.position,rush.from)
    // A jump to another place is no flight.
    rush.rate=dt>.3 || way>40 ? 0 : rush.rate+(way/Math.max(dt,.002)-rush.rate)*Math.min(1,dt*9)
    rush.at=now
    rush.from.copy(camera.position)
    const on=rushing && !!light.flying && rush.rate>(rush.on ? 9 : 14)
    if (on!==rush.on) {rush.on=on;invalidate()}
    const lag=on ? T.MathUtils.clamp(rush.rate*.11,1.5,2*RUSH) : 1.5
    rush.ahead.setLength(on ? lag/2 : 0)
    return lag*lag
  }
  function reach() {
    const near=mobile && indoor, size=near && !chosen ? Math.max(texels,1024) : texels
    shadow.camera.far=near ? SHORT : range
    shadow.mapSize.set(size,size)
    // The coarse texels of a phone's map striped sunlit ground. Offset the
    // receivers there by one and a half texels of the near cascade.
    shadow.normalBias=mobile || size<2048 ? 138/size*(near ? SHORT/175 : 1) : .034
    if (display) display.shadow=size
  }
  // Returns a promise where an effect is still being prepared.
  function configurePost(walking) {
    steady?.()
    const far=sun.castShadow && features.farShadows!==false
    if (far!==display.farShadows) {
      // Keep one stable depth atlas and pipeline. Clearing the second
      // viewport with no casters makes a live single-cascade comparison.
      // It still sees the lights (LIGHTS). A camera that sees none gives the scene another set of lights, and three.js then writes the
      // shaders of every mesh anew, once for that camera and once for the eye: 0.3 s at each shadow map of the walk at Low.
      shadow.getCamera(1).layers.mask=far?shadow.getCamera(0).layers.mask:1<<LIGHTS
      display.farShadows=far
      invalidate()
    }
    const done=post.configure(aa,display,walking)
    expose()
    return done
  }
  if (new URLSearchParams(location.search).has('bench')) globalThis.benchPost=()=>configurePost(true)
  function expose() {
    const metered=display.effects.exposure
    const base=sun.userData.night ? 1.72 : sun.userData.gold?1.08:1.04
    renderer.toneMappingExposure=base
    // The meter has opened the eye before, and not twice.
    bare.value.set(metered ? 0 : eyes.gain,eyes.cool,eyes.awake)
  }
  function resize() {
    if (!innerWidth || !innerHeight) return
    const {width,height,limited}=sizeFor(true,scale,pixels,8192)
    camera.aspect=fixedSize ? fixedSize.width/fixedSize.height : innerWidth/innerHeight
    camera.fov=camera.aspect<.9 ? 72 : T.MathUtils.clamp(T.MathUtils.radToDeg(2*Math.atan(1.58/camera.aspect)),48,62)
    camera.updateProjectionMatrix()
    if (canvas.width!==width || canvas.height!==height) renderer.setDrawingBufferSize(width,height,1)
    display={width,height,limited,shadow:shadow.mapSize.x,prewarmed:samples?.children.length??0}
    configurePost()
    invalidate()
  }
  const light={
    reflection, resize, invalidate, display:()=>display,
    // Per-mesh inputs become available when the streamed geometry joins the
    // scene. Attach the lighting nodes once there, before its first draw.
    attach(){},bind:atlas.bind,refreshProbes:reflection.invalidate,configurePost,
    adapt(inside,key,dt,own,museum) {
      adaptEyes(inside,key,dt,own,museum)
      reflection.within(inside)
      expose()
      if (mobile && inside!==indoor) {
        indoor=inside
        reach()
        invalidate()
      }
    },
    prepare(point,distant) {
      atlas.update(point)
      return field.update(point,distant)
    },
    stream(view,distant) {
      const changed=atlas.stream(view)
      return field.stream(view,distant) || changed
    },
    bake(value){field.enabled(value);atlas.enabled(value);invalidate(true)},
    quality(high,distant,mode=aa,next=scale,side='auto',most=pixels) {
      scene.fog.near=distant?48:39
      scene.fog.far=spanOf(distant,745,555)
      // One atlas, two viewports. Keep its mobile footprint close to the
      // old 2048-square map. Both cascades share one comparison sampler.
      chosen=side!=='auto'
      texels=shadowSize({shadow:side,high})
      range=distant?240:175
      reach()
      this.graphics(mode,next,most)
    },
    graphics(mode,next,most=pixels) {
      aa=mode
      scale=next
      pixels=most
      resize()
    },
    async setSky(key,point,distant) {
      const gi=field.select(key,point,distant)
      const [{texture,angle}, {azimuth,elevation}]=await Promise.all([panorama(key,gi),gi,street.select(key)])
      atlas.select(key,point)
      reflection.select(key)
      selectFarSun(key)
      selectAir(key)
      const night=key==='night', gold=key==='gold', dawn=key==='dawn'
      if (cube) cube.dispose()
      else scene.background?.dispose()
      cube=null
      scene.environment=scene.background=texture
      // three.js makes a cube of 512 points a side out of this picture of 1024 by 512, twice what is in it.
      if (mobile && skySide) {
        cube=new T.CubeRenderTarget(skySide).fromEquirectangularTexture(renderer,texture)
        cube.texture.mapping=T.CubeReflectionMapping
        // The light of the sky comes from the same cube, and the picture can go.
        scene.environment=scene.background=cube.texture
        texture.dispose()
      }
      scene.environmentRotation.y=scene.backgroundRotation.y=angle-azimuth
      scene.backgroundIntensity=night ? .048 : gold ? .59 : dawn ? .62 : .69
      scene.environmentIntensity=night ? .057 : gold ? .16 : dawn ? .215 : .265
      scene.fog.color.set(night?0x243651:gold?0xeabda1:dawn?0xd9cfc4:0xb8d1dd)
      sun.userData.night=night
      sun.userData.gold=gold
      configurePost()
      direction.set(Math.cos(azimuth)*Math.cos(elevation),Math.sin(elevation),Math.sin(azimuth)*Math.cos(elevation))
      breathe(key,direction)
      if (night) sun.color.setRGB(.38,.60,1)
      else if (gold) sun.color.setRGB(1,.361,.104)
      else if (dawn) sun.color.setRGB(...dawnSun)
      else sun.color.set(0xffeace)   // ffe3ba made concrete yellow; gpu-field.js has the same
      sun.intensity=night ? .145 : gold ? 7.6 : dawn ? dawnStrength : 6.6
      fill.color.set(night?0xa2c5ff:gold||dawn?0xb1d7ff:0xbfdfff)
      fill.groundColor.set(night?0x8d8176:gold||dawn?0xf4cda2:0xe0d2bf)
      fill.intensity=night ? .09 : gold ? .425 : .42
      reflection.evening.value=night ? 1 : gold ? .53 : 0
      reflection.night.value=Number(night)
      invalidate(true)
    },
    // Before compile(), see gpu-prepare.js. If it fails, everything is made as before.
    ready:ahead ? async function(reflect,key) {
      if (!features.prewarm || !whole) return
      await patience.settled()
      await reflection.settled()
      horizon.update(camera.position,key)
      reflect(camera,false,key,true,true)
      scene.updateMatrixWorld()
      camera.updateMatrixWorld()
      post.settle()
      try {
        if (await ahead.run([post.kind(),sun.castShadow,features.atlas,features.plants].join('/'),key)) reflection.prepared()
      } catch (error) {console.warn('?fast=1: preparing the shaders',error)}
      invalidate(true)
    } : null,
    async compile(reflect,key) {
      await patience?.settled()
      // With ?fast=1 the live cube's pipelines may still be on their way, made
      // beside the walk (gpu-reflections.js). three.js keeps one state for all
      // runs of compileAsync(), and one run can end another's step when both go
      // on in the same turn. So this one starts when that one is over. No
      // picture is drawn from here to the end of post.compile(), so no other
      // can begin meanwhile.
      if (fast) await reflection.settled()
      horizon.update(camera.position,key)
      reflect(camera,false,key,true,features.prewarm)
      scene.traverse(prepareMaterial)
      scene.updateMatrixWorld()
      camera.updateMatrixWorld()
      // Reuse the same small set across teleports. Three keeps render
      // objects for these alive, even after their last real tile leaves.
      if (features.prewarm) {
        samples??=pipelineSamples(scene,solidTiles() ? prepareMaterial.twin : null,sampled)
        display.prewarmed=fast ? sampled.size : samples.children.length
        scene.add(samples)
        try {await post.compile()} finally {scene.remove(samples)}
      } else await post.compile()
      invalidate()
      // With ?fast=1 and WebGPU. The shadows and the effects have pipelines of
      // their own, which the first picture would ask for one by one. A picture
      // that nobody sees asks for all of them at once; what it drew with gaps
      // is drawn again.
      if (fast && patience) {
        // If it fails, the first picture makes them as it always did.
        // No face of the live cube is captured in it: its gaps would stay in the
        // reflections until the next round of six. Without shadows nothing else
        // would have put the capture off.
        const picture=()=>{
          rehearsal=true
          try {this.draw(reflect,key)} finally {rehearsal=false}
        }
        try {await patience.rehearse(picture)} catch (error) {console.warn('?fast=1: the picture before the first one',error)}
        invalidate(true)
      }
    },
    // The draws that were repeated from the picture before, see gpu-steady.js.
    steadyCounts:()=>steady?.counts,
    // For a film: what was never drawn is made ready before its cut, see gpu-writer.js.
    ahead:on=>writer?.ahead(on ? scene : null),
    // For a film, behind its title card: pictures of nothing but what is new (gpu-meet.js).
    meet(on) {meeting?.on(on)},
    met:()=>meeting?.next() ?? 0,
    attach:point=>atlas.attach(point),
    draw(reflect,key,floor) {
      // With ?fast=1 pipelines are made beside the walk, see gpu-reflections.js.
      // Between two steps of compileAsync() three.js leaves the target current
      // that it was called with, here a face of the cube. Each of its steps
      // sets its own target again, so this takes nothing from them.
      if (fast && renderer.getRenderTarget()) renderer.setRenderTarget(null)
      // With ?fast=1: a new picture, so arriving content may go on, see arrival.js.
      if (fast) {
        pictured()
        gate?.frame()
        writer?.picture(rehearsal)
      }
      const lag=hurry()
      display.rushing=rush.on
      if (sun.castShadow && (shadowEye.distanceToSquared(camera.position)>lag && !(rush.on && light.sunLater) ||
          shadowRotation.angleTo(camera.quaternion)>.072)) invalidate()
      if (!rehearsal) drawFarSun()
      // What else asked for the maps waits for their turn too.
      if (rush.on && light.sunLater && shadow.needsUpdate) {owed=true;shadow.needsUpdate=false}
      else if (owed && !light.sunLater) {owed=false;shadow.needsUpdate=sun.castShadow}
      levels()
      renderer.shadowMap.needsUpdate=shadow.needsUpdate
      horizon.update(camera.position,key)
      reflect(camera,false,key,true)
      scene.traverse(prepareMaterial)
      const drawn=shadow.needsUpdate
      display.shadowUpdated=drawn && shadow.parts!==2
      if (display.shadowUpdated) {
        shadowEye.copy(camera.position)
        shadowRotation.copy(camera.quaternion)
      }
      // Fit the depth atlas to the walker, never to a cube face or mirror.
      shadow.needsUpdate=false
      reflection.draw(key,rehearsal || display.shadowUpdated,rush.on)
      // With ?fast=1: no face of the cube is captured while its pipelines are
      // being made beside the walk. The film waits for that too, see film-ready.js.
      if (fast) display.reflectionsPending=reflection.preparing()
      display.floorMirror=!!floor?.(display)
      shadow.needsUpdate=drawn
      display.glassWalls=reflection.walls?.uniforms.wallCount.value ?? 0
      hidden?.look()
      budgetDraw(post,display)
      hidden?.test(post.depth())
      writer?.drawn()
    }
  }
  return {renderer,light,reloadView}
}
