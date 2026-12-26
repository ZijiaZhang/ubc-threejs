// Only with ?fast=1 and WebGPU. The page makes most of its content while the
// visitor walks, and each new kind of it (a material with a vertex layout) needs
// a shader that nobody has compiled yet. Here every module that makes content
// says how its kinds look before any of them is there: a stand-in, a mesh of
// three corners in one point with the module's own material and the layout of
// its real meshes. gpu-prepare.js draws them behind the loading screen.
//
// Which kinds there are, and how near each comes to every starting place, stands
// in shader-kinds.json, made from the campus data by
// tools/shader-kinds.mjs. A key is the name given to offer(), and behind a
// slash what the maker is told: "site/paver".
import {
  BufferAttribute, BufferGeometry, Color, InstancedBufferAttribute, InstancedBufferGeometry, InstancedInterleavedBuffer, InstancedMesh,
  InterleavedBufferAttribute, Mesh,
} from 'three'
import { fast } from './fast.js'

const makers=new Map()
// make(rest) returns the stand-ins of the kind, or a promise for them, [] if this
// visitor's device or settings have none, and nothing if it cannot tell yet
// (asked again later). once: their materials are for this alone, the real mesh
// comes with materials of its own and finds the shaders by their text.
export function offer(family,make,{once=false}={}) {
  if (fast) makers.set(family,{make,once})
}
export async function standIns(key) {
  const cut=key.indexOf('/'), maker=makers.get(cut<0 ? key : key.slice(0,cut))
  const list=await maker?.make(cut<0 ? '' : key.slice(cut+1))
  if (maker?.once) for (const mesh of list ?? []) mesh.userData.once=true
  return list
}

const types={f32:Float32Array,i8:Int8Array,u8:Uint8Array,i16:Int16Array,u16:Uint16Array}
function attribute(text,Type) {
  const [,type,size,normal]=text.match(/^([fiu]\d+)x(\d)(n?)$/)
  return new Type(new types[type](3*size),Number(size),!!normal)
}
// layout: {position:'f32x3',normal:'i8x3n'}, as the real mesh has it before the
// renderer sees it.
export function corners(layout) {
  const g=new BufferGeometry()
  for (const key in layout) g.setAttribute(key,attribute(layout[key],BufferAttribute))
  g.setIndex(new BufferAttribute(new Uint16Array([0,1,2]),1))
  return g
}
// each: the same for attributes that change per instance.
// row: names of four numbers each that stand behind one another in one buffer,
// once per instance. instances: an InstancedMesh, colors: with a colour for each.
// lit: the light map's coordinates arrive later and change the layout.
export function standIn(name,material,layout,{each,row,instances=false,colors=false,casts=false,receives=true,lit=false,layer,also}={}) {
  const g=row ? new InstancedBufferGeometry().copy(corners(layout)) : corners(layout)
  for (const key in each) g.setAttribute(key,attribute(each[key],InstancedBufferAttribute))
  if (row) {
    g.instanceCount=1
    const data=new InstancedInterleavedBuffer(new Float32Array(4*row.length),4*row.length,1)
    row.forEach((key,k)=>g.setAttribute(key,new InterleavedBufferAttribute(data,4,4*k)))
  }
  const mesh=instances ? new InstancedMesh(g,material,1) : new Mesh(g,material)
  if (colors) mesh.setColorAt(0,new Color())
  return dress(mesh,{name,casts,receives,lit,layer,also})
}
// The same for a mesh or geometry that a module made itself.
export function dress(mesh,{name=mesh.name,casts=false,receives=true,lit=false,layer,also}={}) {
  mesh.name=name
  mesh.castShadow=casts
  mesh.receiveShadow=receives
  if (layer!==undefined) mesh.layers.set(layer)
  if (also!==undefined) mesh.layers.enable(also)
  mesh.userData.lit=lit
  return mesh
}
