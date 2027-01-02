// The shell of the Horticulture greenhouse after Google Earth (Jul 2025) and street view (Sep 2018), local trial: ten low bays, glass,
// ventilators, white cloth under the roof, the railing. Shapes from hort/hort.bin (made by make.py); what grows inside is as before.
import * as T from 'three/webgpu'
import { attribute, cameraPosition, cameraViewMatrix, float, mix, normalWorld, positionView, positionWorld, smoothstep, step, vec2, vec3, vec4 } from 'three/tsl'

const base='./hort/'
export const hortOn=new URLSearchParams(location.search).get('hort')!=='0'
const hash=v=>{const a=v.xyx.mul(vec3(.1031,.1030,.0973)).fract(), b=a.add(a.dot(a.yzx.add(33.33)));return b.x.add(b.y).mul(b.z).fract()}
const soft=p=>{const i=p.floor(), f=p.fract(), s=f.mul(f).mul(f.mul(-2).add(3))
  return mix(mix(hash(i),hash(i.add(vec2(1,0))),s.x),mix(hash(i.add(vec2(0,1))),hash(i.add(vec2(1,1))),s.x),s.y)}
// Along the house and across or up it, in metres from its middle.
const place=()=>{const p=positionWorld.sub(vec3(72.49,85,606)), u=p.x.mul(.88295).sub(p.z.mul(.46947)), v=p.x.mul(-.46947).sub(p.z.mul(.88295));return {u,v,y:p.y}}
function bars() {
  const m=new T.MeshStandardNodeMaterial(), tone=attribute('tone','vec4'), {u,v,y}=place(), stone=step(.9,tone.a), d=smoothstep(8,40,positionView.length()).oneMinus()
  const dirt=soft(vec2(u.add(v),y).mul(vec2(3.1,1.7))).mul(.6).add(soft(vec2(u.sub(v),y).mul(13)).mul(.4)).sub(.5)
  m.colorNode=tone.rgb.pow(2.2).mul(dirt.mul(mix(float(.22),float(.55),stone)).mul(d.mul(.6).add(.4)).add(1))
  m.metalnessNode=stone.oneMinus().mul(.55)
  m.roughnessNode=tone.a
  return m
}
function glass() {
  const m=new T.MeshStandardNodeMaterial({transparent:true,side:T.DoubleSide,depthWrite:false,metalness:1}), tone=attribute('tone','vec4'), {u,v,y}=place()
  const look=positionWorld.sub(cameraPosition).normalize(), facing=look.dot(normalWorld).abs(), flat=normalWorld.y.abs()
  // Rain leaves runs down the slope; the old panes are duller than the new ones.
  const across=mix(u.add(v),u,smoothstep(.5,.8,flat)), down=mix(y,v,smoothstep(.5,.8,flat))
  const runs=soft(vec2(across.mul(7),down.mul(.9))).mul(.6).add(soft(vec2(across.mul(1.7),down.mul(1.3)).add(9)).mul(.4)), old=tone.r
  const dust=runs.mul(.13).add(.02).mul(old.mul(.9).add(.45)), sky=facing.oneMinus().pow(5).mul(.92).add(.08)
  const all=sky.add(dust).min(1)
  m.opacityNode=all
  // What the glass throws back mirrors, what lies on it does not: share by weight.
  m.colorNode=mix(vec3(.93,.96,.96),vec3(.62,.63,.58),dust.div(all))
  m.metalnessNode=sky.div(all)
  m.roughnessNode=dust.mul(1.4).add(.05)
  return m
}
function cloth() {
  const m=new T.MeshStandardNodeMaterial({side:T.DoubleSide,metalness:0,roughness:.95}), c=attribute('tone','vec4').rgb.pow(2.2), {u,v}=place()
  const stain=soft(vec2(u,v).mul(.9)).mul(.6).add(soft(vec2(u,v).mul(4.3)).mul(.4))
  m.colorNode=c.mul(stain.mul(.16).add(.86))
  // Seen from below it is lit through.
  m.normalNode=cameraViewMatrix.mul(vec4(normalWorld.mul(normalWorld.y.sign()),0)).xyz.normalize()
  return m
}

export async function createHort(scene) {
  if (!hortOn) return
  const [rows,packed]=await Promise.all([fetch(base+'hort.json').then(r=>r.json()),fetch(base+'hort.bin')])
  const raw=await new Response(packed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), made={frame:bars(),glass:glass(),cloth:cloth()}, steps=[]
  for (const m of Object.values(made)) m.userData.campusLight=true
  for (const {kind,n,i,at} of rows) {
    const g=new T.BufferGeometry(), up=at+12*n, ink=up+Math.ceil(3*n/4)*4, [name,far]=kind.split(' ')
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3))
    g.setAttribute('normal',new T.BufferAttribute(new Int8Array(raw,up,3*n),3,true))
    g.setAttribute('tone',new T.BufferAttribute(new Uint8Array(raw,ink,4*n),4,true))
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,ink+4*n,i),1))
    g.computeBoundingSphere()
    const mesh=new T.Mesh(g,made[name])
    Object.assign(mesh,{name:'Greenhouse '+kind,matrixAutoUpdate:false,receiveShadow:name!=='glass',castShadow:name!=='glass'})
    if (name==='glass') mesh.renderOrder=4
    scene.add(mesh)
    steps.push([mesh,name==='frame'?(far?1:-1):0])
  }
  return at=>{
    const d=Math.hypot(at.x-72.5,at.y-88,at.z-606)
    for (const [mesh,step] of steps) mesh.visible=d<1100&&(!step||(step>0)===d>190)
  }
}
