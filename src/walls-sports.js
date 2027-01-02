// Walls of the layers fixsports, fixsporth and fixstad (fix/sports, after street view): shuttered concrete, red brick, coated sheet and dark panes.
// A trailing e, w, s or n: what stands where an older, larger house stood when the light was baked reads its light a few metres outside (lightShift).
import * as T from 'three/webgpu'
import { attribute, cameraPosition, float, fwidth, max, mix, normalWorld, positionView, positionWorld, smoothstep, vec2, vec3 } from 'three/tsl'

const P=positionWorld.sub(vec3(500,90,500)), across=()=>P.x.mul(normalWorld.z).sub(P.z.mul(normalWorld.x)), base=()=>attribute('tone','vec4').rgb.pow(2.2)
const hash=v=>{const a=v.mul(vec3(.1031,.1030,.0973)).fract(), b=a.add(a.dot(a.yzx.add(33.33)));return b.x.add(b.y).mul(b.z).fract()}
const noise=p=>{const i=p.floor(), f=p.fract(), s=f.mul(f).mul(f.mul(-2).add(3)), h=(x,y)=>hash(vec3(i.add(vec2(x,y)),7));return mix(mix(h(0,0),h(1,0),s.x),mix(h(0,1),h(1,1),s.x),s.y)}
// Concrete from the shuttering, a little clouded, with faint runs.
function cast() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), up=normalWorld.y.abs(), st=mix(vec2(across(),P.y),P.xz,smoothstep(.5,.6,up)), d=positionView.length()
  const cloud=noise(st.mul(.7)).sub(.5).add(noise(st.mul(2.9).add(9)).sub(.5).mul(.6)), run=noise(st.mul(vec2(3.1,.22)).add(31)).sub(.5), grain=noise(st.mul(61)).sub(.5).mul(smoothstep(3,14,d).oneMinus())
  m.colorNode=base().mul(cloud.mul(.20).add(run.mul(.16)).add(grain.mul(.16)).add(1))
  m.roughnessNode=float(.9)
  return m
}
// Common brick in running bond; the joints melt into the colour where they are narrower than a step of the screen.
function redbrick() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), st=vec2(across(),P.y), pitch=vec2(.20,.0675), grid=st.div(pitch), cell=vec2(grid.x.add(grid.y.floor().mod(2).mul(.5)),grid.y)
  const aa=max(fwidth(st),vec2(.0001)), d=vec2(.5).sub(cell.fract().sub(.5).abs()).mul(pitch), gap=vec2(.005), far=smoothstep(.02,.065,max(aa.x,aa.y)).oneMinus()
  const seam=smoothstep(gap.sub(aa.mul(.5)),gap.add(aa.mul(.5)),d).oneMinus().mul(gap.mul(2).div(aa).min(1)), joint=mix(float(.18),max(seam.x,seam.y),far)
  const own=hash(vec3(cell.floor(),3)).sub(.5).mul(far), cloud=noise(st.mul(vec2(.6,.5))).sub(.5)
  m.colorNode=mix(base().mul(own.mul(.42).add(cloud.mul(.16)).add(1)),vec3(.27,.235,.21),joint.mul(.55))
  m.roughnessNode=float(.85)
  return m
}
function clad() {
  const m=new T.MeshStandardNodeMaterial({metalness:.3,roughness:.5})
  m.colorNode=base()
  m.userData.openSheet=()=>float(1)
  return m
}
function paint() {
  const m=new T.MeshStandardNodeMaterial({metalness:0})
  m.colorNode=base();m.roughnessNode=attribute('tone','vec4').a
  return m
}
// Panes before dark rooms, closed: the sky mirrors in them.
function dusk() {
  const m=new T.MeshStandardNodeMaterial({}), facing=positionWorld.sub(cameraPosition).normalize().dot(normalWorld).abs(), sky=facing.oneMinus().pow(5).mul(.86).add(.09), body=base()
  m.colorNode=mix(body,vec3(.86,.93,.95),sky)
  m.metalnessNode=sky.div(sky.add(body.y.mul(.5)))
  m.roughnessNode=float(.07)
  return m
}
const out=(f,at)=>()=>{const m=f();m.userData.lightShift=at;return m}, E=[4.6,-2.45], W=[-4.6,2.45], S=[2.45,4.6], N=[-2.45,-4.6]
export const wallsSports={cast,redbrick,dusk}
for (const [n,f] of Object.entries({cast,redbrick,dusk,paint,clad})) Object.assign(wallsSports,{[n+'e']:out(f,E),[n+'w']:out(f,W),[n+'s']:out(f,S),[n+'n']:out(f,N)})
