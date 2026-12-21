import { MeshStandardNodeMaterial } from 'three/webgpu'
import {
  attribute, cameraPosition, cameraViewMatrix, faceDirection, float, fract, fwidth,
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

function museum(source,type) {
  const m=standard(source)
  const proxy=type==='Proxy', lamp=type==='Lamp', glass=type==='Glass'
  const ink=proxy ? vec4(.20,.23,.26,1) : attribute('finish','vec4')
  const base=ink.rgb.pow(2.2)
  const night=level(source.uniforms?.night)
  if (glass || proxy) {
    m.colorNode=proxy ? mix(vec3(.023,.035,.045),vec3(.115,.078,.044),night) : base.mul(.11)
    m.metalness=proxy ? .37 : .06
    m.roughness=.085
    if (glass) m.opacityNode=mix(.105,.81,facing(attribute('normal','vec3').normalize()).oneMinus().pow(5))
  } else if (lamp) {
    m.colorNode=vec3(0)
    m.emissiveNode=base.mul(mix(3.6,1.85,night))
  } else {
    // The alpha channel here stores skylight access, not a finish tag.
    const access=mix(.24,1,ink.a)
    const lower=smoothstep(-2.2,.5,positionLocal.y).oneMinus()
    m.colorNode=base.mul(access)
    m.emissiveNode=base.mul(vec3(1,.775,.58)).mul(access).mul(mix(.23,.58,lower))
    m.metalness=type==='Alloy' ? .62 : 0
    m.roughness=type==='Alloy' ? .32 : type==='Bone' ? .73 : .85
  }
  return m
}

function ring(point,x,z,phase) {
  const delta=point.sub(vec2(x,z)), r=delta.length()
  const angle=r.mul(28.5).sub(time.mul(8.2)).add(phase)
  const pulse=angle.cos().mul(.036).add(angle.mul(1.74).cos().mul(.014))
  return delta.div(max(r,.05)).mul(pulse).mul(smoothstep(.12,1.95,r).oneMinus())
}

function siteWater(m,raw,water,bump) {
  const p=positionWorld.xz
  const wave=p.dot(vec2(9.4,4.9)).sub(time.mul(4.1))
  const chop=p.dot(vec2(-7.8,22.7)).add(time.mul(6.8)).add(wave.sin().mul(.35))
  const ripples=vec2(.016,.008).mul(wave.cos()).add(vec2(-.004,.012).mul(chop.cos()))
    .add(ring(p,30.842,-43.122,.4)).add(ring(p,29.631,-45.400,1.7)).add(ring(p,28.410,-47.696,3.2))
  // Keep water displacement in the position graph so the shadow pass uses
  // the same jet silhouette. The fountain and all furniture share packets.
  const phase=positionLocal.dot(vec3(3.9,9.7,6.4)).sub(time.mul(10))
  const offset=vec3(phase.mul(.73).sin().mul(.006),phase.sin().mul(.012),phase.mul(.91).cos().mul(.006))
  m.positionNode=positionLocal.add(offset.mul(is(raw,7)))
  return bump.add(vec3(ripples.x,0,ripples.y).mul(water))
}

function campus(source,u,site,edges) {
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
  }
  if (source.transparent) {
    m.colorNode=site ? vec3(.033,.073,.08) : base.mul(vec3(.55,.65,.68))
    m.opacityNode=mix(source.opacity,.85,grazing)
    m.roughness=.072
    m.emissiveNode=vec3(.027,.032,.04).mul(night)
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
    for (const [id,layer,scale] of [[4,1,3.55],[6,3,2.65]]) {
      const mask=is(kind,id), coord=st.div(scale)
      tint=mix(tint,scan(u.albedoScans?.value[layer],coord,u.averages?.value[layer]),mask)
      texel=mix(texel,detail(u.normalScans?.value[layer],coord),mask)
      strength=mix(strength,layer===1 ? .81 : .66,mask)
    }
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
    bump=siteWater(m,raw,water,bump)
    const foam=P.dot(vec3(13.2,48,19)).add(time.mul(25)).sin().mul(.5).add(.5)
    color=mix(color,base.mul(.70),water)
    color=mix(color,mix(vec3(.09,.18,.21),vec3(.69,.82,.84),foam),jet)
    metallic=metallic.add(water.mul(.27))
    rough=mix(rough,.085,water)
    rough=mix(rough,foam.mul(.15).add(.12),jet)
    emission=vec3(2.4,1.44,.65).mul(is(tag,64)).mul(evening)
      .add(vec3(.087,.054,.035).mul(night).mul(glass))
    if (u.boxwood?.value) {
      const leaf=texture(u.boxwood.value,st.div(.64))
      const body=is(tag.div(16).floor().mod(4),1)
      color=mix(color,base.mul(mix(vec3(.66,.83,.82),vec3(1.17,1.04,.73),leaf.a)).mul(leaf.b).mul(1.67),body)
      bump=bump.add(T.mul(leaf.r.sub(.5)).add(B.mul(leaf.g.sub(.5))).mul(body))
    }
  }

  // Existing joint distances survive the mesh conversion. No synthetic
  // grid is introduced across cut stones or split paving cells.
  const court=vec2(P.x.mul(.88294759).sub(P.z.mul(.46947156)),P.x.mul(-.46947156).sub(P.z.mul(.88294759)))
  const wear=u.paverWear?.value ? texture(u.paverWear.value,court.div(5.83)).rgb : vec3(0)
  const stoneUV=court.mul(.76)
  const sediment=smoothstep(.31,.86,wear.g)
  let dirt=sediment.mul(.38).add(wear.b.mul(.49))
  if (edges) {
    const edge=attribute('paverEdge','vec4').mul(65535*.0001)
    const size=min(edge.x.add(edge.y),edge.z.add(edge.w))
    const margin=min(min(edge.x,edge.y),min(edge.z,edge.w))
    const cut=wear.r.pow(2).mul(.014).add(.003)
    const near=smoothstep(.002,.03,fwidth(margin)).oneMinus().mul(step(.028,size))
    dirt=dirt.add(smoothstep(cut,cut.add(.012),margin).oneMinus().mul(.53).mul(near))
  }
  const slab=base.mul(mix(vec3(1),scan(stone,stoneUV,stoneMean),.57))
    .mul(mix(vec3(1.08,1.08,1.07),vec3(.46,.42,.36),dirt.saturate()))
  color=mix(color,slab,paver)
  const sand=detail(stoneN,stoneUV).rg.sub(.5).mul(.83)
  bump=bump.add(vec3(sand.x,0,sand.y).mul(paver))
  rough=mix(rough,dirt.mul(.19).add(.67),paver)
  const pane=vec2(T.dot(positionLocal),B.dot(positionLocal))
  const warp=sin(pane.mul(vec2(3.3,1.9)).add(sin(pane.yx.mul(3)).mul(.21)))
  bump=bump.add(T.mul(warp.x).add(B.mul(warp.y)).mul(glass).mul(.004))
  color=mix(color,base.mul(vec3(.50,.61,.65)),glass)
  m.colorNode=color
  m.normalNode=cameraViewMatrix.mul(vec4(n.add(bump).normalize(),0)).xyz.mul(faceDirection)
  m.emissiveNode=emission
  m.roughnessNode=mix(mix(rough,.32,metal),.113,glass).clamp(.065,1)
  m.metalnessNode=metallic
  return m
}

export function gpuArchitecture() {
  const cache=new Map(), uniforms=new Map()
  return function convert(mesh,material) {
    const a=mesh.geometry?.attributes
    const beaty=material.name?.match(/^Beaty (Glass|Proxy|Lamp|Alloy|Bone|Surface)$/)?.[1]
    if (!beaty && a?.finish?.itemSize!==4) return null
    // Native unorm16x4 preserves the 0.1 mm scale without widening each
    // distance to a 32-bit integer when the WebGPU backend uploads it.
    if (a?.paverEdge) a.paverEdge.normalized=true
    const site=!!a?.siteRange || material.userData?.surfaceLight==='paving'
    const family=beaty || (site?'site':'facade')
    const key=[family,material.side,material.transparent,material.opacity,material.depthWrite,!!a?.paverEdge].join(':')
    if (!cache.has(key)) {
      if (!beaty && !uniforms.has(family)) uniforms.set(family,bindings(material))
      const m=beaty ? museum(material,beaty) : campus(material,uniforms.get(family),site,!!a.paverEdge)
      m.name='GPU '+family
      cache.set(key,m)
    }
    return cache.get(key)
  }
}
