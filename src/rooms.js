import * as T from 'three'
import { binary, json, roomFile, unpack } from './assets.js'
import { geometry, material as fixture, vertexLight } from './beaty.js'
import { mobile } from './device.js'
import { smallTextures } from './detail-size.js'
import { features } from './features.js'
import { fast } from './fast.js'
import { levels } from './lod.js'
import { flying, housed } from './film-mode.js'
import { lux, places as spots, readRoom } from './eyes.js'
import { decks } from './room-walk.js'
import { skinMaps, skinRows, skinShader, skinTable } from './room-skins.js'
import { roomTraces } from './room-traces.js'
import { roomViews, roomViewShader } from './room-views.js'
import { floorMirror, mirrorShader, smoothFloors } from './room-mirror.js'
import { pageBegin, pageShader, pageVertex, roomPages, unpackViews } from './room-light.js'
import { offer, standIn } from './kinds.js'
import { gate } from './arrival.js'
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
// times of day, and the lamps in the spare byte of the colour, or on the pages
// of room-light.js. A second set of bytes names the material and the direction
// of its grain.
function surface(type,shared,paged) {
  const m=new T.MeshStandardMaterial({
    name:'Room '+type,side:T.DoubleSide,shadowSide:T.BackSide,roughness:.8,metalness:type==='Alloy' ? .6 : 0,
  })
  m.userData.vertexLight=features.atlas!==false || !!shared.pageMap
  m.userData.paged=paged
  m.userData.sealed=true
  m.uniforms=shared
  if (shared.floorMap) m.defines={...m.defines,FLOOR_MIRROR:1}
  if (paged) m.defines={...m.defines,PAGED:1}
  m.customProgramCacheKey=()=>'room'
  m.onBeforeCompile=function(shader) {
    Object.assign(shader.uniforms,this.uniforms)
    shader.vertexShader='attribute vec4 finish,grain;\nvarying vec4 tint;\nvarying vec3 point,upward;\nvarying vec4 fibre;\n'+(paged ? pageVertex : '')+
      shader.vertexShader.replace('#include <begin_vertex>',`
        #include <begin_vertex>
        tint=finish;
        point=position;
        upward=normal;
        fibre=grain*255.;
        ${paged ? pageBegin : ''}
      `)
    shader.fragmentShader='varying vec4 tint;\nvarying vec3 point,upward;\nvarying vec4 fibre;\nuniform float lamps,lens,night;\n'+
      roomViewShader+(shared.floorMap ? mirrorShader : '')+(paged ? pageShader : '')+skinShader+
      shader.fragmentShader.replace('#include <color_fragment>',`
        #include <color_fragment>
        vec3 ink=sRGBTransferEOTF(tint).rgb,rise;
        float rough,gloss,relief;
        float side=gl_FrontFacing?1.:-1.;
        vec3 at=roomAxes(point),wall=roomAxes(normalize(upward)),eye=roomAxes(normalize((vec4(vViewPosition,0.)*viewMatrix).xyz));
        roomSkin(at,wall,eye,fibre,step(.1,metalness),ink,rise,rough,gloss,relief);
        float feet,span=length(fwidth(point));
        vec3 own;
        relief*=1.-smoothstep(.003,.012,span);
        #ifdef PAGED
          vec4 pageLight;
          roomPage(wall,normalize(wall-rise)-wall,relief,pageLight,own,feet);
        #else
          own=vec3(tint.a*tint.a);
          feet=roomContact(at,abs(wall.z));
          ink*=feet;
          // The light of a vertex has no direction. Close up, the relief takes
          // it from the brightness of the room around.
          if (relief>0.) ink*=mix(1.,roomRelief(at,wall*side,normalize(wall-rise)*side),relief);
        #endif
        diffuseColor.rgb*=ink;
      `).replace('#include <roughnessmap_fragment>',`
        float roughnessFactor=rough;
      `).replace('#include <metalnessmap_fragment>','float metalnessFactor=0.;'
      ).replace('#include <lights_physical_fragment>',`
        #include <lights_physical_fragment>
        // roomSkin has split the metal into what it mirrors and a dark rest.
        // Only the sun asks for this one. The indirect term would scatter the
        // whole sky in a metal, roof or not.
        material.specularColorBlended=skinF0;
      `).replace('#include <normal_fragment_maps>',`
        #include <normal_fragment_maps>
        normal=normalize(normal-(viewMatrix*vec4(roomWorld(rise),0.)).xyz*faceDirection);
      `).replace('#include <lights_fragment_end>',`
        #ifndef USE_SHADOWMAP
          // Without a roof depth test the sun would reach every room.
          reflectedLight.directDiffuse=vec3(0.);
          reflectedLight.directSpecular=vec3(0.);
        #endif
        // Beside its lamps nobody sees the moon in a room. It laid blue bars on the walls.
        reflectedLight.directDiffuse*=1.-.75*night;
        reflectedLight.directSpecular*=1.-.75*night;
        // The room itself is what shows in its floors and handrails, not the sky.
        radiance=vec3(0.);
        if (gloss>0.) {
          vec3 n=(vec4(normal,0.)*viewMatrix).xyz, v=roomWorld(eye), ray=reflect(-v,n);
          vec4 image=vec4(0.);
          #ifdef FLOOR_MIRROR
            if (floorPlane.y>0. && abs(at.z-floorPlane.x)<.0125 && wall.z*side>.99)
              image=floorMirror(point,ray,reflect(-v,vec3(0.,1.,0.)),length(vViewPosition),rough);
          #endif
          // Close to other things the panorama would shine through them.
          vec3 seen=image.a<1.?feet*feet*roomSeen(at,roomAxes(ray),rough):vec3(0.);
          totalEmissiveRadiance+=roomShare(roomAxes(n),eye,skinF0,skinSheen,rough,gloss)*mix(seen,image.rgb*mix(1.,feet,.5),image.a);
        }
        totalEmissiveRadiance+=diffuseColor.rgb*own*lamps*vec3(1.,.80,.60);
        #include <lights_fragment_end>
      `)
  }
  return m
}

// Where the meters look, -1 to 1, and their weight. The first ones fill the frame
// as well as all of them.
const places=spots.slice(0,240).map(([x,y,weight])=>[2*x-1,2*y-1,weight])
const quartic=Float32Array.from({length:256},(_,i)=>(i/255)**4)
const luma=(r,g,b)=>.2126*r+.7152*g+.0722*b

// What the visitor sees of a room, for readRoom() of eyes.js. The colours come
// from the panoramas as in roomView() of room-views.js. They show a space from its
// middle, so what is outdoors comes from the grid of places in Outlook.bin, see
// room_outlook.py. Undefined outside the spaces.
function glances({roomBoxes:{value:boxes},roomFrame:{value:frame}},bytes,width,plan,sight) {
  const data=new Uint8Array(bytes), height=width/2, n=width*height, lit=[], typical={}
  const seen=Array.from(places,()=>[0,0,0,0]), low=[0,0,0], high=[0,0,0], eye=[0,0,0], start=[0,0,0]
  const share=sight && new Uint8Array(sight), pieces=plan && plan.turns*plan.tilts, starts=[], corners=[0,0,0,0], parts=[0,0,0,0]
  if (plan) plan.spaces.reduce((at,[i,j,k])=>{starts.push(at);return at+i*j*k*pieces},0)
  const spot=(space,key)=>[4*(4*space+(key==='night'?2:key==='gold'?1:0))*n,4*(4*space+3)*n]
  // The light of the lamps on the surfaces of a space. Outdoors it does not get,
  // which tells the view through a window from a sunlit wall.
  const lampLight=space=>{
    if (lit[space]===undefined) {
      const all=[], from=spot(space)[1]
      for (let i=from;i<from+4*n;i+=148) all.push(luma(quartic[data[i]],quartic[data[i+1]],quartic[data[i+2]]))
      lit[space]=all.sort((a,b)=>a-b)[all.length>>1]
    }
    return lit[space]
  }
  function read(d,o,lamps,lens,out) {
    const lamp=luma(quartic[data[o]],quartic[data[o+1]],quartic[data[o+2]]), glass=lens*data[d+3]/255
    out[0]=frame.w*(quartic[data[d]]+lamps*quartic[data[o]])+glass
    out[1]=frame.w*(quartic[data[d+1]]+lamps*quartic[data[o+1]])+glass*.87
    out[2]=frame.w*(quartic[data[d+2]]+lamps*quartic[data[o+2]])+glass*.68
    return luma(quartic[data[d]],quartic[data[d+1]],quartic[data[d+2]])>.5*lamp && lamp<.13*lampLight(o/(4*n)>>2)
  }
  // The usual colours of each space and of the outdoors, where the panorama shows
  // the other of the two
  function usual(key,lamps,lens) {
    if (typical[key]) return typical[key]
    const out=[0,0,0], one=[0,0,0], inner=[]
    let count=0
    for (let space=0;space<frame.z;space++) {
      const [d,o]=spot(space,key), own=inner[space]=[0,0,0]
      let inside=0
      for (let i=0;i<4*n;i+=116) {
        const outdoors=read(d+i,o+i,lamps,lens,one), sum=outdoors ? out : own
        if (outdoors) count++; else inside++
        for (let c=0;c<3;c++) sum[c]+=Math.log(one[c]+1e-6)
      }
      for (let c=0;c<3;c++) own[c]/=inside || 1
    }
    for (let c=0;c<3;c++) out[c]=count ? out[c]/count : -2
    return typical[key]={out,inner}
  }
  // right, up and ahead: the axes of the picture in the world, the first two as
  // long as half the picture is wide and tall
  return (x,y,z,key,{lamps,lens},right,up,ahead)=>{
    const u=frame.x*x-frame.y*z, v=-frame.y*x-frame.x*z
    let space=-1, best=-.6
    for (let i=0;i<frame.z;i++) {
      const lo=boxes[3*i], hi=boxes[3*i+1], within=Math.min(u-lo.x,hi.x-u,v-lo.y,hi.y-v,y-lo.z,hi.z-y)
      if (within>best) { best=within; space=i }
    }
    if (space<0) return
    boxes[3*space].toArray(low); boxes[3*space+1].toArray(high); boxes[3*space+2].toArray(eye)
    start[0]=u; start[1]=v; start[2]=y
    if (share) {
      // The four places around the visitor
      const [nu,nv,nz,u0,v0,z0,du,dv,dz]=plan.spaces[space], among=(q,most)=>Math.min(most,Math.max(0,q))
      const a=among((u-u0)/du,nu-1), b=among((v-v0)/dv,nv-1), c=Math.round(among((y-z0)/dz,nz-1))
      const i=Math.min(Math.floor(a),Math.max(0,nu-2)), j=Math.min(Math.floor(b),Math.max(0,nv-2))
      for (let q=0;q<4;q++) {
        const s=q&1, r=q>>1
        corners[q]=starts[space]+pieces*(nu*(nv*c+Math.min(nv-1,j+r))+Math.min(nu-1,i+s))
        parts[q]=(s ? a-i : 1-a+i)*(r ? b-j : 1-b+j)/255
      }
    }
    for (let c=0;c<3;c++) start[c]=Math.min(high[c]-.01,Math.max(low[c]+.01,start[c]))
    const [day,own]=spot(space,key), {out:street,inner}=usual(key,lamps.value,lens.value)
    for (let k=0;k<places.length;k++) {
      const [across,above,weight]=places[k], out=seen[k]
      const wx=across*right.x+above*up.x+ahead.x, wy=across*right.y+above*up.y+ahead.y, wz=across*right.z+above*up.z+ahead.z
      const du=(frame.x*wx-frame.y*wz) || 1e-6, dv=(-frame.y*wx-frame.x*wz) || 1e-6, dw=wy || 1e-6
      const far=Math.min(((du>0 ? high : low)[0]-start[0])/du,((dv>0 ? high : low)[1]-start[1])/dv,((dw>0 ? high : low)[2]-start[2])/dw)
      const a=start[0]+du*far-eye[0], b=start[1]+dv*far-eye[1], c=start[2]+dw*far-eye[2]
      const column=Math.floor((Math.atan2(b,a)/(2*Math.PI)+.5)*width)%width
      const row=Math.min(height-1,Math.floor((Math.asin(c/Math.sqrt(a*a+b*b+c*c))/Math.PI+.5)*height)), at=4*(row*width+column)
      const outdoors=read(day+at,own+at,lamps.value,lens.value,out)
      let open=Number(outdoors)
      if (share) {
        const turn=Math.floor((Math.atan2(dv,du)/(2*Math.PI)+.5)*plan.turns)%plan.turns
        const tilt=Math.min(plan.tilts-1,Math.max(0,Math.floor((Math.atan2(dw,Math.hypot(du,dv))/(2*Math.PI/3)+.5)*plan.tilts)))
        open=0
        for (let q=0;q<4;q++) open+=parts[q]*share[corners[q]+tilt*plan.turns+turn]
        const other=outdoors ? inner[space] : street, part=outdoors ? 1-open : open
        if (part>.01) for (let q=0;q<3;q++) out[q]=Math.exp((1-part)*Math.log(out[q]+1e-6)+part*other[q])
      }
      out[3]=weight
    }
    return readRoom(seen,key)
  }
}

const shadeMaterial=new T.MeshBasicMaterial({name:'Room shade'})

// With ?fast=1, see kinds.js: every kind of face in a ground floor, before any
// is loaded. All have the same meshes. The pictures are empty and of the same
// sort as the real ones, whose numbers and sizes stand in no shader. skylight:
// the row of the gloss among the kinds of face, which does. The metal fittings
// have the shader of the other surfaces.
function standInRoom(shared,skylight) {
  const array=(layers,format,min,wrap)=>{
    const map=new T.DataArrayTexture(new Uint8Array((format===T.RGFormat ? 2 : 4)*layers),1,1,layers)
    map.format=format
    map.unpackAlignment=1
    map.magFilter=T.LinearFilter
    map.minFilter=min
    map.generateMipmaps=min!==T.LinearFilter
    if (wrap) map.wrapS=map.wrapT=T.RepeatWrapping
    map.needsUpdate=true
    return {value:map}
  }
  const rows=skinRows(['gloss']), four=()=>({value:new T.Vector4(0,0,1,1)})
  const uniforms={...shared,...roomViews({walk:{spaces:[{box:[0,0,0,1,1,1],eye:[0,0,0]}],turn:0},view:[2,1]},new Uint8Array(32)),
    roomUse:array(1,T.RGFormat,T.LinearFilter),roomPaths:four(),roomLevels:four(),skinTable:{value:skinTable(rows)},skinRows:{value:rows},
    skinMap:array(1,T.RGBAFormat,T.LinearMipmapLinearFilter,true),skinFine:array(1,T.RGBAFormat,T.LinearMipmapLinearFilter,true),
    pageMap:array(4,T.RGBAFormat,T.LinearFilter),pageKey:{value:0},floorPlane:{value:new T.Vector4()},skylight:{value:skylight}}
  const plain={position:'f32x3',normal:'i8x3n',finish:'u8x4n',grain:'u8x4n'}
  const paged={...plain,pagePlace:'u16x4n',pageGain:'u8x4n'}, baked={...plain,bakedLight:'u8x4n'}
  const make=(type,layout)=>{
    const glass=type==='Glass', m=glass || type==='Lamp' ? fixture(type,uniforms) : surface(type,uniforms,layout===paged)
    m.name='Room '+type
    return standIn('Room '+type,m,layout,{casts:!glass && !mobile,receives:!glass})
  }
  const list=[make('Surface',paged),make('Surface',baked),make('Lamp',baked),make('Glass',plain)]
  if (mobile && features.shadows) list.push(standIn('Room shade',shadeMaterial,{position:'f32x3'},{casts:true,receives:false,layer:1}))
  return {list,uniforms}
}

export function createRooms(scene,state,reflection,buildings,camera,renderer) {
  const mirror=reflection.floor && floorMirror(scene,camera,reflection.floor)
  const shared={...reflection.uniforms,...mirror?.uniforms,sunset:{value:0},night:{value:0},lamps:{value:1},lens:{value:1},roomKey:{value:0}}
  const patient=!!renderer.backend?.isWebGPUBackend
  const rooms=Object.entries(codes).map(([code,uid])=>({code,uid,path:code.toLowerCase()+'/',group:null,sky:[]}))
  // What shows, and what loads meanwhile
  let key, coming
  function setSky(next) {
    key=coming=next
    shared.sunset.value=key==='gold'?1:0
    shared.night.value=key==='night'?1:0
    shared.roomKey.value=key==='night'?2:key==='gold'?1:0
    shared.lamps.value=2*lampScale(key)      // 2: the packed range
    shared.lens.value=lensScale(key)
    for (const room of rooms) for (const select of room.sky) select(key)
    for (const {shade} of rooms) aim(shade)
    for (const {group,pages} of rooms) if (group) pages?.show(key)
    mirror?.renew()
  }
  setSky(state.light)
  offer('room',skylight=>{
    const {list,uniforms}=standInRoom(shared,Number(skylight))
    return [...list,...mirror?.kinds(uniforms) ?? []]
  },{once:true})

  async function relight(room) {
    try {
      await room.pending
      await room.pages?.want(coming,room.fine,0)
      if (coming===key) room.pages?.show(key)
    } catch (error) {
      // The room stays in the old light until the download succeeds.
      console.warn('Could not load the light of the ground floor. Retrying later.',room.code,error)
      setTimeout(relight,10000,room)
    }
  }
  // The pages of the next time of day, before setSky() shows it
  async function prepare(next) {
    coming=next
    await Promise.all(rooms.map(relight))
  }
  // The pages of a room next door are half the size.
  function closeUp(room,d) {
    // A film that names its ground floors has them ready, close up, before it is there.
    room.fine=!smallTextures && features.atlas!==false && (d<(room.fine ? 60 : 32) || !!housed())
    return room.fine
  }

  // The sun of each time of day has its own casters.
  function aim(shade) {
    const range=shade?.geometry.groups.find((_,i)=>shade.userData.keys[i]===key)
    if (range) shade.geometry.setDrawRange(range.start,range.count)
  }

  function release(room) {
    if (!room.group) return
    unstage(room)
    buildings.openRoom?.(room.uid,false)
    mirror?.release(room)
    scene.remove(room.group)
    for (const mesh of room.group.children) {
      mesh.geometry.dispose()
      mesh.dispose()
    }
    for (const m of room.materials.values()) m.dispose()
    for (const {value} of Object.values(room.views)) value.dispose?.()
    room.pages?.dispose()
    room.pages=null
    room.group=room.materials=room.uniforms=room.views=room.shade=room.floors=room.plane=room.look=null
    room.sky=[]
  }

  // With ?fast=1: the worn paths of the rooms next door can wait for the first
  // frame. They take a second, and everybody would wait for it.
  async function pathsLater(room,traces) {
    while (state.busy && gap(room,camera.position)>0) await new Promise(resolve=>setTimeout(resolve,120))
    await traces.finish()
  }
  async function load(room,priority,fine) {
    const {index}=room
    const pages=index.pages && roomPages(renderer,index,room.path)
    try {
      await build(room,priority,fine,pages)
    } catch (error) {
      pages?.dispose()
      throw error
    }
  }
  async function build(room,priority,fine,pages) {
    const {index}=room, spaces=index.walk.spaces.length
    // Small textures include panoramas of half the size.
    const view=index.views==='webp' ? [index.view[0]/(smallTextures ? 2 : 1),index.view[1]] : index.view
    const cast=mobile && features.shadows ? index.shade : null
    const [skins,shadows,sight,panoramas,feet,...packets]=await Promise.all([skinMaps(),cast && unpack(roomFile(room.path+cast.file),priority),
      index.outlook && unpack(roomFile(room.path+index.outlook.file),priority),
      index.views==='webp' ? binary(roomFile(room.path+'Views.bin'),priority).then(bytes=>unpackViews(bytes,view[0],spaces)) : unpack(roomFile(room.path+'Views.bin'),priority),
      index.contact && unpack(roomFile(room.path+'Floor.bin'),priority),...index.meshes.flatMap(m=>[
      unpack(roomFile(room.path+m.file),priority),typeof m.light==='string' && unpack(roomFile(room.path+m.light),priority)]),pages?.want(coming,fine,priority)])
    // The time of day may have changed meanwhile.
    for (pages?.show(coming);pages && !pages.uniforms.pageMap.value;pages.show(coming)) await pages.want(coming,fine,priority)
    const traces=roomTraces(index,room.floor), rows=skinRows(index.walk.kinds,index.code)
    const views={...roomViews({...index,view},panoramas,feet),...traces.uniforms,skinTable:{value:skinTable(rows)}}
    const plane={value:new T.Vector4()}
    const uniforms={...shared,...views,...pages?.uniforms,floorPlane:plane,skylight:{value:index.walk.kinds?.indexOf('gloss') ?? -1},...skins,skinRows:{value:rows}}
    const group=new T.Group(), materials=new Map()
    group.name=room.code+' ground floor'
    group.position.fromArray(index.origin)
    group.visible=false
    for (const [i,record] of index.meshes.entries()) {
      const g=geometry(record,packets[2*i],index.units,index.pages?.size)
      await traces.mark(g)
      // An older package has the three times of day in one file.
      const lit=packets[2*i+1], own=pages?.attributes[record.name]
      if (own) g.setAttribute('bakedLight',own)
      if (lit) {
        const select=vertexLight(g,lit,2)
        select(key)
        room.sky.push(select)
      }
      const finishes=record.groups.map(([type])=>{
        const name=type+(record.paged ? ' paged' : '')
        if (!materials.has(name)) {
          const m=type==='Glass' || type==='Lamp' ? fixture(type,uniforms) : surface(type,uniforms,!!record.paged)
          m.name='Room '+type
          materials.set(name,m)
        }
        return materials.get(name)
      })
      const mesh=new T.Mesh(g,finishes), glass=record.name==='Glazing'
      mesh.name=room.code+' '+record.name
      // A phone has a mesh of its own for the shadows.
      mesh.castShadow=!glass && !mobile
      mesh.receiveShadow=!glass
      mesh.renderOrder=glass ? 1 : 0
      group.add(mesh)
    }
    // The room opens before the paths across its floors are known.
    const paths=fast ? pathsLater(room,traces) : traces.finish()
    paths.catch(console.warn)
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
    // Its materials are new, and three.js writes a shader for each of them. With
    // ?fast=1 that happens in one picture for each and not in one for all.
    await Promise.all(group.children.map(mesh=>gate(mesh)))
    room.group=group
    room.plane=plane
    room.look=glances(views,panoramas,view[0],index.outlook,sight)
    room.floors=mirror && smoothFloors(index,group.children.map(mesh=>mesh.geometry))
    room.materials=materials
    room.views=views
    room.uniforms=uniforms
    room.pages=pages
    if (patient) group.userData.waits={open:false,count:0,made:[]}
    scene.add(group)
  }

  // Distance to the building's own rectangle.
  function gap(room,{x,z}) {
    const {origin,bounds:[x0,,z0,x1,,z1]}=room.index
    return Math.hypot(Math.max(origin[0]+x0-x,0,x-origin[0]-x1),Math.max(origin[2]+z0-z,0,z-origin[2]-z1))
  }
  async function update(point) {
    const named=housed()
    await Promise.all(rooms.map(async room=>{
      if (named && !named.has(room.code)) {
        // One that is still being built is let go by the next request.
        if (room.group) release(room)
        return
      }
      if (room.retryAt>performance.now()) return
      try {
        room.index??=await json(roomFile(room.path+'index.json'),2)
        room.floor??=decks(room.index)
        const d=gap(room,point), reach=named ? Infinity : mobile ? 46 : Math.min(150,levels?.museum ?? 120)
        // A computer keeps it for longer, or whoever turns round fetches all of it again.
        if (d>reach+(fast && !mobile ? 55 : 25)) return release(room)
        // Not from the flight of the demo film: nobody looks into a ground floor from there.
        if (d<=reach && !room.group && !flying()) {
          room.pending??=load(room,d<20 ? 0 : 1,closeUp(room,d)).finally(()=>{room.pending=null})
          await room.pending
        }
        if (!room.pages) return
        await room.pages.want(coming,closeUp(room,d),d<20 ? 0 : 1)
        if (coming===key) room.pages?.show(key)
      } catch (error) {
        // The building keeps its painted windows and the walk goes on.
        room.retryAt=performance.now()+10000
        if (!room.group) room.sky=[]
        console.warn('Could not load the ground floor. Retrying later.',room.code,error)
      }
    }))
  }
  // With WebGPU a new room stands behind the closed shell for a moment, until
  // its pipelines are made, see gpu-patience.js. True as long as it does.
  function stage(room) {
    const {group}=room, {waits}=group.userData
    if (!waits || waits.open || state.busy) return false
    if (!room.stage) {
      const front=room.stage=new T.Group()
      front.name=room.code+' behind the shell'
      front.position.copy(group.position)
      front.userData.waits=waits
      // Also what the visitor does not look at now
      for (const mesh of [...group.children]) {
        front.add(mesh)
        mesh.frustumCulled=false
      }
      scene.add(front)
      room.stagedAt=renderer.info.frame
      return true
    }
    return waits.count>0 || renderer.info.frame<room.stagedAt+3
  }
  function unstage(room) {
    if (!room.stage) return
    for (const mesh of [...room.stage.children]) {
      room.group.add(mesh)
      mesh.frustumCulled=true
    }
    scene.remove(room.stage)
    room.stage=null
  }
  // Show the room only while the detailed shell with its clear panes stands.
  function sync() {
    let changed=false
    for (const room of rooms) {
      const {group,uid,shade}=room
      if (!group) continue
      if (stage(room)) {
        changed||=renderer.info.frame===room.stagedAt     // its shadows too
        continue
      }
      unstage(room)
      if (group.userData.waits) group.userData.waits.open=true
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
  // How far the eye opens for what the visitor sees of the room
  const right=new T.Vector3(), up=new T.Vector3(), ahead=new T.Vector3()
  let felt, feltAt=-1, feltKey
  function mood(camera,now=false) {
    const {x,y,z}=camera.position
    const time=performance.now()
    // The eye is slow. Ten looks a second are enough.
    if (!now && feltKey===key && time-feltAt<100) return felt
    feltKey=key; feltAt=time; felt=undefined
    camera.matrixWorld.extractBasis(right,up,ahead)
    const tall=Math.tan(T.MathUtils.degToRad(camera.fov)/2)
    right.multiplyScalar(tall*camera.aspect); up.multiplyScalar(tall); ahead.negate()
    if (key===coming) for (const room of rooms) {
      if (!room.group?.visible) continue
      const [a,b,c]=room.index.origin, own=room.look(x-a,y-b,z-c,key,shared,right,up,ahead)
      if (own) return felt=own
    }
  }
  // The floor under the visitor mirrors the room, see room-mirror.js.
  function reflect({position,indoors},display,dt) {
    return mirror?.reflect(indoors ? around(position) : undefined,position.y,display,dt)
  }
  const around=({x,y,z})=>rooms.find(room=>room.group?.visible && room.floor(x,z,y,.2)!==undefined)
  // For the film: does this ground floor stand open, with its light close up?
  const ready=code=>{
    const room=rooms.find(room=>room.code===code)
    return !!room?.group?.visible && !room.pending
  }
  // Is it loaded, whether or not its shell stands open yet? A shell opens only near the visitor.
  const loaded=code=>{
    const room=rooms.find(room=>room.code===code)
    return !!room?.group && !room.pending
  }
  return {update,around,prepare,setSky,sync,floor,mood,reflect,ready,loaded,mirror,list:rooms}
}
