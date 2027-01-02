// The bus loop after Google Earth and street view, local trial: pale concrete bays, grey pavers on the platforms, arrows,
// the blue glass of the canopies. Shapes come from busloop/busloop.bin (made by make.py); nothing of it is
// a photograph. ?busloop=0: as before.
import * as T from 'three/webgpu'
import {attribute,cameraPosition,cameraViewMatrix,float,mix,positionView,positionWorld,smoothstep,transformNormalToView,vec2,vec3,vec4} from 'three/tsl'

const base='./busloop/'
export const busloopOn=new URLSearchParams(location.search).get('busloop')!=='0'
const hash=v=>v.dot(vec2(127.1,311.7)).sin().mul(43758.5453).fract()
const soft=at=>{const i=at.floor(), f=at.fract(), s=f.mul(f).mul(f.mul(-2).add(3))
  return mix(mix(hash(i),hash(i.add(vec2(1,0))),s.x),mix(hash(i.add(vec2(0,1))),hash(i.add(vec2(1,1))),s.x),s.y)}
// along the road to the north-east and across it
const along=()=>{const q=positionWorld.xz;return vec2(q.dot(vec2(.88,-.475)),q.dot(vec2(.475,.88)))}
const fade=(near,far)=>smoothstep(near,far,positionView.length()).oneMinus()
// how much of a joint of the given width lies in the pixel: never narrower than the pixel, paler instead
const joint=(x,w)=>{const d=x.fract().sub(.5).abs().oneMinus().sub(.5), px=x.fwidth().max(1e-5), wide=px.max(w);return smoothstep(wide.mul(.35),wide.mul(.75),d).oneMinus().mul(float(w).div(wide).min(1))}
const offset=(m,v)=>Object.assign(m,{polygonOffset:true,polygonOffsetFactor:v,polygonOffsetUnits:v})

function concrete() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), p=along(), slab=vec2(p.x.div(4.6),p.y.div(3.9))
  const tone=hash(slab.floor()).sub(.5).mul(.13), wide=soft(p.mul(.21)).mul(.6).add(soft(p.mul(.9)).mul(.4)), fine=soft(p.mul(37)).mul(.5).add(soft(vec2(p.x.add(p.y),p.x.sub(p.y)).mul(61)).mul(.5)).sub(.5).mul(fade(4,18)).mul(.20)
  // Tyres darken two tracks; oil falls where the buses stand.
  const worn=soft(vec2(p.x.mul(.06),p.y.mul(.8))).mul(.16), oil=smoothstep(.70,.95,soft(p.mul(vec2(.55,1.3)).add(17))).mul(.20)
  const line=joint(slab.x,.0035).max(joint(slab.y,.0042))
  m.colorNode=vec3(.300,.293,.276).mul(tone.add(1)).mul(wide.mul(.24).add(.90)).mul(fine.add(1)).mul(worn.oneMinus()).mul(oil.oneMinus()).mul(line.mul(.72).oneMinus())
  m.roughnessNode=float(.90)
  return offset(m,-2)
}
function pavers() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), p=along(), row=p.y.div(.15), r=row.floor(), q=vec2(p.x.div(.30).add(r.mod(2).mul(.5)),row), own=hash(q.floor())
  const near=fade(9,34), line=joint(q.x,.016).max(joint(q.y,.034)), wide=soft(p.mul(.33)).mul(.6).add(soft(p.mul(1.9)).mul(.4))
  m.colorNode=mix(vec3(.150,.147,.143),vec3(.215,.208,.200),own).mul(wide.mul(.30).add(.86)).mul(soft(p.mul(70)).sub(.5).mul(near).mul(.22).add(1)).mul(line.mul(.62).oneMinus())
  m.roughnessNode=float(.84)
  return offset(m,-2)
}
function paint() {
  const m=new T.MeshStandardNodeMaterial({metalness:0,roughness:.75}), p=along(), c=attribute('tone','vec4')
  m.colorNode=c.rgb.pow(2.2).mul(soft(p.mul(9)).mul(.5).add(soft(p.mul(31)).mul(.3)).add(.52))
  return offset(m,-5)
}
// Frosted panes: from above pale blue with the sky on them, from below lit through. Both sides take the light of the upper one.
function glass() {
  const m=new T.MeshStandardNodeMaterial({metalness:0,roughness:.22,transparent:true,side:T.DoubleSide,depthWrite:false}), c=attribute('tone','vec4'), p=along()
  const below=smoothstep(-.05,.05,positionWorld.y.sub(cameraPosition.y)), dirt=soft(p.mul(.8)).mul(.6).add(soft(p.mul(3.7)).mul(.4))
  m.normalNode=transformNormalToView(vec3(0,1,0)).normalize()
  m.colorNode=c.rgb.pow(2.2).mul(dirt.mul(.26).add(.84)).mul(mix(float(1),float(.85),below))
  m.opacityNode=mix(float(.86),float(.80),below)
  return m
}

export async function createBusloop(scene) {
  if (!busloopOn) return
  const [rows,packed]=await Promise.all([fetch(base+'busloop.json').then(r=>r.json()),fetch(base+'busloop.bin')])
  const raw=await new Response(packed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  const made={concrete:concrete(),pavers:pavers(),paint:paint(),glass:glass()}, meshes=[]
  for (const m of Object.values(made)) m.userData.campusLight=true
  for (const k of ['concrete','pavers','paint']) made[k].userData.surfaceLight=true
  for (const {name,kind,n,i,at:start} of rows) {
    const g=new T.BufferGeometry();let at=start
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('normal',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('tone',new T.BufferAttribute(new Uint8Array(raw,at,4*n),4,true));at+=4*n
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,at,i),1))
    g.computeBoundingSphere()
    const mesh=new T.Mesh(g,made[kind])
    mesh.name='Bus loop '+name
    mesh.matrixAutoUpdate=false
    mesh.receiveShadow=true
    if (kind==='glass') mesh.renderOrder=4
    scene.add(mesh)
    meshes.push([mesh,g.boundingSphere,kind==='paint'?350:900])
  }
  return at=>{for (const [mesh,{center:c,radius},far] of meshes) mesh.visible=Math.hypot(at.x-c.x,at.y-c.y,at.z-c.z)-radius<far}
}
