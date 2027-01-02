// University Boulevard between West Mall and Lower Mall and the square of Ponderosa Commons after street view, local trial:
// grey pavers from edge to edge, beds in rusty steel, grasses, yew and spirea, the orange sculpture. Shapes come from
// pond/pond.bin (ponderosa/make.py); nothing of it is a photograph. ?pond=0: without it.
import * as T from 'three/webgpu'
import {attribute,cameraViewMatrix,float,mix,positionGeometry,positionView,positionWorld,smoothstep,time,varying,vec2,vec3,vec4} from 'three/tsl'
import {LeafLight} from './gpu-plants.js'
import {mobile} from './device.js'
import {air,windAt} from './wind.js'

const base='./pond/'
export const pondOn=new URLSearchParams(location.search).get('pond')!=='0'
const hash=v=>v.dot(vec2(127.1,311.7)).sin().mul(43758.5453).fract()
const soft=at=>{const i=at.floor(), f=at.fract(), s=f.mul(f).mul(f.mul(-2).add(3))
  return mix(mix(hash(i),hash(i.add(vec2(1,0))),s.x),mix(hash(i.add(vec2(0,1))),hash(i.add(vec2(1,1))),s.x),s.y)}
// x along the street to the east, y across it to the north
const along=()=>{const q=positionWorld.xz.sub(vec2(-130,345));return vec2(q.dot(vec2(.88295,-.46947)),q.dot(vec2(-.46947,-.88295)))}
const fade=(near,far)=>smoothstep(near,far,positionView.length()).oneMinus()
// how much of a joint of the given width lies in the pixel: never narrower than the pixel, paler instead
const joint=(x,w)=>{const d=x.fract().sub(.5).abs().oneMinus().sub(.5), px=x.fwidth().max(1e-5), wide=px.max(w);return smoothstep(wide.mul(.35),wide.mul(.75),d).oneMinus().mul(float(w).div(wide).min(1))}
const offset=(m,v)=>Object.assign(m,{polygonOffset:true,polygonOffsetFactor:v,polygonOffsetUnits:v})
const plain=more=>new T.MeshStandardNodeMaterial({metalness:0,...more})

// Courses lie across the street, each block 40 by 20 cm with its long side across; four greys, one of them rare and brown.
function pavers() {
  const m=plain(), p=along(), row=p.x.div(.20), r=row.floor(), q=vec2(p.y.div(.40).add(r.mod(2).mul(.5)),row), own=hash(q.floor()), two=hash(q.floor().add(91.7))
  const near=fade(9,40), line=joint(q.x,.014).max(joint(q.y,.028)), wide=soft(p.mul(.19)).mul(.6).add(soft(p.mul(1.1)).mul(.4))
  const tone=mix(mix(vec3(.066,.073,.083),vec3(.083,.091,.103),smoothstep(.2,.5,own)),vec3(.108,.116,.128),smoothstep(.62,.95,own))
  const track=soft(vec2(p.x.mul(.05),p.y.mul(.9))).mul(.14), stain=smoothstep(.72,.95,soft(p.mul(vec2(.7,1.1)).add(23))).mul(.22)
  m.colorNode=mix(tone,tone.mul(vec3(1.05,1.0,.95)),smoothstep(.80,.9,two)).mul(wide.mul(.34).add(.84)).mul(soft(p.mul(64)).sub(.5).mul(near).mul(.26).add(1)).mul(track.oneMinus()).mul(stain.oneMinus()).mul(line.mul(.60).oneMinus())
  m.roughnessNode=mix(float(.80),float(.92),own)
  return offset(m,-2)
}
// tone: shade; alpha: 90 and more the slabs of a walk, less the long pieces of the edge
function concrete() {
  const m=plain(), p=along(), w=attribute('tone','vec4'), walk=smoothstep(.2,.3,w.a), slab=mix(vec2(p.x.div(3),p.y.sub(.55).div(40).add(.5)),vec2(p.x.div(1.65),p.y.sub(.55).div(1.65)),walk)
  const tone=hash(slab.floor()).sub(.5).mul(.12), wide=soft(p.mul(.23)).mul(.55).add(soft(p.mul(1.3)).mul(.45)), near=fade(4,20)
  const broom=soft(vec2(p.x.mul(4),p.y.mul(140))).sub(.5).mul(near).mul(.10), fine=soft(p.mul(47)).sub(.5).mul(near).mul(.16)
  const stain=smoothstep(.66,.95,soft(p.mul(.83).add(11))).mul(.13), gum=smoothstep(.93,.97,soft(p.mul(3.1).add(5))).mul(near).mul(.16)
  const line=joint(slab.x,mix(float(.003),float(.006),walk)).max(joint(slab.y,.006).mul(walk))
  m.colorNode=vec3(.305,.300,.285).mul(w.rgb.pow(2.2).mul(3.4)).mul(tone.add(1)).mul(wide.mul(.22).add(.89)).mul(broom.add(fine).add(1)).mul(stain.add(gum).oneMinus()).mul(line.mul(.66).oneMinus())
  m.roughnessNode=float(.90)
  return offset(m,-2)
}
function mulch() {
  const m=plain({roughness:.97}), q=positionWorld.xz, w=attribute('tone','vec4'), near=fade(5,26)
  const a=soft(vec2(q.x.add(q.y).mul(23),q.x.sub(q.y).mul(61))), b=soft(vec2(q.x.mul(57).add(q.y.mul(18)),q.y.mul(26)).add(31)), leaf=smoothstep(.86,.93,soft(q.mul(13).add(7))).mul(near)
  const bark=mix(vec3(.040,.026,.016),vec3(.145,.096,.060),a.mul(.55).add(b.mul(.45)).sub(.5).mul(near.mul(.9).add(.5)).add(.5))
  m.colorNode=mix(bark,vec3(.19,.115,.05),leaf.mul(.7)).mul(soft(q.mul(.7)).mul(.4).add(.8)).mul(w.rgb.pow(2.2).mul(5))
  return offset(m,-2)
}
// concrete blocks, painted steel, signs: the colour of every corner, its roughness, and a little dirt
function solid() {
  const m=plain(), c=attribute('tone','vec4'), P=positionWorld, near=fade(6,30)
  const dirt=soft(vec2(P.x.add(P.z).mul(2.1),P.y.mul(1.3))).mul(.6).add(soft(vec2(P.x.sub(P.z).mul(17),P.y.mul(23).add(P.x.mul(9)))).mul(.4))
  m.colorNode=c.rgb.pow(2.2).mul(dirt.sub(.5).mul(near.mul(.16).add(.16)).add(1))
  m.roughnessNode=c.a
  return m
}
// Weathered timber: long fibres, dark cracks, run along the street or, with tone.a 0, across it.
function timber() {
  const m=plain({roughness:.93}), c=attribute('tone','vec4'), p=along(), h=positionWorld.y, near=fade(4,18)
  const g=mix(vec2(p.x,p.y.add(h)),vec2(p.y,p.x.add(h)),step0(c.a)), grain=soft(vec2(g.x.mul(2.2),g.y.mul(95))).mul(.6).add(soft(vec2(g.x.mul(6),g.y.mul(230))).mul(.4))
  const crack=smoothstep(.80,.92,soft(vec2(g.x.mul(1.1),g.y.mul(48)).add(9))).mul(near)
  m.colorNode=c.rgb.pow(2.2).mul(grain.sub(.5).mul(near.mul(.55).add(.12)).add(1)).mul(crack.mul(.55).oneMinus())
  return m
}
const step0=a=>smoothstep(.45,.55,a).oneMinus()
function rust() {
  const m=plain({roughness:.86}), c=attribute('tone','vec4'), P=positionWorld, s=P.x.mul(.88).sub(P.z.mul(.47))
  const blot=soft(vec2(s.mul(1.7),P.y.mul(4.5))).mul(.6).add(soft(vec2(s.mul(9),P.y.mul(3))).mul(.4)), fine=soft(vec2(s.mul(60),P.y.mul(60))).sub(.5).mul(fade(4,16))
  m.colorNode=mix(vec3(.085,.036,.020),vec3(.255,.098,.040),blot).mul(c.rgb.length().mul(1.1).add(.35)).mul(fine.mul(.35).add(1))
  return m
}
// Leaves and blades of all clumps. tone.a: height as a share; spot: x y z turn; form: wide, high, tone, how dry.
function foliage(sky) {
  const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide}), ink=attribute('tone','vec4'), spot=attribute('spot','vec4'), form=attribute('form','vec4')
  const c=spot.w.cos(), s=spot.w.sin(), p=positionGeometry, up=ink.a
  const here=windAt(spot.xz), sway=air.z.mul(1.1).add(spot.x.mul(.9)).add(spot.z.mul(.7)).sin().mul(.016).add(air.z.mul(2.7).add(spot.x.mul(3.1)).add(p.x.mul(5)).sin().mul(.006)).add(smoothstep(1,3,air.x).mul(.016)).mul(here.z.mul(air.x.min(4))).mul(up.mul(up)).mul(form.y)
  m.positionNode=vec3(p.x.mul(c).add(p.z.mul(s)).mul(form.x).add(sway),p.y.mul(form.y),p.z.mul(c).sub(p.x.mul(s)).mul(form.x).add(sway.mul(.6))).add(spot.xyz)
  m.colorNode=varying(mix(ink.rgb.pow(2.2),vec3(.34,.27,.13),form.w.mul(up).mul(.8)).mul(form.z).mul(smoothstep(0,.55,up).mul(.66).add(.34)))
  const n=attribute('normal','vec3'), turned=vec3(n.x.mul(c).add(n.z.mul(s)),n.y,n.z.mul(c).sub(n.x.mul(s)))
  m.normalNode=cameraViewMatrix.mul(vec4(varying(turned.add(vec3(0,.55,0))),0)).xyz.normalize()
  const open=varying(smoothstep(0,.7,up))
  m.setupLightingModel=()=>new LeafLight(vec3(open.mul(.7).add(.45)).mul(sky),float(.3),null,float(.06),{open:open.mul(.3).add(.7),glow:float(.2),skin:.02})
  return m
}

export async function createPond(scene) {
  if (!pondOn) return
  const [list,packed]=await Promise.all([fetch(base+'pond.json').then(r=>r.json()),fetch(base+'pond.bin')])
  const raw=await new Response(packed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  const shape=({n,i,at})=>{
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('normal',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('tone',new T.BufferAttribute(new Uint8Array(raw,at,4*n),4,true));at+=4*n
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,at,i),1))
    return g
  }
  const made={pavers:pavers(),concrete:concrete(),mulch:mulch(),lids:offset(solid(),-5),solid:solid(),timber:timber(),rust:rust()}, far=[]
  // campusLight: street lamps and sky as on the campus; surfaceLight: the baked light of the ground (gpu-renderer.js)
  for (const m of Object.values(made)) m.userData.campusLight=true
  for (const k of ['pavers','concrete','mulch','lids']) made[k].userData.surfaceLight=true
  for (const row of list.meshes) {
    const g=shape(row), mesh=new T.Mesh(g,made[row.kind])
    g.computeBoundingSphere()
    mesh.name='Ponderosa '+row.name
    mesh.matrixAutoUpdate=false
    mesh.castShadow=!made[row.kind].userData.surfaceLight
    mesh.receiveShadow=true
    far.push([mesh,g.boundingSphere,row.far??900])
    scene.add(mesh)
  }
  const leaf=foliage(1)
  for (const block of list.plants) {
    const near=shape(list.clumps[block.kind]), g=new T.InstancedBufferGeometry()
    for (const k of ['position','normal','tone']) g.setAttribute(k,near.attributes[k])
    g.setIndex(near.index)
    const both=new T.InstancedInterleavedBuffer(new Float32Array(raw,block.at,8*block.n),8)
    g.setAttribute('spot',new T.InterleavedBufferAttribute(both,4,0))
    g.setAttribute('form',new T.InterleavedBufferAttribute(both,4,4))
    g.instanceCount=mobile?Math.ceil(block.n*.7):block.n
    g.boundingSphere=new T.Sphere(new T.Vector3(...block.mid),block.r)
    // gpu-hidden.js asks for the box: that of the whole block and not of one clump.
    const wide=new T.Vector3().setScalar(block.r), middle=g.boundingSphere.center
    g.boundingBox=new T.Box3(middle.clone().sub(wide),middle.clone().add(wide))
    const mesh=new T.Mesh(g,leaf)
    mesh.name='Ponderosa '+block.kind
    mesh.castShadow=mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    scene.add(mesh)
    // Every leaf at hand; further off the first third of each clump, which is spread over all of it.
    far.push([mesh,g.boundingSphere,mobile?140:420,d=>{const [less,all]=list.clumps[block.kind].steps;g.setDrawRange(0,d<(mobile?9:22)?all:less);mesh.castShadow=d<70}])
  }
  let last=[1e9,0,0]
  return at=>{
    if (Math.abs(at.x-last[0])+Math.abs(at.y-last[1])+Math.abs(at.z-last[2])<.7) return
    last=[at.x,at.y,at.z]
    for (const [mesh,{center,radius},reach,step] of far) {
      const d=Math.max(0,Math.hypot(at.x-center.x,at.y-center.y,at.z-center.z)-radius)
      mesh.visible=d<reach
      if (mesh.visible) step?.(d)
    }
  }
}
