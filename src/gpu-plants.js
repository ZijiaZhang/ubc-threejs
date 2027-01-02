import * as T from 'three/webgpu'
import {
  atan, attribute, cameraPosition, cameraProjectionMatrix, cameraViewMatrix, cameraWorldMatrix,
  diffuseColor, faceDirection, float, instanceIndex, interleavedGradientNoise, mix, normalMap, normalView,
  normalViewGeometry, normalWorld, positionGeometry, positionView, positionViewDirection, positionWorld, referenceAttribute,
  screenCoordinate, select, smoothstep, sRGBTransferEOTF, texture, time, uv, varying,
  vec2, vec3, vec4,
} from 'three/tsl'
import { uniform, ofObject, given } from './gpu-uniform.js'
import { fast } from './fast.js'
import { levels } from './lod.js'
import { sodBlades } from './sod-gpu.js'
import { azalea, bedTint, seasons } from './season.js'
import { air, windAt } from './wind.js'
import { toSun as sunward } from './leaf-light.js'

// NodeMaterial evaluates positionNode after applying instanceMatrix. Build from
// the original vertex, transforming it exactly once, even during shadow passes.
const matrix = referenceAttribute('instanceMatrix','mat4')
const bx = matrix.element(0).xyz, by = matrix.element(1).xyz, bz = matrix.element(2).xyz
const root = matrix.element(3).xyz, p = positionGeometry
const pose = xyz => matrix.mul(vec4(xyz,1)).xyz
const noise = interleavedGradientNoise(screenCoordinate.xy)
const rangeValue = ref => uniform(ref.value).onRenderUpdate(()=>ref.value)
const bend = (xz,y) => vec3(xz.x,y,xz.y)
const toSun = uniform(sunward)

function materialFor(source) {
  const NodeMaterial = source.isMeshStandardMaterial ? T.MeshStandardNodeMaterial : T.MeshLambertNodeMaterial
  const m = new NodeMaterial()
  m.color.copy(source.color)
  m.side = source.side
  m.shadowSide = source.shadowSide
  m.vertexColors = source.vertexColors
  m.alphaTest = source.alphaTest
  m.transparent = source.transparent
  m.opacity = source.opacity
  m.depthWrite = source.depthWrite
  m.flatShading = source.flatShading
  if (source.isMeshStandardMaterial) {
    m.roughness = source.roughness
    m.metalness = source.metalness
    m.normalMap = source.normalMap
    m.normalScale.copy(source.normalScale)
  }
  return m
}

// Add the shadowed back-light and wax lobe of leaf-light.js to Lambert.
// Pigment alpha in the flower beds specifies transmission, not coverage.
export class LeafLight extends T.PhongLightingModel {
  // crown: one flat picture stands for all leaves of a tree, those that face the
  // sun and those that let it through. open: share of the sun that gets in.
  constructor(sky,thickness,pass,gloss,{crown,open,glow,skin,air}={}) {
    super(false)
    this.skin = skin
    this.air = air
    this.glow = glow
    this.crown = crown
    this.open = open
    this.gloss = gloss
    this.sky = sky
    this.thickness = thickness
    this.pass = pass
  }
  transmission() {
    const c = diffuseColor.rgb
    if (this.crown) return c.mul(vec3(1.06,1.14,.60)).mul(this.pass)
    if (this.pass) return c.mul(this.pass)
    if (this.glow) return c.mul(vec3(1.22,1.30,.55)).mul(this.glow)
    if (this.thickness) return c.mul(vec3(.7,.78,.43))
      .mul(float(.42).sub(this.thickness).mul(2.8).exp2()).min(vec3(.24,.38,.12))
    return c.mul(vec3(.63,.72,.37)).mul(mix(.77,1.14,smoothstep(.02,.28,c.g))).min(vec3(.19,.32,.11))
  }
  direct({lightDirection:L,lightColor,reflectedLight}) {
    const V=positionViewDirection, N=normalView
    const nl=N.dot(L), front=nl.saturate(), nv=N.dot(V).saturate()
    const forward=V.dot(L).negate().saturate().pow4()
    const behind=this.crown ? nl.mul(-.75).add(.25) : nl.negate()
    const through=this.transmission().mul(behind.max(0)).mul(forward.mul(.68).add(.82))
    const halfway=L.add(V)
    const H=halfway.div(halfway.dot(halfway).max(.000001).sqrt())
    const nh=N.dot(H).saturate(), vh=V.dot(H).saturate()
    const rough=this.thickness
      ? this.thickness.mul(.19).add(.405).add(smoothstep(4,38,positionView.length()).mul(.12))
        .add(smoothstep(-.26,.26,N.dot(cameraViewMatrix.element(1).xyz).negate()).mul(.09)).clamp(.42,.80)
      : smoothstep(3,34,positionView.length()).mul(.10).add(.57)
    const a2=rough.pow4()
    const D=a2.div(a2.sub(1).mul(nh.mul(nh)).add(1).pow2())
    const smith=z=>a2.add(a2.oneMinus().mul(z.mul(z))).sqrt()
    const G=float(.5).div(front.mul(smith(nv)).add(nv.mul(smith(front))).max(.0001))
    const F=vh.oneMinus().pow(5).mul(.973).add(.027)
    let wax=D.mul(G).mul(F).mul(front).mul(smoothstep(0,.18,nv))
    if (this.gloss) wax=wax.min(this.gloss)
    const reflected=diffuseColor.rgb.mul(front).mul(.973)
    let all=reflected.add(through).add(wax)
    if (this.open) all=all.mul(this.open)
    reflectedLight.directDiffuse.addAssign(all.mul(lightColor).mul(1/Math.PI))
  }
  indirect(builder) {
    const {irradiance,ambientOcclusion,reflectedLight}=builder.context
    // The opposite face sees the ground where the front receives skylight.
    const hemi=builder.lightsNode.getLightNodes(builder).find(node=>node.light?.isHemisphereLight)
    const near=this.air?.toward(normalWorld), far=this.air?.toward(normalWorld.negate())
    let diffuse=diffuseColor.rgb.mul(near ? irradiance.mul(near) : irradiance)
    if (hemi) {
      const side=normalWorld.dot(hemi.lightDirectionNode).mul(.5).add(.5)
      const back=mix(hemi.colorNode,hemi.groundColorNode,side)
      diffuse=diffuse.add(this.transmission().mul(far ? back.mul(far) : back))
    }
    if (this.skin) diffuse=diffuse.add(irradiance.mul(this.skin))
    reflectedLight.indirectDiffuse.addAssign(diffuse.mul(ambientOcclusion).mul(this.sky).mul(1/Math.PI))
  }
}

// Upright blades catch a low sun that only grazes the ground, and glow against
// it. The scan of the lawn below also gets the light of the sky's picture, which
// a Lambert surface does not: without `skyShare` blades stand in the shade like pins.
// By day that picture is strongest. With the light of the day at sunset the tips
// were pale hairs. The blue in it keeps them from the colour of straw, and so does
// the green in the sun's light on them.
const skyShare = uniform(1.6).onRenderUpdate(({scene},self)=>{
  if (scene) self.value=Math.max(1.2,.32+8*scene.environmentIntensity)
})
class BladeLight extends T.PhongLightingModel {
  constructor(near,tip) {
    super(false)
    this.near = near
    this.tip = tip
  }
  direct({lightDirection:L,lightColor,reflectedLight}) {
    const nl=normalView.dot(L).saturate(), forward=positionViewDirection.dot(L).negate().saturate().pow4()
    const front=nl.add(nl.oneMinus().pow2().mul(.12).mul(this.near))
    const light=diffuseColor.rgb.mul(vec3(.85,1.05,1)).mul(vec3(.7,1.2,.4).mul(forward.mul(this.tip).mul(.2)).add(front))
    reflectedLight.directDiffuse.addAssign(light.mul(lightColor).mul(1/Math.PI))
  }
  indirect(builder) {
    const {irradiance,ambientOcclusion,reflectedLight}=builder.context
    reflectedLight.indirectDiffuse.addAssign(diffuseColor.rgb.mul(irradiance).mul(ambientOcclusion).mul(vec3(1.02,1.1,1.2).mul(skyShare).div(Math.PI)))
  }
}

function sampleColour(m,map,coords,bias,balance=vec3(1),bark=false) {
  const texel = texture(map,coords).bias(bias)
  const rgb = map.premultiplyAlpha ? sRGBTransferEOTF(texel.rgb.div(texel.a.max(.001))) : texel.rgb
  // Keep .map unset. Three's shadow override multiplies map.a and colorNode.a
  // otherwise, which would sample the wrong atlas cell and cut out twice.
  m.userData.shadowAlpha = texel.a
  let tint = fast ? given(m.color.clone()) : vec3(m.color.r,m.color.g,m.color.b)
  // The tint of a crown is for its leaves. Bark is all that is redder than green.
  if (bark) tint = mix(tint,vec3(.74,.82,1),smoothstep(.92,1.08,rgb.r.div(rgb.g.max(.001))))
  m.colorNode = vec4(rgb.mul(tint).mul(balance),texel.a)
}

function card(m,source,oak) {
  // Orthographic shadow views face the sun. Perspective views face the eye.
  const direction = select(cameraProjectionMatrix.element(3).w.greaterThan(.5),
    cameraWorldMatrix.element(2).xz,cameraPosition.xz.sub(root.xz))
  const front = direction.add(vec2(.00001,0)).normalize()
  const right = vec2(front.y,front.x.negate())
  const angle = atan(front.dot(bx.xz.normalize()),front.dot(bz.xz.normalize()))
  const index = angle.mul(4/Math.PI).add(.5).floor().add(8).mod(8)
  const cell = vec2(index.mod(2),index.mul(.5).floor().mod(2))
  const st = vec2(select(index.greaterThanEqual(4),uv().x.oneMinus(),uv().x),uv().y.oneMinus())
  const coords = varying(cell.add(st).mul(.5))
  let tint
  if (source.defines?.BROAD_CROWN) {
    const frame = index.mod(4)
    tint = varying(select(frame.lessThan(.5),vec3(1.08),
      select(frame.lessThan(1.5),vec3(.97),select(frame.lessThan(2.5),
        vec3(1.36,1.30,1.24),vec3(.48,.66,.81)))))
  }
  sampleColour(m,source.map,coords,oak ? -.55 : -.58,tint,source.userData.crown.bark)
  const offset = right.mul(p.x).mul(bx.length())
  m.positionNode = root.add(bend(offset,p.y.mul(by.length())))
  const lateral = right.mul(uv().x.sub(.5).mul(1.7)).add(front.mul(oak ? .58 : .64))
  const height = uv().y.sub(oak ? .43 : .46).mul(oak ? 1.85 : 1.9)
  m.normalNode = varying(cameraViewMatrix.mul(vec4(bend(lateral,height),0)).xyz).normalize()
  // The picture has one side that faces the eye. A crown has leaves on all sides:
  // the sun behind it comes through its edge and its top, and the sky reaches the
  // top more than the foot, as in the near models.
  const y=uv().y, edge=uv().x.mul(2).sub(1).abs().max(y)
  const {open}=source.userData.crown
  const sky=mix(.58,1.06,smoothstep(.08,.72,y)).mul(given(open))
  m.setupLightingModel=()=>new LeafLight(sky,null,mix(.16,.45,smoothstep(.35,.95,edge)),float(.004),{crown:true})
  // No crown lies in the shadow of its own picture, which stands across the sun.
  const low=toSun.xz.length().max(.2), clear=p.x.abs().mul(bx.length()).mul(.5).min(2.2)
  const across=varying(offset.dot(toSun.xz.div(low))), free=varying(clear)
  m.receivedShadowPositionNode=positionWorld.add(toSun.mul(across.negate().max(0).add(free).div(low)))
}

function flutter() {
  const world=pose(p)
  const here=windAt(root.xz), hard=here.z.mul(air.x.min(3.4)).toVar()
  const gust=world.xz.dot(vec2(.32,.24)).add(air.z.mul(1.53)).add(here.w).sin().mul(hard)
  const flicker=world.y.mul(3.1).add(world.x.mul(1.84)).add(air.z.mul(3.1)).sin().mul(hard)
  return {gust,flicker}
}

function oakTree(m,source,refs,isCard,leaf) {
  const eye=uniform(refs.eye)
  const limits=uniform(refs.limits)
  const d=eye.xz.sub(root.xz).length()
  const fade=varying(vec2(smoothstep(limits.x,limits.y,d),smoothstep(limits.z,limits.w,d)))
  m.maskNode=noise.lessThan(fade.x).and(noise.greaterThanEqual(fade.y))
  if (isCard) return card(m,source,true)

  const phase=root.xz.dot(vec2(.714,1.439))
  const lift=smoothstep(1.8,9.7,p.y)
  const branch=vec2(phase.cos(),phase.mul(.7).sin()).mul(.21)
    .mul(smoothstep(0,3,p.y)).mul(lift.oneMinus())
  const crown=vec2(p.y.mul(.75).add(phase).sin(),phase.mul(.5).cos()).mul(.26).mul(lift)
  const h=p.y.add(p.xz.dot(vec2(phase.sin(),phase.cos())).mul(.042).mul(lift.oneMinus()))
  let xz=p.xz
  if (!leaf) {
    const stem=smoothstep(.23,.65,p.xz.length()).oneMinus().mul(smoothstep(2.6,4.3,p.y).oneMinus())
    const base=smoothstep(-.1,1.15,p.y).oneMinus()
    const ridge=atan(p.z,p.x.add(.000001)).mul(5).add(phase).sin()
    const flare=phase.cos().mul(.10).add(.34).add(base.mul(ridge.mul(.23).add(.72)))
    xz=xz.mul(stem.mul(flare).add(1))
    const near=smoothstep(2,10,positionView.length()).oneMinus()
    const pores=texture(source.map,uv().mul(3.19).add(vec2(.21,.76))).rgb
    const grain=pores.dot(vec3(.24,.65,.11)).sub(.19).clamp(-.18,.35).mul(near)
    const bark=texture(source.map).rgb.mul(varying(base.mul(.38).oneMinus())).mul(grain.mul(.68).add(1))
    m.colorNode=vec4(bark,1)
    m.roughnessNode=float(.89).sub(grain.mul(.65)).clamp(.63,.97)
  }
  const resting=bend(xz.add(branch).add(crown),h)
  m.positionNode=pose(resting)
  if (!leaf) return
  const st=varying(uv().add(attribute('leafCell','vec2')).mul(.5))
  sampleColour(m,source.map,st,-.35)
  let thickness
  if (source.normalMap) {
    const detail=texture(source.normalMap,st).bias(-.35)
    thickness=detail.b
    m.normalNode=normalMap(detail.rgb,vec2(1))
    m.normalNode.unpackNormalMode=T.NormalRGPacking
  }
  m.setupLightingModel=()=>new LeafLight(1.54,thickness)
  const {gust,flicker}=flutter()
  const tip=uv().y.oneMinus()
  const breeze=gust.add(flicker.mul(.44)).mul(lift.add(.53)).mul(tip)
  m.castShadowPositionNode=m.positionNode
  m.positionNode=pose(resting.add(bend(vec2(.012,.006).mul(breeze),flicker.mul(.005).mul(tip))))
}

// A shrub with a picture goes through the year as those without one.
const turning=m=>{m.colorNode=vec4(m.colorNode.rgb.mul(varying(bedTint(root.xz,root.xz.dot(vec2(5.412,7.831)).fract(),root.x.mul(.9).add(root.z.mul(.7).sin().mul(1.3)).sin().mul(.5).add(.5)))),m.colorNode.a)}

function street(m,source,isCard) {
  const {fade,foliage} = source.userData
  if (fade) {
    const scale=bx.length().max(by.length())
    const reach=rangeValue(fade.range).mul(fade.span ? scale.mul(given(fade.span*.62)).clamp(.56,1) : 1)
    const d=cameraPosition.xz.sub(root.xz).length()
    m.maskNode=noise.greaterThanEqual(varying(smoothstep(reach.mul(.80),reach.sub(1.3),d)))
    // Shadow cameras are not the walking camera: always true.
    m.maskShadowNode=float(1).greaterThan(0)
  }
  if (isCard) return card(m,source,false)
  // Trunks, stones and leaves without a picture cut nothing out.
  m.userData.plainShadow=!(source.alphaTest>0) && !source.transparent
  if (!foliage) {
    m.map=source.map
    return
  }
  if (source.map) sampleColour(m,source.map,uv(),-.42)
  if (seasons && source.map && foliage.kind==='shrub') turning(m)
  const {gust,flicker}=flutter()
  const sway=gust.add(flicker.mul(.38)).mul(smoothstep(0,4,p.y))
  m.positionNode=pose(p.add(vec3(.018,0,.008).mul(sway)))
  m.castShadowPositionNode=pose(p)
  const {kind,width,height,wax}=foliage
  const bright=kind==='tree' ? 1.7 : 1.34
  let sky=fast ? given(bright*.64) : float(bright).mul(.64)
  if (width>0 && height>0) {
    const openness=p.y.div(given(height)).add(p.xz.dot(p.xz).mul(given(1.65/(width*width))))
    sky=sky.mul(mix(.58,1.06,smoothstep(.45,1,openness)))
  } else if (source.map) sky=sky.mul(smoothstep(0,.5,p.y).mul(.5).add(.5)) // close to the ground little sky is left
  let open=null
  if (kind==='shrub' && !source.map) {
    // The shrubs without a picture: a crown of a metre and a half on stems.
    const inside=inBush(vec3(p.x.mul(.69),p.y.mul(.89).sub(.02),p.z.mul(.69)))
    sky=sky.mul(inside)
    open=varying(inside.mul(.3).add(.7))
    m.normalNode=rounded(p.sub(vec3(0,.14,0)))
    if (seasons) m.colorNode=vec4(given(m.color.clone()).mul(varying(bedTint(root.xz,root.xz.dot(vec2(5.412,7.831)).fract(),root.x.mul(.9).add(root.z.mul(.7).sin().mul(1.3)).sin().mul(.5).add(.5)))),1)
  }
  const gain=varying(sky)
  m.setupLightingModel=()=>new LeafLight(gain,null,null,wax,{open})
}

// Less sky and sun reach the middle of a bush and its foot. at: place in a bush
// one unit wide, from the foot of its stems.
const inBush=at=>mix(.40,1,smoothstep(.12,.62,at.length()))
// The leaves lean outwards: that gives a bush a sunny and a shady side.
function rounded(out) {
  const axes=bx.mul(out.x).add(by.mul(out.y)).add(bz.mul(out.z))
  return mix(normalViewGeometry.mul(faceDirection),varying(cameraViewMatrix.mul(vec4(axes,0)).xyz).normalize(),.40).normalize()
}

function bed(m,source) {
  const {range,transmission}=source.userData.bed
  // No two plants have the same green, and neighbours are more alike than others.
  const each=root.xz.dot(vec2(5.412,7.831)).fract(), patch=root.x.mul(.9).add(root.z.mul(.7).sin().mul(1.3)).sin().mul(.5).add(.5)
  const own=mix(vec3(.80,.86,.84),vec3(1.18,1.10,.94),mix(each,patch,.5)).mul(p.y.mul(.25).add(1))
  const own_=seasons ? own.mul(bedTint(root.xz,each,patch)) : own
  let pass, inside
  if (source.map) {
    const tint=texture(source.map)
    m.colorNode=vec4(tint.rgb.div(tint.a.max(.001)).pow2(),tint.a)
    m.userData.shadowAlpha=tint.a
    const reach=rangeValue(range)
    m.maskNode=noise.greaterThanEqual(smoothstep(reach.mul(.84),reach.sub(1),positionView.length()))
    m.maskShadowNode=float(1).greaterThan(0)
    pass=fast ? given(transmission) : float(transmission)
    inside=mix(.45,1,smoothstep(-.5,.12,varying(p.y)))
    const green=m.colorNode.rgb.mul(varying(own_))
    if (seasons) {const bloom=azalea(varying(root.xz),varying(p),varying(each),varying(patch)).toVar();m.colorNode=vec4(mix(green,bloom.rgb.mul(tint.g.mul(.6).add(.7)),bloom.a),tint.a)}
    else m.colorNode=vec4(green,tint.a)
  } else {
    const pigment=attribute('pigment','vec4')
    // Stems let no light through. So do the hearts of flowers, which are bright.
    // Those of real shrubs are grey brown, not terracotta, and dull at the foot.
    const paint=pigment.rgb.pow2(), stem=pigment.a.lessThan(.002).and(paint.r.lessThan(.12))
    const bark=vec3(.060,.052,.042).mul(mix(.55,1,smoothstep(-.5,0,p.y)))
    const bloom=seasons ? azalea(root.xz,p,each,patch).toVar() : null, leafy=seasons ? mix(paint.mul(own_),bloom.rgb,bloom.a) : paint.mul(own_)
    m.colorNode=vec4(varying(select(stem,bark,select(pigment.a.lessThan(.002),paint,leafy))),1)
    m.userData.plainShadow=!(source.alphaTest>0)
    pass=varying(pigment.a)
    inside=varying(inBush(p.mul(vec3(1,.8,1)).add(vec3(0,.38,0))))
    m.normalNode=rounded(p.add(vec3(0,.35,0)))
  }
  m.setupLightingModel=()=>new LeafLight(inside,null,pass,null,{open:inside.mul(.3).add(.7)})
}

function lawn(m) {
  const d=root.xz.sub(cameraPosition.xz).length()
  // All six patch geometries share this material. The first blade's reach
  // is the fixed coverage of the current patch, as in groundTurf.select.
  const coverage=ofObject(1).onObjectUpdate(({object})=>object.geometry.attributes.reach.getX(0))
  const scale=uniform(1).onRenderUpdate(()=>levels.grassScale)
  const radius=attribute('reach','float')
  const limit=select(radius.lessThan(coverage),radius.mul(scale).min(coverage),coverage)
  const reach=limit.mul(root.xz.dot(vec2(5.412,7.831)).fract().mul(.12).add(.88))
  const fade=smoothstep(reach.mul(.66),reach,d).oneMinus()
  const tip=smoothstep(0,.056,p.y)
  const moisture=root.xz.dot(vec2(1.47,.86)).add(root.z.mul(2.34).sin()).sin()
  const here=windAt(root.xz)
  const gust=air.z.mul(1.78).sub(root.xz.dot(vec2(.83,.42))).sin().mul(.38)
    .add(air.z.mul(3.26).sub(root.x.mul(2.4)).add(root.z).add(moisture).sin().mul(.19)).add(.53).mul(here.z.mul(air.x))
  const wind=vec3(here.x,0,here.y)
  const bendTip=vec2(wind.dot(bx),wind.dot(bz)).mul(.009).mul(tip.pow2()).mul(gust)
    .mul(smoothstep(9,34,d).oneMinus())
  const spread=attribute('spread','vec2').mul(d.sub(6).mul(.00034).clamp(0,.022))
  const xz=p.xz.add(bendTip).add(spread).mul(smoothstep(0,.42,fade))
  m.positionNode=pose(bend(xz,p.y.add(.008).mul(fade).sub(.008)))
  const shade=vec3(moisture.mul(.27).add(1.10),moisture.mul(-.06).add(1.08),.92)
  // Near the eye a tuft is dark at its foot and light at its tips. Further away,
  // where nobody can tell the blades apart, both come close to the scan below.
  const far=smoothstep(4,14,d), tone=mix(mix(.62,.94,far),mix(1.25,1.06,far),tip)
  // No two tufts are the same: in the shade that is all one sees of them.
  const tuft=root.xz.dot(vec2(23.7,41.3)).sin().mul(.24).add(1.04)
  const blade=attribute('color','vec3').mul(shade).mul(tone).mul(tuft)
  m.vertexColors=false
  m.colorNode=vec4(varying(mix(blade,vec3(.112,.135,.032),smoothstep(5,40,d).mul(.85))),1)
  m.normalNode=normalViewGeometry
  const near=varying(smoothstep(14,40,d).oneMinus()), top=varying(tip.mul(smoothstep(14,40,d).oneMinus()))
  m.setupLightingModel=()=>new BladeLight(near,top)
}

function litter(m,source) {
  if (!source.map) {
    // The footprint was an unlit, translucent stain below each blade.
    m.emissive.copy(source.color)
    m.color.setRGB(0,0,0)
    const stain=uv().sub(vec2(.5,.46)).mul(2)
    m.opacityNode=smoothstep(.07,.90,stain.dot(stain)).oneMinus().mul(source.opacity)
    return
  }
  const i=float(instanceIndex).mod(4)
  const st=varying(uv().add(vec2(i.mod(2),i.mul(.5).floor())).mul(.5))
  const leaf=texture(source.map,st)
  const natural=leaf.rgb.div(leaf.a.max(.02))
  const veins=natural.dot(vec3(.30,.64,.06))
  m.colorNode=vec4(mix(vec3(1),natural.mul(2),.18).mul(veins.pow2()).mul(4.6),leaf.a)
}

export function gpuPlants() {
  const cache=new WeakMap()
  return function convert(mesh,source) {
    const group=mesh.parent?.name, oak=mesh.userData.oak
    // Mobile shadow-only oaks reuse the visible material, but have a
    // distinct fade interval. Blocks within one interval can share nodes.
    const key=oak?.limits??source
    if (cache.has(key)) return cache.get(key)
    const card=mesh.name.endsWith(' • distance') || mesh.name.endsWith(' • sun')
    let m
    if (oak) {
      m=materialFor(source)
      oakTree(m,source,oak,mesh.name.startsWith('Red oak crown '),!!mesh.geometry.attributes.leafCell)
    } else if (source.userData.bed) {
      m=materialFor(source)
      bed(m,source)
    } else if (group==='Main Mall · fallen leaves' || source.userData.stain) {
      m=materialFor(source)
      litter(m,source)
    } else if (group==='Campus planting' || source.userData.foliage || mesh.userData.instanceLimit) {
      m=materialFor(source)
      street(m,source,card)
      if (seasons && card && /shrub/i.test(mesh.name)) turning(m)
    } else if (mesh.name==='Lawn') {
      m=materialFor(source)
      lawn(m)
    } else if (mesh.name==='Sod') {
      m=materialFor(source)
      sodBlades(m,skyShare)
    } else if (mesh.name.startsWith('Oak roots ')) {
      m=materialFor(source)
      m.map=source.map
      m.userData.plainShadow=!(source.alphaTest>0)
    } else return null
    cache.set(key,m)
    return m
  }
}
