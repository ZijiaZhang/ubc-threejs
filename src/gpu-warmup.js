import {
  BufferAttribute, BufferGeometry, Color, Group, InstancedBufferAttribute, InstancedBufferGeometry, InstancedInterleavedBuffer, InstancedMesh,
  InterleavedBuffer, InterleavedBufferAttribute, Mesh,
} from 'three/webgpu'
import { mobile } from './device.js'
import { features } from './features.js'
import { fast } from './fast.js'
import { MIRROR } from './room-mirror.js'

// Precompile upcoming LODs and lightmap layouts in the same pass as the
// visible scene. Using real (hidden) batches would upload every tree and
// allocate full instance buffers before the walk starts.
// What a sample stands for: a material with a vertex layout. Nothing for a mesh
// that cannot be sampled.
export function sampleKey(mesh,material,atlas,casts) {
  if (fast) return fullKey(mesh,material,atlas,casts)
  const layout=[]
  for (const [name,a] of Object.entries(mesh.geometry.attributes)) {
    if (!a.array) return
    layout.push(name,a.array.constructor.name,a.itemSize,a.normalized)
  }
  return [material.id,mesh.receiveShadow,!!mesh.instanceColor,atlas,...layout].join('/')
}

// With ?fast=1: whether a mesh with this material can get the coordinates of the
// light map later, which changes its layout. Light that is kept in its corners
// stays there.
export const litLater=({attributes:{finish,atlasUV,bakedLight}},material)=>features.atlas && !!finish && !atlasUV && !bakedLight &&
  /^(GPU site|GPU facade|Campus terrain$|GPU Beaty (Surface|Alloy))/.test(material.name)
// With ?fast=1 the samples stand for everything that will come (gpu-prepare.js):
// also for its shadow and for the cameras that see it. A mesh that has the light
// map's coordinates already is the same as one that will get them.
const lightMap=(mobile ? 'Uint16Array' : 'Float32Array')+'/3/'+mobile
function fullKey(mesh,material,atlas,casts=mesh.castShadow) {
  const layout=[]
  for (const [name,a] of Object.entries(mesh.geometry.attributes)) {
    if (!a.array) return
    layout.push(name+'/'+a.array.constructor.name+'/'+a.itemSize+'/'+a.normalized+
      (a.isInstancedBufferAttribute || a.data?.isInstancedInterleavedBuffer ? '/each' : ''))
  }
  if (atlas) layout.push('atlasUV/'+lightMap)
  // Meshes come and go on the layer of the floor mirror with the walker's place.
  const seenBy=mesh.layers.mask&~(1<<MIRROR)
  return [material.id,mesh.isInstancedMesh ? mesh.instanceColor ? 'colours' : 'instances' : '',mesh.receiveShadow,casts,seenBy,...layout.sort()].join('/')
}
// The same layout with three corners and one instance.
function copyLayout(attributes,to) {
  const buffers=new Map()
  for (const [name,a] of Object.entries(attributes)) {
    const Type=a.array.constructor
    if (a.isInterleavedBufferAttribute) {
      const each=a.data.isInstancedInterleavedBuffer, {stride}=a.data
      if (!buffers.has(a.data)) buffers.set(a.data,each ? new InstancedInterleavedBuffer(new Type(stride),stride,1) : new InterleavedBuffer(new Type(3*stride),stride))
      to.setAttribute(name,new InterleavedBufferAttribute(buffers.get(a.data),a.itemSize,a.offset,a.normalized))
    } else if (a.isInstancedBufferAttribute) to.setAttribute(name,new InstancedBufferAttribute(new Type(a.itemSize),a.itemSize,a.normalized))
    else to.setAttribute(name,new BufferAttribute(new Type(3*a.itemSize),a.itemSize,a.normalized))
  }
}

// seen: the samples made so far by their keys. Returns the new sample, or
// nothing if there is one for this material and layout or none can be made.
export function sampler(samples,seen) {
  return function sample(mesh,material,atlas,casts=mesh.castShadow) {
    const {attributes,index}=mesh.geometry
    const key=sampleKey(mesh,material,atlas,casts)
    if (key===undefined || seen.has(key)) return
    const g=fast && mesh.geometry.isInstancedBufferGeometry ? new InstancedBufferGeometry() : new BufferGeometry()
    if (fast) {
      if (g.isInstancedBufferGeometry) g.instanceCount=1
      copyLayout(attributes,g)
    } else for (const [name,a] of Object.entries(attributes)) {
      const data=new a.array.constructor(3*a.itemSize)
      g.setAttribute(name,new BufferAttribute(data,a.itemSize,a.normalized))
    }
    if (atlas) {
      const uv=mobile ? new Uint16Array(9) : new Float32Array(9)
      g.setAttribute('atlasUV',new BufferAttribute(uv,3,mobile))
    }
    if (index) g.setIndex([0,1,2])
    const proxy=mesh.isInstancedMesh ? new InstancedMesh(g,material,1) : new Mesh(g,material)
    if (mesh.instanceColor) proxy.setColorAt(0,new Color())
    proxy.name='Warm '+mesh.name
    proxy.receiveShadow=mesh.receiveShadow
    proxy.frustumCulled=false
    if (fast) {
      proxy.castShadow=casts
      proxy.layers.mask=mesh.layers.mask
      // A room takes its materials and pictures along when it goes. A sample that
      // stayed would keep both in memory, one more set with every visit.
      material.addEventListener('dispose',function gone() {
        material.removeEventListener('dispose',gone)
        if (seen.get(key)===proxy) seen.delete(key)
        g.dispose()
      })
    }
    seen.set(key,proxy)
    samples.add(proxy)
    return proxy
  }
}

// twin: with ?fast=1, the other material of a street tile's pair, see gpu-renderer.js.
// seen: with ?fast=1 the gate goes on from these samples, see gpu-gate.js.
export function pipelineSamples(scene,twin,seen=new Map()) {
  const samples=new Group(), sample=sampler(samples,seen)
  scene.traverse(mesh=>{
    if (!mesh.isMesh || !mesh.layers.isEnabled(0)) return
    if (mesh.userData.oak || mesh.parent?.name==='Campus planting') {
      sample(mesh,mesh.material,false)
    } else if (fast) {
      // With ?fast=1 the ground too, whose light map arrives during the walk.
      for (const m of [mesh.material].flat()) if (litLater(mesh.geometry,m)) sample(mesh,m,true)
    } else if (features.atlas && mesh.geometry.attributes.finish && !mesh.geometry.attributes.atlasUV) {
      for (const m of [mesh.material].flat()) if (m.name==='GPU site' || m.name==='GPU facade') sample(mesh,m,true)
    }
    // A street tile changes to the other material of its pair as the walker
    // comes near or leaves. Both are made here, with and without a light map.
    // Only the tiles that props.js has measured can change.
    if (twin && mesh.userData.solidSite!==undefined) {
      for (const m of [mesh.material].flat()) {
        const other=twin(m)
        if (!other) continue
        sample(mesh,other,false)
        if (features.atlas && !mesh.geometry.attributes.atlasUV) sample(mesh,other,true)
      }
    }
  })
  return samples
}
