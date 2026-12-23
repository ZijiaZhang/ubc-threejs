import * as T from 'three'
import { json, roomFile, unpack } from './assets.js'
import { geometry, material as fixture, vertexLight } from './beaty.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { levels } from './lod.js'
import { lux } from './eyes.js'
import { decks } from './room-walk.js'
import { skinMap, skinRows, skinShader } from './room-skins.js'
import { roomViews, roomViewShader } from './room-views.js'
import codes from './rooms.json' with {type:'json'}

// Ground floors behind the glass of ordinary buildings, one package each from
// tools/campus/export_rooms.py. buildings.js clears the panes of the shell as
// soon as the room behind them is resident, and closes them again without it.

// export_rooms.py stores the lamps so that a well lit floor gets .5 pi units
// of their colour, of luminance .828. By day that floor has 400 lux, a common
// level for a lobby, and a luminaire has 8000 candela per square metre.
const lampScale=key=>key==='night' ? .72 : 400/(.5*Math.PI*.828*lux[key])
const lensScale=key=>key==='night' ? 1.85 : 8000/lux[key]

// Everything that receives light carries its own: sky and bounce for three
// times of day, and the lamps in the spare byte of the colour. A second set of
// bytes names the material and the direction of its grain.
function surface(type,shared) {
  const m=new T.MeshStandardMaterial({
    name:'Room '+type,side:T.DoubleSide,shadowSide:T.BackSide,roughness:.8,metalness:type==='Alloy' ? .6 : 0,
  })
  m.userData.vertexLight=features.atlas!==false
  m.userData.sealed=true
  m.uniforms=shared
  // The shader holds as many rows of materials as the building has kinds.
  m.customProgramCacheKey=()=>'room-'+shared.skinRows.value.length
  m.onBeforeCompile=function(shader) {
    Object.assign(shader.uniforms,this.uniforms)
    shader.vertexShader='attribute vec4 finish,grain;\nvarying vec4 tint;\nvarying vec3 point,upward;\nvarying vec2 fibre;\n'+
      shader.vertexShader.replace('#include <begin_vertex>',`
        #include <begin_vertex>
        tint=finish;
        point=position;
        upward=normal;
        fibre=grain.xy*255.;
      `)
    shader.fragmentShader='varying vec4 tint;\nvarying vec3 point,upward;\nvarying vec2 fibre;\nuniform float lamps,lens;\n'+
      roomViewShader+skinShader(shared.skinRows.value.length/4)+
      shader.fragmentShader.replace('#include <color_fragment>',`
        #include <color_fragment>
        vec3 ink=sRGBTransferEOTF(tint).rgb,rise;
        float rough,gloss,relief;
        float side=gl_FrontFacing?1.:-1.;
        vec3 at=roomAxes(point),wall=roomAxes(normalize(upward));
        roomSkin(at,wall,fibre.x,fibre.y,ink,rise,rough,gloss,relief);
        float feet=roomContact(at,abs(wall.z)),span=length(fwidth(point));
        gloss*=feet*feet;
        ink*=feet;
        // The baked light has no direction. Close up, the relief takes it from
        // the brightness of the room around.
        relief*=1.-smoothstep(.002,.007,span);
        if (relief>0.) ink*=mix(1.,roomRelief(at,wall*side,normalize(wall-rise)*side),relief);
        diffuseColor.rgb*=ink;
      `).replace('#include <roughnessmap_fragment>',`
        float roughnessFactor=rough;
      `).replace('#include <normal_fragment_maps>',`
        #include <normal_fragment_maps>
        normal=normalize(normal-(viewMatrix*vec4(roomWorld(rise),0.)).xyz*faceDirection);
      `).replace('#include <lights_fragment_end>',`
        #ifndef USE_SHADOWMAP
          // Without a roof depth test the sun would reach every room.
          reflectedLight.directDiffuse=vec3(0.);
          reflectedLight.directSpecular=vec3(0.);
        #endif
        // The room itself is what shows in its floors and handrails, not the sky.
        radiance=vec3(0.);
        if (gloss>0.) {
          vec3 n=(vec4(normal,0.)*viewMatrix).xyz, v=normalize((vec4(vViewPosition,0.)*viewMatrix).xyz);
          vec3 f0=mix(vec3(.04),diffuseColor.rgb,metalnessFactor);
          totalEmissiveRadiance+=gloss*mirrored(f0,rough,saturate(dot(n,v)))*
            roomView(at,roomAxes(reflect(-v,n)),max(0.,7.*rough-.4));
        }
        totalEmissiveRadiance+=diffuseColor.rgb*tint.a*tint.a*lamps*vec3(1.,.80,.60);
        #include <lights_fragment_end>
      `)
  }
  return m
}

const shadeMaterial=new T.MeshBasicMaterial({name:'Room shade'})

export function createRooms(scene,state,reflection,buildings) {
  const shared={...reflection.uniforms,sunset:{value:0},night:{value:0},lamps:{value:1},lens:{value:1},roomKey:{value:0}}
  const rooms=Object.entries(codes).map(([code,uid])=>({code,uid,path:code.toLowerCase()+'/',group:null,sky:[]}))
  let key
  function setSky(next) {
    key=next
    shared.sunset.value=key==='gold'?1:0
    shared.night.value=key==='night'?1:0
    shared.roomKey.value=key==='night'?2:key==='gold'?1:0
    shared.lamps.value=2*lampScale(key)      // 2: the packed range
    shared.lens.value=lensScale(key)
    for (const room of rooms) for (const select of room.sky) select(key)
    for (const {shade} of rooms) aim(shade)
  }
  setSky(state.light)

  // The sun of each time of day has its own casters.
  function aim(shade) {
    const range=shade?.geometry.groups.find((_,i)=>shade.userData.keys[i]===key)
    if (range) shade.geometry.setDrawRange(range.start,range.count)
  }

  function release(room) {
    if (!room.group) return
    buildings.openRoom?.(room.uid,false)
    scene.remove(room.group)
    for (const mesh of room.group.children) {
      mesh.geometry.dispose()
      mesh.dispose()
    }
    for (const m of room.materials.values()) m.dispose()
    room.views.roomMap.value.dispose()
    room.views.roomFeet.value.dispose()
    room.group=room.materials=room.views=room.shade=null
    room.sky=[]
  }

  async function load(room,priority) {
    const {index}=room
    const cast=mobile && features.shadows ? index.shade : null
    const [skins,shadows,panoramas,feet,...packets]=await Promise.all([skinMap(),cast && unpack(roomFile(room.path+cast.file),priority),unpack(roomFile(room.path+'Views.bin'),priority),unpack(roomFile(room.path+'Floor.bin'),priority),...index.meshes.flatMap(m=>[
      unpack(roomFile(room.path+m.file),priority),m.light && unpack(roomFile(room.path+m.light),priority)])])
    const views=roomViews(index,panoramas,feet)
    const uniforms={...shared,...views,skinMap:{value:skins},skinRows:{value:skinRows(index.walk.kinds)}}
    const group=new T.Group(), materials=new Map()
    group.name=room.code+' ground floor'
    group.position.fromArray(index.origin)
    group.visible=false
    for (const [i,record] of index.meshes.entries()) {
      const g=geometry(record,packets[2*i],index.units)
      const lit=packets[2*i+1]
      if (lit) {
        const select=vertexLight(g,lit,2)
        select(key)
        room.sky.push(select)
      }
      const finishes=record.groups.map(([type])=>{
        if (!materials.has(type)) {
          const m=type==='Glass' || type==='Lamp' ? fixture(type,uniforms) : surface(type,uniforms)
          m.name='Room '+type
          materials.set(type,m)
        }
        return materials.get(type)
      })
      const mesh=new T.Mesh(g,finishes), glass=record.name==='Glazing'
      mesh.name=room.code+' '+record.name
      // A phone has a mesh of its own for the shadows.
      mesh.castShadow=!glass && !mobile
      mesh.receiveShadow=!glass
      mesh.renderOrder=glass ? 1 : 0
      group.add(mesh)
    }
    if (shadows) {
      const g=geometry(cast,shadows,index.units)
      g.deleteAttribute('normal')
      g.deleteAttribute('finish')
      const shade=room.shade=new T.Mesh(g,shadeMaterial)
      shade.name=room.code+' shade'
      shade.userData.keys=cast.groups.map(([name])=>name)
      shade.castShadow=true
      shade.layers.set(1)     // only the sun looks at these, see light.js
      aim(shade)
      group.add(shade)
    }
    room.group=group
    room.materials=materials
    room.views=views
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
        room.index??=await json(roomFile(room.path+'index.json'),2)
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
    for (const {group,uid,shade} of rooms) {
      if (!group) continue
      const open=!!buildings.openRoom?.(uid,true,shade)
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
