// Walls of the layer fixtowers: white-painted brick, rained-on concrete and green glass of MacLeod and its bridge, coated sheet of Orchard Commons.
import * as T from 'three/webgpu'
import { attribute, cameraPosition, float, fwidth, max, mix, normalWorld, positionView, positionWorld, smoothstep, vec2, vec3 } from 'three/tsl'

const P=positionWorld.sub(vec3(350,95,570)), across=()=>P.x.mul(normalWorld.z).sub(P.z.mul(normalWorld.x)), base=()=>attribute('tone','vec4').rgb.pow(2.2)
const hash=v=>{const a=v.mul(vec3(.1031,.1030,.0973)).fract(), b=a.add(a.dot(a.yzx.add(33.33)));return b.x.add(b.y).mul(b.z).fract()}
const noise=p=>{const i=p.floor(), f=p.fract(), s=f.mul(f).mul(f.mul(-2).add(3)), h=(x,y)=>hash(vec3(i.add(vec2(x,y)),7));return mix(mix(h(0,0),h(1,0),s.x),mix(h(0,1),h(1,1),s.x),s.y)}
// Long bricks under paint: the joints have the same paint and lie in shade.
function whitebrick() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), st=vec2(across(),P.y), pitch=vec2(.30,.095), grid=st.div(pitch), cell=vec2(grid.x.add(grid.y.floor().mod(2).mul(.5)),grid.y)
  const aa=max(fwidth(st),vec2(.0001)), d=vec2(.5).sub(cell.fract().sub(.5).abs()).mul(pitch), gap=vec2(.0035,.0095), far=smoothstep(.03,.09,max(aa.x,aa.y)).oneMinus()
  const seam=smoothstep(gap.sub(aa.mul(.5)),gap.add(aa.mul(.5)),d).oneMinus().mul(gap.mul(2).div(aa).min(1)), joint=mix(float(.17),max(seam.x.mul(.7),seam.y),far)
  const own=hash(vec3(cell.floor(),3)).sub(.5).mul(far), cloud=noise(st.mul(vec2(.5,.35))).sub(.5), run=noise(st.mul(vec2(2.3,.2)).add(31)).sub(.5), grain=noise(st.mul(120)).sub(.5).mul(smoothstep(2,8,positionView.length()).oneMinus())
  m.colorNode=base().mul(own.mul(.09).add(cloud.mul(.10)).add(run.mul(.07)).add(grain.mul(.1)).add(1)).mul(joint.mul(.72).oneMinus())
  m.roughnessNode=float(.7)
  return m
}
// Bands and posts on which the rain has run for fifty years: dark runs from the upper edge, paler where it drips off.
function rained() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), up=normalWorld.y.abs(), st=mix(vec2(across(),P.y),P.xz,smoothstep(.5,.6,up)), d=positionView.length()
  const cloud=noise(st.mul(1.1)).sub(.5).add(noise(st.mul(3.1).add(9)).sub(.5).mul(.6)), run=smoothstep(.45,.85,noise(st.mul(vec2(5.2,.35)).add(31))), fine=noise(st.mul(vec2(17,1.1)).add(70)).sub(.5).mul(smoothstep(12,45,d).oneMinus())
  const pore=smoothstep(.88,.98,noise(st.mul(57).add(5))).mul(smoothstep(3,9,d).oneMinus())
  m.colorNode=base().mul(cloud.mul(.30).add(fine.mul(.22)).add(1)).mul(run.mul(vec3(.34,.36,.40)).oneMinus()).mul(pore.mul(.2).oneMinus())
  m.roughnessNode=float(.9)
  return m
}
// Sheet with a coat from the works, see `smooth` in gpu-architecture.js.
function clad() {
  const m=new T.MeshStandardNodeMaterial({metalness:.58,roughness:.4})
  m.colorNode=base()
  m.userData.openSheet=()=>float(1)
  return m
}
// Pale green panes one sees through, with the sky in them at a low angle.
function aqua() {
  const m=new T.MeshStandardNodeMaterial({transparent:true,side:T.DoubleSide,depthWrite:false,roughness:.06})
  const facing=positionWorld.sub(cameraPosition).normalize().dot(normalWorld).abs(), sky=facing.oneMinus().pow(5).mul(.9).add(.08), body=float(.40)
  m.colorNode=mix(vec3(.9,.95,.94),base(),body.div(sky.add(body)))
  m.metalnessNode=sky.div(sky.add(body))
  m.opacityNode=sky.add(body).min(1)
  return m
}
export const wallsTowers={whitebrick,rained,clad,aqua}
