import { MeshStandardNodeMaterial } from 'three/webgpu'
import { gpuPaver } from './gpu-ground.js'
import { gpuMuseum } from './gpu-museum.js'
import { gpuRooms } from './gpu-rooms.js'
import {
  Fn, If, attribute, cameraPosition, cameraViewMatrix, faceDirection, float, fract, fwidth,
  interleavedGradientNoise, max, min, mix, positionLocal, positionWorld, screenCoordinate,
  sin, smoothstep, step, texture, time,
  uniform, varying, vec2, vec3, vec4,
} from 'three/tsl'

// The two legacy material factories close over the campus scans and their
// live lighting controls. Read their bindings once, without compiling GLSL
// or cloning textures. Streaming upgrades the same Texture objects in place.
function bindings(source) {
  const shader={uniforms:{},vertexShader:'',fragmentShader:''}
  source.onBeforeCompile?.(shader)
  return shader.uniforms
}

const level=control=>control ? uniform(0).onRenderUpdate(()=>control.value) : float(0)
const is=(value,id)=>step(.5,value.sub(id).abs()).oneMinus()
const scan=(map,uv,mean)=>map && mean
  ? texture(map,uv).rgb.div(vec3(mean.x,mean.y,mean.z)).clamp(.22,2.4)
  : vec3(1)
const detail=(map,uv)=>map ? texture(map,uv).rgb : vec3(.5,.5,.81)
const facing=normal=>normal.dot(cameraPosition.sub(positionWorld).normalize()).abs().saturate()

function standard(source) {
  const m=new MeshStandardNodeMaterial({
    side:source.side,transparent:source.transparent,opacity:source.opacity,
    depthWrite:source.depthWrite,depthTest:source.depthTest,roughness:.79,
  })
  m.forceSinglePass=source.forceSinglePass
  return m
}

function siteWater(m,raw,water,jet,u,base,n) {
  // Tag 7 is only the moving spray. Avoid evaluating three oscillators on
  // the millions of ordinary vertices that use this same site material.
  m.positionNode=Fn(()=>{
    const moved=positionLocal.toVar()
    If(raw.sub(7).abs().lessThan(.5),()=>{
      const phase=positionLocal.dot(vec3(3.9,9.7,6.4)).sub(time.mul(10))
      moved.addAssign(vec3(phase.mul(.73).sin().mul(.006),phase.sin().mul(.012),phase.mul(.91).cos().mul(.006)))
    })
    return moved
  })()
  const P=positionWorld, p=P.xz, eye=cameraPosition.sub(P)
  const pixel=eye.dot(eye).mul(.00125).div(max(eye.y.abs(),eye.length().mul(.14)))
  const plaza=p.sub(vec2(72.3015,228.8995)), disc=p.sub(vec2(76.6755,228.3065))
  const local=p.sub(vec2(29.683,-45.451))
  const buck=local.x.abs().lessThan(5.5).and(local.y.abs().lessThan(6.2)).and(P.y.sub(86.63696).abs().lessThan(.015))
  const piper=plaza.dot(plaza).lessThan(86).and(P.y.sub(91.862).abs().lessThan(.015))
  const calm=disc.dot(disc).lessThan(2.9).and(P.y.sub(91.996).abs().lessThan(.015))
  const sample=(uv,lod)=>texture(u.siteDetail.value,uv).depth(1).level(lod).sub(128/255)
  // Match spillUv in pool-surface.js. Height unfolds the waterfalls onto
  // their downstream axis, including the vertical sections between steps.
  const run=P.x.lessThan(0).select(vec2(0,1),vec2(.883,-.469))
  const spillUv=p.sub(run.mul(P.y.mul(.79).add(time.mul(1.05))))
  const spill=base.r.greaterThan(.049)
  // Keep the animated texture fetches inside the water branch. xy stores
  // the perturbed normal, z the shallow-water mix and w the visible bed.
  const layer=Fn(()=>{
    const result=vec4(0).toVar()
    If(water.greaterThan(.5),()=>{
      const lod=max(0,max(.001,pixel).mul(53).log2()).toVar()
      const uv=spill.select(spillUv,p).toVar()
      const a=sample(uv.mul(.103).add(time.mul(vec2(-.019,.013))),lod).rg.toVar()
      const b=sample(uv.yx.mul(.241).add(time.mul(vec2(.031,.017)),a.mul(.021)),lod.add(1)).gr.toVar()
      const c=sample(uv.mul(.476).add(time.mul(vec2(.025,-.036)),b.mul(.013)),lod.add(2)).rg.toVar()
      const slope=a.mul(.093).add(b.mul(.078),c.mul(.042)).toVar()
      If(buck.or(piper).or(calm),()=>{
        const edge=min(plaza.length().negate().add(9.1875),disc.length().sub(1.918)).toVar()
        If(buck,()=>{
          const d=vec2(local.dot(vec2(.88294759,-.46947156)),local.dot(vec2(.46947156,.88294759))).abs()
          edge.assign(min(min(d.x.negate().add(3.75),d.y.negate().add(5.85)),vec2(3.75,4.55).sub(d).dot(vec2(.6306,.7761))))
        })
        If(calm,()=>{
          edge.assign(min(disc.length().negate().add(1.661),disc.length().sub(.418)))
          slope.mulAssign(.20)
        }).Else(()=>{
          const at=buck.select(local.div(.068).add(vec2(416,160)),plaza.div(.06).add(vec2(160)))
            .add(a.mul(1.18),b.mul(.63)).toVar()
          const angle=time.mul(6.15).add(a.x.mul(.84),b.y.mul(.55))
          const spin=vec2(angle.cos(),angle.sin())
          const difference=d=>sample(at.add(d).div(512),0).ba.sub(sample(at.sub(d).div(512),0).ba).dot(spin)
          slope.addAssign(vec2(difference(vec2(.65,0)),difference(vec2(0,.65))).mul(.135,smoothstep(.026,.105,pixel).oneMinus()))
        })
        const shoal=smoothstep(.025,1.15,edge).oneMinus()
        const bed=p.sub(eye.xz.div(max(eye.length(),.001)).mul(shoal.mul(-.15).add(.23))).add(slope.mul(.25))
        const grain=texture(u.stone.value,bed.div(2.7)).level(lod.add(1)).g.div(u.stoneMean.value.y).clamp(.45,1.65)
        const caustic=smoothstep(.18,.57,a.sub(b).add(c.mul(.54)).length())
        const light=mix(1,grain,shoal.mul(.19).add(.28)).mul(caustic.mul(.31).add(.89),smoothstep(0,.15,edge).mul(.45).add(.55))
        result.assign(vec4(slope,shoal,light))
      }).Else(()=>{
        // Outside the two fountains, z in [-2,-1] encodes local flow.
        const flow=spill.select(1,n.xz.length().mul(11).saturate())
        const gust=smoothstep(.11,.55,a.add(b.mul(.66)).length())
        slope.mulAssign(gust.mul(.48).add(flow.mul(.52),.34))
        result.assign(vec4(slope,flow.sub(2),gust))
      })
    }).ElseIf(jet.greaterThan(.5),()=>{
      const spray=sample(spillUv.mul(.56).add(time.mul(vec2(.017,-.042))),1).rg
      result.w.assign(smoothstep(-.42,.42,spray.x.add(spray.y)))
    })
    return result
  })().toVar()
  const deep=mix(vec3(.014,.062,.076),base,.24)
  const tint=mix(deep,vec3(.074,.148,.12),layer.z.mul(.76)).mul(layer.w)
  const flow=layer.z.add(2), gust=layer.w, pond=layer.z.lessThan(0)
  const current=base.mul(gust.mul(.22).add(.67)).add(vec3(.023,.048,.051).mul(flow,gust))
  const rough=calm.select(.118,smoothstep(.009,.06,pixel).mul(.055).add(.152))
  return {bump:vec3(layer.x,0,layer.y),color:pond.select(current,tint),foam:layer.w,
    rough:rough.add(pond.select(flow.mul(.073).sub(.016),0))}
}

function campus(source,u,site,edges,reflections) {
  const m=standard(source)
  const ink=attribute('finish','vec4'), raw=ink.a.mul(255), tag=raw.round()
  const evening=level(u.evening)
  const night=u.nightMode ? level(u.nightMode) : step(.995,evening)
  const channel=is(tag,8).add(is(tag,10))
  const kind=site ? tag.mod(16) : mix(tag,mix(tag.sub(8),float(1),night),channel)
  const glass=site ? is(kind,1) : is(kind,1).add(step(16,tag))
  const base=ink.rgb.pow(2.2)
  const n=attribute('normal','vec3').normalize()
  const facingEye=facing(n), grazing=facingEye.oneMinus().pow(4)
  if (site) {
    // Every vertex has the same tile radius. Keep it as an object uniform
    // rather than uploading a widened Uint32 per vertex on WebGPU.
    const reach=uniform(512).onObjectUpdate(({object})=>
      2*(object.geometry.attributes.siteRange?.array?.[0] || 256))
    const cutoff=smoothstep(reach.mul(.88),reach,positionWorld.xz.sub(cameraPosition.xz).length())
    m.maskNode=interleavedGradientNoise(screenCoordinate.xy).greaterThanEqual(cutoff)
    // Shadow passes bind the cascade camera, hundreds of metres from the
    // walker. Reusing the view fade there makes nearby roofs stop casting
    // as the view turns. props.js already limits opaque shadow casters.
    if (!source.transparent) m.maskShadowNode=float(1).greaterThan(0)
  }
  if (source.transparent) {
    m.colorNode=site ? vec3(.033,.073,.08) : base.mul(vec3(.55,.65,.68))
    m.opacityNode=mix(source.opacity,.85,grazing)
    m.roughness=.072
    m.emissiveNode=vec3(.027,.032,.04).mul(night)
    reflections?.apply(m,n,float(1),null,!site)
    return m
  }
  const metal=is(kind,2), cedar=is(kind,5)
  const water=site ? is(kind,6) : float(0), jet=site ? is(kind,7) : float(0)
  const paver=site ? is(kind,9).add(is(kind,11)) : is(kind,11).mul(step(.88,n.y))
  const T=n.y.abs().greaterThan(.87).select(vec3(1,0,0),vec3(n.z,0,n.x.negate())).normalize()
  const B=n.cross(T).normalize()
  const P=positionWorld
  const st=vec2(T.dot(P),B.dot(P)), distance=cameraPosition.sub(P).length()
  const stone=site ? u.stone?.value : u.albedoScans?.value[0]
  const stoneN=site ? u.stoneN?.value : u.detailScans?.value[0]
  const stoneMean=site ? u.stoneMean?.value : u.averages?.value[0]
  const wood=site ? u.wood?.value : u.albedoScans?.value[2]
  const woodN=site ? u.woodN?.value : u.detailScans?.value[1]
  const woodMean=site ? u.woodMean?.value : u.averages?.value[2]
  const uv=st.div(site ? 2.18 : mix(4,.91,is(kind,7)))
  const grain=st.div(site ? 1.64 : 1.8)
  let tint=mix(scan(stone,uv,stoneMean),scan(wood,grain,woodMean),cedar)
  let texel=mix(detail(stoneN,uv),detail(woodN,grain),cedar)
  let strength=site ? mix(.61,.23,is(kind,0)) : float(.41)
  if (!site) {
    // Masonry and granite share a sampler. A higher-resolution scan can
    // replace the backing array between frames, including on a cached LOD.
    // Sample one node twice. Two nodes would differ for the first frame after
    // that, and a shader built just then would exceed 16 textures.
    const shared=scans=>scans && texture(scans.value,vec2(0)).onRenderUpdate(()=>scans.value)
    const relief=shared(u.pairedScans), albedo=shared(u.pairedColors)
    // A stone that is modelled has its own joints. It takes the one large face
    // of the masonry scan, folded back at its edges.
    const block=is(kind,12).add(is(kind,13)), size=vec2(.28,.13), fold=st.div(3.55).div(size).mod(2).toVar()
    const face=vec2(.385,.488).add(size.mul(fold.sub(1).abs().oneMinus())), turn=mix(vec2(1),step(fold,vec2(1)).mul(2).sub(1),block)
    for (const [id,layer,scale] of [[4,1,3.55],[6,3,2.65]]) {
      const mask=layer===1 ? is(kind,id).add(block) : is(kind,id), coord=layer===1 ? mix(st.div(scale),face,block) : st.div(scale)
      const mean=u.averages.value[layer]
      tint=mix(tint,albedo.sample(coord).depth(layer>>1).rgb.div(vec3(mean.x,mean.y,mean.z)).clamp(.22,2.4),mask)
      if (relief) texel=mix(texel,relief.sample(coord).depth(layer>>1).rgb,mask)
      strength=mix(strength,layer===1 ? .81 : .66,mask)
    }
    tint=tint.mul(mix(vec3(1),vec3(.994,.983,.975),block))
    texel=vec3(texel.xy.sub(.5).mul(turn).add(.5),texel.z)
    strength=mix(strength,.4,is(kind,13))
  }
  const surface=glass.add(metal).add(water).add(jet).add(paver).oneMinus()
  const fade=smoothstep(site?32:90,site?134:290,distance).oneMinus()
  const amount=mix(strength,.66,cedar).mul(fade).mul(surface)
  let color=base.mul(mix(vec3(1),tint,amount))
  let bump=T.mul(texel.r.sub(.5)).add(B.mul(texel.g.sub(.5))).mul(amount)
  let rough=mix(.81,.55,cedar).add(texel.b.sub(.81).mul(amount))
  let metallic=metal.mul(.55).add(glass.mul(.29))
  let emission=vec3(0)

  if (!site) {
    // The campus brickwork uses staggered 228 x 79 mm courses.
    const pitch=vec2(.228,.079), grid=st.div(pitch)
    const cell=vec2(grid.x.add(grid.y.floor().mod(2).mul(.5)),grid.y)
    const d=vec2(.5).sub(fract(cell).sub(.5).abs()).mul(pitch)
    const aa=max(fwidth(st).mul(.5),vec2(.0001))
    const seam=smoothstep(vec2(.0045).sub(aa),vec2(.0045).add(aa),d).oneMinus()
    const joint=max(seam.x,seam.y).mul(is(kind,7)).mul(smoothstep(.01,.04,max(aa.x,aa.y)).oneMinus())
    color=mix(color,vec3(.29,.264,.224),joint.mul(.76))
    // Dusk occupancy is encoded per corner. Resolve the flag before the
    // sill-to-head value interpolates across the window.
    const dusk=varying(is(raw.round().mod(16),1).mul(step(16,raw)))
    const room=raw.sub(9).div(32).floor()
    const lamp=mix(vec3(1,.56,.27),vec3(.93,.88,.84),fract(room.mul(.618).add(.24)))
    emission=lamp.mul(glass).mul(mix(evening.mul(dusk).mul(.12),float(.112),night))
  } else {
    const surface=siteWater(m,raw,water,jet,u,base,n)
    bump=bump.add(surface.bump)
    const foam=surface.foam
    color=mix(color,surface.color,water)
    color=mix(color,mix(vec3(.09,.18,.21),vec3(.69,.82,.84),foam),jet)
    rough=mix(rough,surface.rough,water)
    rough=mix(rough,foam.mul(.15).add(.12),jet)
    emission=vec3(2.4,1.44,.65).mul(is(tag,64)).mul(evening)
      .add(vec3(.087,.054,.035).mul(night).mul(glass))
    if (u.siteDetail?.value) {
      const leaf=texture(u.siteDetail.value,st.div(.64)).depth(0)
      const body=is(tag.div(16).floor().mod(4),1)
      color=mix(color,base.mul(mix(vec3(.66,.83,.82),vec3(1.17,1.04,.73),leaf.a)).mul(leaf.b).mul(1.67),body)
      bump=bump.add(T.mul(leaf.r.sub(.5)).add(B.mul(leaf.g.sub(.5))).mul(body))
    }
  }

  const slab=gpuPaver({paver,base,n,edges,stone,stoneN,stoneMean,wearMap:u.paverWear?.value})
  color=mix(color,slab.color,paver)
  bump=mix(bump,slab.bump,paver)
  rough=mix(rough,slab.rough,paver)
  const pane=vec2(T.dot(positionLocal),B.dot(positionLocal))
  const warp=sin(pane.mul(vec2(3.3,1.9)).add(sin(pane.yx.mul(3)).mul(.21)))
  bump=bump.add(T.mul(warp.x).add(B.mul(warp.y)).mul(glass).mul(.004))
  color=mix(color,base.mul(vec3(.50,.61,.65)),glass)
  m.colorNode=color
  const normal=n.add(bump).normalize()
  m.normalNode=cameraViewMatrix.mul(vec4(normal,0)).xyz.mul(faceDirection)
  m.emissiveNode=emission
  m.roughnessNode=mix(mix(rough,.32,metal),.113,glass).clamp(.065,1)
  m.metalnessNode=metallic
  reflections?.apply(m,normal,glass,site?water:null,!site)
  return m
}

export function gpuArchitecture(reflections) {
  const cache=new Map(), uniforms=new Map()
  const museum=gpuMuseum(reflections,standard), rooms=gpuRooms(reflections,standard)
  return function convert(mesh,material) {
    const a=mesh.geometry?.attributes
    const beaty=material.name?.match(/^Beaty (Glass|Proxy|Lamp|Alloy|Bone|Surface)$/)?.[1]
    if (beaty) return museum(material,beaty)
    const room=material.name?.match(/^Room (Glass|Lamp|Alloy|Surface)$/)?.[1]
    if (room) return rooms(material,room)
    if (a?.finish?.itemSize!==4) return null
    // Native unorm16x4 preserves the 0.1 mm scale without widening each
    // distance to a 32-bit integer when the WebGPU backend uploads it.
    if (a?.paverEdge) a.paverEdge.normalized=true
    const site=!!a?.siteRange || material.userData?.surfaceLight==='paving'
    const family=site?'site':'facade'
    const key=[family,material.side,material.transparent,material.opacity,material.depthWrite,!!a?.paverEdge].join(':')
    if (!cache.has(key)) {
      if (!uniforms.has(family)) uniforms.set(family,bindings(material))
      const m=campus(material,uniforms.get(family),site,!!a.paverEdge,reflections)
      m.name='GPU '+family
      cache.set(key,m)
    }
    return cache.get(key)
  }
}
