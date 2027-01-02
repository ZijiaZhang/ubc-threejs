// Light on and through the petals of the cherries (near shapes, flat flowers and far pictures alike). A petal is thin: what one sees of it is the light
// on the side of the eye and the light from the other side that comes through, redder on its way, less at the heart. The light of the sky has a
// direction: blue from above, bright and warm from the horizon near the sun, little from the ground; and a flower gets as much of it as its place in
// the crown leaves open on that side. Against the sky or the low sun flowers glow, and a crown has a light and a dark side also where no sun comes.
import { Fn, If, cameraPosition, diffuseColor, float, mix, normalView, normalWorld, positionViewDirection, positionWorld, smoothstep, vec3 } from 'three/tsl'
import { hazeAlong } from './gpu-air.js'
import { LeafLight } from './gpu-plants.js'

const lum=c=>c.dot(vec3(.3,.6,.1))
// gain: all light of the sky. fill: what the petals of a crown throw to each other. through, sun: light of the sky and of the sun through a petal.
const P={gain:3.85,fill:.38,through:1.40,sun:1.5,ground:.42,sheen:.16}
// The light that falls on a surface looking along d.
function skyFrom(d,zenith,ground) {
  const low=hazeAlong(d).mul(lum(zenith).div(lum(hazeAlong(vec3(0,1,0))).max(1e-4))), sky=mix(low,zenith,d.y.max(0).mul(.50).add(.22))
  return mix(ground.mul(P.ground),sky,smoothstep(-.75,.55,d.y))
}
// flower: where a petal is, else a leaf or a twig, which keep their own light (true, false: known beforehand). place: 0 deep in the crown, 1 at its skin.
// behind: how far this place lies on the other side of the crown, -1 to 1. thin: how much a petal lets through here, 0 to 1. tint: for a leaf.
export class PetalLight extends LeafLight {
  constructor(petal,tint,...all) {super(...all);this.petal=petal;this.tint=tint}
  transmission() {return diffuseColor.rgb.mul(this.tint).mul(this.glow)}
  through() {return this.c.mul(this.c.div(lum(this.c).max(.02)).pow(vec3(.75))).mul(vec3(1.06,.97,.93))}
  branch(own,leaf) {
    const {flower}=this.petal
    if (flower===true) return own()
    return Fn(()=>{const out=vec3(0).toVar();If(flower,()=>{out.assign(own())}).Else(()=>{leaf(out)});return out})()
  }
  // What both branches read is worked out before them.
  prepare() {
    if (this.n) return
    const {behind,thin,place}=this.petal
    this.v=positionViewDirection.toVar();this.n=normalView.toVar();this.nw=normalWorld.toVar();this.away=positionWorld.sub(cameraPosition).normalize().toVar()
    this.c=diffuseColor.rgb.mul(mix(vec3(1.02,.90,.93),vec3(1),float(place).saturate())).toVar();this.nv=this.n.dot(this.v).toVar();this.seen=smoothstep(-.22,.22,this.nv).toVar()
    this.thin=float(thin).toVar();this.place=float(place).saturate().toVar();this.behind=float(behind ?? this.nw.dot(this.away)).toVar()
  }
  direct(all) {
    if (this.petal.flower===false) return super.direct(all)
    this.prepare()
    const L=all.lightDirection.toVar(), lightColor=vec3(all.lightColor).toVar(), {n,v,nv}=this
    all.reflectedLight.directDiffuse.addAssign(this.branch(()=>{
      const nl=n.dot(L), same=mix(nl.negate(),nl,this.seen).toVar(), on=same.max(0).mul(.90).add(same.add(.35).max(0).mul(.10)), against=v.dot(L).negate().saturate()
      const through=this.through().mul(this.thin).mul(same.negate().mul(.85).add(.15).max(0)).mul(against.pow3().mul(1.5).add(.75)).mul(P.sun)
      const grazing=nv.abs().oneMinus().saturate().pow4().mul(P.sheen).mul(same.max(0))
      return this.c.mul(on).add(through).add(grazing).mul(this.open).mul(lightColor).mul(1/Math.PI)
    },out=>super.direct({...all,lightDirection:L,lightColor,reflectedLight:{directDiffuse:out}})))
  }
  indirect(builder) {
    const {ambientOcclusion,irradiance,reflectedLight}=builder.context, hemi=builder.lightsNode.getLightNodes(builder).find(node=>node.light?.isHemisphereLight)
    if (!hemi||this.petal.flower===false) return super.indirect(builder)
    this.prepare()
    const {nw,away,place,behind,seen,air}=this, zenith=mix(vec3(lum(vec3(hemi.colorNode))),vec3(hemi.colorNode),.62).toVar(), ground=vec3(hemi.groundColorNode).toVar(), around=vec3(irradiance).toVar(), ao=float(ambientOcclusion).toVar()
    reflectedLight.indirectDiffuse.addAssign(this.branch(()=>{
      const to=nw.mul(mix(-1,1,seen)).sub(away.mul(.18)).normalize().toVar(), from=to.negate().add(away.mul(.9)).normalize().toVar()
      const open=q=>mix(.20,1,smoothstep(-.75,.85,q.add(place.sub(.62).mul(1.25))))
      const lightOn=d=>{const l=skyFrom(d,zenith,ground);return air ? l.mul(air.toward(d)) : l}
      const front=lightOn(to).mul(open(behind.negate().mul(.8))).toVar(), back=lightOn(from).mul(open(behind))
      const fill=mix(ground.mul(.6),zenith,.45).mul(this.c).mul(P.fill).mul(place.mul(.7).add(.3))
      const grazing=this.nv.abs().oneMinus().saturate().pow4().mul(P.sheen)
      return this.c.mul(front.add(fill)).add(front.mul(grazing)).add(this.through().mul(this.thin).mul(back).mul(P.through)).mul(ao).mul(P.gain/Math.PI)
    },out=>super.indirect({context:{irradiance:around,ambientOcclusion:ao,reflectedLight:{indirectDiffuse:out}},lightsNode:{getLightNodes:()=>[{light:hemi.light,lightDirectionNode:hemi.lightDirectionNode,colorNode:zenith,groundColorNode:ground}]}})))
  }
}
