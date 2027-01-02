// Walls of the layers hallgage, halltotem, hallvanier (fix/halls, 332 to 336): tan brick of Totem Park and Place Vanier, grey concrete of
// Walter Gage with the marks of its boards, and the same with split ribs.
import * as T from 'three/webgpu'
import { attribute, cameraViewMatrix, float, fwidth, max, mix, normalWorld, positionView, positionWorld, smoothstep, vec2, vec3, vec4 } from 'three/tsl'

const P=positionWorld.sub(vec3(0,80,300)), across=()=>P.x.mul(normalWorld.z).sub(P.z.mul(normalWorld.x)), base=()=>attribute('tone','vec4').rgb.pow(2.2)
const hash=v=>{const a=v.mul(vec3(.1031,.1030,.0973)).fract(), b=a.add(a.dot(a.yzx.add(33.33)));return b.x.add(b.y).mul(b.z).fract()}
const noise=p=>{const i=p.floor(), f=p.fract(), s=f.mul(f).mul(f.mul(-2).add(3)), h=(x,y)=>hash(vec3(i.add(vec2(x,y)),7));return mix(mix(h(0,0),h(1,0),s.x),mix(h(0,1),h(1,1),s.x),s.y)}
const level=()=>smoothstep(.5,.6,normalWorld.y.abs()), flat=()=>mix(vec2(across(),P.y),P.xz,level())
// Long thin bricks, no two of one colour; the joints melt into the colour where they are narrower than a step of the screen.
function tanbrick() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), st=flat(), pitch=vec2(.292,.070), grid=st.div(pitch), cell=vec2(grid.x.add(grid.y.floor().mod(2).mul(.5)),grid.y)
  const aa=max(fwidth(st),vec2(.0001)), d=vec2(.5).sub(cell.fract().sub(.5).abs()).mul(pitch), gap=vec2(.004,.005), size=max(aa.x,aa.y), far=smoothstep(.03,.09,size).oneMinus()
  const seam=smoothstep(gap.sub(aa.mul(.5)),gap.add(aa.mul(.5)),d).oneMinus().mul(gap.mul(2).div(aa).min(1)), joint=mix(float(.13),max(seam.x,seam.y),far)
  const fired=hash(vec3(cell.floor().mod(199),3)).sub(.5).mul(smoothstep(.03,.10,size).oneMinus()), cloud=noise(st.mul(.6)).sub(.5), grain=noise(st.mul(140)).sub(.5).mul(smoothstep(2,8,positionView.length()).oneMinus())
  m.colorNode=mix(base().mul(vec3(.34,.42,.48).mul(fired).add(cloud.mul(.12)).add(grain.mul(.16)).add(1)),vec3(.30,.27,.22),joint.mul(.55))
  m.roughnessNode=float(.85)
  return m
}
// Concrete cast against boards, fifty winters old: lines of the boards, clouds, dark runs below the edge. ribs: split ribs, pitch in metres.
const cast=ribs=>()=>{
  const m=new T.MeshStandardNodeMaterial({metalness:0}), st=flat(), d=positionView.length(), near=smoothstep(14,50,d).oneMinus()
  const cloud=noise(st.mul(vec2(.45,.7))).sub(.5).add(noise(st.mul(2.7).add(9)).sub(.5).mul(.55)), run=smoothstep(.5,.9,noise(st.mul(vec2(3.7,.25)).add(31))).mul(level().oneMinus())
  const fine=noise(st.mul(vec2(23,19))).sub(.5).add(noise(st.mul(90).add(4)).sub(.5).mul(.7)).mul(near)
  let shade=cloud.mul(.26).add(fine.mul(.16)).add(1).mul(run.mul(.26).oneMinus())
  if (ribs) {
    const t=st.x.div(ribs), w=fwidth(t), seen=smoothstep(.18,.6,w).oneMinus(), e=t.fract().sub(.5).abs().mul(2), one=hash(vec3(t.floor().mod(211),2,5))
    const broken=noise(vec2(t.floor().mul(7.3),P.y.mul(5.5))), groove=smoothstep(w.negate().add(.62),w.add(.74),e).mul(broken.mul(.6).add(.2)).mul(one.mul(1.1).add(.15)).min(1)
    shade=shade.mul(mix(float(.88),groove.mul(.62).oneMinus(),seen)).mul(one.sub(.5).mul(.16,seen).add(1))
    const side=t.fract().sub(.5).sign().mul(smoothstep(.55,.8,e)).mul(seen).mul(one).mul(.45).mul(level().oneMinus())
    m.normalNode=cameraViewMatrix.mul(vec4(normalWorld.add(vec3(normalWorld.z,0,normalWorld.x.negate()).mul(side)).normalize(),0)).xyz.normalize()
  } else {
    const t=st.y.div(.145), w=fwidth(t), line=smoothstep(w.mul(.5).add(.03),w.mul(1.5).add(.07),t.fract().sub(.5).abs().negate().add(.5)).oneMinus().mul(smoothstep(.12,.4,w).oneMinus()).mul(level().oneMinus())
    shade=shade.mul(line.mul(noise(st.mul(vec2(.9,7)))).mul(.17).oneMinus()).mul(hash(vec3(t.floor().mod(97),1,2)).sub(.5).mul(.07).mul(near).add(1))
  }
  m.colorNode=base().mul(shade)
  m.roughnessNode=float(.92)
  return m
}
export const wallsHalls={tanbrick,boardcast:cast(0),ribcast:cast(.105)}
