import { stored } from './dawn.js'
import * as T from 'three/webgpu'
import {
  Fn, If, Loop, asin, atan, cameraPosition, float, int, max, min, mix, output, positionLocal,
  positionWorld, property, reflect, smoothstep, uniformCubeTexture, uniformTexture,
  vec2, vec3, vec4,
} from 'three/tsl'
import { noise } from './gpu-outer-skins.js'
import { uniform, uniformArray } from './gpu-uniform.js'
import { features, bakedReflections } from './features.js'
import { mobile } from './device.js'
import { panoramaBank } from './reflection-maps.js'
import { wallReflections } from './wall-reflections.js'
import { createFountain } from './fountain.js'
import { captured, holdCapture } from './capture-budget.js'
import { lean, moves } from './lean.js'

// How far away the things in a mirror are taken to be, metres: round the pool, and across a street from a window. Between two pictures
// the last one is moved by that. Without it (?steadymirror=0) the old picture stuck to the water, and the windows did not notice a step.
const BEHIND=35, ACROSS=60, FAR=40, STEP=moves&&!mobile?3.5:7, PACE=mobile?95:moves?50:0

const equirect=R=>vec2(atan(R.z,R.x).mul(.1591549431),asin(R.y.clamp(-1,1)).mul(.3183098862)).add(.5)
function radiance(encoded) {
  const sq=encoded.rgb.pow(2)
  return sq.div(max(sq.oneMinus(),vec3(.0078)))
}

// What stands opposite a pane of the campus that no stored view reaches: a row of
// trees 24 m from the wall, ground before them and `sky` above. After street() in
// gpu-outer-panes.js, without its houses. `side` runs along the wall.
const opposite=Fn(([P,N,side,R,sky,evening,pixel])=>{
  const away=float(24).div(max(R.dot(N).abs(),.09)).toVar(), feet=min(cameraPosition.y.sub(1.65),P.y.sub(1))
  const q=vec2(side.dot(P).add(R.dot(side).mul(away),N.x.mul(37)),P.y.sub(feet).add(R.y.mul(away))).toVar()
  const blur=pixel.mul(away,.35).toVar()
  const clumps=mix(noise(q.mul(vec2(.45,.6))),vec2(.5),smoothstep(.8,3,blur)).toVar(), leaves=mix(noise(q.mul(1.7)),vec2(.5),smoothstep(.2,.8,blur)).toVar()
  const top=noise(vec2(q.x.mul(.11),N.z.mul(2).add(3.5))).x.mul(11).add(2.5,clumps.x.sub(.5).mul(2.6),leaves.x.sub(.5).mul(1.2)).toVar()
  const low=mix(mix(vec3(.022,.030,.014),vec3(.105,.125,.060),clumps.y.mul(.9).add(.4).mul(leaves.y)),vec3(.19,.195,.17),smoothstep(0,blur.add(.5),q.y).oneMinus())
  return mix(low.mul(mix(vec3(1),vec3(.52,.40,.31),smoothstep(0,.5,evening))),sky,smoothstep(top.sub(.2).sub(blur),top.add(.2).add(blur),q.y))
})

// The original bank owns neighbourhood selection, request cancellation and
// crossfades. Expand RGB8 only once at the handoff to WebGPU's RGBA8 format.
function panoramaTexture(tex) {
  if (tex.format===T.RGBFormat) {
    const src=tex.image.data, dst=new Uint8Array(src.length/3*4)
    for (let i=0,j=0;i<src.length;i+=3,j+=4) {
      dst[j]=src[i]; dst[j+1]=src[i+1]; dst[j+2]=src[i+2]; dst[j+3]=255
    }
    tex.format=T.RGBAFormat
    tex.internalFormat=null
    tex.image.data=dst
    tex.needsUpdate=true
  }
  return tex
}

// Reuse wall-stream's LRU, measured wall frusta and WebP tile extraction.
// Both node backends accept a DataArrayTexture with dirty layer indices.
const arrayUpload={
  copyTextureToTexture(source,target,region,offset) {
    const {width,height,depth}=target.image
    const bytes=width*height*4
    const pixels=source.image.data ?? source.image.getContext('2d').getImageData(0,0,width,height).data
    target.image.data??=new Uint8Array(bytes*depth)
    target.image.data.set(pixels,bytes*offset.z)
    target.addLayerUpdate(offset.z)
    target.source.dataReady=true
    target.needsUpdate=true
  }
}

function wallNodes(walls) {
  const empty=new T.DataArrayTexture(new Uint8Array(8),1,1,2)
  empty.wrapS=T.RepeatWrapping
  empty.magFilter=empty.minFilter=T.LinearFilter
  empty.needsUpdate=true
  const map=uniformTexture(empty), count=uniform(0,'int')
  // One packed UBO leaves room for the field, irradiance atlas and lights.
  const tables=['wallCenters','wallNormals','wallOrigins','wallSizes'].map(name=>walls.uniforms[name].value)
  const values=Array.from({length:24*4},()=>new T.Vector4())
  const rows=uniformArray(values,'vec4')
  function sync() {
    count.value=walls.uniforms.wallCount.value
    map.value=walls.uniforms.wallAtlas.value ?? empty
    for (let i=0;i<count.value*4;i+=4)
      for (let k=0;k<4;k++) values[i+k].fromArray(tables[k],i)
  }
  function shade(ray,normal,color,coverage) {
    If(count.greaterThan(0),()=>{
      const origin=positionWorld.sub(positionLocal)
      const best=float(0).toVar(), group=float(-1).toVar()
      const weight=vec2(0).toVar(), layer=vec2(0).toVar()
      Loop({start:0,end:count,type:'int'},({i})=>{
        const id=i.mul(int(4)), offset=origin.sub(rows.element(id.add(int(2))).xyz)
        // A third of a metre: crossing.js sets a building back by a hair while it changes.
        If(offset.dot(offset).lessThan(.1),()=>{
          const normalLayer=rows.element(id.add(int(1))), plane=normalLayer.xyz, center=rows.element(id)
          const delta=positionWorld.sub(center.xyz), size=rows.element(id.add(int(3)))
          const align=normal.dot(plane).abs(), gap=delta.dot(plane).abs()
          const axis=plane.xz.length().lessThan(.000001)
            .select(vec3(1,0,0),vec3(plane.z.negate(),0,plane.x)).normalize()
          const outside=vec2(delta.dot(axis),delta.dot(axis.cross(plane))).abs().sub(size.xy.mul(.5))
          const edge=max(outside.x,outside.y)
          const w=center.w.mul(smoothstep(-.35,1.65,edge).oneMinus())
            .mul(smoothstep(.23,2,gap).oneMinus()).mul(smoothstep(.96,.997,align))
          const score=w.div(gap.mul(8).add(max(edge,0).mul(3)).add(1))
          // Interpolate neighbours on the winning plane only. Parallel
          // panes set back behind that plane have a different group ID.
          If(score.greaterThan(best),()=>{
            weight.assign(vec2(w,size.z.equal(group).select(weight.x,0)))
            layer.assign(vec2(normalLayer.w,layer.x))
            best.assign(score)
            group.assign(size.z)
          }).ElseIf(size.z.equal(group).and(w.greaterThan(weight.y)),()=>{
            weight.y.assign(w)
            layer.y.assign(normalLayer.w)
          })
        })
      })
      If(weight.x.greaterThan(0),()=>{
        const uv=equirect(ray), total=weight.x.add(weight.y)
        const sample=index=>radiance(map.sample(uv).depth(int(index)).level(0))
        const c=sample(layer.x).toVar()
        If(weight.y.greaterThan(.001),()=>{ c.assign(mix(c,sample(layer.y),weight.y.div(total))) })
        // The sun itself comes from the light, not from its picture.
        c.mulAssign(min(1,float(1.5).div(max(c.r,max(c.g,max(c.b,.001))))))
        color.assign(mix(color,c,total.saturate()))
        coverage.assign(max(coverage,total.saturate()))
      })
    })
  }
  return {sync,shade}
}

// three lists the materials that show a texture. When one is released, it is
// crossed off only at the texture it showed last, and any that it showed before,
// such as the other cube, would keep all of it in memory.
export function forget(renderer,...textures) {
  for (const texture of textures) {
    const {bindGroups}=renderer._textures.get(texture)
    for (const group of bindGroups ?? []) if (!renderer._bindings.has(group)) bindGroups.delete(group)
  }
}

// Keep a complete old cube available until all six faces of the replacement
// have been drawn. Never bind either capture attachment as an input.
function liveProbes(renderer,scene,camera,glass,water,weight,basin,beside) {
  const config={type:T.HalfFloatType,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter}
  const blank=glass ? new T.CubeRenderTarget(1,{...config,depthBuffer:false}) : null
  if (blank) renderer.initRenderTarget(blank)
  // Both cubes stay bound for good, and a number says which is the new one. Every wall and every
  // street tile shows them: a texture exchanged there is a new binding for each of these meshes.
  const pair=glass && [0,1].map(()=>uniformCubeTexture(blank.texture)), held=[blank?.texture,blank?.texture]
  const front=uniform(0)
  // From where each of the two cubes was drawn.
  const stood=uniform(new T.Vector3()), stoodBefore=uniform(new T.Vector3())
  const blend=uniform(1), view=uniform(new T.Matrix4())
  const black=new T.DataTexture(new Uint16Array(4),1,1,T.RGBAFormat,T.HalfFloatType)
  black.generateMipmaps=true
  black.minFilter=T.LinearMipmapLinearFilter
  black.magFilter=T.LinearFilter
  black.needsUpdate=true
  const mirror=uniformTexture(black)
  const targets=glass && [0,1].map(()=>new T.CubeRenderTarget(mobile?128:256,config))
  const cube=glass && new T.CubeCamera(.55,275,targets[0])
  // A mesh is drawn into both by the same commands, see gpu-steady.js.
  if (targets) for (const target of targets) target.kin=targets
  if (cube) {
    cube.coordinateSystem=renderer.coordinateSystem
    cube.updateCoordinateSystem()
    if (mobile) cube.layers.set(2)
  }
  let face=0, next=0, wanted=true, ready=false, first=false, fade=1, last=0, shot=0
  // `beside` comes with ?fast=1 and WebGPU. Without it the cube counts as made.
  // kept: gpu-prepare.js has made them for the whole visit.
  let made=!beside, making=null, again=false, kept=false
  let resume=performance.now()+(mobile?1200:0)
  // Windows mirror the campus. From within a ground floor the cube would show the
  // room in all of them, so the last one from outdoors stays, or none: the sky.
  let indoors=false
  const previous=new T.Quaternion(), eye=new T.Vector3()
  const pool=water && createFountain(scene,renderer,eye=>{
    basin.value=0
    mirror.value=black
    lean(scene,()=>renderer.render(scene,eye))
  })
  function reset() {
    face=next=0
    wanted=true
    ready=false
    fade=blend.value=1
    weight.value=basin.value=0
    mirror.value=black
    made=!beside || kept
    again=!!making
  }
  // The cube needs shaders and pipelines of its own for the whole scene. Have them
  // made beside the walk, before the first cube is drawn.
  async function make(target) {
    for (let side=0;side<6;side++) {
      const rt=renderer.getRenderTarget(), old=renderer.getActiveCubeFace(), mip=renderer.getActiveMipmapLevel()
      let job
      try {
        renderer.setRenderTarget(target,side)
        job=renderer.compileAsync(scene,cube.children[side],null,null)
      } finally {renderer.setRenderTarget(rt,old,mip)}
      await job
      // Every step of compileAsync() ends by making current the target it was
      // called with: the cube. The renderer's draw() sets that right before
      // each picture. Here for whatever else comes before the next one.
      if (renderer.getRenderTarget()===target) renderer.setRenderTarget(null)
    }
  }
  // For gpu-prepare.js: a face of the cube and the mirror of the pool, a few
  // pixels wide, for the pipelines alone. Nobody sees or keeps them.
  function rehearse() {
    const rt=renderer.getRenderTarget(), side=renderer.getActiveCubeFace(), mip=renderer.getActiveMipmapLevel()
    const own=[]
    try {
      if (glass) {
        const small=new T.CubeRenderTarget(8,config)
        own.push(small)
        cube.position.copy(camera.position)
        cube.updateMatrixWorld()
        renderer.setRenderTarget(small,0)
        renderer.render(scene,cube.children[0])
      }
      if (water) {
        const small=new T.RenderTarget(8,8,config), eye=camera.clone(false)
        own.push(small)
        if (mobile) eye.layers.set(2)
        renderer.setRenderTarget(small)
        renderer.render(scene,eye)
      }
    } finally {
      renderer.setRenderTarget(rt,side,mip)
      for (const target of own) target.dispose()
    }
  }
  function capture(target) {
    const rt=renderer.getRenderTarget(), side=renderer.getActiveCubeFace(), mip=renderer.getActiveMipmapLevel()
    const active=weight.value
    weight.value=0
    for (const one of pair) one.value=blank.texture
    try {
      target.texture.mipmapsAutoUpdate=face===5
      renderer.setRenderTarget(target,face)
      lean(scene,()=>renderer.render(scene,cube.children[face]))
    } finally {
      target.texture.mipmapsAutoUpdate=true
      renderer.setRenderTarget(rt,side,mip)
      pair.forEach((one,i)=>{one.value=held[i]})
      weight.value=active
    }
  }
  // flight: too fast for a cube of six pictures, which would be thrown away unfinished 35 m on.
  function draw(key,dirty,flight) {
    const now=performance.now()
    if (mobile && previous.angleTo(camera.quaternion)>.045) resume=now+170
    previous.copy(camera.quaternion)
    const defer=dirty || holdCapture() || now<resume
    const travel=glass ? cube.position.distanceToSquared(camera.position) : 0
    if ((indoors ? eye.distanceToSquared(camera.position) : travel)>35*35 && (ready || face)) reset()
    eye.copy(camera.position)
    let reflected=false
    if (pool && (!defer || mobile)) {
      reflected=pool.reflect(camera,true,key,defer)
      const u=pool.uniforms
      basin.value=u.basinWeight.value
      mirror.value=u.basinMap.value ?? black
      view.value.copy(u.basinView.value)
      if (reflected) captured('water')
    }
    if (!glass) return
    if (fade<1) {
      fade=Math.min(1,fade+Math.min(.13,(now-last)/420))
      last=now
      const amount=T.MathUtils.smoothstep(fade,0,1)
      if (first) weight.value=amount
      else blend.value=amount
      if (fade===1) forget(renderer,black,blank.texture,...targets.map(target=>target.texture))
      return
    }
    if (defer || flight || reflected || ((mobile || ready) && now-shot<PACE) || (!face && !wanted && travel<STEP*STEP)) return
    if (!face) {
      if (indoors) return
      if (!ready || travel>4) cube.position.copy(camera.position)
      cube.updateMatrixWorld()
      wanted=false
    }
    shot=now
    if (!made) {
      making??=make(targets[next]).catch(error=>console.warn('Preparing the reflections',error)).finally(()=>{
        making=null
        made=!again
        again=false
      })
      wanted=true
      return
    }
    capture(targets[next])
    captured('glass')
    if (++face!==6) return
    face=0
    pair[next].value=held[next]=targets[next].texture
    front.value=next
    first=!ready
    stoodBefore.value.copy(stood.value)
    stood.value.copy(cube.position)
    next=1-next
    blend.value=ready?0:1
    last=performance.now()
    fade=0
    ready=true
  }
  function environment(ray,lod) {
    // A pane at hand shows what stands across the street from itself, not from the cube: the sky stays, the houses move with each step.
    const reach=mix(ACROSS,1000,smoothstep(.35,.8,ray.y))
    const from=at=>{
      if (!moves) return ray
      const off=positionWorld.xz.sub(at.xz), near=smoothstep(FAR*.4,FAR,off.length()).oneMinus()
      return ray.mul(reach).add(vec3(off.x,0,off.y).mul(near))
    }
    const color=vec3(0).toVar(), [a,b]=pair, at=(one,stand)=>one.sample(from(stand)).level(lod).rgb
    If(front.lessThan(.5),()=>{
      color.assign(at(a,stood))
      If(blend.lessThan(1),()=>{color.assign(mix(at(b,stoodBefore),color,blend))})
    }).Else(()=>{
      color.assign(at(b,stood))
      If(blend.lessThan(1),()=>{color.assign(mix(at(a,stoodBefore),color,blend))})
    })
    return color
  }
  function planar(ray,incident,color,coverage) {
    const smooth=reflect(incident,vec3(0,1,0))
    const distance=positionWorld.sub(cameraPosition).length()
    const warped=moves ? positionWorld.add(smooth.mul(BEHIND),ray.sub(smooth).mul(distance.add(BEHIND)).mul(.60)) :
      positionWorld.add(ray.sub(smooth).mul(distance).mul(.60))
    const q=view.mul(vec4(warped,1))
    // Node render targets use top-left UVs on both backends.
    const uv=q.xy.div(max(q.w,.001)).mul(vec2(.5,-.5)).add(.5)
    const edge=min(uv,uv.oneMinus())
    coverage.assign(smoothstep(0,.055,min(edge.x,edge.y)).mul(basin))
    color.assign(mirror.sample(uv).level(1.11).rgb)
  }
  // preparing, settled: only ?fast=1 has the cube's pipelines made beside the
  // walk. Is that going on, and the promise that ends with it (never rejects).
  // Without the switch: false and null.
  return {draw,reset,rehearse,environment,planar,request(){wanted=true},within(room){indoors=room},preparing:()=>!!making,settled:()=>making,
    // Its pipelines are there already, see gpu-prepare.js.
    prepared(){ kept=made=true }}
}

// beside: have the pipelines of the live cube made beside the walk, see liveProbes().
export function gpuReflections(renderer,scene,camera,beside=false) {
  const {glass,water}=features
  const baked=bakedReflections, weight=uniform(0), basin=uniform(0)
  const probes=baked && (glass || water) ? panoramaBank(camera) : null
  const walls=baked && glass ? wallReflections(arrayUpload,camera) : null
  const fitted=walls && wallNodes(walls)
  const live=!baked && (glass || water) ? liveProbes(renderer,scene,camera,glass,water,weight,basin,beside) : null
  const black=new T.DataTexture(new Uint8Array(4),1,1)
  black.wrapS=T.RepeatWrapping
  black.generateMipmaps=true
  black.minFilter=T.LinearMipmapLinearFilter
  black.magFilter=T.LinearFilter
  black.needsUpdate=true
  const map=uniformTexture(black)
  let sky
  function reset() {
    probes?.reset()
    walls?.reset()
    fitted?.sync()
    live?.reset()
    map.value=black
    weight.value=basin.value=0
  }
  function select(key) {
    if (key!==sky) { reset(); sky=key }
  }
  function draw(key,dirty=false,flight=false) {
    select(key)
    if (probes) {
      probes.updateMaps(stored(key),state.places ?? [])
      const u=probes.uniforms
      map.value=u.reflectionMap.value ? panoramaTexture(u.reflectionMap.value) : black
      weight.value=u.hasReflection.value
      basin.value=u.basinWeight.value
      if (walls) { walls.update(key,state.wallRows); fitted.sync() }
    } else live?.draw(key,dirty,flight)
  }
  const pano=(ray,lod)=>radiance(map.sample(equirect(ray)).level(lod))
  // The closed windows of the campus. A stored view of its own wall or the live
  // picture is best, then the panorama of the place, then trees and sky. All of it
  // lies behind the air, so it is mixed in before the fog.
  // pane: {N, side, up: axes of the wall, turn: how far the pane stands out of it,
  // distance, evening, night}
  function closed(material,normal,glazing,{N,side,up,turn,distance,evening,night}) {
    const sky=property('vec3','skyInPane')
    // three has looked up the sky in the direction of the mirror, dimmed as it is
    // for light. Instead of the little that a dark, rough surface shows of it, the
    // pane gets it as it is drawn. After dark it keeps what it had.
    material.setupLightingModel=()=>new class extends T.PhysicalLightingModel {
      indirect(builder) {
        super.indirect(builder)
        const {radiance,reflectedLight}=builder.context
        sky.assign(radiance.mul(mix(2.6,3.7,evening.mul(2).clamp())))
        reflectedLight.indirectSpecular.mulAssign(mix(1,night,glazing))
      }
    }()
    material.setupFog=function(builder,plain) {
      const seen=Fn(()=>{
        const base=vec4(plain).toVar()
        If(glazing.greaterThan(.5),()=>{
          const incident=positionWorld.sub(cameraPosition).normalize().toVar(), grazing=normal.dot(incident).abs().saturate().oneMinus().toVar()
          const ray=reflect(incident,normal.add(side.mul(turn.x),up.mul(turn.y)).normalize()).toVar()
          const color=base.rgb.toVar(), coverage=weight.toVar()
          If(night.lessThan(.5),()=>{
            const bright=max(sky.r,max(sky.g,sky.b)).toVar(), above=sky.mul(min(1,float(.95).div(max(bright,.001)))).toVar()
            above.assign(mix(above,vec3(above.dot(vec3(.3,.6,.1))),.25))
            color.assign(opposite(positionWorld,N,side,ray,above,evening,distance.mul(.0016)))
          })
          If(weight.greaterThan(0),()=>{ color.assign(mix(color,baked ? pano(ray,1.08) : live.environment(ray,1.08),mix(weight,1,night))) })
          if (fitted) fitted.shade(ray,normal,color,coverage)
          // A pane takes the warm end out of what it mirrors, more so straight on than along the wall: sunlit houses opposite lay in it like gold leaf.
          const cold=color.dot(vec3(.25,.6,.15)), pale=grazing.pow(4).mul(.7).oneMinus().mul(night.oneMinus())
          color.assign(mix(color,mix(color,vec3(cold),.35).mul(vec3(.80,1,1.01)),pale))
          const fresnel=mix(grazing.pow(3.2).mul(.80).add(.20),grazing.pow(4).mul(.54).add(.18).mul(coverage),night)
          base.rgb.assign(mix(base.rgb,color,fresnel))
        })
        return base
      })()
      return T.MeshStandardNodeMaterial.prototype.setupFog.call(this,builder,seen)
    }
  }
  // tint: what the glass leaves of its mirror picture, by colour; null: all of it.
  function apply(material,normal,glazing,liquid,facade=false,pane=null,tint=null) {
    const offset=liquid && positionWorld.sub(vec3(29.683,86.63696,-45.451))
    const pool=liquid && offset.x.abs().lessThan(5.5).and(offset.z.abs().lessThan(6.2)).and(offset.y.abs().lessThan(.015))
    if (liquid) {
      // Standard dielectric F0 is .04. Water is .0204. As the measured
      // reflection arrives it replaces the sky lobe instead of adding to it.
      class PoolLighting extends T.PhysicalLightingModel {
        indirect(builder) {
          super.indirect(builder)
          const light=builder.context.reflectedLight
          const mapped=water ? pool.select(basin,weight) : float(0)
          light.directSpecular.mulAssign(mix(1,.51,liquid))
          light.indirectSpecular.mulAssign(mix(1,mapped.oneMinus().mul(.51),liquid))
        }
      }
      material.setupLightingModel=()=>new PoolLighting()
    }
    if (!(glass && glazing) && !(water && liquid)) return
    if (pane) {
      closed(material,normal,glazing,pane)
      return
    }
    material.outputNode=Fn(()=>{
      const base=output.rgb.toVar(), incident=positionWorld.sub(cameraPosition).normalize()
      const ray=reflect(incident,normal), grazing=normal.dot(incident).abs().saturate().oneMinus()
      if (glass && glazing) {
        If(glazing.greaterThan(.5),()=>{
          const color=output.rgb.toVar(), coverage=weight.toVar()
          const lod=material.transparent ? .68 : 1.08
          If(weight.greaterThan(0),()=>{ color.assign(baked ? pano(ray,lod) : live.environment(ray,lod)) })
          if (facade && fitted) fitted.shade(ray,normal,color,coverage)
          if (tint) color.mulAssign(mix(tint,vec3(1),grazing.pow(4).mul(.5)))
          const fresnel=grazing.pow(4).mul(.54).add(material.transparent ? .27 : .18)
          base.assign(mix(base,color,coverage.mul(fresnel)))
        })
      }
      if (water && liquid) {
        If(liquid.greaterThan(.5),()=>{
          const color=output.rgb.toVar(), coverage=float(0).toVar()
          If(pool.and(basin.greaterThan(0)),()=>{
            if (baked) {
              const bend=smoothstep(.15,.65,ray.y).oneMinus().div(30)
              const dir=vec3(ray.x,max(ray.y,.01),ray.z).add(offset.mul(bend)).normalize()
              color.assign(pano(dir,1.28))
              coverage.assign(basin)
            } else live.planar(ray,incident,color,coverage)
          })
          if (glass) If(pool.not().and(weight.greaterThan(0)),()=>{
            color.assign(baked ? pano(ray,1.32) : live.environment(ray,1.32))
            coverage.assign(weight)
          })
          const fresnel=grazing.pow(5).mul(.9796).add(.0204)
          base.assign(mix(base,color,coverage.mul(fresnel)))
        })
      }
      return vec4(base,output.a)
    })()
  }
  const state={uniforms:{},evening:{value:0},night:{value:0},walls,apply,select,draw,
    environment(ray,lod,fallback) {
      return glass ? mix(fallback,baked ? pano(ray,lod) : live.environment(ray,lod),weight) : fallback
    },
    update(){},invalidate(){live?.request()},within(room){live?.within(room)},
    // See liveProbes(). Baked reflections have nothing to prepare.
    preparing:()=>live?.preparing() ?? false,settled:()=>live?.settled() ?? null,
    // Nothing without live reflections.
    rehearse:live?.rehearse,prepared:()=>live?.prepared()}
  return state
}
