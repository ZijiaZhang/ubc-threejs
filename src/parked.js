// Parked cars on the roofs of the four parkades, with the bays, arrows, ramps and lamps that were missing there. Shapes come from
// parked/parked.bin (made by make.py, our own work); nothing of it is a photograph. ?parked=0: without.
// The vehicles themselves, here, in the lots and at the streets, are in parked/fleet.bin (fix/parked/fleet.py, of no make): near with
// seats behind clear panes, and two lighter forms; one form gives way to the next by a pattern of dots in half a second.
import * as T from 'three/webgpu'
import { darkness } from './street-light.js'
import {attribute,cameraPosition,float,frontFacing,interleavedGradientNoise,uniform,mix,normalWorld,positionGeometry,positionView,positionWorld,screenCoordinate,select,smoothstep,step,vec2,vec3} from 'three/tsl'

const base='./parked/'
export const parkedOn=new URLSearchParams(location.search).get('parked')!=='0'
// The user wants no cars for now (1 January 2027): ?cars=1 brings them back. Bays, arrows, ramps and lamps stay.
export const carsOn=new URLSearchParams(location.search).get('cars')==='1'
const hash=v=>v.dot(vec2(127.1,311.7)).sin().mul(43758.5453).fract()
const soft=at=>{const i=at.floor(), f=at.fract(), s=f.mul(f).mul(f.mul(-2).add(3))
  return mix(mix(hash(i),hash(i.add(vec2(1,0))),s.x),mix(hash(i.add(vec2(0,1))),hash(i.add(vec2(1,1))),s.x),s.y)}
const fade=(near,far)=>smoothstep(near,far,positionView.length()).oneMinus()
// To here reach the near and the middle form; beyond 900 m there is nothing to see of them.
const hand=matchMedia('(pointer:coarse)').matches, NEAR=hand ? 11 : 20, MIDDLE=hand ? 48 : 95, END=900, INSIDE=hand ? 80 : 170, CHANGE=450

function solid(kind) {
  const m=new T.MeshStandardNodeMaterial({metalness:0,roughness:kind==='metal'?.5:.88}), c=attribute('tone','vec4').rgb.pow(2.2), p=positionWorld, flat=p.xz
  const up=smoothstep(.4,.8,normalWorld.y.abs()), side=vec2(p.x.add(p.z).mul(.7),p.y), wide=mix(soft(side.mul(vec2(.9,.35))),soft(flat.mul(.35)).mul(.6).add(soft(flat.mul(1.3)).mul(.4)),up)
  // Two grids turned against each other: one alone shows its squares.
  const turned=q=>vec2(q.x.mul(.8).sub(q.y.mul(.6)),q.x.mul(.6).add(q.y.mul(.8))), grain=q=>soft(q.mul(41)).add(soft(turned(q).mul(67))).mul(.5)
  const fine=mix(grain(side),grain(flat),up).sub(.5).mul(fade(3,14)).mul(.20)
  m.colorNode=kind==='paint' ? c.mul(soft(flat.mul(8)).mul(.34).add(soft(flat.mul(27)).mul(.26)).add(.56)) : kind==='metal' ? c : c.mul(wide.mul(.30).add(.84)).mul(fine.add(1))
  if (kind==='paint') Object.assign(m,{polygonOffset:true,polygonOffsetFactor:-4,polygonOffsetUnits:-4})
  return m
}
// The inside of the parkades (parked/inside.bin by inside.py): each corner knows how much sky and sunlit ground it sees through the
// openings (bakedLight) and how much its lamps give (within.y); within.x is how far in it lies, where no sun comes any more.
const lamps=uniform(0), shade=m=>{m.receivedShadowNode=shadow=>shadow.mul(attribute('within','vec4').x.oneMinus());m.userData.campusLight=m.userData.vertexLight=m.userData.sealed=true;return m}
function inner() {
  const m=solid('concrete'), p=positionWorld.xz, ground=step(.5,normalWorld.y), tone=attribute('tone','vec4').rgb.pow(2.2)
  // Oil where the engines stand, tyre dust along the lanes, rain marks on the ceiling.
  const oil=smoothstep(.66,.86,soft(p.mul(.9)).mul(.6).add(soft(p.mul(2.7)).mul(.4))).mul(ground).mul(.42), wet=smoothstep(.62,.8,soft(p.mul(.33))).mul(ground.oneMinus()).mul(.16)
  m.colorNode=m.colorNode.mul(oil.add(wet).oneMinus())
  m.emissiveNode=tone.mul(vec3(1,.94,.84)).mul(attribute('within','vec4').y.mul(1.5)).mul(lamps)
  return shade(m)
}
function tube() {
  const m=new T.MeshBasicNodeMaterial();m.colorNode=vec3(1,.97,.90).mul(lamps.mul(9).add(.42));return m
}
function screen() {
  const m=new T.MeshStandardNodeMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,metalness:0,roughness:.6}), p=positionWorld, along=p.x.mul(.47).add(p.z.mul(.88))
  // Dark expanded metal: its holes near, an even veil from afar.
  const a=vec2(along.add(p.y),along.sub(p.y)).mul(9).fract().sub(.5).abs(), hole=smoothstep(.34,.40,a.x.max(a.y))
  m.colorNode=vec3(.045,.047,.05);m.opacityNode=mix(float(.50),hole.mul(.9),fade(6,20));m.userData.campusLight=true
  return m
}
// hue.w says which dots of an instance are there: 2 all, 0..1 those of a form that comes, -3..-2 those of one that goes.
const dots=()=>{const w=attribute('hue','vec4').w, noise=interleavedGradientNoise(screenCoordinate.xy);return select(w.greaterThan(0),noise.lessThan(w),noise.greaterThanEqual(w.add(3)))}
function enamel(inside) {
  const m=new T.MeshStandardNodeMaterial({side:T.DoubleSide,shadowSide:T.BackSide}), tone=attribute('tone','vec4'), kind=tone.a.mul(255).round(), is=k=>step(k-.5,kind).mul(step(kind,k+.5)), hue=attribute('hue','vec4').rgb
  // Dust lies on what faces up and along the sills.
  const low=positionGeometry.y, dust=smoothstep(.55,1,normalWorld.y).mul(.02).add(smoothstep(.62,.22,low).mul(.10))
  const coat=mix(tone.rgb.div(200/255).mul(hue).pow(2.2),vec3(.20,.18,.155),dust)
  const front=mix(mix(tone.rgb.pow(2.2),vec3(.125,.135,.14),is(1)),coat,is(0))
  // Through a pane one sees the sheet from within: its lining.
  m.colorNode=select(frontFacing,front,vec3(.030,.030,.032))
  m.roughnessNode=select(frontFacing,is(0).mul(.22).add(is(1).mul(.07)).add(is(2).mul(.85)).add(is(3).mul(.25)).add(dust.mul(is(0))),.9)
  // Panes mirror on both faces, and the lacquer over the paint mirrors too.
  m.metalnessNode=select(frontFacing,is(1),0)
  m.maskNode=dots()
  if (inside) { m.emissiveNode=m.colorNode.mul(attribute('within','vec4').y.mul(1.5)).mul(lamps);shade(m) }
  return m
}
// Clear panes of the near form: a little green, darker where the tone says so, and the sky in them.
function glazing() {
  const m=new T.MeshStandardNodeMaterial({transparent:true,depthWrite:false,roughness:.05}), tone=attribute('tone','vec4')
  const facing=positionWorld.sub(cameraPosition).normalize().dot(normalWorld).abs(), sky=facing.oneMinus().pow(5).mul(.9).add(.075), body=tone.a
  m.colorNode=vec3(.9,.95,.94).mul(sky).add(tone.rgb.pow(2.2).mul(body).mul(.35)).div(sky.add(body))
  m.metalnessNode=sky.div(sky.add(body.mul(.15)))
  m.opacityNode=sky.add(body).min(1)
  m.maskNode=dots()
  m.userData.campusLight=true
  return m
}

async function insides(scene) {
  const plan=await (await fetch(base+'inside.json')).json(), raw=await new Response((await fetch(base+'inside.bin')).body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), made={inner:inner(),paint:null,tube:tube(),screen:screen()}, still=[]
  made.paint=shade(solid('paint'));made.paint.emissiveNode=made.paint.colorNode.mul(attribute('within','vec4').y.mul(1.5)).mul(lamps)
  for (const {code,name,n,i,at:start} of plan.shapes) {
    const g=new T.BufferGeometry();let at=start
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('normal',new T.InterleavedBufferAttribute(new T.InterleavedBuffer(new Int8Array(raw,at,4*n),4),3,0,true));at+=4*n
    for (const key of ['tone','bakedLight','within']) { if (name!=='screen' || key==='tone') g.setAttribute(key,new T.BufferAttribute(new Uint8Array(raw,at,4*n),4,true));at+=4*n }
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,at,i),1));g.computeBoundingSphere()
    const mesh=new T.Mesh(g,made[name])
    Object.assign(mesh,{name:`Parkade inside ${code} ${name}`,matrixAutoUpdate:false,receiveShadow:name!=='tube',castShadow:name==='inner'})
    if (name==='paint') mesh.userData.reach=120
    if (name==='tube') mesh.userData.reach=500
    if (name==='screen') mesh.renderOrder=3
    scene.add(mesh);still.push(mesh)
  }
  return {raw,cars:plan.cars,still}
}

// The bodies stop a walker, as one more tile of the streets (props.js).
function solid_(g,cars) {
  const list=g.index.array, from=g.attributes.position.array, p=new Float32Array(3*list.length*cars.length), box=new T.Box3(), v=new T.Vector3(), m=new T.Matrix4();let at=0
  for (const c of cars) { m.fromArray(c.m);for (const i of list) { v.fromArray(from,3*i).applyMatrix4(m);box.expandByPoint(v);v.toArray(p,at);at+=3 } }
  return {tier:0,left:box.min.x,right:box.max.x,top:box.min.z,bottom:box.max.z,collision:{p,tags:new Uint8Array(p.length/9)}}
}

export async function createParked(scene,carry) {
  if (!parkedOn) return
  const [plan,packed,park,parts]=await Promise.all([fetch(base+'parked.json').then(r=>r.json()),fetch(base+'parked.bin'),fetch(base+'fleet.json').then(r=>r.json()),fetch(base+'fleet.bin').then(r=>new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())])
  const raw=await new Response(packed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), still=[]
  const shape=({n,i,at:start})=>{
    const g=new T.BufferGeometry();let at=start
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('normal',new T.BufferAttribute(new Float32Array(raw,at,3*n),3));at+=12*n
    g.setAttribute('tone',new T.BufferAttribute(new Uint8Array(raw,at,4*n),4,true));at+=4*n
    g.setIndex(new T.BufferAttribute(new Uint32Array(raw,at,i),1))
    return g
  }
  for (const row of plan.shapes) {
    const g=shape(row), mesh=new T.Mesh(g,solid(row.name))
    mesh.material.userData.campusLight=true
    g.computeBoundingSphere()
    Object.assign(mesh,{name:'Parkade '+row.name,matrixAutoUpdate:false,receiveShadow:true,castShadow:row.name!=='paint'})
    scene.add(mesh);still.push(mesh)
  }
  // forms[kind][step]: body and, near, pane
  const names=[...new Set(park.models.map(m=>m.name))], forms=names.map(()=>[{},{},{}])
  for (const {name,step,part,n,i,at} of park.models) {
    const g=new T.BufferGeometry(), up=at+6*n, ink=up+3*n, from=ink+4*n+(ink+4*n)%2
    g.setAttribute('position',new T.BufferAttribute(Float32Array.from(new Int16Array(parts,at,3*n),v=>v/park.unit),3))
    g.setAttribute('normal',new T.BufferAttribute(Float32Array.from(new Int8Array(parts,up,3*n),v=>v/127),3))
    g.setAttribute('tone',new T.BufferAttribute(new Uint8Array(parts.slice(ink,ink+4*n)),4,true))
    g.setIndex(new T.BufferAttribute(new Uint16Array(parts,from,i),1))
    forms[names.indexOf(name)][step][part]=g
  }
  const copy=g=>{const c=new T.BufferGeometry();for (const k of ['position','normal','tone']) c.setAttribute(k,g.attributes[k]);c.setIndex(g.index);return c}
  const matrix=new T.Matrix4(), a=new T.Vector3(), up=new T.Vector3(), side=new T.Vector3(), size=new T.Vector3()
  const stand=(r,kind,scale)=>{a.set(r[3],r[4],r[5]);up.set(r[6],r[7],r[8]);side.crossVectors(a,up)
    return {x:r[0],y:r[1],z:r[2],kind,hue:[r[10]/255,r[11]/255,r[12]/255,2],level:null,was:null,since:0,m:new Float32Array(matrix.makeBasis(a,up,side).scale(size.fromArray(scale ?? [1,1,1])).setPosition(r[0],r[1],r[2]).elements)}}
  // Rows of place, two directions, kind, colour; inside also the light of the spot and how far in it is.
  const rowsOf=(raw_,{n,wide,at:from},inside)=>{
    const rows=new Float32Array(raw_,from,n*wide)
    return Array.from({length:n},(_,i)=>{const r=rows.subarray(i*wide,(i+1)*wide), c=stand(r,r[9])
      return inside ? Object.assign(c,{light:[...r.subarray(13,17)].map(k=>Math.round(k*255)),within:[Math.round(r[17]*255),Math.round(r[18]*255),0,0]}) : c})
  }
  const fleetOf=(cars,coat,glass,end,inside)=>{
    const kinds=forms.map((steps,kind)=>steps.map((form,step)=>{
      const most=cars.filter(c=>c.kind===kind).length
      if (!most || inside && !step) return
      const g=copy(form.body), mesh=new T.InstancedMesh(g,coat,most), each=[[new T.InstancedBufferAttribute(new Float32Array(4*most),4),'hue']], meshes=[mesh]
      if (inside) for (const name of ['light','within']) each.push([new T.InstancedBufferAttribute(new Uint8Array(4*most),4,true),name])
      for (const [buffer,name] of each) g.setAttribute(name==='light' ? 'bakedLight' : name,buffer)
      if (form.pane && glass) { const p=copy(form.pane), pane=new T.InstancedMesh(p,glass,most);p.setAttribute('hue',each[0][0]);pane.instanceMatrix=mesh.instanceMatrix;pane.renderOrder=4;meshes.push(pane) }
      for (const o of meshes) { Object.assign(o,{name:`Parked ${inside ? 'inside ' : ''}${names[kind]} ${step}${o===mesh ? '' : ' panes'}`,matrixAutoUpdate:false,receiveShadow:true,castShadow:!inside && step<2 && o===mesh,count:0,visible:false,frustumCulled:false});scene.add(o) }
      return {mesh,meshes,each}
    }))
    const all=kinds.flat().filter(Boolean)
    let busy=false
    const move=(at,now)=>{
      for (const k of all) k.count=0
      busy=false
      const add=(c,level,dots)=>{
        const form=kinds[c.kind][level], {mesh,each}=form, i=form.count++
        mesh.instanceMatrix.array.set(c.m,16*i);c.hue[3]=dots
        for (const [buffer,name] of each) buffer.array.set(c[name],buffer.itemSize*i)
      }
      for (const c of cars) {
        const far=Math.hypot(at.x-c.x,at.y-c.y,at.z-c.z), gone=c.was==null || far>end ? 1 : (now-c.since)/CHANGE
        if (gone>=1) c.was=null
        if (far>end) { c.level=null;continue }
        const wanted=far<NEAR && !inside ? 0 : far<(inside ? MIDDLE/2 : MIDDLE) ? 1 : 2
        // A new form comes only when the last change is over.
        if (c.level==null) c.level=wanted
        else if (wanted!==c.level && c.was==null) { c.was=c.level;c.level=wanted;c.since=now }
        if (c.was==null) add(c,c.level,2)
        else { const share=Math.min(.999,Math.max(.001,(now-c.since)/CHANGE));busy=true;add(c,c.level,share);add(c,c.was,share-3) }
      }
      for (const {count,meshes,mesh,each} of all) { for (const o of meshes) { o.count=count;o.visible=count>0 };if (count) for (const buffer of [mesh.instanceMatrix,...each.map(e=>e[0])]) buffer.needsUpdate=true }
    }
    move.busy=()=>busy
    return move
  }
  const coat=enamel(), rack=names.indexOf('rack');coat.userData.campusLight=true
  const street=park.street.filter(r=>carsOn || names[r[9]]==='phone').flatMap(r=>{const scale=r.slice(13,16), c=stand(r,r[9],scale);return r[16] ? [c,stand(r,rack,scale)] : [c]})
  for (const c of street) carry?.(solid_(forms[c.kind][2].body,[c]))
  const moves=[fleetOf([...(carsOn ? rowsOf(raw,plan.cars) : []),...street],coat,glazing(),END)], rooms=await insides(scene).catch(e=>console.warn('parkade inside',e.message))
  if (rooms) { still.push(...rooms.still);if (carsOn) moves.push(fleetOf(rowsOf(rooms.raw,rooms.cars,true),enamel(true),null,INSIDE,true)) }
  let last=null
  return at=>{
    lamps.value=darkness.value ? .42 : .035
    const now=performance.now()
    if (last && Math.hypot(at.x-last.x,at.y-last.y,at.z-last.z)<1.5) { for (const move of moves) if (move.busy()) move(at,now);return }
    last={x:at.x,y:at.y,z:at.z}
    for (const move of moves) move(at,now)
    for (const mesh of still) { const {center:c,radius}=mesh.geometry.boundingSphere;mesh.visible=Math.hypot(at.x-c.x,at.y-c.y,at.z-c.z)-radius<(mesh.userData.reach ?? (mesh.name.endsWith('paint') ? 400 : 1200)) }
  }
}
