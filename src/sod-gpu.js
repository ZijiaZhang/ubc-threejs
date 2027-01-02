// Light and shape of the mown lawn of sod.js (local trial).
import * as T from 'three/webgpu'
import {
  Fn, If, attribute, cameraPosition, cameraViewMatrix, diffuseColor, float, mat3, mix, normalView, positionGeometry, positionViewDirection,
  property, referenceAttribute, select, smoothstep, time, varying, vec2, vec3, vec4,
} from 'three/tsl'
import { hasPetals, petalsOnLawn } from './season-fx.js'
import { LAYERS, autumnAt, carpet, freshly, lush, springAt, wetAt, witherAt, leafAt, leafTint, seasons, strewn } from './season.js'
import { uniform, ofObject } from './gpu-uniform.js'
import { levels } from './lod.js'
import { SOD } from './sod.js'
import { air, waveOver, windAt } from './wind.js'
import { strong } from './power.js'
import { mobile } from './device.js'
import { blades, turfColour } from './pitch.js'
import { GREEN, STRAW, YELLOW, cornerNoise as noise } from './gpu-ground.js'

const matrix=referenceAttribute('instanceMatrix','mat4'), p=positionGeometry
const root=matrix.element(3).xyz
const pose=v=>matrix.mul(vec4(v,1)).xyz

// Sun and sky fade separately on their way down between the blades.
export class SodLight extends T.PhongLightingModel {
  constructor(depth,near,skyShare) { super(false);Object.assign(this,{depth,near,skyShare}) }
  direct({lightDirection:L,lightColor,reflectedLight}) {
    const face=normalView.dot(L).saturate(), forward=positionViewDirection.dot(L).negate().saturate().pow4()
    const inside=mix(.24,1,this.depth.pow(1.35))
    // A blade with the sun behind it glows; one that is seen flat against it shines a little.
    const through=vec3(.75,1.25,.35).mul(forward.mul(.45).add(face.oneMinus().pow2().mul(.10))).mul(this.near)
    const half=L.add(positionViewDirection).normalize(), wax=normalView.dot(half).saturate().pow(38).mul(this.near).mul(.028)
    const light=diffuseColor.rgb.mul(vec3(.85,1.05,1)).mul(through.add(face)).add(wax)
    reflectedLight.directDiffuse.addAssign(light.mul(lightColor).mul(inside).mul(1/Math.PI))
  }
  indirect(builder) {
    const {irradiance,ambientOcclusion,reflectedLight}=builder.context
    reflectedLight.indirectDiffuse.addAssign(diffuseColor.rgb.mul(irradiance).mul(ambientOcclusion)
      .mul(vec3(1.02,1.08,1.12).mul(this.skyShare).div(Math.PI)).mul(mix(.56,1,this.depth)))
  }
}

export function sodBlades(m,skyShare) {
  m.userData.lowSway=true      // in the shade of the trees as the soil under it, see tree-shade.js
  const b=attribute('blade','vec4'), form=attribute('form','vec3'), cut=attribute('cut','vec2')
  const t=p.y, type=cut.y, grass=type.lessThan(.5), turn=b.x, tall=b.y, lean=b.z, hue=b.w
  const foot=pose(vec3(p.x,0,p.z)).toVar(), d=vec3(foot.x.sub(cameraPosition.x),cameraPosition.y.sub(foot.y).sub(3).max(0),foot.z.sub(cameraPosition.z)).length().toVar()
  const scale=uniform(1).onRenderUpdate(()=>levels.grassScale)
  // As in groundTurf.select: the first blade carries the reach of the whole patch.
  const coverage=ofObject(1).onObjectUpdate(({object})=>object.geometry.attributes.cut.getX(0))
  const limit=select(cut.x.lessThan(coverage),cut.x.mul(scale).min(coverage),coverage)
  const reach=limit.mul(select(cut.x.lessThan(coverage),1,root.xz.dot(vec2(5.412,7.831)).fract().mul(.12).add(.88)))
  const stands=smoothstep(reach.mul(.80),reach.mul(.99),d).oneMinus()
  // Those that remain grow wider, so that the lawn stays closed.
  const wide=float(SOD.near).div(d.div(scale).max(SOD.near)).pow(SOD.power).pow(-.80)

  // What a lawn has in common over a hand's breadth and over some metres.
  const q=foot.xz.mul(vec2(1,-1)), hand=noise(q.mul(3.7)).toVar()
  // Packed by sod-state.js: 24 bits in each of the four numbers a matrix does not need.
  const bits=(k,from,top)=>matrix.element(k).w.div(from).floor().mod(top+1).div(top)
  const fall_=seasons ? autumnAt(foot.xz).toVar() : null, wet=wetAt(foot.xz).toVar(), withered=seasons ? witherAt(foot.xz).toVar() : float(0)
  const straw=bits(0,1,255).mul(wet).add(withered).min(.92), yellow=bits(0,256,255).mul(wet).add(withered.mul(.8)).min(1), clovery=bits(1,1,255), pace=bits(1,256,255)
  // gaps: the share of the blades that is missing here; vigour: how high the grass stands.
  const gaps=bits(0,65536,255), vigour=bits(1,65536,255).mul(1.5)
  const dice=turn.mul(7.31).add(hue.mul(3.17)).fract()
  // A blade of an artificial pitch: its colour, read at its own foot, and whether it stands in a painted line. They lie in handfuls, every handful its own way.
  const onPitch=matrix.element(3).w.greaterThan(254.5*65536), pitched=blades()
  const ink=pitched ? Fn(()=>{const out=vec4(0).toVar();If(onPitch,()=>{out.assign(turfColour(foot.xz,bits(2,65536,255).mul(255)))});return out})().toVar() : null
  const lies=pitched ? Fn(()=>{const out=vec2(0).toVar();If(onPitch,()=>{
    const a=bits(2,256,255).mul(6.2832).add(noise(foot.xz.mul(9.3)).mul(9),turn.sub(.5).mul(1.9))
    out.assign(vec2(a.cos(),a.sin()))
  });return out})().toVar() : null
  const other=(a,b)=>pitched ? select(onPitch,a,b) : b
  const lives=stands.mul(select(dice.lessThan(gaps.mul(gaps).mul(.72)),0,1))
  // Most of the others in a thin place are stubble: short, so that it is open but never a blurred picture of the ground.
  const short=select(dice.lessThan(gaps.mul(.95)),turn.mul(.34).add(.42),1)
  // Clover, daisies and dandelions keep to their patches. Types: 1 clover leaf, 2 daisy, 3 its heart, 4 dandelion, 5 head of clover, 6 fallen leaf. Of a flower
  // the fraction is the shade, 0 to .4, and .45 its stem.
  const leaf=vec3(bits(2,1,15),bits(2,16,15),bits(2,256,15)), leaves=bits(2,4096,63)
  const luck=root.x.mul(17.31).add(root.z.mul(9.7)).add(turn.mul(5.1)).fract()
  const chance=select(type.lessThan(1.5),clovery.mul(.95),select(type.lessThan(3.5),bits(2,262144,63).mul(seasons ? springAt(foot.xz).mul(.45).add(.55) : .55),select(type.lessThan(4.5),bits(3,65536,255).mul(seasons ? springAt(foot.xz).mul(.16).add(.14) : .14),select(type.lessThan(5.5),clovery.mul(.22),seasons ? leaves.mul(mix(.42,.55,strewn(fall_))) : leaves.mul(.42)))))
  const plain=select(grass,lives.mul(select(tall.mul(3.3).add(hue.mul(1.7)).fract().lessThan(clovery.mul(.55)),0,1)),select(luck.lessThan(chance),stands,0))

  const shown=pitched ? select(onPitch,select(grass.and(ink.w.greaterThan(-.5)),stands,0),plain) : plain

  // The mower leaves them all at one height, but for the youngest and those that lie.
  const by=matrix.element(1).xyz.length(), grown_=by.pow(.35).mul(hand.mul(.14).add(.87)).mul(tall.mul(.34).add(.76)).mul(.050).mul(select(grass,short,1)).mul(vigour).mul(straw.mul(-.25).add(1))
  // xyz: the colour of the fallen leaf that lies here, w: whether one does.
  const pressed=seasons ? Fn(()=>{
    const out=vec4(0).toVar()
    If(fall_.greaterThan(.02),()=>{const tint=freshly(leaf.mul(leaf)).toVar(), much=carpet(leaves,fall_,q).toVar();for (const layer of LAYERS.slice(0,2)) {const {on,die}=leafAt(q,layer);out.assign(mix(out,vec4(leafTint(tint,die),1),on.mul(select(die.x.lessThan(much.mul(.95)),1,0))))}})
    return out
  })().toVar() : null
  const high=pitched ? select(onPitch,tall.mul(.20).add(.86).mul(hand.mul(.16).add(.92)).mul(.031),grown_) : seasons ? grown_.mul(pressed.w.mul(-.5).add(1)) : grown_
  const way=turn.mul(6.2832), sweep=vec2(bits(3,1,255),bits(3,256,255)).sub(.5).mul(2.2), dir=pitched ? select(onPitch,lies,vec2(way.cos(),way.sin()).add(sweep)) : vec2(way.cos(),way.sin()).add(sweep)
  const facing=turn.mul(23.7).fract().mul(6.2832)
  const eye=cameraPosition.xz.sub(foot.xz).div(d.max(.05))
  // Far off every blade shows its flat side.
  const own=vec2(facing.cos(),facing.sin()), flat=mix(own,vec2(eye.y.negate(),eye.x),smoothstep(3,14,d)).normalize()
  const slim=matrix.element(0).xyz.length().mul(1.15).min(1)
  const over=other(lean.mul(.60).add(.38),lean.mul(lean).mul(.95).add(.16)).mul(high).mul(t.pow(1.7))
  // Blades nod in the gust and lie over a little as it passes.
  const here=windAt(foot.xz), gust=air.z.mul(1.78).sub(foot.xz.dot(vec2(.83,.42))).sin().mul(.6).add(air.z.mul(3.3).add(foot.x.mul(2.4)).sin().mul(.4)).add(smoothstep(1,3,air.x).mul(.9)).mul(here.z.mul(air.x)).mul(.0022).mul(t.pow(2)).mul(smoothstep(5,14,d).oneMinus()).mul(other(.15,1))
  // A gust lays the lawn over in waves (wind.js) and the blades tremble in it. Only the blades move, no colour changes with it (user, 2027-01-01).
  const wave=mobile ? null : waveOver(foot.xz,noise), laying=wave ? high.mul(t.pow(1.5)).mul(wave).mul(other(.12,1.05)).mul(air.z.mul(7.3).add(luck.mul(6.28)).sub(foot.x.mul(1.7)).sin().mul(.22).add(.9)).mul(smoothstep(30,60,d).oneMinus()) : float(0)
  const blade=vec3(dir.x,0,dir.y).mul(over).add(vec3(flat.x,0,flat.y).mul(form.x.mul(SOD.width/2).mul(wide,other(1.45,1)).mul(slim)))
    .add(vec3(0,high.mul(t).mul(lean.mul(lean).mul(-.30).add(1)),0)).add(vec3(here.x,0,here.y).mul(gust.add(laying)).sub(vec3(0,laying.mul(.45),0)))
  // A flower lies turned with its tuft, each of its own size.
  const spin=matrix.element(0).xz.normalize(), flower=type.greaterThan(1.5).and(type.lessThan(5.6)), grown=select(flower,luck.mul(37.7).fract().mul(.42).add(.72),1)
  const laid=vec2(spin.x.mul(form.x).sub(spin.y.mul(form.z)),spin.y.mul(form.x).add(spin.x.mul(form.z))).mul(grown).toVar()
  const weed=vec3(laid.x,t.mul(high).mul(select(type.lessThan(1.5),.86,select(type.lessThan(4.5),1.06,select(type.lessThan(5.5),1.0,.72)))).add(form.y.mul(grown)),laid.y)
  // What leans or spreads does so along the slope, not level: on a mound the blades towards the hill went into the ground (user, 2026-12-31).
  const plane=matrix.element(1).xyz.normalize(), body=select(grass,blade,weed).toVar(), slope=body.xz.dot(plane.xz).negate().div(plane.y.max(.5))
  // A painted line lies two centimetres above the turf in the model.
  const lift=pitched ? vec3(0,ink.w.max(0).mul(.018),0) : vec3(0)
  m.positionNode=foot.add(lift).add(body.add(vec3(0,slope,0)).mul(shown)).sub(vec3(0,shown.oneMinus().mul(.02),0))

  // The side that is turned to the eye takes the light, but mostly the lawn as a whole does.
  const side=vec3(flat.y.negate(),0,flat.x), toward=select(side.xz.dot(eye).greaterThan(0),1,-1)
  const close=smoothstep(4,15,d).oneMinus()
  const up=matrix.element(1).xyz.normalize()
  m.normalNode=varying(mat3(cameraViewMatrix).mul(up.add(select(grass,side.mul(toward).mul(.62).mul(close),select(flower,vec3(laid.x,0,laid.y).mul(45),vec3(0)))).normalize()))

  const young=vec3(.070,.118,.026), pale=vec3(.130,.150,.050), dull=vec3(.080,.106,.042)
  const fresh=mix(mix(young,dull,pace.mul(.6).add(hand.mul(.4))),pale,smoothstep(.62,1,hue).mul(.85)).mul(pace.mul(.30).add(1.0)).mul(tall.mul(.25).add(.95))
  // A few dead ones in every lawn, many in a dry one. The mower leaves the tips dry.
  const dead=hue.mul(5.3).add(turn).fract(), gone=select(dead.lessThan(straw.mul(.86).add(.045)),1,0)
  const tipped=mix(fresh,vec3(.135,.130,.055),smoothstep(.72,1,t).mul(.35).mul(select(cut.x.lessThan(9),1,0)))
  const one=mix(mix(tipped,vec3(...YELLOW).mul(tall.mul(.3).add(.95)),yellow.mul(hue.mul(.5).add(.35))),vec3(...STRAW).mul(tall.mul(.6).add(.85)),gone)
  const all=mix(mix(mix(vec3(...GREEN).mul(pace.mul(.3).add(1.0)),vec3(...YELLOW),yellow.mul(.62)),vec3(.060,.104,.027),clovery.mul(.75)),vec3(...STRAW),straw)
  // The light of the lawn is greener than that of the painted ground further off, and close by the blades shade one another: both are given back.
  const own_=pitched ? (()=>{
    const worn=mix(vec3(1),vec3(1.16,.97,1.12),pace.mul(.7)), dyed=select(ink.g.greaterThan(ink.r.mul(1.2)),vec3(1.36,1,1.28),select(ink.w.greaterThan(.5),vec3(1.08,.90,.98),vec3(1.34,1.25,1.25)))
    const base=ink.rgb.mul(dyed,worn,bits(2,1,255).add(.5)).mul(mix(1.42,1.06,smoothstep(5,34,d))).toVar()
    const close=mix(vec3(.94,.97,1),vec3(1.14,1.05,.96),t).mul(tall.mul(.34).add(.72,hue.mul(.26)))
    return base.mul(mix(close,vec3(1),smoothstep(6,30,d)))
  })() : null
  const lawn_=mix(one,all,(strong ? smoothstep(8,34,d).mul(.9) : smoothstep(1,8,d).mul(.85)))
  const lawnColour=seasons ? mix(lawn_.mul(lush(foot.xz)),freshly(leaf.mul(leaf)).mul(vec3(.90,.74,.62)),carpet(leaves,fall_,foot.xz.mul(vec2(1,-1))).mul(smoothstep(20,60,d)).mul(.40)).mul(pressed.w.mul(-.95).add(1)).add(pressed.xyz.mul(pressed.w).mul(.95)) : lawn_.mul(lush(foot.xz))
  const strewn_=hasPetals ? petalsOnLawn(foot,q,d) : null, petalled=strewn_ ? mix(lawnColour,strewn_.xyz,strewn_.w) : lawnColour
  const colour=pitched ? select(onPitch,own_,petalled) : petalled
  const clover=vec3(.050,.104,.027).mul(hue.mul(.5).add(.85))
  const mark=type.fract(), shade=mark.div(.4).min(1), leafy=(seasons ? mix(leaf.mul(leaf),freshly(leaf.mul(leaf)).mul(mix(vec3(1.2,1.1,.8),vec3(.95,.62,.6),luck.mul(23.1).fract())),strewn(fall_)) : leaf.mul(leaf)).mul(hue.mul(.9).add(.5)).mul(lean.mul(.5).add(.7))
  const head=select(type.lessThan(2.5),mix(vec3(.80,.77,.78),vec3(.33,.36,.28),shade),select(type.lessThan(3.5),mix(vec3(.74,.47,.02),vec3(.34,.19,.01),shade),
    select(type.lessThan(4.5),mix(vec3(.74,.50,.015),vec3(.40,.22,.005),shade),mix(vec3(.66,.60,.58),vec3(.27,.29,.17),shade))))
  const petal=select(type.greaterThan(5.6),leafy,select(mark.greaterThan(.42),vec3(.085,.120,.040),head))
  m.vertexColors=false
  m.colorNode=vec4(varying(select(grass,colour,select(type.lessThan(1.5),clover,petal))),1)
  const depth=varying(select(grass,mix(t,1,(strong ? smoothstep(7,24,d).mul(.75) : smoothstep(0,7,d).mul(.60).add(.30))),1)), near=varying(close)
  m.setupLightingModel=()=>new SodLight(depth,near,skyShare)
}
