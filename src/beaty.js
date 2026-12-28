import * as T from 'three'
import { reflectionShader } from './reflections.js'
import { roomViewShader } from './room-views.js'
import { json, unpack } from './assets.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { levels } from './lod.js'
import { registerAtlas } from './atlas-uv.js'
import { atlasVersion } from './ios-atlas-cells.js'
import { offer, standIn } from './kinds.js'
import { gate } from './arrival.js'
import { housed } from './film-mode.js'

const root='./beaty/'
const pivot=new T.Vector3(193.6621117,93.106,379.1004846)
const cos=.88294759,sin=.46947156

// The plain faces of a room have a page of light and a place on it instead of
// the byte for the lamps, see room-light.js. side is the size of a page.
export function geometry(record,buffer,units,side) {
  const count=record.vertices, length=3*record.triangles
  const data=new Uint8Array(buffer)
  if(data.length!==(record.paged?24:14)*count+3*length) throw Error('Unexpected museum mesh size: '+record.file)
  let cursor=0
  function restore(target,offset,stride,n,mul) {
    let value=0
    for(let i=0;i<n;i++) {
      const p=cursor+i
      value+=data[p] | data[p+n]<<8 | (data[p+2*n]<<24)>>8
      target[offset+stride*i]=value*mul
    }
    cursor+=3*n
  }
  const pos=new Float32Array(count*3),normal=new Int8Array(count*3)
  for(let c=0;c<3;c++) restore(pos,c,3,count,1/units)
  for(let c=0;c<3;c++) for(let i=0;i<count;i++)normal[3*i+c]=data[cursor++]
  const tint=new Uint8Array(count*4)
  // Rooms add a material and the direction of its grain to each colour.
  const grain=record.palette[0].length>3 && new Uint8Array(count*4)
  for(let i=0;i<count;i++) {
    const rgb=record.palette[data[cursor+i]]
    if(grain) {
      grain[4*i]=rgb[3]&31
      grain[4*i+1]=rgb[3]>>5
    }
    tint[4*i]=rgb[0]; tint[4*i+1]=rgb[1]; tint[4*i+2]=rgb[2]
    if(!record.paged) tint[4*i+3]=data[cursor+count+i]
  }
  cursor+=2*count
  let place, gain
  if(record.paged) {
    place=new Uint16Array(4*count)
    gain=new Uint8Array(4*count)
    for(let i=0;i<count;i++) {
      place[4*i+2]=data[cursor-count+i]
      for(let c=0;c<4;c++)gain[4*i+c]=data[cursor+c*count+i]
    }
    cursor+=4*count
    // From 1/32 of a texel to the range of the attribute
    for(let c=0;c<2;c++) restore(place,c,4,count,65535/(32*side))
  }
  const index=count<65536 ? new Uint16Array(length) : new Uint32Array(length)
  restore(index,0,1,length,1)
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
  g.computeBoundingSphere()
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

const exhibitPars=/* glsl */ `
  varying vec4 tint;
  varying vec3 point;
  uniform float night;
  uniform highp sampler2D cells;
  uniform vec4 wash[LIGHT_COUNT];
  uniform float falloff[LIGHT_COUNT];
  #ifdef BONE
    // Sample in object space so the fine speckle follows the curved ribs.
    // Fade each octave once its period approaches a screen pixel.
    float fleck(vec3 p){
      vec3 q=fract(p*vec3(.1031,.1030,.0973));
      q+=dot(q,q.yzx+33.33);
      return fract((q.x+q.y)*q.z);
    }
    float mottling(vec3 p,float footprint){
      if(footprint>=1.)return 0.;
      vec3 ij=floor(p),t=fract(p);
      t=t*t*(3.-2.*t);
      float a=mix(fleck(ij),fleck(ij+vec3(1,0,0)),t.x);
      float b=mix(fleck(ij+vec3(0,1,0)),fleck(ij+vec3(1,1,0)),t.x);
      float c=mix(fleck(ij+vec3(0,0,1)),fleck(ij+vec3(1,0,1)),t.x);
      float d=mix(fleck(ij+vec3(0,1,1)),fleck(ij+vec3(1)),t.x);
      return (mix(mix(a,b,t.y),mix(c,d,t.y),t.z)-.5)*(1.-smoothstep(.3,1.,footprint));
    }
  #endif
  vec3 ceilingLight(vec3 n,vec3 v,vec3 albedo,float access) {
    ivec2 cell=ivec2(floor(point.xz+vec2(10.,36.)));
    if(point.y< -1.05)cell.y+=96;
    ivec4 lamps=ivec4(texelFetch(cells,cell,0)*255.+.5);
    float lit=0.,spec=0.;
    #ifdef ALLOY
      const float gloss=55.,strength=.34;
    #else
      const float gloss=22.,strength=.047;
    #endif
    for(int i=0;i<4;i++) {
      int id=lamps[i];
      vec4 source=wash[id];
      vec3 delta=source.xyz-point;
      float d2=max(.0001,dot(delta,delta));
      vec3 l=delta*inversesqrt(d2);
      float cut=max(0.,1.-d2*falloff[id]);
      float light=source.w*cut*cut/(d2+1.25);
      float nl=max(0.,dot(n,l));
      lit+=light*(.14+.86*nl);
      vec3 h=l+v;
      h*=inversesqrt(max(1.e-10,dot(h,h)));
      spec+=light*nl*pow(max(0.,dot(n,h)),gloss);
    }
    vec3 warm=vec3(1.,.755,.562)*(1.-.32*night);
    return warm*access*(lit*albedo+strength*spec);
  }
`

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
  surface.onBeforeCompile=function(shader) {
    Object.assign(shader.uniforms,this.uniforms)
    shader.vertexShader=/* glsl */ `
      attribute vec4 finish;
      varying vec4 tint;
      varying vec3 point;
    `+shader.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      tint=finish;
      point=position;
    `)
    shader.fragmentShader=exhibitPars+shader.fragmentShader.replace('#include <color_fragment>',`
      #include <color_fragment>
      diffuseColor.rgb*=sRGBTransferEOTF(tint).rgb;
      #ifdef BONE
        float footprint=length(fwidth(point));
        float patina=.27*mottling(point*13.,13.*footprint)+.17*mottling(point*66.,66.*footprint)
                    +.26*mottling(point*340.,340.*footprint);
        diffuseColor.rgb*=1.+patina*vec3(.67,.9,1.15);
        float localAccess=.43+.57*tint.a;
      #else
        float localAccess=.24+.76*tint.a;
      #endif
    `).replace('#include <lights_fragment_end>',`
      #ifndef USE_SHADOWMAP
        // Without a roof depth test an unshadowed sun reaches the basement.
        reflectedLight.directDiffuse=vec3(0.);
        reflectedLight.directSpecular=vec3(0.);
      #endif
      // Occlude fill and sky before the campus shader adds the baked bounce.
      // The latter already accounts for the geometry around each texel.
      irradiance*=localAccess;
      iblIrradiance*=localAccess;
      radiance*=mix(1.,localAccess,.48);
      vec3 exhibitNormal=(vec4(normal,0.)*viewMatrix).xyz;
      vec3 exhibitView=normalize((vec4(vViewPosition,0.)*viewMatrix).xyz);
      totalEmissiveRadiance+=ceilingLight(exhibitNormal,exhibitView,material.diffuseColor,localAccess);
      #include <lights_fragment_end>
    `)
  }
  return surface
}

// A pane in a closed roof shows the sky and no lamp: by day, in the evening and
// at night. The plans give such a lamp the finish of gloss.
export const SKYLIGHT=[[.47,.47,.47],[.62,.45,.36],[.009,.013,.021]]
const sky=SKYLIGHT.map(c=>`vec3(${c})`)
const vertexShader=/* glsl */ `
  #include <fog_pars_vertex>
  attribute vec4 finish;
  varying vec4 tint;
  varying vec3 face,eye,point;
  #ifdef SKYLIT
    attribute vec4 grain;
    varying float kind;
  #endif
  void main(){
    #ifdef SKYLIT
      kind=mod(floor(grain.x*255.+.5),32.);   // above: the traces
    #endif
    tint=finish;
    face=normal;
    point=position;
    eye=cameraPosition-(modelMatrix*vec4(position,1.)).xyz;
    vec4 mvPosition=modelViewMatrix*vec4(position,1.);
    gl_Position=projectionMatrix*mvPosition;
    #include <fog_vertex>
  }
`

const fragmentShader=/* glsl */ `
  #include <fog_pars_fragment>
  varying vec4 tint;
  varying vec3 face,eye,point;
  uniform float sunset,night,lens;
  ${reflectionShader}
  #ifdef SKYLIT
    varying float kind;
    uniform float skylight;
  #endif
  #ifdef ROOM
    uniform float lamps;
    ${roomViewShader}
  #endif
  void main(){
    vec3 color=sRGBTransferEOTF(tint).rgb;
    float alpha=1.;
    #ifdef LAMP
      vec3 light=vec3(lens);
      #ifdef SKYLIT
        if (abs(kind-skylight)<.5) light=mix(mix(${sky[0]},${sky[1]},sunset),${sky[2]},night);
      #endif
      color*=light;
    #else
      vec3 n=normalize(face)*(gl_FrontFacing?1.:-1.);
      vec3 v=normalize(eye);
      vec3 ray=reflect(-v,n);
      vec3 sky=mix(vec3(.30,.46,.70),vec3(.58,.36,.21),sunset);
      vec3 fallback=mix(vec3(.065,.055,.043),sky,smoothstep(-.16,.23,ray.y))*(1.-.94*night);
      vec3 env,film=vec3(.11);
      float mirror=.81;
      #ifdef ROOM
        // Partitions mirror the room and are no brighter than it, the panes of
        // the facade mirror the campus. A picture taken in the middle of the
        // room does not fit the wall behind the glass, so a partition keeps
        // it soft and faint even where glass would mirror all.
        if (tint.a<.5) {
          mirror=.3;
          env=roomView(roomAxes(point),roomAxes(ray),2.);
          film=roomView(roomAxes(point),roomAxes(n),5.)*.3;
        } else
      #endif
      env=localEnvironment(ray,1.2,fallback);
      #ifdef PROXY
        color=mix(mix(vec3(.023,.035,.045),vec3(.087,.062,.046),sunset),vec3(.115,.078,.044),night)+.22*env;
      #else
        float fresnel=pow(1.-clamp(dot(v,n),0.,1.),5.);
        color=mix(color*film,env,.61+.38*fresnel);
        alpha=mix(.105,mirror,fresnel);
      #endif
    #endif
    gl_FragColor=vec4(color,alpha);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    #include <fog_fragment>
  }
`

export function material(type,shared,lighting) {
  if(type==='Surface'||type==='Alloy'||type==='Bone')return exhibit(type,shared,lighting)
  const glass=type==='Glass'
  const defines={[type.toUpperCase()]:1}
  if (glass && shared.roomMap) defines.ROOM=1
  if (type==='Lamp' && shared.skylight) defines.SKYLIT=1
  return new T.ShaderMaterial({
    name:'Beaty '+type, vertexShader,fragmentShader,defines,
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
    shared.sunset.value=key==='gold'?1:0
    shared.night.value=key==='night'?1:0
    // Brightness of the luminaires themselves.
    shared.lens.value=key==='night'?1.85:3.6
    selectLight?.(key)
  }
  setSky(state.light)
  // With ?fast=1, see kinds.js. The number of lamps stands in the shaders. The
  // metals have the shader of the other surfaces.
  offer('museum',lamps=>{
    const lights=lighting(Array.from({length:Number(lamps)},()=>[0,-1e4,0,0,1]))
    const plain={position:'f32x3',normal:'i8x3n',finish:'u8x4n'}, bone=material('Bone',shared,lights)
    bone.userData.vertexLight=!!features.atlas
    return [
      ...['Surface','Lamp'].map(type=>standIn('Museum '+type,material(type,shared,lights),plain,{casts:true,lit:true})),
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
    const [packets,baked]=await Promise.all([
      Promise.all(index.meshes.map(mesh=>unpack(root+mesh.file,priority))),
      features.atlas ? unpack(root+'BonesLight.bin?v='+atlasVersion,priority).catch(fallback) : null,
    ])
    group.position.fromArray(index.origin)
    lightingData=lighting(index.lights)
    for(const [i,record] of index.meshes.entries()) {
      const g=geometry(record,packets[i],index.units)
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
          restore:async()=>geometry(record,await unpack(root+record.file,2),index.units)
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
  async function update(point) {
    const x=point.x-pivot.x,z=point.z-pivot.z
    const forward=x*sin+z*cos
    const distance=Math.hypot(Math.max(0,Math.abs(x*cos-z*sin)-6.8),
      Math.max(0,-forward,forward-55.42))
    // A film that names its houses has the museum by name, however far it is.
    const named=housed(), radius=named ? named.has('BETY') ? Infinity : -Infinity : levels?.museum ?? 160
    if(distance>radius+40 && group.visible)release()
    proxy.visible=!group.visible && distance<(state.distant?780:590)
    if(distance>radius||group.visible)return
    pending??=load(distance<54?0:1).catch(error=>{
      release()
      proxy.visible=true
      throw error
    }).finally(()=>{pending=null})
    await pending
  }
  return {group,setSky,update,ready:()=>group.visible}
}
