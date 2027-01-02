import { stored } from './dawn.js'
import { spanOf } from './far-view.js'
import * as T from 'three'
import { json, unpack } from './assets.js'
import { restoreMesh } from './room-mesh.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { levels } from './lod.js'
import { registerAtlas } from './atlas-uv.js'
import { lightVersion } from './light-version.js'
import { offer, standIn } from './kinds.js'
import { gate } from './arrival.js'
import { housed } from './film-mode.js'
import { dressMesh, museumMaps, museumSkins, skinPlaces, textured } from './beaty-skins.js'

const root='./beaty/'
const pivot=new T.Vector3(193.6621117,93.106,379.1004846)
const cos=.88294759,sin=.46947156

export const geometry=(record,buffer,units,side)=>roomGeometry(record,restoreMesh(record,buffer,units,side))
export function roomGeometry(record,{pos,normal,tint,grain,place,gain,index,sphere}) {
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(pos,3))
  g.setAttribute('normal',new T.BufferAttribute(normal,3,true))
  g.setAttribute('finish',new T.BufferAttribute(tint,4,true))
  if(grain) g.setAttribute('grain',new T.BufferAttribute(grain,4,true))
  if(place) {
    g.setAttribute('pagePlace',new T.BufferAttribute(place,4,true))
    g.setAttribute('pageGain',new T.BufferAttribute(gain,4,true))
  }
  g.setIndex(new T.BufferAttribute(index,1))
  let start=0
  for(const [slot,[,size]] of record.groups.entries()) {
    g.addGroup(start,size,slot)
    start+=size
  }
  g.boundingSphere=new T.Sphere(new T.Vector3(sphere[0],sphere[1],sphere[2]),sphere[3])
  if(mobile) {
    for(const attribute of [g.index,...Object.values(g.attributes)])
      attribute.onUpload(function(){this.array=null})
  }
  return g
}

// pack_vertex_light.py combines the atlas seam copies in linear light.
// VGI1: magic, vertex and triangle counts, source digest, then three blocks
// of RGBA8 in mesh order. Only one normalized attribute is resident on GPU.
export function vertexLight(g,packet,version=1) {
  const n=g.attributes.position.count, bytes=4*n
  const header=new DataView(packet)
  if(packet.byteLength!==44+3*bytes || header.getUint32(0)!==0x56474930+version ||
     header.getUint32(4,true)!==n || header.getUint32(8,true)*3!==g.index.count)
    throw Error('Lighting does not match the museum mesh')
  const views=[0,1,2].map(i=>new Uint8Array(packet,44+i*bytes,bytes))
  const attr=new T.BufferAttribute(views[0],4,true)
  g.setAttribute('bakedLight',attr)
  return key=>{
    const view=views[key==='night'?2:key==='gold'?1:0]
    if(attr.array===view)return
    attr.array=view
    attr.needsUpdate=true
  }
}

// Two storeys, four strongest local luminaires per square metre. Entries are
// 1-based. Zero addresses a dark light to avoid branches on unoccupied cells.
function lighting(lights) {
  const strength=new Float32Array(96*192*4), ids=new Uint8Array(strength.length)
  const wash=[new T.Vector4(0,0,0,0)], range=[0]
  for(const [x,y,z,energy,radius] of lights) {
    const id=wash.length
    wash.push(new T.Vector4(x,y,z,energy/(4*Math.PI*Math.PI)))
    range.push(1/(radius*radius))
    for(let row=Math.floor(z-radius);row<=z+radius;row++)
      for(let col=Math.floor(x-radius);col<=x+radius;col++) {
        if(col< -10||row< -36||col>=86||row>=60)continue
        const d2=(row+.5-z)**2+(col+.5-x)**2
        if(d2>=radius*radius)continue
        const start=4*(col+10+96*(row+36+(y<0 ? 96 : 0)))
        let value=energy*(1-d2/(radius*radius))**2/(1+d2),slot=id
        for(let k=start;k<start+4;k++) if(value>strength[k]) {
          const prev=strength[k],other=ids[k]
          ids[k]=slot; strength[k]=value
          value=prev; slot=other
        }
      }
  }
  const grid=new T.DataTexture(ids,96,192)
  grid.needsUpdate=true
  return {wash:{value:wash},falloff:{value:range},cells:{value:grid}}
}


// The same standard shader as the campus handles the sun, shadow cascades,
// sky, probes and baked surface pages. Only the local fixtures need extra
// lighting. The exhibit axes are world-aligned, translated by the group.
function exhibit(type,shared,lighting) {
  const alloy=type==='Alloy'
  const surface=new T.MeshStandardMaterial({
    name:'Beaty '+type,side:T.DoubleSide,
    roughness:alloy ? .38 : type==='Bone' ? .72 : .79,metalness:alloy ? .31 : 0
  })
  surface.userData.atlasLight=type!=='Bone'
  surface.defines[type.toUpperCase()]=1
  surface.defines.LIGHT_COUNT=lighting.wash.value.length
  // gpu-museum reads the same light grid and time controls on conversion.
  surface.uniforms={...shared,...lighting}
  return surface
}

// A pane in a closed roof shows the sky and no lamp: by day, in the evening and
// at night. The plans give such a lamp the finish of gloss.
export const SKYLIGHT=[[.47,.47,.47],[.62,.45,.36],[.009,.013,.021]]


export function material(type,shared,lighting) {
  if(type==='Surface'||type==='Alloy'||type==='Bone')return exhibit(type,shared,lighting)
  const glass=type==='Glass'
  const defines={[type.toUpperCase()]:1}
  if (glass && shared.roomMap) defines.ROOM=1
  if (type==='Lamp' && shared.skylight) defines.SKYLIT=1
  // Only the values: gpu-museum.js draws it.
  return new T.ShaderMaterial({
    name:'Beaty '+type,defines,
    uniforms:{...T.UniformsUtils.clone(T.UniformsLib.fog),...shared,...lighting},
    side:glass?T.FrontSide:T.DoubleSide,fog:true,
    transparent:glass,depthWrite:!glass,
  })
}

// Keep the four exterior panes present when only the shell LOD is resident.
function distantPanes(shared) {
  const pos=[]
  function pane(x,z,u,w) {
    const corner=(a,b,h)=>[a*cos+b*sin,h,-a*sin+b*cos]
    const p=corner(x,z,.19),q=corner(u,w,.19),r=corner(u,w,7.37),s=corner(x,z,7.37)
    pos.push(...p,...q,...r,...p,...r,...s)
  }
  pane(-6.65,0,-6.83,55.37)
  pane(6.69,0,6.71,55.37)
  pane(-6.83,55.42,6.71,55.42)
  pane(-6.65,-.064,6.69,-.064)
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  geometry.computeVertexNormals()
  const mesh=new T.Mesh(geometry,material('Proxy',shared))
  mesh.name='Beaty distant panes'
  mesh.position.copy(pivot)
  return mesh
}

export function createBeaty(scene,state,reflection) {
  const shared={...reflection.uniforms,
    sunset:{value:0},night:{value:0},lens:{value:0}}
  const proxy=distantPanes(shared)
  const group=new T.Group()
  group.name='Beaty Museum Interior'
  group.visible=false
  scene.add(group,proxy)
  const materials=new Map()
  let pending,lightingData,selectLight
  function setSky(key) {
    key=stored(key)
    shared.sunset.value=key==='gold'?1:0
    shared.night.value=key==='night'?1:0
    // Brightness of the luminaires themselves.
    shared.lens.value=key==='night'?1.85:3.6
    selectLight?.(key)
  }
  setSky(state.light)
  // With ?fast=1, see kinds.js. The number of lamps stands in the shaders. The
  // metals have the shader of the other surfaces.
  offer('museum',async lamps=>{
    Object.assign(shared,await museumMaps())
    const lights=lighting(Array.from({length:Number(lamps)},()=>[0,-1e4,0,0,1]))
    const plain={position:'f32x3',normal:'i8x3n',finish:'u8x4n'}, bone=material('Bone',shared,lights)
    const skinned=textured() ? {...plain,skin:'u8x4n'} : plain
    bone.userData.vertexLight=!!features.atlas
    return [
      ...['Surface','Lamp'].map(type=>standIn('Museum '+type,material(type,shared,lights),type==='Surface' ? skinned : plain,{casts:true,lit:true})),
      standIn('Museum bones',bone,features.atlas ? {...plain,bakedLight:'u8x4n'} : plain,{casts:true}),
      standIn('Museum glass',material('Glass',shared,lights),plain,{receives:false}),
    ]
  },{once:true})
  function release() {
    group.visible=false
    for(const child of group.children) {
      child.geometry.dispose()
      child.dispose()
    }
    group.clear()
    for(const m of materials.values())m.dispose()
    materials.clear()
    lightingData?.cells.value.dispose()
    lightingData=null
    selectLight=null
  }
  async function load(priority) {
    const index=await json(root+'index.json',priority)
    const fallback=error=>console.warn('Using campus probes for the whale skeleton',error)
    const [packets,baked,skins]=await Promise.all([
      Promise.all(index.meshes.map(mesh=>unpack(root+mesh.file,priority))),
      features.atlas ? unpack(root+'BonesLight.bin?v='+lightVersion,priority).catch(fallback) : null,
      museumSkins(priority),
    ])
    if(skins) {
      const {places,size}=skinPlaces(index)
      if(size===skins.bytes.length) {skins.places=places;Object.assign(shared,skins.maps)}
      else {skins.places=null;console.warn('The textures do not match the museum')}
    }
    const made=(record,packet)=>dressMesh(geometry(record,packet,index.units),record,skins?.places && skins)
    group.position.fromArray(index.origin)
    lightingData=lighting(index.lights)
    for(const [i,record] of index.meshes.entries()) {
      const g=made(record,packets[i])
      if(record.name==='Bones' && baked) {
        try {
          selectLight=vertexLight(g,baked)
          selectLight(state.light)
        } catch(error) { fallback(error) }
      }
      const finishes=record.groups.map(([type])=>{
        if(record.name==='Bones' && type==='Surface')type='Bone'
        if(!materials.has(type))materials.set(type,material(type,shared,lightingData))
        if(type==='Bone')materials.get(type).userData.vertexLight=g.hasAttribute('bakedLight')
        return materials.get(type)
      })
      const mesh=new T.Mesh(g,finishes)
      // The exporter sorts glass last. A mixed mesh still casts its opaque
      // groups. Restrict only the depth pass and leave the UV indices intact.
      const glass=record.groups.findIndex(([type])=>type==='Glass')
      mesh.castShadow=mesh.receiveShadow=glass!==0
      if(glass>0) {
        const opaque=g.groups[glass].start
        mesh.onBeforeShadow=()=>g.setDrawRange(0,opaque)
        mesh.onAfterShadow=()=>g.setDrawRange(0,Infinity)
      }
      // Glass, lamps and vertex-baked geometry never occupy atlas slots.
      if(finishes.some(surface=>surface.userData.atlasLight)) {
        registerAtlas(mesh,'beaty/'+record.file.slice(0,-4),{
          restore:async()=>made(record,await unpack(root+record.file,2))
        })
      }
      mesh.name='Beaty '+record.name
      mesh.renderOrder=record.name==='Glazing'?2:0
      group.add(mesh)
    }
    // As in rooms.js: with ?fast=1 one shader is written a picture.
    await Promise.all(group.children.map(mesh=>gate(mesh,{lit:!!mesh.geometry.attributes.finish})))
    group.visible=true
    proxy.visible=false
  }
  // Film only: whether one of these points comes near the museum.
  const near=(points,reach=120)=>points.some(p=>Math.hypot(p.x-pivot.x,p.z-pivot.z)<reach+30 && p.y-pivot.y<45)
  async function update(point) {
    const x=point.x-pivot.x,z=point.z-pivot.z
    const forward=x*sin+z*cos
    const distance=Math.hypot(Math.max(0,Math.abs(x*cos-z*sin)-6.8),
      Math.max(0,-forward,forward-55.42))
    // A film that names its houses has the museum by name, however far it is.
    const named=housed(), radius=named ? named.has('BETY') ? Infinity : -Infinity : levels?.museum ?? 160
    if(distance>radius+40 && group.visible)release()
    proxy.visible=!group.visible && distance<spanOf(state.distant,780,590)
    if(distance>radius||group.visible)return
    pending??=load(distance<54?0:1).catch(error=>{
      release()
      proxy.visible=true
      throw error
    }).finally(()=>{pending=null})
    await pending
  }
  return {group,setSky,update,near,ready:()=>group.visible}
}
