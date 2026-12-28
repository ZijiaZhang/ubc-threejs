import * as T from 'three'
import { inView, json, unpack } from './assets.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { gpuMode } from './gpu-mode.js'
import { levels } from './lod.js'
import { leafLighting } from './leaf-light.js'
import { plantBatch, sizePlantBatch } from './trees.js'
import { sameInstances } from './plant-geometry.js'
import { contactSpots, SPOTS } from './contact-spots.js'
import { offer, standIn } from './kinds.js'
import { sameLens, stays } from './film-shelf.js'

const path='./beds/'
const baseBudget=mobile ? 100000 : 1050000
const maxBudget=gpuMode ? mobile ? 550000 : 1550000 : baseBudget

function prototype(buffer,{n,faces}) {
  const g=new T.BufferGeometry(), start=faces*6
  g.setIndex(new T.BufferAttribute(new Uint16Array(buffer,0,faces*3),1))
  g.setAttribute('position',new T.BufferAttribute(new Int16Array(buffer,start,3*n),3,true))
  g.setAttribute('normal',new T.BufferAttribute(new Int8Array(buffer,start+6*n,3*n),3,true))
  g.setAttribute('pigment',new T.BufferAttribute(new Uint8Array(buffer,start+9*n,4*n),4,true))
  return g
}

// Keep the same footprint from above and from either side of the path.
// Each projection comes from a different depth pass over the Blender mesh.
function projections(span) {
  const g=new T.BufferGeometry(), p=[],uv=[],normals=[],index=[]
  for(const [i,[u,v,w]] of [[0,1,2],[2,1,0],[0,2,1]].entries()) {
    for(const [x,y] of [[0,0],[1,0],[1,1],[0,1]]) {
      const xyz=[0,0,0]
      xyz[u]=(x-.5)*span
      xyz[v]=(y-.5)*span
      p.push(...xyz)
      xyz[w]=span*.45
      normals.push(...new T.Vector3(...xyz).normalize().toArray())
      uv.push(x,(i+y)/3)
    }
    const j=i*4
    // Only XY has positive winding toward the projection axis.
    if(i===0) index.push(j,j+1,j+2,j,j+2,j+3)
    else index.push(j,j+2,j+1,j,j+3,j+2)
  }
  g.setAttribute('position',new T.Float32BufferAttribute(p,3))
  g.setAttribute('normal',new T.Float32BufferAttribute(normals,3))
  g.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
  g.setIndex(index)
  return g
}

function foliage(map,range,transmission) {
  const m=new T.MeshLambertMaterial({side:T.DoubleSide,map,alphaTest:map ? .23 : 0})
  if (gpuMode) m.userData.bed={range,transmission}
  m.customProgramCacheKey=()=>map?'bed-view':'bed-leaf'
  // For the numbers in here see `bed` in gpu-plants.js.
  m.onBeforeCompile=shader=>{
    shader.vertexShader='varying vec3 vOwn; varying float vInside;\n'+shader.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      vec3 root=instanceMatrix[3].xyz;
      float patch_=.5+.5*sin(root.x*.9+1.3*sin(root.z*.7));
      vOwn=mix(vec3(.80,.86,.84),vec3(1.18,1.10,.94),mix(fract(dot(root.xz,vec2(5.412,7.831))),patch_,.5))*(1.+.25*position.y);
      vInside=${map ? 'position.y' : 'mix(.40,1.,smoothstep(.12,.62,length(position*vec3(1.,.8,1.)+vec3(0.,.38,0.))))'};
    `)
    shader.fragmentShader='varying vec3 vOwn; varying float vInside;\n'+leafLighting(shader.fragmentShader,false).replace('#include <lights_fragment_end>',`
      #include <lights_fragment_end>
      float inside=${map ? 'mix(.45,1.,smoothstep(-.5,.12,vInside))' : 'vInside'};
      reflectedLight.indirectDiffuse*=inside;
      reflectedLight.directDiffuse*=.7+.3*inside;
    `)
    if(map) {
      shader.uniforms.bedRange=range
      shader.uniforms.bedTransmission={value:transmission}
      shader.fragmentShader='uniform float bedRange,bedTransmission;\n'+shader.fragmentShader.replace(
        '#include <map_fragment>',`
          vec4 tint=texture2D(map,vMapUv);
          tint.rgb/=max(tint.a,.001);
          diffuseColor.rgb*=tint.rgb*tint.rgb*vOwn;
          diffuseColor.a*=tint.a;
          float fade=smoothstep(.84*bedRange,bedRange-1.,length(vViewPosition));
          if(fade>fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.005837))))) discard;
        `)
    } else {
      // Blender's LeafTint alpha controls transmitted sunlight. Stems are
      // opaque and must not be discarded when that channel is zero.
      shader.vertexShader='attribute vec4 pigment; varying vec4 vPigment; varying vec3 vOut;\n'+shader.vertexShader
        .replace('#include <color_vertex>',`vPigment=vec4(pigment.rgb*pigment.rgb,pigment.a);
          // Stems are grey brown. The hearts of flowers let no light through either.
          float leafy=step(.002,pigment.a);
          if (leafy<.5 && vPigment.r<.12) vPigment.rgb=vec3(.060,.052,.042)*mix(.55,1.,smoothstep(-.5,0.,position.y));
        `)
        .replace('#include <defaultnormal_vertex>',`
          #include <defaultnormal_vertex>
          vOut=mat3(viewMatrix)*(mat3(instanceMatrix)*(position+vec3(0.,.35,0.)));
        `)
      shader.fragmentShader='varying vec4 vPigment; varying vec3 vOut;\n'+shader.fragmentShader
        .replace('#include <color_fragment>','diffuseColor.rgb*=vPigment.rgb*mix(vec3(1.),vOwn,step(.002,vPigment.a));')
        .replace('#include <normal_fragment_maps>','#include <normal_fragment_maps>\n normal=normalize(mix(normal,normalize(vOut),.40));')
    }
    shader.fragmentShader=shader.fragmentShader.replace('#include <lights_fragment_begin>',`
      leafT=diffuseColor.rgb*${map?'bedTransmission':'vPigment.a'};
      #include <lights_fragment_begin>
    `)
  }
  return m
}

function filtered(map) {
  map.magFilter=T.LinearFilter
  map.minFilter=T.LinearMipmapLinearFilter
  map.generateMipmaps=true
  map.needsUpdate=true
  return map
}

const matrix=new T.Matrix4()
const sourceID=root=>root.id
function upload(mesh,list) {
  const visible=mesh.visible
  sizePlantBatch(mesh,list.length)
  if(!mesh.visible) return visible
  if(sameInstances(mesh,list,sourceID)) return !visible
  for(let i=0;i<mesh.count;i++) {
    const {x,y,z,words,offset:k}=list[i]
    const angle=words[k+4]*Math.PI/32768,c=Math.cos(angle),s=Math.sin(angle)
    const a=words[k+5]/16384,b=words[k+6]/16384,d=words[k+7]/16384
    matrix.set(a*c,0,d*s,x, 0,b,0,y, -a*s,0,d*c,z, 0,0,0,1)
    mesh.setMatrixAt(i,matrix)
  }
  mesh.instanceMatrix.clearUpdateRanges()
  mesh.instanceMatrix.addUpdateRange(0,16*mesh.count)
  mesh.instanceMatrix.needsUpdate=true
  mesh.computeBoundingSphere()
  return true
}

export async function createGardenBeds(scene,camera) {
  const {models,size,cells}=await json(path+'index.json')
  const group=new T.Group(), range={value:0}
  group.name='GardenBeds'
  scene.add(group)
  const leaves=features.plants ? foliage(null,range) : null
  // With ?fast=1, see kinds.js. All cards have one shader.
  offer('bed',()=>leaves ? [standIn('Garden bed',leaves,{position:'i16x3n',normal:'i8x3n',pigment:'u8x4n'},{instances:true,casts:!mobile})] : [])
  offer('bed-card',()=>{
    const material=foliage(filtered(new T.DataTexture(new Uint8Array(12),1,3)),range,models[0].transmission)
    const card={position:'f32x3',normal:'f32x3',uv:'f32x2'}, list=[standIn('Garden card',material,card,{instances:true,casts:true})]
    if(mobile && features.plants && features.shadows) list.push(standIn('Garden card • sun',material,card,{instances:true,casts:true,receives:false,layer:1}))
    return list
  },{once:true})
  const resources=new Map()
  function once(file,decode) {
    if(!resources.has(file)) resources.set(file,unpack(path+file+'.bin?v=level2').then(decode)
      .catch(e=>{resources.delete(file);throw e}))
    return resources.get(file)
  }
  function batch(m,g,material,near) {
    const capacity=near ? Math.min(m.count,Math.floor(maxBudget/m.faces)) : m.count
    const mesh=plantBatch(g,material,capacity)
    mesh.name=m.name+(near?'':' • distance')
    mesh.receiveShadow=true
    mesh.castShadow=!mobile || !near
    group.add(mesh)
    return mesh
  }
  for(const m of models) {m.near=[];m.far=[]}
  const last=new T.Vector3(Infinity,0,0), stain=contactSpots(group)
  let roots=[],budget,nearRange,yaw,lens,lastDetail,nextID=0

  // Stream by position, never by heading. The small packed rows and shared
  // prototype buffers stay cached, but only nearby plants enter the draw lists.
  async function prepare(point,distant,high) {
    const radius=distant?140:92
    const close=mobile?(high?16:12):(high?26:18)
    const tiles=await Promise.all(cells.map(([name,x,z])=>{
      const d=Math.hypot(Math.max(x-point.x,point.x-x-64,0),Math.max(z-point.z,point.z-z-64,0))
      if(d<=radius+12) return once(name,data=>{
        const first=nextID
        nextID+=data.byteLength/16
        return {x,z,first,words:new Uint16Array(data)}
      })
    }))
    const next=[],near=new Set(),far=new Set()
    for(const tile of tiles) if(tile) {
      const {words}=tile
      for(let k=0;k<words.length;k+=8) {
        const id=words[k],x=tile.x+(words[k+1]+.5)/1024,y=words[k+2]/512,z=tile.z+(words[k+3]+.5)/1024
        const distance=Math.hypot(x-point.x,z-point.z)
        if(distance>radius+12) continue
        const scale=Math.max(words[k+5],words[k+6],words[k+7])/16384
        const reach=close*Math.min(1,.38+.59*scale)
        next.push({x,y,z,words,offset:k,id:tile.first+k/8,model:models[id],reach})
        far.add(id)
        if(features.plants && distance<=reach*(levels?levels.bed/close:1)+12) near.add(id)
      }
    }
    await Promise.all([
      ...Array.from(near,id=>once('m'+id,data=>{
        const m=models[id]
        m.full=batch(m,prototype(data,m),leaves,true)
      })),
      ...Array.from(far,id=>once('v'+id,data=>{
        const m=models[id]
        const map=filtered(new T.DataTexture(new Uint8Array(data),size,3*size))
        m.view=batch(m,projections(m.span),foliage(map,range,m.transmission),false)
        // Reuse the three surveyed projections for the high-detail plants'
        // shadows. Far plants already draw these same six triangles once.
        if(mobile && features.plants && features.shadows) {
          m.shadow=batch(m,m.view.geometry,m.view.material,true)
          m.shadow.name=m.name+' • sun'
          m.shadow.layers.set(1)
          m.shadow.castShadow=true
          m.shadow.receiveShadow=false
        }
      })),
    ])
    roots=next
    budget=high ? 1 : .62
    nearRange=close
    range.value=radius
    last.x=Infinity
  }

  function update() {
    const eye=camera.position,f=camera.projectionMatrix.elements[0]
    if(lastDetail===levels && last.distanceToSquared(eye)<(stays()?2.2:.36) && Math.abs(camera.rotation.y-yaw)<.1 && sameLens(lens,f)) return false
    lastDetail=levels
    const reach=levels?levels.bed/nearRange:1
    last.copy(eye)
    yaw=camera.rotation.y
    lens=f
    for(const m of models) m.near.length=m.far.length=0
    const close=[], spots=[]
    for(const root of roots) {
      const {x,z,model:m}=root
      const d=Math.hypot(x-eye.x,z-eye.z)
      if(d>range.value) continue
      // The packed height lies a hand's breadth below the soil.
      if(d<SPOTS) spots.push(root.spot??={key:root.id,x,y:root.y+.04,z,size:Math.max(root.words[root.offset+5],root.words[root.offset+7])/18800,turn:root.words[root.offset+4]*Math.PI/32768})
      const front=mobile ? inView(camera,x,z,x,z,2+.14*d) :
        d<=8 || inView(camera,x,z,x,z,4+.18*d)
      // Retain a cheap casting ring behind the viewer on iOS, without
      // spending the near-detail budget on flowers outside the view.
      if(!front && d>8) continue
      if(front && d<nearRange*reach+1 && m.full && d<=root.reach*reach+(root.full?1:0)) {
        root.rank=d-(root.full ? .75 : 0)
        close.push(root)
      } else {
        root.full=false
        m.far.push(root)
      }
    }
    // Preserve the entire planted bed when a dense patch exhausts the near
    // budget. Retain full geometry for the closest plants first.
    close.sort((a,b)=>a.rank-b.rank)
    const area=reach<1 ? Math.max(.35,reach*reach) : 1+(reach-1)*(mobile?10:1)
    let remaining=Math.floor(budget*Math.min(maxBudget,baseBudget*area))
    // Reserve a six-triangle projection for every visible root first.
    // Promoting one only costs the extra faces above that projection.
    const card=mobile ? 6 : 0
    if(mobile) remaining-=card*(close.length+models.reduce((n,m)=>n+m.far.length,0))
    for(const root of close) {
      const m=root.model
      const extra=m.faces-card
      root.full=extra<=remaining
      if(root.full) {m.near.push(root);remaining-=extra}
      else m.far.push(root)
    }
    stain(spots,eye)
    let changed=false
    for(const m of models) {
      if(m.full && upload(m.full,m.near) && m.full.castShadow) changed=true
      if(m.shadow && upload(m.shadow,m.near)) changed=true
      if(m.view && upload(m.view,m.far)) changed=true
    }
    return changed
  }
  return {prepare,update}
}
