// The pool before Irving K. Barber with its bench and hedges, after Google Earth (Jul 2025) and street view (Jul 2019), local trial.
// Shapes come from library/library.bin (made by make.py), nothing of it is a photograph. Water and paving are drawn in the material of
// the streets, so mirror, ripples and jets stay as they are. ?library=0: without the new pieces.
import * as T from 'three/webgpu'
import { fwidth, attribute, cameraPosition, cameraViewMatrix, float, mix, normalWorld, positionView, positionWorld, smoothstep, varying, vec2, vec3, vec4 } from 'three/tsl'
import { LeafLight } from './gpu-plants.js'
import { gpuLeaf } from './gpu-outer-leaf.js'
import { createPlaces } from './places.js'
import { plantsOrch, wallsOrch } from './walls-orch.js'
import { wallsTowers } from './walls-towers.js'
import { wallsScience } from './walls-science.js'
import { wallsHalls } from './walls-halls.js'
import { wallsHomes } from './walls-homes.js'
import { wallsHosp } from './walls-hosp.js'
import { wallsSports } from './walls-sports.js'

export const libraryOn=new URLSearchParams(location.search).get('library')!=='0'
// Whole numbers in, small ones at that (the place lies near the middle below): larger ones leave a weave of lines on the stone.
const hash=v=>{const a=v.mul(vec3(.1031,.1030,.0973)).fract(), b=a.add(a.dot(a.yzx.add(33.33)));return b.x.add(b.y).mul(b.z).fract()}
// Noise in space: a stone has faces to all sides.
const soft=p=>{const i=p.floor(), f=p.fract(), s=f.mul(f).mul(f.mul(-2).add(3)), h=(x,y,z)=>hash(i.add(vec3(x,y,z)))
  const flat=z=>mix(mix(h(0,0,z),h(1,0,z),s.x),mix(h(0,1,z),h(1,1,z),s.x),s.y)
  return mix(flat(0),flat(1),s.z)}
// Granite, split and not polished: pale and dark grains, a grain of its own in the light, darker where rain runs off.
function granite() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), tone=attribute('tone','vec4'), P=positionWorld.sub(vec3(20,80,-60)), d=positionView.length()
  const near=smoothstep(3,16,d).oneMinus(), mid=smoothstep(14,60,d).oneMinus()
  const grain=soft(P.mul(170)).sub(.5), chip=soft(P.mul(37)).sub(.5), cloud=soft(P.mul(2.3)).sub(.5)
  const dark=smoothstep(.68,.86,soft(P.mul(95).add(31)))
  m.colorNode=tone.rgb.pow(2.2).mul(grain.mul(near).mul(.26).add(chip.mul(mid).mul(.13)).add(cloud.mul(.15)).add(1)).mul(dark.mul(near).mul(.15).oneMinus())
  const bend=v=>vec3(soft(P.mul(v)).sub(.5),soft(P.mul(v).add(17)).sub(.5),soft(P.mul(v).add(53)).sub(.5))
  m.normalNode=cameraViewMatrix.mul(vec4(normalWorld.add(bend(22).mul(mid).mul(.24)).add(bend(90).mul(near).mul(.18)).normalize(),0)).xyz.normalize()
  m.roughnessNode=tone.a
  m.userData.campusLight=true
  return m
}
function clipped() {
  const m=new T.MeshLambertNodeMaterial(), own=varying(attribute('tone','vec4')), away=positionWorld.sub(cameraPosition).length()
  const colour=vec3(.060,.108,.030).mul(own.y.mul(.7).add(.65)).mul(vec3(1.5,1.18,.85).sub(1).mul(own.z).add(1))
  const skin=gpuLeaf({mask:float(1),base:colour,n:normalWorld,P:positionWorld,distance:away})
  m.colorNode=skin.color.mul(smoothstep(-.05,.45,own.x).mul(.5).add(.5))
  m.normalNode=cameraViewMatrix.mul(vec4(normalWorld.add(skin.bump).normalize(),0)).xyz.normalize()
  const open=smoothstep(0,.8,own.x)
  m.setupLightingModel=()=>new LeafLight(vec3(open.mul(.75).add(.45)),float(.45),null,float(.05),{open:open.mul(.2).add(.8),glow:float(.12),skin:.018})
  return m
}

function steel() {
  const m=new T.MeshStandardNodeMaterial({metalness:.6}), tone=attribute('tone','vec4')
  m.colorNode=tone.rgb.pow(2.2)
  m.roughnessNode=tone.a
  return m
}
// Clear panes of a railing, a little green.
function pane() {
  const m=new T.MeshStandardNodeMaterial({transparent:true,side:T.DoubleSide,depthWrite:false,metalness:1,roughness:.06})
  const facing=positionWorld.sub(cameraPosition).normalize().dot(normalWorld).abs(), sky=facing.oneMinus().pow(5).mul(.92).add(.07), body=float(.10)
  m.colorNode=mix(vec3(.9,.95,.94),vec3(.20,.42,.36),body.div(sky.add(body)))
  m.metalnessNode=sky.div(sky.add(body))
  m.opacityNode=sky.add(body).min(1)
  return m
}
// What stops a walker or carries the feet, as one more tile of the streets (props.js).
function solid(list) {
  let n=0;for (const g of list) n+=g.index.count
  const p=new Float32Array(3*n), box=new T.Box3();let at=0
  for (const g of list) {const from=g.attributes.position.array;for (const i of g.index.array) {p[at++]=from[3*i];p[at++]=from[3*i+1];p[at++]=from[3*i+2]};g.computeBoundingBox();box.union(g.boundingBox)}
  return {tier:0,left:box.min.x,right:box.max.x,top:box.min.z,bottom:box.max.z,collision:{p,tags:new Uint8Array(n/3)}}
}

// Steel and boards with a coat of paint.
function paint() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), tone=attribute('tone','vec4')
  m.colorNode=tone.rgb.pow(2.2)
  m.roughnessNode=tone.a
  return m
}
// Glass with a pattern of white and dark upright strokes baked on, of uneven length. tone.a: how strong the pattern is.
function frit() {
  const m=new T.MeshStandardNodeMaterial({metalness:.12,roughness:.3}), tone=attribute('tone','vec4'), P=positionWorld.sub(vec3(260,100,510)), n=normalWorld, d=positionView.length()
  const along=P.x.mul(n.z).sub(P.z.mul(n.x)), far=smoothstep(35,150,d)
  const line=(w,h,at)=>soft(vec3(along.mul(w),P.y.mul(h),at)), pale=smoothstep(.5,.68,line(34,.5,1)).mul(.62).add(smoothstep(.55,.72,line(13,.4,7)).mul(.3)), dark=smoothstep(.56,.72,line(25,.5,4))
  const shade=pale.sub(dark.mul(.36)).sub(.12), calm=line(2.1,.25,2).sub(.5).mul(.22)
  m.colorNode=tone.rgb.pow(2.2).mul(mix(shade,calm,far).mul(tone.a).add(1))
  m.userData.campusLight=true
  return m
}
// Mirror glass printed with close upright pale lines (Alumni Centre, fixalum). tone.a: share of the lines.
function veil() {
  const m=new T.MeshStandardNodeMaterial({}), tone=attribute('tone','vec4'), P=positionWorld.sub(vec3(280,95,105)), n=normalWorld
  const t=P.x.mul(n.z).sub(P.z.mul(n.x)).div(.17), w=fwidth(t).max(.001), e=t.fract().sub(.5).abs().mul(2)
  const line=mix(smoothstep(tone.a.sub(w),tone.a.add(w),e).oneMinus(),tone.a,smoothstep(.3,.8,w))
  m.colorNode=mix(vec3(.29,.40,.38),tone.rgb.pow(2.2),line)
  m.metalnessNode=mix(float(.86),float(.45),line)
  m.roughnessNode=mix(float(.08),float(.3),line)
  return m
}
// What stands under a block that hangs over (Nest, fixnest): the map of the light has one value for a spot and is black
// there, so the light is read on the open square before it (lightShift, gpu-field.js); tone holds the shade.
function lee() {
  const m=paint()
  m.aoNode=float(.5)
  m.userData.lightShift=[-6.7,17.2]
  return m
}
// Laid stones of fixwood: long grey bricks of a wall, setts of a lane, bays of a concrete yard. Joints melt into the colour where they
// are narrower than a step of the screen, so nothing flickers far off. tone.a: how uneven the stones are.
function laid({w,h,joint,mortar,bond=.5,flat=false,turn=false,stain=.2}) {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), tone=attribute('tone','vec4'), P=positionWorld.sub(vec3(380,95,600)), n=normalWorld
  // The houses stand askew to the north: along them, and from the face along itself.
  const east=P.x.mul(.88295).sub(P.z.mul(.46947)), north=P.x.mul(-.46947).sub(P.z.mul(.88295))
  const along=flat ? turn ? north : east : P.x.mul(n.z).sub(P.z.mul(n.x)), up=flat ? turn ? east : north : P.y
  const row=up.div(h), line=row.floor(), q=vec2(along.div(w).add(line.mul(bond).fract()),row), cell=q.floor()
  const aa=vec2(fwidth(along),fwidth(up)).max(.0004), d=q.fract().sub(.5).abs().negate().add(.5).mul(vec2(w,h))
  const seam=smoothstep(aa.negate().mul(.6).add(joint),aa.mul(.6).add(joint),d).oneMinus().mul(aa.max(joint).reciprocal().mul(joint)), cut=seam.x.max(seam.y)
  const size=aa.x.max(aa.y), seen=smoothstep(h*.35,h*.9,size).oneMinus()
  const own=hash(vec3(cell.x.mod(97),cell.y.mod(89),3)).sub(.5), patch=soft(vec3(P.x,P.y,P.z).mul(.55)).sub(.5), rough=soft(P.mul(31)).sub(.5).mul(smoothstep(.004,.02,size).oneMinus())
  m.colorNode=tone.rgb.pow(2.2).mul(own.mul(tone.a,1.3,seen).add(patch.mul(stain)).add(rough.mul(.22)).add(1)).mul(mix(vec3(1),vec3(...mortar),cut))
  m.roughnessNode=float(.86)
  return m
}
// Sheets with waves that lie (the yard front of the civil engineering laboratory): 75 mm from wave to wave, faded in streaks.
function sheet() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), tone=attribute('tone','vec4'), P=positionWorld.sub(vec3(340,95,430)), n=normalWorld
  const along=P.x.mul(n.z).sub(P.z.mul(n.x)), t=P.y.div(.076), size=fwidth(t), seen=smoothstep(.18,.55,size).oneMinus(), turn=t.mul(Math.PI*2)
  const streak=soft(vec3(along.mul(2.6),P.y.mul(.35),5)).sub(.5), run=soft(vec3(along.mul(9),P.y.mul(.5),1)).sub(.5), lap=smoothstep(.012,.02,along.div(3.1).fract().sub(.5).abs().negate().add(.5).mul(3.1)).oneMinus().mul(smoothstep(.01,.05,fwidth(along)).oneMinus())
  m.colorNode=tone.rgb.pow(2.2).mul(streak.mul(.34).add(run.mul(.16)).add(1)).mul(turn.sin().mul(.5).add(.5).mul(.42).add(.66).mul(seen).add(seen.oneMinus().mul(.87))).mul(lap.mul(-.35).add(1))
  m.normalNode=cameraViewMatrix.mul(vec4(n.add(vec3(0,turn.cos().mul(seen,-.75,tone.a),0)).normalize(),0)).xyz.normalize()
  m.roughnessNode=float(.62)
  return m
}
const shifted=(m,at)=>{m.aoNode=float(.62);m.userData.lightShift=at;return m}
const own={brickwall:()=>laid({w:.395,h:.098,joint:.006,mortar:[1.28,1.27,1.25]}),setts:()=>laid({w:.225,h:.112,joint:.005,mortar:[.42,.41,.40],flat:true,turn:true}),bays:()=>laid({w:3.05,h:3.05,joint:.007,mortar:[.30,.29,.27],bond:0,flat:true,stain:.42}),sheet,
  leew:()=>shifted(paint(),[-4.2,2.25]), lees:()=>shifted(paint(),[1.9,3.55])}
Object.assign(own,wallsOrch)   // kinds of walls-orch.js, needed by the layer fixorch (36, 56, 35): without this line three fronts are open
Object.assign(own,{coursed:()=>laid({w:1.2,h:.41,joint:.009,mortar:[.50,.50,.50],bond:.37,stain:.12}),rubble:()=>laid({w:.47,h:.17,joint:.007,mortar:[.72,.71,.70],bond:.41,stain:.34})})   // layer fixheart (301)
Object.assign(own,wallsScience)   // layer fixsci (303, 304, 323 to 326)
Object.assign(own,wallsTowers)   // layer fixtowers (116, 56)
Object.assign(own,wallsHalls)   // layers hallgage, halltotem, hallvanier (332 to 336)
Object.assign(own,wallsHosp)   // layer fixhosp (305, 321, 330, 322, 320)
Object.assign(own,wallsSports)   // layers fixsports, fixsporth, fixstad
Object.assign(own,wallsHomes,{homehedge:clipped})   // residences (337 to 344, 312, 313; fix/homes)
const ownKind=name=>{const m=own[name]();m.userData.campusLight=true;return m}
// Dark green panes of a front: what is behind them shows dimly.
function tint() {
  const m=pane(), facing=positionWorld.sub(cameraPosition).normalize().dot(normalWorld).abs(), sky=facing.oneMinus().pow(5).mul(.85).add(.07), body=float(.76)
  // The mirrored part must not take the sun like paint: colour and metalness share it out.
  m.colorNode=vec3(.9,.95,.94).mul(sky).add(vec3(.018,.040,.033).mul(body)).div(sky.add(body))
  m.metalnessNode=sky.mul(.93).div(sky.mul(.93).add(body.mul(.030)))
  m.opacityNode=sky.add(body).min(1)
  m.userData.lightShift=[-6.7,17.2]
  return m
}
import {createKerbs} from './kerbs.js'
const sets=[
  {name:'library',middle:[26,86,-50],lawn:true},
  {name:'scarfe',middle:[95,103,348]},
  {name:'hennings',middle:[107,92,91]},
  {name:'bookstore',middle:[276,87,133]},
  {name:'kaiser',middle:[268,100,498],wide:900},
  {name:'fixnest',middle:[270,90,40],wide:900,trial:true},
  {name:'fixalum',middle:[285,95,110],wide:900,trial:true},
  {name:'fixscarfe',middle:[110,95,330],wide:900,trial:true},
  {name:'fixnorth',middle:[40,95,-350],wide:900,trial:true},
  {name:'fixkoerner',middle:[85,500,212],wide:1200,trial:true}, {name:'fixkoernerm',middle:[251,97,403],wide:120,trial:true},
  {name:'fixarts',middle:[-200,85,-200],wide:900,trial:true},
  {name:'fixyards',middle:[-30,85,50],wide:1200,trial:true},
  {name:'fixpits',middle:[550,85,300],wide:1500,trial:true},   // soil and steel edge round street trees
  {name:'fixicics',middle:[375,95,640],wide:900,trial:true}, {name:'fixwood',middle:[380,95,600],wide:1000,trial:true},
  {name:'fixhealth',middle:[560,95,560],wide:1200,trial:true}, {name:'fixblvd',middle:[200,92,130],wide:1200,trial:true},
  {name:'fixsci',middle:[200,95,440],wide:3000,trial:true},
  {name:'fixorch',middle:[175,95,645],wide:900,trial:true}, {name:'fixtowers',middle:[260,100,605],wide:3000,trial:true},
  {name:'hallgage',middle:[285,95,-265],wide:900,trial:true}, {name:'halltotem',middle:[110,85,965],wide:900,trial:true},
  {name:'hallvanier',middle:[-345,82,290],wide:900,trial:true},
  {name:'fixhosp',middle:[545,95,285],wide:900,trial:true},
  {name:'fixwest',middle:[150,90,250],wide:1400,trial:true},   // C.K. Choi, Asian Centre, CIRS, Swing Space, Food and Nutrition, Strangway
  {name:'fixsports',middle:[240,95,-215],wide:900,trial:true}, {name:'fixsporth',middle:[790,98,630],wide:900,trial:true}, {name:'fixstad',middle:[650,92,1310],wide:900,trial:true},
  {name:'fixheart',middle:[-10,90,0],wide:1100,trial:true},   // 301 302 314 315 316
  // swap: metres from the middle where the rows 'near' go; rows without that word always stand
  {name:'homesw',middle:[-155,88,655],wide:3500,trial:true,swap:150}, {name:'homesm',middle:[440,92,880],wide:3500,trial:true,swap:260},
  {name:'homese',middle:[1180,98,690],wide:3500,trial:true,swap:420}, {name:'homesv',middle:[1230,88,1420],wide:3500,trial:true,swap:170},
]
let skins=null

export async function createLibrary(scene,street,carry) {
  if (!libraryOn) return
  const steps=await Promise.all(sets.map(set=>set.trial ? place(scene,street,carry,set).catch(()=>()=>{}) : place(scene,street,carry,set)))
  steps.push(await createKerbs(scene,street).catch(()=>()=>{}))
  return at=>{for (const step of steps) step(at)}
}
async function place(scene,street,carry,{name:set,middle,lawn:grown,wide=700,swap=0}) {
  const base=`./${set}/`, [rows,packed]=await Promise.all([fetch(`${base}${set}.json`).then(r=>r.json()),fetch(`${base}${set}.bin`)])
  const raw=await new Response(packed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), made=skins??={stone:granite(),hedge:clipped(),steel:steel(),pane:pane(),paint:paint(),frit:frit(),veil:veil(),lee:lee(),tint:tint()}, steps=[], hard=[]
  made.lee.userData.campusLight=made.tint.userData.campusLight=made.veil.userData.campusLight=made.steel.userData.campusLight=made.paint.userData.campusLight=made.pane.userData.campusLight=true
  for (const {kind,n,i,at} of rows) {
    const g=new T.BufferGeometry(), up=at+12*n, ink=up+Math.ceil(3*n/4)*4, [name,far]=kind.split(' '), ours=name==='water'||name==='paving'||name==='plain'
    if (ours && far) continue
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3))
    g.setAttribute('normal',new T.BufferAttribute(new Int8Array(raw,up,3*n),3,true))
    g.setAttribute(ours?'finish':'tone',new T.BufferAttribute(new Uint8Array(raw,ink,4*n),4,true))
    if (ours) g.setAttribute('siteRange',new T.BufferAttribute(new Uint16Array(n).fill(512),1))
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,ink+4*n,i),1))
    g.computeBoundingSphere()
    if (kind==='stone far' || kind==='hedge far' || name==='paint' || name==='plain' || name==='pane' || name==='tint' || name==='lee' || name in own&&!plantsOrch.has(name)&&far!=='near') hard.push(g)
    const mesh=new T.Mesh(g,ours?street:made[name]??=ownKind(name))
    Object.assign(mesh,{name:`Place ${set} ${kind}`,matrixAutoUpdate:false,receiveShadow:true,castShadow:!ours&&name!=='pane'&&name!=='tint'&&name!=='aqua'&&name!=='hglass'&&name!=='orchvine'||name==='plain'})
    if (name==='pane'||name==='tint'||name==='aqua'||name==='hglass') mesh.renderOrder=4
    scene.add(mesh)
    steps.push([mesh,swap?far==='near'?-1:0:ours||name==='pane'||name==='paint'||name==='frit'||name==='veil'||name==='lee'||name==='tint'||own[name]?0:far?1:-1])
  }
  carry?.(solid(hard))
  const lawn=grown&&await createPlaces(scene,base)
  return at=>{
    if (lawn) lawn(at)
    const d=Math.hypot(at.x-middle[0],at.y-middle[1],at.z-middle[2])
    for (const [mesh,step] of steps) mesh.visible=d<(step||wide>700?wide:420)&&(!step||(step>0)===d>(swap||55))
  }
}
