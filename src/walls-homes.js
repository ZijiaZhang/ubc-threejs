// Walls, panes and pavers of the residences (layers homesw, homesm, homese, homesv; fix/homes): boards, rubble, setts in herringbone, closed panes.
import * as T from 'three/webgpu'
import { Fn, attribute, cameraPosition, cameraViewMatrix, float, fwidth, max, min, mix, normalWorld, positionView, positionWorld, select, smoothstep, vec2, vec3, vec4 } from 'three/tsl'

// Whole numbers stay small: the pattern starts anew every 1024 m, at lines no house of these layers crosses (x -264, 760, 1784, z 176, 1200)
const P=vec3(positionWorld.x.add(264).mod(1024),positionWorld.y,positionWorld.z.add(848).mod(1024)), across=()=>P.x.mul(normalWorld.z).sub(P.z.mul(normalWorld.x)), base=()=>attribute('tone','vec4').rgb.pow(2.2)
const hash=v=>{const a=v.mul(vec3(.1031,.1030,.0973)).fract(), b=a.add(a.dot(a.yzx.add(33.33)));return b.x.add(b.y).mul(b.z).fract()}
const noise=p=>{const i=p.floor(), f=p.fract(), s=f.mul(f).mul(f.mul(-2).add(3)), h=(x,y)=>hash(vec3(i.add(vec2(x,y)),7));return mix(mix(h(0,0),h(1,0),s.x),mix(h(0,1),h(1,1),s.x),s.y)}
const tilt=(m,v)=>{m.normalNode=cameraViewMatrix.mul(vec4(normalWorld.add(v).normalize(),0)).xyz.normalize()}
// Panes one does not see through: the room behind is one dark tone or a curtain (tone), the sky lies on them, more at a low angle. No pane is quite flat.
function homeglass() {
  const m=new T.MeshStandardNodeMaterial({roughness:.07}), st=vec2(across(),P.y), near=smoothstep(20,70,positionView.length()).oneMinus()
  const facing=positionWorld.sub(cameraPosition).normalize().dot(normalWorld).abs(), sky=facing.oneMinus().pow(5).mul(.80).add(.16), body=float(.62)
  const fold=noise(vec2(st.x.mul(9),st.y.mul(.3))).sub(.5), deep=noise(st.mul(vec2(.9,.7)).add(40)).sub(.5)
  m.colorNode=vec3(.86,.93,.95).mul(sky).add(base().mul(fold.mul(.5,near).add(deep.mul(.6)).add(1)).mul(body)).div(sky.add(body))
  m.metalnessNode=sky.div(sky.add(body.mul(.22)))
  const wave=noise(st.mul(vec2(.8,1.1)).add(9)).sub(.5).mul(.022)
  tilt(m,vec3(normalWorld.z.mul(wave),wave,normalWorld.x.mul(wave.negate())))
  return m
}
// Lapped boards, 14 cm from edge to edge: each throws a thin shadow on the next.
function homeclap() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), st=vec2(across(),P.y), t=st.y.div(.14), w=fwidth(t).max(.001), f=t.fract(), seen=smoothstep(.16,.5,w).oneMinus()
  const line=smoothstep(float(.86).sub(w),float(.86).add(w),f).mul(seen), row=hash(vec3(t.floor(),3,1)).sub(.5), cloud=noise(st.mul(vec2(.6,.5))).sub(.5), run=noise(st.mul(vec2(3,.25)).add(31)).sub(.5)
  m.colorNode=base().mul(row.mul(.07,seen).add(cloud.mul(.12)).add(run.mul(.10)).add(1)).mul(mix(float(.93),line.mul(.55).oneMinus(),seen))
  tilt(m,vec3(0,seen.mul(.10),0))
  m.roughnessNode=float(.72)
  return m
}
// A wall of grey field stones in mortar: cells of uneven size, their nearest two centres give the joint.
function homestone() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), st=vec2(across(),P.y), flat=normalWorld.y.abs(), q=mix(st,P.xz,smoothstep(.5,.6,flat)).div(vec2(.34,.235)), i=q.floor(), f=q.fract()
  m.colorNode=Fn(()=>{
  let a=float(9).toVar(), b=float(9).toVar(), own=float(0).toVar()
  for (let x=-1;x<2;x++) for (let y=-1;y<2;y++) {
    const g=vec2(x,y), c=i.add(g), h=vec2(hash(vec3(c,1)),hash(vec3(c,2))).mul(.72).add(.14), d=g.add(h).sub(f).length().toVar(), closer=d.lessThan(a)
    b=select(closer,a,min(b,d)).toVar();own=select(closer,hash(vec3(c,5)),own).toVar();a=min(a,d).toVar()
  }
  const aa=fwidth(q.x).max(fwidth(q.y)).max(.01), joint=smoothstep(float(.05),float(.10).add(aa),b.sub(a)).oneMinus(), seen=smoothstep(.25,.9,aa).oneMinus(), d=positionView.length()
  const grain=noise(st.add(P.xz).mul(41)).sub(.5).mul(smoothstep(5,20,d).oneMinus()), cloud=noise(st.mul(.7)).sub(.5)
  const warm=mix(vec3(.86,.93,1.04),vec3(1.14,1.02,.88),own)
  const face=base().mul(warm).mul(own.sub(.5).mul(.62).add(grain.mul(.34)).add(cloud.mul(.2)).add(1))
  return mix(base().mul(.92),mix(face,base().mul(.62),joint.mul(.9)),seen)
  })()
  m.roughnessNode=float(.9)
  return m
}
// Clay and concrete setts 20 by 10 cm laid in herringbone, along the axes of the campus. tone.a: how far apart the tones of the stones are.
function homeherring() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), tone=attribute('tone','vec4'), s=.105
  const r=vec2(P.x.mul(.88295).sub(P.z.mul(.46947)),P.x.mul(-.46947).sub(P.z.mul(.88295))).div(s).add(vec2(.5,8192)), i=r.floor(), f=r.fract()
  // Which of the four quarters of the pattern a cell is: two lie along, two across
  const k=i.x.sub(i.y).mod(4), along=k.lessThan(1.5)
  const cell=select(along,select(k.lessThan(.5),i,i.sub(vec2(1,0))),select(k.lessThan(2.5),i,i.sub(vec2(0,-1))))
  const left=select(along.and(k.greaterThan(.5)),9,f.x), right=select(along.and(k.lessThan(.5)),9,f.x.oneMinus()), down=select(along.not().and(k.lessThan(2.5)),9,f.y), up=select(along.not().and(k.greaterThan(2.5)),9,f.y.oneMinus())
  const e=min(min(left,right),min(down,up)).mul(s), aa=max(fwidth(r.x),fwidth(r.y)).mul(s).max(.0004), seen=smoothstep(.03,.10,aa).oneMinus()
  const joint=smoothstep(float(.0035).sub(aa.mul(.6)),float(.0035).add(aa.mul(.6)),e).oneMinus().mul(min(float(.007).div(aa),1)), own=hash(vec3(cell.mod(211),along.select(3,4))).sub(.5)
  const cloud=noise(P.xz.mul(.45)).sub(.5), blot=smoothstep(.72,.9,noise(P.xz.mul(1.3).add(77))), grain=noise(P.xz.mul(160)).sub(.5).mul(smoothstep(2,8,positionView.length()).oneMinus())
  m.colorNode=base().mul(own.mul(tone.a,.9,seen).add(cloud.mul(.22)).add(grain.mul(.3)).add(1)).mul(mix(float(.9),joint.mul(.62).oneMinus(),seen)).mul(blot.mul(.16).oneMinus())
  m.roughnessNode=float(.87)
  m.polygonOffset=true;m.polygonOffsetFactor=-1;m.polygonOffsetUnits=-2
  return m
}
export const wallsHomes={homeglass,homeclap,homestone,homeherring}
