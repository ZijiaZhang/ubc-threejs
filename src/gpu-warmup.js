import { BufferAttribute, BufferGeometry, Color, Group, InstancedMesh, Mesh } from 'three/webgpu'
import { mobile } from './device.js'
import { features } from './features.js'
import { fast } from './fast.js'

// Precompile upcoming LODs and lightmap layouts in the same pass as the
// visible scene. Using real (hidden) batches would upload every tree and
// allocate full instance buffers before the walk starts.
// What a sample stands for: a material with a vertex layout. Nothing for a mesh
// that cannot be sampled.
export function sampleKey(mesh,material,atlas) {
  const layout=[]
  for (const [name,a] of Object.entries(mesh.geometry.attributes)) {
    if (!a.array) return
    layout.push(name,a.array.constructor.name,a.itemSize,a.normalized)
  }
  return [material.id,mesh.receiveShadow,!!mesh.instanceColor,atlas,...layout].join('/')
}

// seen: the samples made so far by their keys. Returns the new sample, or
// nothing if there is one for this material and layout or none can be made.
export function sampler(samples,seen) {
  return function sample(mesh,material,atlas) {
    const {attributes,index}=mesh.geometry
    const key=sampleKey(mesh,material,atlas)
    if (key===undefined || seen.has(key)) return
    const g=new BufferGeometry()
    for (const [name,a] of Object.entries(attributes)) {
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
    } else if (features.atlas && mesh.geometry.attributes.finish && !mesh.geometry.attributes.atlasUV) {
      for (const m of [mesh.material].flat()) {
        // With ?fast=1 the ground too, whose light map arrives during the walk.
        if (fast ? /^(GPU site|GPU facade|Campus terrain)/.test(m.name) : m.name==='GPU site' || m.name==='GPU facade') sample(mesh,m,true)
      }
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
