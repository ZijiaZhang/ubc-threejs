import * as T from 'three'
import { unpack } from './assets.js'
import { mobile } from './device.js'
import { skinMaps } from './room-skins.js'
import { startLook } from './tier.js'

// What the surfaces of the Beaty museum are made of. The mesh has only colours, so Skins.bin names a material for every vertex, with the
// axis of its grain, the piece it belongs to and its place between the edges of its face. The patterns are those of the rooms, room-skins.js.
// After photographs: smooth cast concrete with the holes of its formwork, polished concrete upstairs and under the whale, marbled sheet
// flooring between the cabinets, cabinets with a fine powder coat.
//   tile size along, across, layer, contrast
//   slope, how sharp lamps show in it, how strongly, unevenness of the gloss
//   clouds, difference between pieces, worn edges, dirt low on a wall
//   joints along, across, width, darkness
const CONCRETE=0, FLOOR=1, WOOD=2, GYPSUM=3, CLOTH=4, CARPET=5
const rows=[
  [.5,.5,GYPSUM,0,         0,22,1,0,        0,0,0,0,            0,0,0,0],        // plain: specimens, labels
  [2.71,2.71,CONCRETE,.20, .8,18,.8,.5,     .17,.08,0,.22,      2.44,2.44,.007,.5],   // concrete
  [3.4,3.4,FLOOR,.19,      .03,120,2.6,.75, .10,.05,0,0,        0,0,0,0],        // polished concrete
  [.62,.62,CARPET,.34,     .10,70,1.7,.5,   .12,.02,0,0,        0,0,0,0],        // marbled sheet
  [.5,.5,CARPET,.45,       1.2,10,.15,.1,   .10,.03,0,0,        0,0,0,0],        // carpet
  [.23,.23,GYPSUM,.07,     .28,45,1,.55,  .07,.10,.30,.25,    0,0,0,0],        // powder coat
  [.23,.23,GYPSUM,.07,     .25,50,1,.4,     .09,.06,.12,.15,    0,0,0,0],        // painted frames
  [2.4,1.2,WOOD,.05,       .05,60,1.2,.6,   .05,.05,0,0,        0,0,0,0],        // brushed steel
  [2.4,1.2,WOOD,.52,       .30,45,1.3,.6,   .05,.20,.10,0,      0,0,0,0],        // wood
  [.16,.16,CLOTH,.34,      1.2,10,.15,.1,   .09,.07,0,0,        0,0,0,0],        // cloth
  [.5,.5,GYPSUM,.06,       .30,24,1,.35,    .06,.03,.08,.14,    0,0,0,0],        // paint
  [.10,.10,CLOTH,.14,      .5,16,.6,.2,     .08,.12,.18,0,      0,0,0,0],        // the spine of a book
]
export const ROWS=4, KINDS=rows.length
// As vectors for the shader, see gpu-museum-skins.js.
export const skinList=()=>rows.flatMap(row=>Array.from({length:ROWS},(_,i)=>new T.Vector4(...row.slice(4*i,4*i+4))))

// Phones at Low and Medium keep the plain colours: no pictures, no longer shader.
export const textured=()=>!(mobile && ['low','balanced'].includes(startLook()?.lod))

// Meshes that have no surfaces of their own.
const bare=new Set(['Bones','Fixtures','Glazing'])
// The pictures, and the bytes of every mesh by its name. Nothing where something is missing: the museum then stays plain.
export function museumSkins(priority) {
  if (!textured()) return Promise.resolve(null)
  return Promise.all([skinMaps(),unpack('./beaty/Skins.bin?v=1',priority)]).then(([maps,bytes])=>({maps,bytes:new Uint8Array(bytes)}))
    .catch(error=>{console.warn('The museum stays without textures',error);return null})
}
export const museumMaps=()=>textured() ? skinMaps().catch(()=>null) : Promise.resolve(null)
// The bytes are four planes a mesh, in the order of index.json, each as differences.
export function skinPlaces(index) {
  const places=new Map();let at=0
  for (const {name,vertices} of index.meshes) if (!bare.has(name)) {places.set(name,at);at+=4*vertices}
  return {places,size:at}
}
export function dressMesh(g,record,skins) {
  if (!skins || bare.has(record.name)) return g
  const n=record.vertices, from=skins.places.get(record.name), out=new Uint8Array(4*n), {bytes}=skins
  for (let c=0;c<4;c++) for (let i=0,v=0,p=from+c*n;i<n;i++) out[4*i+c]=v=(v+bytes[p+i])&255
  const skin=new T.BufferAttribute(out,4,true)
  if (mobile) skin.onUpload(function(){this.array=null})
  // Beside the colour: the stand-in of the shader has the same order.
  const {position,normal,finish,...rest}=g.attributes
  g.attributes={position,normal,finish,skin,...rest}
  return g
}
