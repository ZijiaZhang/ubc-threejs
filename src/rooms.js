import * as T from 'three'
import { json, unpack } from './assets.js'
import { geometry, material as fixture, vertexLight } from './beaty.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { levels } from './lod.js'
import { decks } from './room-walk.js'
import codes from './rooms.json' with {type:'json'}

// Ground floors behind the glass of ordinary buildings, one package each from
// tools/campus/export_rooms.py. buildings.js clears the panes of the shell as
// soon as the room behind them is resident, and closes them again without it.
const root='./rooms/'

// Everything that receives light carries its own: sky and bounce for three
// times of day, and the lamps in the spare byte of the colour.
function surface(type,shared) {
  const m=new T.MeshStandardMaterial({
    name:'Room '+type,side:T.DoubleSide,
    roughness:type==='Alloy' ? .36 : .8,metalness:type==='Alloy' ? .4 : 0,
  })
  m.userData.vertexLight=features.atlas!==false
  m.uniforms=shared
  m.onBeforeCompile=function(shader) {
    Object.assign(shader.uniforms,this.uniforms)
    shader.vertexShader='attribute vec4 finish;\nvarying vec4 tint;\nvarying vec2 lie;\n'+
      shader.vertexShader.replace('#include <begin_vertex>',`
        #include <begin_vertex>
        tint=finish;
        lie=vec2(normal.y,position.y);
      `)
    shader.fragmentShader='varying vec4 tint;\nvarying vec2 lie;\nuniform float lamps;\n'+
      shader.fragmentShader.replace('#include <color_fragment>',`
        #include <color_fragment>
        diffuseColor.rgb*=sRGBTransferEOTF(tint).rgb;
      `).replace('#include <roughnessmap_fragment>',`
        #include <roughnessmap_fragment>
        ${type==='Surface' ? 'if (lie.x>.95 && abs(lie.y)<.012) roughnessFactor=.38;' : ''}
      `).replace('#include <lights_fragment_end>',`
        #ifndef USE_SHADOWMAP
          // Without a roof depth test the sun would reach every room.
          reflectedLight.directDiffuse=vec3(0.);
          reflectedLight.directSpecular=vec3(0.);
        #endif
        totalEmissiveRadiance+=diffuseColor.rgb*tint.a*tint.a*lamps*vec3(1.,.80,.60);
        #include <lights_fragment_end>
      `)
  }
  return m
}

export function createRooms(scene,state,reflection,buildings) {
  const shared={...reflection.uniforms,sunset:{value:0},night:{value:0},lamps:{value:1}}
  const rooms=Object.entries(codes).map(([code,uid])=>({code,uid,path:root+code.toLowerCase()+'/',group:null,sky:[]}))
  let key
  function setSky(next) {
    key=next
    shared.sunset.value=key==='gold'?1:0
    shared.night.value=key==='night'?1:0
    // The packed range of the lamps, dimmed a little for the dark-adapted eye.
    shared.lamps.value=2*(key==='night'?.72:1)
    for (const room of rooms) for (const select of room.sky) select(key)
  }
  setSky(state.light)

  function release(room) {
    if (!room.group) return
    buildings.openRoom?.(room.uid,false)
    scene.remove(room.group)
    for (const mesh of room.group.children) {
      mesh.geometry.dispose()
      mesh.dispose()
    }
    for (const m of room.materials.values()) m.dispose()
    room.group=room.materials=null
    room.sky=[]
  }

  async function load(room,priority) {
    const {index}=room
    const packets=await Promise.all(index.meshes.flatMap(m=>[
      unpack(room.path+m.file,priority),m.light && unpack(room.path+m.light,priority)]))
    const group=new T.Group(), materials=new Map()
    group.name=room.code+' ground floor'
    group.position.fromArray(index.origin)
    group.visible=false
    for (const [i,record] of index.meshes.entries()) {
      const g=geometry(record,packets[2*i],index.units)
      const lit=packets[2*i+1]
      if (lit) {
        const select=vertexLight(g,lit)
        select(key)
        room.sky.push(select)
      }
      const finishes=record.groups.map(([type])=>{
        if (!materials.has(type)) {
          const m=type==='Glass' || type==='Lamp' ? fixture(type,shared) : surface(type,shared)
          m.name='Room '+type
          materials.set(type,m)
        }
        return materials.get(type)
      })
      const mesh=new T.Mesh(g,finishes), glass=record.name==='Glazing'
      mesh.name=room.code+' '+record.name
      // On a phone the simple shell that casts the shadows has no openings,
      // so no sun gets in and nothing in here would show a shadow.
      mesh.castShadow=!glass && !mobile
      mesh.receiveShadow=!glass
      mesh.renderOrder=glass ? 1 : 0
      group.add(mesh)
    }
    room.group=group
    room.materials=materials
    scene.add(group)
  }

  // Distance to the building's own rectangle.
  function gap(room,{x,z}) {
    const {origin,bounds:[x0,,z0,x1,,z1]}=room.index
    return Math.hypot(Math.max(origin[0]+x0-x,0,x-origin[0]-x1),Math.max(origin[2]+z0-z,0,z-origin[2]-z1))
  }
  async function update(point) {
    await Promise.all(rooms.map(async room=>{
      if (room.retryAt>performance.now()) return
      try {
        room.index??=await json(room.path+'index.json',2)
        room.floor??=decks(room.index)
        const d=gap(room,point), reach=mobile ? 46 : Math.min(150,levels?.museum ?? 120)
        if (d>reach+25) return release(room)
        if (d>reach || room.group) return
        room.pending??=load(room,d<20 ? 0 : 1).finally(()=>{room.pending=null})
        await room.pending
      } catch (error) {
        // The building keeps its painted windows and the walk goes on.
        room.retryAt=performance.now()+10000
        if (!room.group) room.sky=[]
        console.warn('Could not load the ground floor. Retrying later.',room.code,error)
      }
    }))
  }
  // Show the room only while the detailed shell with its clear panes stands.
  function sync() {
    let changed=false
    for (const {group,uid} of rooms) {
      if (!group) continue
      const open=!!buildings.openRoom?.(uid,true)
      if (group.visible===open) continue
      group.visible=open
      changed=true
    }
    return changed
  }
  // Undefined outside, null at an obstacle, or a height to stand on.
  function floor(x,z,previous,radius) {
    for (const room of rooms) {
      if (!room.group?.visible) continue
      const y=room.floor(x,z,previous,radius)
      if (y!==undefined) return y
    }
  }
  return {update,setSky,sync,floor}
}
