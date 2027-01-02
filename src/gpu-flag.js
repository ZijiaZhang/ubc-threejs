import * as T from 'three/webgpu'
import {
  dFdx, dFdy, diffuseColor, faceDirection, float, fwidth, mix, mx_noise_float, normalView, normalViewGeometry, normalWorld,
  positionView, positionViewDirection, select, smoothstep, texture, uv, vec2, vec3,
} from 'three/tsl'
import { WIDE, HIGH } from './flag-cloth.js'

// Sewn nylon: red and white panels with felled seams between them, hems folded
// over and stitched, a heading of white canvas with two brass eyes. One layer
// lets much of the sun through, seams and hems less, so they show dark against
// the light.
class ClothLight extends T.PhongLightingModel {
  constructor(pass,rough,metal) {
    super(false)
    this.pass=pass
    this.rough=rough
    this.metal=metal
  }
  direct({lightDirection:L,lightColor,reflectedLight}) {
    const V=positionViewDirection, N=normalView, nl=N.dot(L), front=nl.saturate(), nv=N.dot(V).saturate()
    // The weave scatters what it lets through, a little of it straight on.
    const on=V.dot(L).negate().saturate().pow4()
    const through=this.pass.mul(nl.negate().saturate()).mul(on.mul(1.3).add(1))
    const H=L.add(V).normalize(), nh=N.dot(H).saturate(), vh=V.dot(H).saturate()
    const a2=this.rough.pow4(), D=a2.div(a2.sub(1).mul(nh.mul(nh)).add(1).pow2())
    const smith=z=>a2.add(a2.oneMinus().mul(z.mul(z))).sqrt()
    const G=float(.5).div(front.mul(smith(nv)).add(nv.mul(smith(front))).max(.0001))
    const F=mix(vec3(.026),vec3(.78,.55,.24),this.metal), gloss=F.add(F.oneMinus().mul(vh.oneMinus().pow(5)))
    const sheen=gloss.mul(D).mul(G).mul(front).mul(smoothstep(0,.15,nv)).min(.5)
    const seen=diffuseColor.rgb.mul(front).mul(this.metal.mul(.85).oneMinus())
    reflectedLight.directDiffuse.addAssign(seen.add(through).add(sheen).mul(lightColor).mul(1/Math.PI))
  }
  indirect(builder) {
    const {irradiance,ambientOcclusion,reflectedLight}=builder.context
    const hemi=builder.lightsNode.getLightNodes(builder).find(node=>node.light?.isHemisphereLight)
    let all=diffuseColor.rgb.mul(irradiance)
    // The far side of the cloth faces the other half of the sky.
    if (hemi) all=all.add(this.pass.mul(mix(hemi.colorNode,hemi.groundColorNode,normalWorld.dot(hemi.lightDirectionNode).mul(.5).add(.5))))
    reflectedLight.indirectDiffuse.addAssign(all.mul(ambientOcclusion).mul(1.45).mul(1/Math.PI))
  }
}

export function flagCloth(map) {
  const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide})
  m.name='Flag cloth'
  const at=vec2(uv().x.mul(WIDE),uv().y.oneMinus().mul(HIGH)).toVar(), x=at.x, y=at.y
  // Size of a pixel on the cloth, for everything too fine to be seen from afar.
  const pixel=fwidth(at).length().max(.0002).toVar()
  const band=(d,half)=>smoothstep(half.negate?.() ?? -half,half,d)
  const inside=(d,half)=>smoothstep(pixel.mul(-.7),pixel.mul(.7),float(half).sub(d))
  const seamA=x.sub(WIDE/4).abs(), seamB=x.sub(WIDE*3/4).abs(), seam=seamA.min(seamB)
  const edge=y.min(float(HIGH).sub(y)), fly=float(WIDE).sub(x), hem=edge.min(fly.sub(.015))
  const ink=texture(map), red=band(ink.r.sub(.5),fwidth(ink.r).max(.02).mul(.8)).toVar()
  const canvas=inside(x,.055)

  // How many layers lie on one another: hem three, seam four, the leaf's satin edge two.
  const folded=inside(hem,.03), sewn=inside(seam,.011), satin=smoothstep(.55,.8,ink.g)
  const layers=float(1).add(folded.mul(2)).add(sewn.mul(2.5)).add(satin.mul(.8)).add(canvas.mul(5)).toVar()

  // Two rows of stitches along each hem and seam, seven to the inch.
  const near=smoothstep(.0035,.001,pixel)
  const row=(d,where)=>smoothstep(.0016,.0004,d.sub(where).abs())
  const dash=along=>smoothstep(.15,.45,along.mul(Math.PI/.0036).sin().abs())
  const acrossY=row(seam,.009).add(row(fly,.004)).add(row(fly,.04)).add(row(x,.05)), acrossX=row(edge,.004).add(row(edge,.027))
  const thread=acrossY.mul(dash(y)).add(acrossX.mul(dash(x))).saturate().mul(near).toVar()

  const eye=vec2(x.sub(.027),edge.sub(.035)).length(), brass=inside(eye,.014).mul(inside(eye,.0075).oneMinus()).toVar()

  // Relief in metres: nylon creases, the gathers that the thread pulls into the
  // cloth beside a seam, the step of a fold.
  const crease=p=>{
    const q=vec2(p.x.mul(.8).add(p.y.mul(.6)),p.y.mul(.8).sub(p.x.mul(.6))).toVar()
    const wide=mx_noise_float(q.mul(vec2(3.2,7.5))), small=mx_noise_float(q.mul(vec2(13,19)).add(7.3))
    return wide.mul(.0042).add(small.mul(.0011))
  }
  const gather=(d,along,reach)=>along.mul(118).add(along.mul(31).sin().mul(2.2)).sin().mul(along.mul(43).sin().mul(.45).add(.7)).mul(d.div(-reach).exp()).mul(.0011)
  const relief=p=>{
    const px=p.x, py=p.y, s=px.sub(WIDE/4).abs().min(px.sub(WIDE*3/4).abs()), e=py.min(float(HIGH).sub(py)), f=float(WIDE).sub(px)
    const slack=smoothstep(.0,.03,s).mul(.35).add(.65)
    return crease(p).mul(smoothstep(.03,.25,px)).mul(smoothstep(.0,.05,e.min(f))).mul(slack)
      .add(gather(s,py,.045)).add(gather(f,py,.05)).add(gather(e,px,.05))
      .add(smoothstep(.0135,.0095,s).mul(.0009)).add(smoothstep(.033,.029,e.min(f.sub(.015))).mul(.0008))
  }
  const d=pixel.mul(.6).clamp(.0015,.02), h=relief(at).toVar()
  const slope=vec2(relief(at.add(vec2(d,0))).sub(h),relief(at.add(vec2(0,d))).sub(h)).div(d).mul(smoothstep(.05,.012,pixel)).toVar()
  const weave=vec2(x.mul(2*Math.PI/.0011).sin(),y.mul(2*Math.PI/.0011).sin()).mul(.10).mul(smoothstep(.0005,.00022,pixel))
  const tilt=slope.add(weave)

  // Directions of x and y on the cloth as the camera sees them.
  const bare=normalViewGeometry.mul(faceDirection).normalize().toVar()
  // At the turn of a fold the smoothed normal looks away from the eye: bright dots there.
  const N=bare.sub(positionViewDirection.mul(bare.dot(positionViewDirection).sub(.06).min(0))).normalize().toVar()
  const q0=dFdx(positionView), q1=dFdy(positionView), s0=dFdx(at), s1=dFdy(at)
  const r0=q1.cross(N), r1=N.cross(q0), X=r0.mul(s0.x).add(r1.mul(s1.x)), Y=r0.mul(s0.y).add(r1.mul(s1.y))
  const size=X.dot(X).max(Y.dot(Y)).max(1e-20).inverseSqrt()
  m.normalNode=N.sub(X.mul(tilt.x).add(Y.mul(tilt.y)).mul(size).mul(faceDirection)).normalize()

  const dye=mix(vec3(.66,.655,.635),vec3(.40,.0036,.012),red), cloth=mix(dye,vec3(.66,.64,.58),canvas)
  const shade=float(1).sub(folded.mul(.05)).sub(sewn.mul(.06)).sub(satin.mul(.07))
  const colour=mix(cloth.mul(shade),mix(vec3(.80,.79,.74),vec3(.56,.02,.03),red.mul(canvas.oneMinus())),thread.mul(.45))
  m.colorNode=mix(colour,vec3(.55,.36,.13),brass)
  const lets=mix(vec3(.60,.58,.50),vec3(.37,.0028,.008),red), fewer=layers.sub(1).mul(-.72).exp()
  m.setupLightingModel=()=>new ClothLight(lets.mul(fewer).mul(brass.oneMinus()).toVar(),select(brass.greaterThan(.5),float(.38),mix(float(.56),.72,canvas)),brass)
  return m
}
