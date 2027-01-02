// Floors laid again after the user's remarks of 2027-01-01 (fix/fixground2): plain grey concrete in bays, small setts, dark bands,
// patches of asphalt, marks of paint. Thin sheets a few millimetres over the floor that is there, so nothing of it changes and its baked
// light stays. Shapes come from fixground2/fixground2.bin (make.py); nothing of it is a photograph. ?skins=0: without them.
import * as T from 'three/webgpu'
import { strewnOn } from './season-fx.js'
import { autumnLeaves } from './gpu-ground.js'
import {attribute,float,mix,positionView,positionWorld,smoothstep,vec2,vec3} from 'three/tsl'

export const skinsOn=new URLSearchParams(location.search).get('skins')!=='0'
const hash=v=>v.dot(vec2(127.1,311.7)).sin().mul(43758.5453).fract()
const soft=at=>{const i=at.floor(), f=at.fract(), s=f.mul(f).mul(f.mul(-2).add(3))
  return mix(mix(hash(i),hash(i.add(vec2(1,0))),s.x),mix(hash(i.add(vec2(0,1))),hash(i.add(vec2(1,1))),s.x),s.y)}
// metres in the axes of the campus: x along the cross streets to the north-east, y to the north-west
const along=(x0,z0,turn=0)=>{const a=turn*Math.PI/180, c=Math.cos(a), s=Math.sin(a), q=positionWorld.xz.sub(vec2(x0,z0)), u=q.dot(vec2(.88295,-.46947)), v=q.dot(vec2(-.46947,-.88295));return vec2(u.mul(c).add(v.mul(s)),v.mul(c).sub(u.mul(s)))}
const fade=(near,far)=>smoothstep(near,far,positionView.length()).oneMinus()
// how much of a joint of the given width lies in the pixel: never narrower than the pixel, paler instead
const joint=(x,w)=>{const d=x.fract().sub(.5).abs().oneMinus().sub(.5), px=x.fwidth().max(1e-5), wide=px.max(w);return smoothstep(wide.mul(.35),wide.mul(.75),d).oneMinus().mul(float(w).div(wide).min(1))}
const sheet=(colour,rough,lift=-2)=>{const m=new T.MeshStandardNodeMaterial({metalness:0,polygonOffset:true,polygonOffsetFactor:lift,polygonOffsetUnits:lift});m.colorNode=strewnOn(colour,autumnLeaves);m.roughnessNode=rough;return m}

// tone.rgb: the colour; tone.a: length of a bay, 255 = 5.1 m
function concrete(x0,z0) {
  const p=along(x0,z0), c=attribute('tone','vec4'), pitch=c.a.mul(5.1), slab=p.div(pitch), near=fade(4,22)
  const tone=hash(slab.floor().add(3)).sub(.5).mul(.07), wide=soft(p.mul(.19)).mul(.55).add(soft(p.mul(1.1)).mul(.45))
  const broom=soft(vec2(p.x.mul(5),p.y.mul(150))).sub(.5).mul(near).mul(.09), fine=soft(p.mul(53)).sub(.5).mul(near).mul(.15)
  const stain=smoothstep(.64,.95,soft(p.mul(.57).add(11))).mul(.13), gum=smoothstep(.93,.97,soft(p.mul(3.3).add(5))).mul(near).mul(.16)
  const line=joint(slab.x,float(.007).div(pitch)).max(joint(slab.y,float(.007).div(pitch)))
  return sheet(c.rgb.pow(2.2).mul(tone.add(1)).mul(wide.mul(.20).add(.90)).mul(broom.add(fine).add(1)).mul(stain.add(gum).oneMinus()).mul(line.mul(.55).oneMinus()),float(.90))
}
// Running bond. long, high: one block; some are two halves. tones: pale and dark; rare: a third one; stripe: a dark row across every so many metres.
function setts(x0,z0,{long,high,pale,dark,rare,stripe=0,turn=0,joints=.6}) {
  const p=along(x0,z0,turn), row=p.y.div(high), r=row.floor(), q=vec2(p.x.div(long).add(r.mod(2).mul(.5)).add(hash(vec2(r,7)).mul(.3)),row), id=q.floor(), half=smoothstep(.62,.63,hash(id.add(41)))
  const part=q.x.fract().mul(2).floor().mul(half), own=hash(id.add(part.mul(.37))), two=hash(id.add(part.mul(.53)).add(91.7)), near=fade(6,30)
  const line=joint(q.x,.006/long).max(joint(q.x.add(.5),.006/long).mul(half)).max(joint(q.y,.006/high)), wide=soft(p.mul(.23)).mul(.6).add(soft(p.mul(1.3)).mul(.4))
  let tone=mix(vec3(...pale),vec3(...dark),smoothstep(.70,.95,own))
  tone=mix(tone,vec3(...rare),smoothstep(.90,.96,two))
  if (stripe) tone=mix(tone,vec3(...dark).mul(vec3(.92,.98,1.16)),smoothstep(.10,.11,p.x.div(stripe).fract()).oneMinus().mul(.75))
  const grain=soft(p.mul(67)).sub(.5).mul(near).mul(.26), stain=smoothstep(.70,.95,soft(p.mul(.8).add(23))).mul(.18)
  return sheet(tone.mul(own.mul(.16).add(.92)).mul(wide.mul(.26).add(.87)).mul(grain.add(1)).mul(stain.oneMinus()).mul(line.mul(joints).oneMinus()),mix(float(.82),float(.92),own))
}
function asphalt(x0,z0) {
  const p=along(x0,z0), c=attribute('tone','vec4'), near=fade(5,26), turned=vec2(p.x.mul(.8).add(p.y.mul(.6)),p.y.mul(.8).sub(p.x.mul(.6))), stones=soft(p.mul(83)).add(soft(turned.mul(131))).sub(1).mul(near).mul(.16), wide=soft(p.mul(.31)).mul(.5).add(soft(p.mul(1.7)).mul(.5))
  return sheet(c.rgb.pow(2.2).mul(stones.add(1)).mul(wide.mul(.3).add(.85)),float(.93),-3)
}
function paint(x0,z0) {
  const p=along(x0,z0), c=attribute('tone','vec4')
  return sheet(c.rgb.pow(2.2).mul(soft(p.mul(9)).mul(.5).add(soft(p.mul(31)).mul(.3)).add(.52)),float(.75),-5)
}
const made={concrete,asphalt,paint,
  band:(x,z)=>setts(x,z,{long:.20,high:.10,pale:[.098,.094,.089],dark:[.070,.067,.065],rare:[.118,.108,.098]}),
  // the crossing of Main Mall and Thunderbird Boulevard: warm grey, one in six dark, a few purple brown
  crossing:(x,z)=>setts(x,z,{long:.40,high:.20,pale:[.166,.164,.149],dark:[.113,.109,.101],rare:[.145,.131,.122],joints:.35}),
  // the walk of University Boulevard: grey brown blocks, a bluish row across it every three metres
  walk:(x,z)=>setts(x,z,{long:.60,high:.30,pale:[.186,.180,.173],dark:[.128,.125,.124],rare:[.165,.150,.138],stripe:3.1,turn:-15}),
  // Main Mall before the Ladha Centre and Hebb: reddish grey, one in twelve dark (46)
  mall:(x,z)=>setts(x,z,{long:.42,high:.20,pale:[.198,.176,.156],dark:[.166,.147,.131],rare:[.118,.104,.095],joints:.5}),
  // south of the Alumni Centre: grey blocks, and reddish ones past the drain (25)
  plaza:(x,z)=>setts(x,z,{long:.40,high:.20,pale:[.196,.194,.180],dark:[.160,.158,.148],rare:[.176,.162,.150],joints:.45,turn:90}),
  rose:(x,z)=>setts(x,z,{long:.44,high:.22,pale:[.224,.197,.172],dark:[.190,.167,.146],rare:[.205,.185,.166],joints:.45,turn:90})}

export async function createGroundSkins(scene) {
  if (!skinsOn) return
  const moves=(await Promise.all(['fixground2/fixground2','fixhosp/skins','fixwest/skins','floorsports/floorsports','fixheart/floors'].map(file=>floors(scene,file).catch(e=>console.warn('floors',file,e.message))))).filter(Boolean)
  return at=>{for (const move of moves) move(at)}
}
async function floors(scene,file) {
  const [rows,packed]=await Promise.all([fetch(`./${file}.json`).then(r=>r.json()),fetch(`./${file}.bin`)])
  const raw=await new Response(packed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), have={}, meshes=[]
  for (const {kind,mid,n,i,at} of rows) {
    const g=new T.BufferGeometry(), up=at+12*n, ink=up+Math.ceil(3*n/4)*4
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3))
    g.setAttribute('normal',new T.BufferAttribute(new Int8Array(raw,up,3*n),3,true))
    g.setAttribute('tone',new T.BufferAttribute(new Uint8Array(raw,ink,4*n),4,true))
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,ink+4*n,i),1))
    g.computeBoundingSphere()
    const m=have[kind+mid]??=Object.assign(made[kind](...mid),{name:'Floor '+kind}), mesh=new T.Mesh(g,m)
    m.userData.campusLight=m.userData.surfaceLight=true
    Object.assign(mesh,{name:`Floor ${kind}`,matrixAutoUpdate:false,receiveShadow:true})
    scene.add(mesh)
    meshes.push([mesh,g.boundingSphere,kind==='paint'||kind==='band'?300:700])
  }
  return at=>{for (const [mesh,{center:c,radius},far] of meshes) mesh.visible=Math.hypot(at.x-c.x,at.y-c.y,at.z-c.z)-radius<far}
}
