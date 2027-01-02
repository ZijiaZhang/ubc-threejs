// One shared material family for every loose or built thing on the shore:
// driftwood, stones, rubble, stairs, towers, rafts, ships.
//
// Vertex attributes
//   ink         u8 x 4 normalised   colour (sRGB) and the code byte of the face:
//                                   bits 0-4 material, 5-6 grain axis, 7 moss
//   bakedLight  u8 x 4 normalised   bounce rgb, sky. Per vertex on unique
//                                   meshes, per instance on instanced ones.
//   uv          f32 x 2             only for grain axis 3 and for pictures
//   tint        u8 x 4 normalised   per instance: rgb 128 = 1, a = any number
//                                   that shifts the scan from piece to piece
// gpu-shore-skins.js holds the same shader.
import * as T from 'three'
import { fast } from './fast.js'
import { greySheet } from './shore-reliefs.js'
import { offer, standIn } from './kinds.js'

export const SKINS = ['driftwood','bark','cut end','squared timber','angular rubble','rounded stone',
  'board-marked concrete','painted concrete','rusted steel','painted metal','plain','rope','canvas',
  'grit fill','lamp','weed']

// tools/shore/skins/skins.py: slope across, slope down, brightness of
// 0 wood, 1 bark, 2 stone, 3 rust. Metres across and down, gain of the slope.
export const SKIN_SIZE=[[.6,1.2],[1,2],[.9,.9],[.8,.8]], SKIN_GAIN=[1.5,1.5,1.2,.7]
export const skins=greySheet('skins',[128,128,128])

const family = new Map()
// Stands in for the picture, so that a wall with one needs no other program.
// The renderer writes another shader for a picture without a filter, so with
// ?fast=1 its one point is filtered like a real picture and stays what it is.
export const noPicture=new T.DataTexture(new Uint8Array(4),1,1)
if (fast) noPicture.magFilter=noPicture.minFilter=T.LinearFilter
noPicture.needsUpdate=true

// instanced: the mesh is an InstancedMesh with a 'tint'.
// far: moved to the far plane and paled by the air, for ships.
// picture: a texture shown on material 7 from uv.
export function thingsMaterial({instanced=false,far=false,picture=null}={}) {
  const key=[instanced,far,picture?.uuid??''].join(':')
  if (family.has(key)) return family.get(key)
  const material=new T.MeshStandardMaterial({roughness:.86})
  family.set(key,material)
  material.name='Shore things'
  material.userData.vertexLight=true
  material.shoreThing={instanced,far,picture}
  return material
}



// With ?fast=1, see kinds.js: loose things as shore-things.js makes them, and on
// the beaches the built ones of shore-built.js, among them the towers with their
// painting and the ships.
offer('things',where=>{
  const body={position:'f32x3',normal:'i8x4n',ink:'u8x4n'}, worn={...body,uv:'f32x2'}, light={bakedLight:'u8x4n'}
  const loose=thingsMaterial({instanced:true}), each={...light,tint:'u8x4n'}
  const list=[body,worn].map(layout=>standIn('Shore things',loose,layout,{each,instances:true,casts:true}))
  if (where!=='shore') return list
  const picture=new T.Texture()
  picture.colorSpace=T.SRGBColorSpace
  picture.flipY=false
  const built=thingsMaterial()
  // The stones and benches of the built things throw a shadow also where the loose ones have none (gpu-one-kind.js goes by the name).
  const thrown=[body,worn].map(layout=>standIn('Shore built things',loose,layout,{each,instances:true,casts:true}))
  return [...list,...thrown,...[body,worn].map(layout=>standIn('Shore built',built,{...layout,...light},{casts:true})),
    standIn('Shore built with a picture',thingsMaterial({picture}),{...worn,...light},{casts:true}),
    standIn('Shore ship',thingsMaterial({far:true}),{...body,...light},{receives:false})]
})

