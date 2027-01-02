// Walls of the MacMillan, Forward and Orchard buildings (layer fixorch): brick, white tiles, cast concrete, Boston ivy, loose leaves.
// Ivy: one flat skin before the wall; the leaves come from a picture drawn by fix/fixorch/creeper.py. tone.a: how dense, tone.r: how fresh.
// autumn.value 0..1 is meant for the seasons: it turns the ivy red (see fix/fixorch/INSTALL.md).
import * as T from 'three/webgpu'
import { attribute, cameraViewMatrix, float, fwidth, int, max, mix, normalWorld, normalWorldGeometry, positionView, positionWorld, smoothstep, texture, uniform, varying, vec2, vec3, vec4, vertexIndex } from 'three/tsl'
import { LeafLight } from './gpu-plants.js'
import { bareWall, ivy, seasons } from './season.js'

export const autumn=uniform(0)
const P=positionWorld.sub(vec3(190,95,645)), across=()=>P.x.mul(normalWorld.z).sub(P.z.mul(normalWorld.x))
const hash=v=>{const a=v.mul(vec3(.1031,.1030,.0973)).fract(), b=a.add(a.dot(a.yzx.add(33.33)));return b.x.add(b.y).mul(b.z).fract()}
const noise=p=>{const i=p.floor(), f=p.fract(), s=f.mul(f).mul(f.mul(-2).add(3)), h=(x,y)=>hash(vec3(i.add(vec2(x,y)),7));return mix(mix(h(0,0),h(1,0),s.x),mix(h(0,1),h(1,1),s.x),s.y)}
// wide x high stones, the next course moved by `shift` of a stone
function laid(wide,high,shift,gap,mortar,spread,rough) {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), tone=attribute('tone','vec4'), st=vec2(across(),P.y)
  const pitch=vec2(wide,high), grid=st.div(pitch), row=grid.y.floor(), cell=vec2(grid.x.add(row.mod(2).mul(shift)),grid.y)
  const aa=max(fwidth(st),vec2(.0001)), d=vec2(.5).sub(cell.fract().sub(.5).abs()).mul(pitch), far=smoothstep(.014,.05,max(aa.x,aa.y)).oneMinus()
  const seam=smoothstep(vec2(gap).sub(aa.mul(.5)),vec2(gap).add(aa.mul(.5)),d).oneMinus().mul(vec2(float(gap*2).div(aa.x).min(1),float(gap*2).div(aa.y).min(1)))
  const joint=max(seam.x,seam.y).mul(far).add(far.oneMinus().mul(gap*12)), own=hash(vec3(cell.floor(),3))
  const grain=noise(st.mul(150)).sub(.5).mul(smoothstep(2,9,positionView.length()).oneMinus()), cloud=noise(st.mul(vec2(.55,.35))).sub(.5)
  const face=tone.rgb.pow(2.2).mul(vec3(...spread).mul(own.sub(.5)).mul(far).add(1)).mul(grain.mul(.22).add(cloud.mul(.16)).add(1))
  m.colorNode=mix(face,mortar(face),joint)
  m.roughnessNode=float(rough)
  return m
}
export const brick=()=>laid(.228,.079,.5,.0045,c=>mix(c.mul(1.12),vec3(.29,.264,.224),.38),[.22,.26,.30],.88)
export const tile=()=>laid(.2,.1,0,.0045,c=>c.mul(.34),[.07,.06,.05],.42)
// Cast concrete: clouds, runs of water from the top, a few dark blots, pores from close by.
export function concrete() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), tone=attribute('tone','vec4'), up=normalWorld.y.abs(), st=mix(vec2(across(),P.y),P.xz,smoothstep(.5,.6,up))
  const d=positionView.length(), cloud=noise(st.mul(.9)).sub(.5).add(noise(st.mul(2.7).add(9)).sub(.5).mul(.6)), run=noise(st.mul(vec2(3.1,.22)).add(31)).sub(.5)
  const blot=smoothstep(.80,.93,noise(st.mul(vec2(1.25,1.5)).add(77))), pore=smoothstep(.90,.98,noise(st.mul(61).add(5))).mul(smoothstep(3,8,d).oneMinus())
  m.colorNode=tone.rgb.pow(2.2).mul(cloud.mul(.26).add(run.mul(.20)).add(1)).mul(blot.mul(.24).oneMinus()).mul(pore.mul(.16).oneMinus())
  m.roughnessNode=tone.a
  return m
}
const light=(open,sky)=>new LeafLight(vec3(open.mul(.55).add(sky)),float(.45),null,float(.05),{open:open.mul(.3).add(.7),glow:float(.16),skin:.018})
const picture=name=>{const map=new T.TextureLoader().load('./fixorch/'+name);map.wrapS=map.wrapT=T.RepeatWrapping;map.anisotropy=8;return map}
// tone.g: which way the wall runs (0 along the one axis of the campus, 1 along the other); the normal itself bends with the leaves
export function vine() {
  const m=new T.MeshLambertNodeMaterial(), tone=varying(attribute('tone','vec4')), side=mix(vec3(-.46947,0,-.88295),vec3(.88295,0,-.46947),smoothstep(.4,.6,tone.g))
  const st=vec2(P.dot(side),P.y), s=texture(picture('creeper.webp'),st.div(3)), limit=tone.a.mul(.68).oneMinus().add(.02), far=smoothstep(.02,.07,fwidth(st.y))
  // From far away the picture is one grey: then the edge comes from the density alone
  const seen=seasons ? mix(s.a.sub(limit),tone.a.sub(.42),far).sub(bareWall()) : mix(s.a.sub(limit),tone.a.sub(.42),far)
  m.opacityNode=seen.div(max(fwidth(seen),.02)).add(.5).clamp()
  m.alphaTest=.5
  const shade=mix(s.b,float(.56),far), warm=noise(st.mul(.8).add(3)), patch=noise(st.mul(2.3).add(40)), green=mix(vec3(.020,.050,.012),vec3(.070,.124,.027),shade.mul(.75).add(tone.r.mul(.35))).mul(shade.mul(1.1).add(.14)).mul(patch.mul(.5).add(.76)).mul(noise(st.mul(6.5).add(11)).sub(.5).mul(far.mul(.75)).add(1))
  const red=mix(vec3(.20,.012,.016),vec3(.42,.085,.022),warm.mul(.7).add(shade.mul(.3))).mul(shade.mul(1.1).add(.14))
  m.colorNode=mix(green.mul(mix(vec3(.84,.94,1),vec3(1.18,1.03,.86),warm)),red,autumn)
  if (seasons) m.colorNode=ivy(green.mul(mix(vec3(.84,.94,1),vec3(1.18,1.03,.86),warm)),mix(vec3(.085,.007,.014),vec3(.205,.022,.022),noise(st.mul(1.7).add(23)).mul(.6).add(shade.mul(.4))).mul(shade.mul(1.1).add(.14)),vec2(noise(st.mul(.55).add(60)),noise(st.mul(vec2(9,7)).add(5))),shade.mul(1.1).add(.14))
  const g=s.rg.mul(2).sub(1).mul(far.oneMinus().mul(.75).add(.25))
  m.normalNode=cameraViewMatrix.mul(vec4(normalWorldGeometry.add(side.mul(g.x)).add(vec3(0,1,0).mul(g.y.negate().add(.12))).normalize(),0)).xyz.normalize()
  m.setupLightingModel=()=>light(shade,.40)
  return m
}
// Shrubs of cards: each card (4 corners in order) carries one twig of sprig.webp, the normal is that of the shrub. tone.rgb the colour, tone.a how much sky it sees.
function twigs(half) {
  const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide}), tone=varying(attribute('tone','vec4')), k=int(vertexIndex).mod(4), uv=varying(vec2(k.equal(1).or(k.equal(2)).select(1,0),k.greaterThan(1).select(1,0)).toVec2())
  const s=texture(picture('sprig.webp'),vec2(uv.x.mul(.492).add(.004+half*.5),uv.y)).bias(-1.3), far=smoothstep(.03,.12,fwidth(uv.y)), body=mix(s.b,float(.66),far)
  m.opacityNode=s.a.sub(mix(float(.50),float(.34),far)).div(max(fwidth(s.a),.02)).add(.5).clamp()
  m.alphaTest=.5
  m.colorNode=tone.rgb.pow(2.2).mul(body.mul(1.25).add(.1)).mul(tone.a.mul(.80).add(.20))
  const g=s.rg.mul(2).sub(1).mul(far.oneMinus().mul(.55)), right=vec3(1,0,0), above=vec3(0,1,0)
  m.normalNode=cameraViewMatrix.mul(vec4(normalWorldGeometry,0)).xyz.add(right.mul(g.x)).add(above.mul(g.y)).normalize()
  m.setupLightingModel=()=>light(tone.a.mul(body.mul(.6).add(.55)).min(1),.30)
  return m
}
export const leafy=()=>twigs(0), reed=()=>twigs(1)
// The dark inside of a shrub, canes and twigs.
export function inner() {
  const m=new T.MeshStandardNodeMaterial({metalness:0,roughness:1});const s=texture(picture('creeper.webp'),vec2(P.x.add(P.z.mul(.7)),P.y.add(P.z.mul(.5))).div(1.7));m.colorNode=attribute('tone','vec4').rgb.pow(2.2).mul(s.b.mul(s.b).mul(s.a.min(.75)).mul(5).add(.12));return m
}
// kinds for library.js; the names in `light` are neither solid nor do they throw a shadow of their own where `flat`
export const wallsOrch={orchbrick:brick,orchtile:tile,orchconcrete:concrete,orchvine:vine,orchleaf:leafy,orchreed:reed,orchbody:inner}
export const plantsOrch=new Set(['orchvine','orchleaf','orchreed','orchbody'])
