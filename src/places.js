// Four places finished after street view, local trial: the pool of the Museum of Anthropology, the rose garden and the flagpole
// plaza, the canal of University Boulevard. Shapes come from places/places.bin (made by make.py), nothing of it is a
// photograph. Water plants are clumps drawn as instances in blocks of a few dozen metres.
import * as T from 'three/webgpu'
import {
  attribute, cameraPosition, cameraViewMatrix, faceDirection, float, instancedBufferAttribute, interleavedGradientNoise, mix, normalView, normalWorld, positionGeometry,
  positionLocal, positionView, positionViewDirection, positionWorld, reflector, screenCoordinate, smoothstep, texture, time, transformNormalToView, varying, vec2, vec3, vec4, diffuseColor } from 'three/tsl'
import { LeafLight } from './gpu-plants.js'
import { gpuLeaf } from './gpu-outer-leaf.js'
import { lean } from './lean.js'
import { mobile } from './device.js'
import { strong } from './power.js'
import { air, windAt } from './wind.js'

const base='./places/'
export const placesOn=new URLSearchParams(location.search).get('places')!=='0'
const noise=interleavedGradientNoise(screenCoordinate.xy)
async function picture(name,color) {
  const image=await createImageBitmap(await (await fetch(base+name)).blob(),{colorSpaceConversion:'none',premultiplyAlpha:'none'}), t=new T.Texture(image)
  if (color) t.colorSpace=T.SRGBColorSpace
  t.wrapS=t.wrapT=T.RepeatWrapping
  t.generateMipmaps=true
  t.minFilter=T.LinearMipmapLinearFilter
  t.anisotropy=mobile?4:8
  t.needsUpdate=true
  return t
}
const soft=at=>{const i=at.floor(), f=at.fract(), s=f.mul(f).mul(f.mul(-2).add(3)), h=v=>v.dot(vec2(127.1,311.7)).sin().mul(43758.5453).fract()
  return mix(mix(h(i),h(i.add(vec2(1,0))),s.x),mix(h(i.add(vec2(0,1))),h(i.add(vec2(1,1))),s.x),s.y)}

// Carved wood, letters, stone: the colour and the roughness of every corner, and a little of the grain between them.
function painted() {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), c=attribute('tone','vec4'), P=positionWorld
  const along=soft(vec2(P.x.add(P.z).mul(34),P.y.mul(2.3))).mul(.6).add(soft(vec2(P.x.sub(P.z).mul(90),P.y.mul(5))).mul(.4)), near=smoothstep(8,26,positionView.length()).oneMinus()
  m.colorNode=c.rgb.pow(2.2).mul(along.sub(.5).mul(near.mul(.34).add(.08)).add(1))
  m.roughnessNode=c.a
  return m
}
// Rounded stones of a stream, seen from above: one picture, its second copy turned and larger so that it does not repeat.
function stones([color,bump]) {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), q=positionWorld.xz, w=attribute('tone','vec4')
  const a=texture(color,q.div(1.9)), b=texture(color,vec2(q.y,q.x.negate()).div(7.1)), n=texture(bump,q.div(1.9)).xyz
  m.colorNode=a.rgb.mul(b.rgb.div(vec3(.16,.145,.125)).clamp(.6,1.5)).mul(w.rgb.mul(2))
  m.normalNode=transformNormalToView(attribute('normal','vec3').add(vec3(n.x.sub(.5),0,n.y.sub(.5)).mul(2.2)).normalize())
  m.roughnessNode=float(.82)
  // The stones at the rim lie singly: the high ones stay longest.
  m.maskNode=n.z.mul(.75).add(noise.mul(.2)).lessThan(w.a.mul(1.25))
  m.polygonOffset=true
  m.polygonOffsetFactor=m.polygonOffsetUnits=-2
  return m
}
// The square of the plaza, laid along the grid of the campus from the middle of the round lawn.
function paving([color,bump]) {
  const m=new T.MeshStandardNodeMaterial({metalness:0}), q=positionWorld.xz.sub(vec2(-171.1,-227.93)), uv=vec2(q.dot(vec2(.881,-.473)),q.dot(vec2(-.473,-.881))).add(.26).div(3.1)
  const n=texture(bump,uv).xyz, far=smoothstep(10,45,positionView.length()), x=n.x.sub(.5), y=n.y.sub(.5)
  const worn=soft(q.mul(.23)).mul(.6).add(soft(q.mul(1.1)).mul(.4)), stain=smoothstep(.62,.86,soft(q.mul(.61).add(40))).mul(.10)
  m.colorNode=texture(color,uv).rgb.mul(worn.mul(.26).add(.86)).mul(stain.oneMinus())
  m.normalNode=transformNormalToView(vec3(x.mul(.881).sub(y.mul(.473)),0,x.mul(-.473).sub(y.mul(.881))).mul(far.oneMinus().mul(1.3)).add(vec3(0,1,0)).normalize())
  m.roughnessNode=float(.86)
  m.polygonOffset=true
  m.polygonOffsetFactor=m.polygonOffsetUnits=-2
  return m
}
// A mown lawn under the blades, and beyond them.
// The baked light of the lawns around is not in these pieces, so their shade gets its sky here.
class TurfLight extends T.PhongLightingModel {
  constructor() { super(false) }
  indirect(builder) {
    const {irradiance,ambientOcclusion,reflectedLight}=builder.context
    reflectedLight.indirectDiffuse.addAssign(diffuseColor.rgb.mul(irradiance).mul(ambientOcclusion).mul(3.2/Math.PI))
  }
}
function turf() {
  const m=new T.MeshLambertNodeMaterial(), q=positionWorld.xz, fine=smoothstep(6,30,positionView.length()).oneMinus()
  const wide=soft(q.mul(.37)).mul(.55).add(soft(q.mul(1.7)).mul(.45)), close=soft(q.mul(31)).mul(.5).add(soft(q.mul(83)).mul(.5))
  m.colorNode=mix(vec3(.060,.098,.022),vec3(.125,.150,.045),wide).mul(close.sub(.5).mul(fine).mul(.9).add(1)).mul(attribute('tone','vec4').rgb.mul(1.9922))
  m.polygonOffset=true
  m.polygonOffsetFactor=m.polygonOffsetUnits=-2
  m.setupLightingModel=()=>new TurfLight()
  return m
}
// Clipped box: the skin of the hedges of the beds (bed-hedges.js), a brighter green. tone: height as a share, tone, how yellow.
function clipped() {
  const m=new T.MeshLambertNodeMaterial(), own=varying(attribute('tone','vec4')), away=positionWorld.sub(cameraPosition).length()
  const base=vec3(.068,.115,.032).mul(own.y.mul(.7).add(.65)).mul(vec3(1.5,1.18,.85).sub(1).mul(own.z).add(1))
  const skin=gpuLeaf({mask:float(1),base,n:normalWorld,P:positionWorld,distance:away})
  m.colorNode=skin.color.mul(smoothstep(-.05,.45,own.x).mul(.5).add(.5))
  m.normalNode=cameraViewMatrix.mul(vec4(normalWorld.add(skin.bump).normalize(),0)).xyz.normalize()
  const open=smoothstep(0,.8,own.x)
  m.setupLightingModel=()=>new LeafLight(vec3(open.mul(.75).add(.45)),float(.45),null,float(.05),{open:open.mul(.2).add(.8),glow:float(.12),skin:.018})
  return m
}
// One mirror for the basins of a place. It lies at the height of the basin at hand; the steps between them are smaller than what they show.
function waters(scene,rows,meshes,[color,bump]) {
  const levels=rows.map(r=>r.level), true_=strong&&!mobile
  const mirror=true_&&reflector({resolutionScale:.6,generateMipmaps:false,bounces:false})
  if (mirror) {
    mirror.target.rotateX(-Math.PI/2)
    const own=mirror.reflector, draws=own.updateBefore
    own.updateBefore=function(frame) {return lean(scene,()=>draws.call(this,frame))}
    mirror.target.position.y=levels[0]
    scene.add(mirror.target)
  }
  const q=positionWorld.xz, d=positionView.length(), calm=float(1).div(d.mul(.05).add(1)), deep=attribute('tone','vec4')
  const wave=(s,a,b,v)=>q.dot(vec2(a,b)).mul(s).add(time.mul(v)).sin()
  const slope=vec2(wave(3.1,.8,.6,.9).add(wave(5.3,-.5,.86,1.3).mul(.6)).add(wave(9.7,.2,-.98,1.9).mul(.35)),
    wave(2.7,-.7,.7,.8).add(wave(6.1,.9,.42,1.2).mul(.6)).add(wave(11.3,-.8,.6,2.2).mul(.3))).mul(.0036).mul(calm)
  const facing=positionViewDirection.dot(cameraViewMatrix.mul(vec4(slope.x.mul(3),1,slope.y.mul(3),0)).xyz.normalize()).saturate()
  const fresnel=facing.oneMinus().pow(5).mul(.98).add(.02)
  // deep.a: how far down the stones can be seen, in metres; 0 is black water.
  const look=positionWorld.sub(cameraPosition).normalize(), down=q.add(look.xz.div(look.y.negate().max(.18)).mul(deep.a.mul(.75))).add(slope.mul(6))
  const bed=texture(color,down.div(1.9)).rgb.mul(texture(color,vec2(down.y,down.x.negate()).div(7.1)).rgb.div(vec3(.16,.145,.125)).clamp(.6,1.5))
  const body=mix(deep.rgb.pow(2.2),bed.mul(vec3(.80,.62,.36)),smoothstep(.02,.12,deep.a))
  const real=new T.MeshLambertNodeMaterial(), plain=new T.MeshStandardNodeMaterial({metalness:0,roughness:.1})
  plain.colorNode=vec4(body.mul(.9),1)
  if (mirror) {
    mirror.uvNode=mirror.uvNode.add(slope)
    real.colorNode=vec4(body.mul(fresnel.oneMinus()),1)
    real.emissiveNode=mirror.rgb.mul(fresnel.mul(.95).add(.012))
  }
  const c=rows[0].mid
  for (const mesh of meshes) { mesh.material=mirror?real:plain;mesh.receiveShadow=true;mesh.renderOrder=3 }
  return at=>{
    if (!mirror) return
    const near=Math.hypot(at.x-c[0],at.z-c[1])<rows[0].reach
    let best=0
    rows.forEach((r,i)=>{if (Math.hypot(at.x-r.mid[0],at.z-r.mid[1])<Math.hypot(at.x-rows[best].mid[0],at.z-rows[best].mid[1])) best=i})
    mirror.target.position.y=levels[best]
    mirror.target.updateMatrixWorld()
    for (const mesh of meshes) mesh.material=near?real:plain
  }
}
// Blades of sedge, rush and cattail, pads of water lilies. own: height as a share, tone, how dry; spot: x y z turn, form: wide high tone dry.
function blades(sky=1) {
  const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide}), ink=attribute('tone','vec4'), spot=attribute('spot','vec4'), form=attribute('form','vec4')
  const c=spot.w.cos(), s=spot.w.sin(), p=positionGeometry, up=ink.a
  const here=windAt(spot.xz), sway=air.z.mul(1.1).add(spot.x.mul(.9)).add(spot.z.mul(.7)).sin().mul(.022).add(air.z.mul(2.7).add(spot.x.mul(3.1)).add(p.x.mul(5)).sin().mul(.008)).add(smoothstep(1,3,air.x).mul(.022)).mul(here.z.mul(air.x.min(4))).mul(up.mul(up)).mul(form.y)
  m.positionNode=vec3(p.x.mul(c).add(p.z.mul(s)).mul(form.x).add(sway),p.y.mul(form.y),p.z.mul(c).sub(p.x.mul(s)).mul(form.x).add(sway.mul(.6))).add(spot.xyz)
  const tone=varying(mix(ink.rgb.pow(2.2),vec3(.30,.24,.10),form.w.mul(up).mul(.8)).mul(form.z).mul(smoothstep(0,.55,up).mul(.72).add(.28)))
  m.colorNode=tone
  const n=attribute('normal','vec3'), turned=vec3(n.x.mul(c).add(n.z.mul(s)),n.y,n.z.mul(c).sub(n.x.mul(s)))
  m.normalNode=cameraViewMatrix.mul(vec4(varying(turned.add(vec3(0,.55,0))),0)).xyz.normalize()
  const open=varying(smoothstep(0,.7,up))
  m.setupLightingModel=()=>new LeafLight(vec3(open.mul(.7).add(.45)).mul(sky),float(.3),null,float(.06),{open:open.mul(.3).add(.7),glow:float(.2),skin:.02})
  return m
}

let drawn=null
// own: a folder with lists of its own, drawn with the same materials.
export async function createPlaces(scene,own) {
  if (!placesOn) return
  const [list,packed,...maps]=await Promise.all([fetch((own??base)+'places.json').then(r=>r.json()),fetch((own??base)+'places.bin'),picture('cobble.webp',true),picture('cobble-n.webp',false),picture('paver.webp',true),picture('paver-n.webp',false)])
  const raw=await new Response(packed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  const shape=({n,i,at})=>{
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('normal',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('tone',new T.BufferAttribute(new Uint8Array(raw,at,4*n),4,true));at+=4*n
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,at,i),1))
    return g
  }
  const made=drawn??={painted:painted(),stones:stones(maps),paving:paving(maps.slice(2)),turf:turf(),hedge:clipped(),inlay:painted()}, basins={}, steps=[], far=[]
  Object.assign(made.inlay,{polygonOffset:true,polygonOffsetFactor:-5,polygonOffsetUnits:-5})
  for (const row of list.meshes) {
    const g=shape(row), mesh=new T.Mesh(g,made[row.kind]??made.painted)
    g.computeBoundingSphere()
    mesh.name='Places '+row.name
    mesh.matrixAutoUpdate=false
    if (row.kind==='water') { (basins[row.place]??=[[],[]])[0].push(row);basins[row.place][1].push(mesh) }
    else { mesh.castShadow=row.kind==='painted'||row.kind==='hedge';mesh.receiveShadow=true }
    far.push([mesh,g.boundingSphere,row.far??400])
    scene.add(mesh)
  }
  for (const [rows,meshes] of Object.values(basins)) steps.push(waters(scene,rows,meshes,maps))
  const leaf=made.leaf??=blades(), lawn=made.lawn??=blades(2.4)
  for (const block of list.plants) {
    const near=shape(list.clumps[block.kind]), n=mobile?Math.ceil(block.n*.6):block.n
    const g=new T.InstancedBufferGeometry()
    for (const k of ['position','normal','tone']) g.setAttribute(k,near.attributes[k])
    g.setIndex(near.index)
    const numbers=new Float32Array(raw,block.at,8*block.n), both=new T.InstancedInterleavedBuffer(numbers,8)
    g.setAttribute('spot',new T.InterleavedBufferAttribute(both,4,0))
    g.setAttribute('form',new T.InterleavedBufferAttribute(both,4,4))
    g.instanceCount=n
    g.boundingSphere=new T.Sphere(new T.Vector3(...block.mid),block.r)
    // gpu-hidden.js asks for the box: that of the whole block and not of one clump.
    const wide=new T.Vector3().setScalar(block.r), middle=g.boundingSphere.center
    g.boundingBox=new T.Box3(middle.clone().sub(wide),middle.clone().add(wide))
    const mesh=new T.Mesh(g,block.kind==='turf'?lawn:leaf)
    mesh.name='Places '+block.kind
    mesh.castShadow=mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    scene.add(mesh)
    // Every blade at hand; from forty metres the first third of each clump, which is spread over all of it.
    far.push([mesh,g.boundingSphere,block.far??(mobile?90:220),d=>{const [less,all]=list.clumps[block.kind].steps;g.setDrawRange(0,d<(mobile?14:40)?all:less);mesh.castShadow=d<60&&block.kind!=='turf'}])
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
    for (const step of steps) step(at)
  }
}
