// Walls of the layer fixsci (Earth Sciences, Engineering Design Centre, Kenny, Ponderosa East, civil engineering): boards, tiles, cast concrete, panes.
import * as T from 'three/webgpu'
import { attribute, cameraPosition, float, fwidth, max, mix, normalWorld, positionView, positionWorld, smoothstep, vec2, vec3 } from 'three/tsl'

const P=positionWorld.sub(vec3(200,95,440)), across=()=>P.x.mul(normalWorld.z).sub(P.z.mul(normalWorld.x)), base=()=>attribute('tone','vec4').rgb.pow(2.2)
const hash=v=>{const a=v.mul(vec3(.1031,.1030,.0973)).fract(), b=a.add(a.dot(a.yzx.add(33.33)));return b.x.add(b.y).mul(b.z).fract()}
const noise=p=>{const i=p.floor(), f=p.fract(), s=f.mul(f).mul(f.mul(-2).add(3)), h=(x,y)=>hash(vec3(i.add(vec2(x,y)),7));return mix(mix(h(0,0),h(1,0),s.x),mix(h(0,1),h(1,1),s.x),s.y)}
// Share of a line of this width in a pixel, for lines that come back every `pitch`; it melts into the mean where a step of the screen is wider.
const line=(t,pitch,width)=>{const w=max(fwidth(t),.0002), d=t.div(pitch).fract().sub(.5).abs().negate().add(.5).mul(pitch), near=smoothstep(width.add(w.mul(.5)),width.sub(w.mul(.5)),d)
  return mix(near,width.mul(2).div(pitch),smoothstep(pitch*.25,pitch*.6,w))}
// Coated boards that lie, a dark joint under each.
function boards() {
  const m=new T.MeshStandardNodeMaterial({metalness:.45,roughness:.42}), t=P.y.div(.262), w=fwidth(t), seen=smoothstep(.25,.7,w).oneMinus()
  const own=hash(vec3(t.floor(),across().div(4.1).floor(),3)).sub(.5).mul(.07,seen), lip=smoothstep(.0,.9,t.fract()).mul(.10,seen)
  m.colorNode=base().mul(own.add(lip,.96)).mul(line(P.y,.262,float(.011)).mul(.72).oneMinus())
  m.userData.openSheet=()=>float(1)
  return m
}
// Small grey tiles of metal in rows, upright joints at every panel.
function tiles() {
  const m=new T.MeshStandardNodeMaterial({metalness:.30,roughness:.5}), st=vec2(across(),P.y), cell=vec2(st.x.div(.60),st.y.div(.098)), seen=smoothstep(.25,.8,fwidth(cell.y)).oneMinus()
  const own=hash(vec3(cell.floor(),5)).sub(.5).mul(.11,seen)
  m.colorNode=base().mul(own.add(1)).mul(line(st.y,.098,float(.007)).mul(.52).oneMinus()).mul(line(st.x,.60,float(.010)).mul(.5).oneMinus())
  m.userData.openSheet=()=>float(.8)
  return m
}
// Smooth concrete as it came out of its forms: faint clouds, joints of the sheets, runs from the upper edge. tone.a: share of the open sky it gets beyond the bake.
function cast() {
  const m=new T.MeshStandardNodeMaterial({metalness:0,roughness:.86}), up=smoothstep(.5,.6,normalWorld.y.abs()), st=mix(vec2(across(),P.y),P.xz,up), d=positionView.length()
  const cloud=noise(st.mul(.9)).sub(.5).add(noise(st.mul(3.3).add(9)).sub(.5).mul(.5)), run=smoothstep(.55,.95,noise(st.mul(vec2(3.1,.25)).add(31))), grain=noise(st.mul(90)).sub(.5).mul(smoothstep(2,9,d).oneMinus())
  const form=line(st.x,2.44,float(.006)).add(line(st.y.add(.31),1.22,float(.005)).mul(.7)).mul(up.oneMinus())
  m.colorNode=base().mul(cloud.mul(.15).add(grain.mul(.12),1)).mul(run.mul(vec3(.13,.14,.16)).oneMinus()).mul(form.mul(.30).oneMinus())
  m.userData.openSheet=()=>attribute('tone','vec4').w
  return m
}
// Sheet with upright ribs.
function ribs() {
  const m=new T.MeshStandardNodeMaterial({metalness:.25,roughness:.5}), t=across().div(.305).fract(), w=fwidth(across()), seen=smoothstep(.06,.2,w).oneMinus()
  const side=smoothstep(.30,.36,t).sub(smoothstep(.62,.68,t)), edge=smoothstep(.27,.33,t).mul(smoothstep(.33,.39,t).oneMinus())
  m.colorNode=base().mul(mix(float(.88),side.mul(.20).add(.80).sub(edge.mul(.34)),seen))
  m.userData.openSheet=()=>float(.7)
  return m
}
// A pane with a dim room behind it: the sky lies in it at a low angle, its own colour where one looks straight at it. Not see-through.
function glaze() {
  const m=new T.MeshStandardNodeMaterial({roughness:.07}), tone=attribute('tone','vec4')
  const facing=positionWorld.sub(cameraPosition).normalize().dot(normalWorld).abs(), sky=facing.oneMinus().pow(4).mul(.66).add(tone.w.mul(.5)), body=base(), st=vec2(across(),P.y)
  const wave=noise(st.mul(vec2(.55,.4))).sub(.5).mul(.5).add(1)
  m.colorNode=mix(body.mul(wave),vec3(.80,.90,.90),sky.mul(.9))
  m.metalnessNode=sky.mul(.95)
  m.userData.openSheet=()=>float(.9)
  return m
}
export const wallsScience={boards,tiles,cast,ribs,glaze}
