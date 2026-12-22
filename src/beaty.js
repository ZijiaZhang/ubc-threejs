import * as T from 'three'
import { reflectionShader } from './reflections.js'
import { json, unpack } from './assets.js'
import { mobile } from './device.js'
import { levels } from './lod.js'
import { registerAtlas } from './atlas-uv.js'
import { atlasUniforms, atlasFragment, atlasVertex } from './atlas-light.js'

const root='./beaty/'
const pivot=new T.Vector3(193.6621117,93.106,379.1004846)
const cos=.88294759,sin=.46947156

function geometry(record,buffer,units) {
  const count=record.vertices, length=3*record.triangles
  const data=new Uint8Array(buffer)
  if(data.length!==14*count+3*length) throw Error('博物馆分块尺寸不符')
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
  for(let i=0;i<count;i++) {
    const rgb=record.palette[data[cursor+i]]
    tint[4*i]=rgb[0]; tint[4*i+1]=rgb[1]; tint[4*i+2]=rgb[2]
    tint[4*i+3]=data[cursor+count+i]
  }
  cursor+=2*count
  const index=count<65536 ? new Uint16Array(length) : new Uint32Array(length)
  restore(index,0,1,length,1)
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(pos,3))
  g.setAttribute('normal',new T.BufferAttribute(normal,3,true))
  g.setAttribute('finish',new T.BufferAttribute(tint,4,true))
  g.setIndex(new T.BufferAttribute(index,1))
  g.computeBoundingSphere()
  if(mobile) {
    for(const attribute of [g.index,...Object.values(g.attributes)])
      attribute.onUpload(function(){this.array=null})
  }
  return g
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

const vertexShader=/* glsl */ `
  #include <fog_pars_vertex>
  attribute vec4 finish;
  #ifdef LIGHT_COUNT
    attribute vec3 atlasUV;
    varying highp vec3 vAtlasUV;
    flat varying highp float vAtlasBase;
  #endif
  varying vec4 tint;
  varying vec3 point,face,eye;
  void main(){
    tint=finish;
    #ifdef LIGHT_COUNT
      ${atlasVertex}
    #endif
    point=position;
    face=normal;
    eye=cameraPosition-(modelMatrix*vec4(position,1.)).xyz;
    vec4 mvPosition=modelViewMatrix*vec4(position,1.);
    gl_Position=projectionMatrix*mvPosition;
    #include <fog_vertex>
  }
`

const fragmentShader=/* glsl */ `
  #include <fog_pars_fragment>
  varying vec4 tint;
  varying vec3 point,face,eye;
  uniform float sunset,night;
  ${reflectionShader}
  #ifdef LIGHT_COUNT
    ${atlasFragment}
    uniform highp sampler2D cells;
    uniform vec4 wash[LIGHT_COUNT];
    uniform float falloff[LIGHT_COUNT];
  #endif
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
  vec3 reflection(vec3 ray,float blur) {
    vec3 sky=mix(vec3(.30,.46,.70),vec3(.58,.36,.21),sunset);
    vec3 fallback=mix(vec3(.065,.055,.043),sky,smoothstep(-.16,.23,ray.y))*(1.-.94*night);
    return localEnvironment(ray,blur,fallback);
  }
  void main(){
    vec3 n=normalize(face)*(gl_FrontFacing?1.:-1.);
    vec3 v=normalize(eye);
    vec3 color=sRGBTransferEOTF(tint).rgb;
    float alpha=1.;
    #if defined(GLASS) || defined(PROXY)
      float fresnel=pow(1.-clamp(dot(v,n),0.,1.),5.);
      vec3 env=reflection(reflect(-v,n),1.2);
      #ifdef PROXY
        color=mix(mix(vec3(.023,.035,.045),vec3(.087,.062,.046),sunset),vec3(.115,.078,.044),night)+.22*env;
      #else
        color=mix(color*.11,env,.61+.38*fresnel);
        alpha=mix(.105,.81,fresnel);
      #endif
    #elif defined(LAMP)
      color*=3.6-1.75*night;
    #elif defined(LIGHT_COUNT)
      // The upper gallery uses daylight from the long glazed walls. The
      // subterranean collection floor is lit by the imported ceiling grid.
      float gallery=smoothstep(-2.2,.5,point.y);
      vec3 day=mix(vec3(.34,.40,.49),vec3(.48,.29,.18),sunset);
      vec3 sky=mix(day,vec3(.013,.021,.047),night);
      float access=.24+.76*tint.a;
      #ifdef BONE
        float footprint=length(fwidth(point));
        float patina=.27*mottling(point*13.,13.*footprint)+.17*mottling(point*66.,66.*footprint)
                    +.26*mottling(point*340.,340.*footprint);
        color*=1.+patina*vec3(.67,.9,1.15);
        access=.43+.57*tint.a;
      #endif
      vec3 ambient=vec3(.156,.131,.107)+gallery*sky*(.68+.3*n.y+.27*abs(dot(n,vec3(-.883,0.,.469))));
      // The scan supplies local occlusion until the indirect light arrives.
      // Retain the actual ceiling lights, even in the underground gallery.
      vec4 incident;
      float blend=sampleAtlas(length(eye),incident);
      ambient=mix(ambient*access,(.08+.92*incident.a)*gallery*sky+.25*incident.rgb*incident.rgb*atlasBounce,blend);
      ivec2 cell=ivec2(floor(point.xz+vec2(10.,36.)));
      if(point.y< -1.05)cell.y+=96;
      ivec4 lamps=ivec4(texelFetch(cells,cell,0)*255.+.5);
      float diffuse=0.,spec=0.;
      #ifdef ALLOY
        const float gloss=55.;
      #else
        const float gloss=22.;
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
        diffuse+=light*(.14+.86*nl);
        vec3 h=normalize(l+v);
        spec+=light*nl*pow(max(0.,dot(n,h)),gloss);
      }
      vec3 warm=vec3(1.,.755,.562)*(1.-.32*night);
      vec3 reflected=warm*spec;
      #ifdef ALLOY
        reflected=.34*reflected+.23*reflection(reflect(-v,n),3.)*color;
        color*=.69;
      #else
        reflected*=.047;
      #endif
      color=(ambient+warm*diffuse*access)*color+reflected*access;
    #endif
    gl_FragColor=vec4(color,alpha);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    #include <fog_fragment>
  }
`

function material(type,shared,lighting) {
  const glass=type==='Glass'
  const defines={[type.toUpperCase()]:1}
  if(type==='Surface'||type==='Alloy'||type==='Bone')defines.LIGHT_COUNT=lighting.wash.value.length
  const surface=new T.ShaderMaterial({
    name:'Beaty '+type, vertexShader,fragmentShader,defines,
    uniforms:{...T.UniformsUtils.clone(T.UniformsLib.fog),...shared,...lighting},
    side:glass?T.FrontSide:T.DoubleSide,fog:true,
    transparent:glass,depthWrite:!glass,
  })
  if(defines.LIGHT_COUNT) {
    Object.assign(surface.uniforms,atlasUniforms)
    surface.defaultAttributeValues.atlasUV=[0,0,0]
  }
  return surface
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
    sunset:{value:0},night:{value:0}}
  const proxy=distantPanes(shared)
  const group=new T.Group()
  group.name='Beaty Museum Interior'
  group.visible=false
  scene.add(group,proxy)
  const materials=new Map()
  let pending,lightingData
  function setSky(key) {
    shared.sunset.value=key==='gold'?1:0
    shared.night.value=key==='night'?1:0
  }
  setSky(state.light)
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
  }
  async function load(priority) {
    const index=await json(root+'index.json',priority)
    const packets=await Promise.all(index.meshes.map(mesh=>unpack(root+mesh.file,priority)))
    group.position.fromArray(index.origin)
    lightingData=lighting(index.lights)
    for(const [i,record] of index.meshes.entries()) {
      const g=geometry(record,packets[i],index.units)
      let start=0
      const finishes=record.groups.map(([type,count],slot)=>{
        if(record.name==='Bones' && type==='Surface')type='Bone'
        if(!materials.has(type))materials.set(type,material(type,shared,lightingData))
        g.addGroup(start,count,slot)
        start+=count
        return materials.get(type)
      })
      const mesh=new T.Mesh(g,finishes)
      // Glass and emissive fixtures never sample diffuse irradiance.
      // Avoid evicting a gallery page just to shade an unused material.
      if(finishes.some(surface=>surface.defines.LIGHT_COUNT)) {
        registerAtlas(mesh,'beaty/'+record.file.slice(0,-4),{
          restore:async()=>geometry(record,await unpack(root+record.file,2),index.units)
        })
      }
      mesh.name='Beaty '+record.name
      mesh.renderOrder=record.name==='Glazing'?2:0
      group.add(mesh)
    }
    group.visible=true
    proxy.visible=false
  }
  async function update(point) {
    const x=point.x-pivot.x,z=point.z-pivot.z
    const forward=x*sin+z*cos
    const distance=Math.hypot(Math.max(0,Math.abs(x*cos-z*sin)-6.8),
      Math.max(0,-forward,forward-55.42))
    const radius=levels?.museum ?? 160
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
  return {group,setSky,update}
}
