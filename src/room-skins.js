import * as T from 'three'
import { fast } from './fast.js'
import { onceUploaded } from './gpu-release.js'
import { roomFile } from './assets.js'
import { mobile } from './device.js'
import { smallTextures } from './detail-size.js'

// The materials of the rooms. Each is a few numbers on top of the shared tiles
// of tools/campus/room_skins.py, so a new building adds no textures. All
// lengths are metres along and across the grain, which the model states for
// every face as u, v or z of the building.
//   tile size along, across, layer, contrast
//   slope, roughness, gloss contrast, clouds
//   joints every, across every, width, darkness
//   what use has left: stains, scratches, dirt low on a wall, light on the relief
//   strips of the tile: first, height, how many; depth of the joints
//   metal, sheen of cloth, mirrors its room, difference between pieces
// A negative first joint staggers the pieces at random. Where strips are given,
// every piece shows one of them, so that neighbouring boards differ. Without
// strips the first number is the shift of every other course.
const CONCRETE=0, FLOOR=1, WOOD=2, GYPSUM=3, CLOTH=4, CARPET=5, CHIPS=7
const kinds={
  paint:   [.5,.5,GYPSUM,.05,    .35,.46,.12,.03,   0,0,0,0,             .015,.22,.35,.5,  0,0,0,.001,          0,0,.18,.02],
  gloss:   [.5,.5,GYPSUM,.02,    .05,.17,.07,.03,   0,0,0,0,             .02,.35,.2,0,     0,0,0,.001,          0,0,.8,.02],
  plaster: [.5,.5,GYPSUM,.09,    .5,.72,.2,.05,     0,0,0,0,             .02,.22,.5,.9,    0,0,0,.001,          0,0,.45,.03],
  polished:[3.4,3.4,FLOOR,.20,   .03,.16,.14,.10,   3.02,3.02,.004,.5,   .08,.45,.4,0,     0,0,0,.001,          0,0,1,.05],
  terrazzo:[.5,.5,CHIPS,.24,     .02,.15,.2,.05,    0,0,0,0,             .05,.45,.3,0,     0,0,0,.001,          0,0,1,0],
  stone:   [3.4,3.4,FLOOR,.24,   .04,.30,.2,.10,    0,0,0,0,             .06,.40,.3,0,     0,0,0,.001,          0,0,1,.10],
  concrete:[2.71,2.71,CONCRETE,.42,1.,.72,.5,.08,   2.44,1.22,.004,.45,  .07,.15,.4,1,     0,0,0,.002,          0,0,.5,.14],
  cast:    [2.71,2.71,CONCRETE,.66,1.,.72,.5,.08,   1.22,2.44,.004,.45,  .07,.15,.4,1,     0,0,0,.002,          0,0,.5,.14],
  block:   [.5,.5,CHIPS,.40,     1.6,.84,.3,.05,    .4,.1,.008,.55,      .05,.12,.5,1,     0,0,0,.004,          0,0,.45,.13],
  // The brick of the campus once more, see buildings.js, with its pale mortar
  brick:   [.5,.5,CHIPS,.30,     1.2,.84,.3,.05,    .228,.079,.009,-.3,  .05,.08,.4,1,     .5,0,0,.004,         0,0,.40,.20],
  tile:    [.5,.5,GYPSUM,.05,    .1,.16,.2,.04,     .6,.3,.004,.45,      .03,.2,.4,0,      0,0,0,.0015,         0,0,1,.07],
  glulam:  [3.2,1.28,WOOD,.62,   .35,.40,.2,.05,    -1.7,.042,.0006,.30, .03,.2,.3,.7,     0,.03125,8,.0006,    0,0,1,.34],
  boards:  [3.2,1.28,WOOD,.60,   .35,.34,.2,.05,    -2.6,.13,.0012,.45,  .03,.2,.25,.7,    .25,.125,2,.001,     0,0,1,.26],
  slats:   [3.2,1.28,WOOD,.55,   .4,.55,.35,.04,    -2.9,.043,.012,.88,  .02,.05,.1,.6,    0,.03125,8,.04,      0,0,.8,.30],
  veneer:  [2.4,1.2,WOOD,.34,    .2,.34,.2,.03,     -1e4,.6,0,0,         .02,.3,.4,.6,     .5,.5,1,.001,        0,0,1,.10],
  panels:  [2.4,1.2,WOOD,.44,    .2,.38,.2,.04,     -2.4,.6,.005,.75,    .02,.2,.4,.6,     .5,.5,1,.002,        0,0,1,.16],
  laminate:[.5,.5,GYPSUM,.03,    .08,.32,.08,.02,   0,0,0,0,             .01,.4,.3,.3,     0,0,0,.001,          0,0,.8,.03],
  fabric:  [.16,.16,CLOTH,.36,   1.6,.92,.3,.08,    0,0,0,0,             .05,.06,.25,.9,   0,0,0,.001,          0,.32,.3,.06],
  carpet:  [.5,.5,CARPET,.55,    2.2,.95,.2,.08,    .5,.5,.0015,.25,     .10,.05,.2,.9,    0,0,0,.001,          0,.18,.2,.07],
  // Moulded plastic and lacquer without the waves of a painted wall; paper
  satin:   [.5,.5,GYPSUM,.015,   .03,.40,.06,.015,  0,0,0,0,             .02,.16,.2,0,     0,0,0,.001,          0,0,.28,.02],
  sheet:   [.5,.5,GYPSUM,.02,    .05,.88,.08,.02,   0,0,0,0,             .015,.02,.1,0,    0,0,0,.001,          0,0,.1,.02],
  ribbed:  [.5,.5,CARPET,.5,     1.5,.90,.3,.10,    0,.024,.009,.6,      .10,.05,.2,.7,    0,0,0,.006,          0,.12,.3,.05],
  grooved: [2.71,2.71,CONCRETE,.25,.4,.50,.4,.06,   0,.07,.005,.6,       .06,.35,.3,.6,    0,0,0,.003,          0,0,.9,.05],
  steel:   [2.4,1.2,WOOD,.03,    .02,.30,.25,.03,   0,0,0,0,             .02,.5,.2,0,      .5,.5,1,.001,        1,0,1,.05],
  marble:  [1.6,1.6,CHIPS,2.2,   0,.15,.10,.04,     0,0,0,0,             .05,.45,.3,0,     0,0,0,.001,          0,0,1,0],
  rubber:  [.5,.5,CHIPS,.62,     .03,.27,.12,.02,   0,0,0,0,             .035,.40,.30,0,   0,0,0,.001,          0,0,.9,0],
  timber:  [3.2,1.28,WOOD,.85,   1.1,.78,.3,.12,    0,0,0,0,             .12,.10,.35,1,    0,0,0,.002,          0,0,.35,.22],
  // Slats on edge in front of a dark ground, drawn on one flat face. As solids
  // they flickered in stripes from the next room on. A joint deeper than 5 cm
  // is such a gap: its sides and its ground are found along the ray.
  laths:   [3.2,1.28,WOOD,.55,   .3,.50,.2,.05,     0,.152,.054,.93,     .02,.05,.1,.6,    .5,.125,4,.07,       0,0,.8,.30],
  battens: [3.2,1.28,WOOD,.50,   .3,.55,.2,.05,     0,.2,.15,.95,        .02,.05,.1,.6,    .5,.125,4,.12,       0,0,.6,.26],
  palings: [3.2,1.28,WOOD,.50,   .3,.50,.2,.05,     0,.125,.081,.95,     .02,.10,.2,.6,    .5,.125,4,.055,      0,0,.6,.26],
}
export const ROW=6      // numbers of a kind, in fours
// On white walls the reflection is hardly seen and costs a phone two reads.
const dull=new Set(['plaster','block','brick','concrete','cast','fabric','carpet','ribbed','timber'])
// Buildings whose finishes shine less than elsewhere: roughness and how much
// they mirror. The panorama of a room knows nothing of what stands in the way,
// so a window showed on every oiled panel and as white wedges on dark slate.
// Instead of numbers of its own a building may give a whole row.
const own={
  // Large tiles with open joints, no two quite alike, limescale and wear of a pool
  AQUA:{tile:[.5,.5,GYPSUM,.10,  .22,.24,.3,.08,    .6,.3,.005,.62,      .10,.3,.5,.2,    0,0,0,.0025,         0,0,1,.13]},
}
const calmer={
  ALRD:{veneer:[.6,.12],terrazzo:mobile ? [.55,.45] : [.22,1]},
  GWHB:{veneer:[.5,.4]},
  ANGU:{veneer:[.6,.2]},
}

export function skinRows(names,code) {
  return names.flatMap(name=>{
    const row=(own[code]?.[name] ?? kinds[name])?.slice(), calm=calmer[code]?.[name]
    if (!row) throw Error('Unknown room material: '+name)
    if (calm) [row[5],row[22]]=calm
    if (mobile) row[22]=dull.has(name) ? 0 : name==='paint' ? -row[22] : row[22]
    return Array.from({length:ROW},(_,i)=>new T.Vector4(...row.slice(4*i,4*i+4)))
  })
}

// The rows as a picture. As uniforms they would not leave room for the rest in
// the space that every phone has.
export function skinTable(rows) {
  const map=new T.DataTexture(new Float32Array(rows.flatMap(row=>row.toArray())),ROW,rows.length/ROW,T.RGBAFormat,T.FloatType)
  map.needsUpdate=true
  return map
}

// Every plane of a tile is a grey picture of its own, see room_skins.py.
async function tiles(name) {
  const file=name+(smallTextures ? '-s' : '')+'.webp', response=await fetch(roomFile(file))
  if (!response.ok) throw Error(file+' · HTTP '+response.status)
  const image=await createImageBitmap(await response.blob(),{premultiplyAlpha:'none',colorSpaceConversion:'none'})
  const n=image.width/4, layers=image.height/n, data=new Uint8Array(4*n*n*layers)
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=n
  const context=canvas.getContext('2d',{willReadFrequently:true,alpha:false})
  for (let layer=0;layer<layers;layer++) for (let plane=0;plane<4;plane++) {
    context.drawImage(image,-plane*n,-layer*n)
    const from=context.getImageData(0,0,n,n).data
    for (let i=0,to=4*layer*n*n+plane;i<from.length;i+=4,to+=4) data[to]=from[i]
  }
  image.close()
  canvas.width=canvas.height=0
  const map=new T.DataArrayTexture(data,n,n,layers)
  map.wrapS=map.wrapT=T.RepeatWrapping
  map.magFilter=T.LinearFilter
  map.minFilter=T.LinearMipmapLinearFilter
  map.anisotropy=smallTextures ? 2 : 8
  map.generateMipmaps=true
  if (fast) onceUploaded(map)
  else map.onUpdate=()=>{map.image.data=null}
  map.needsUpdate=true
  return map
}
// One copy for every room. It stays, like the scans of the campus.
let pending
export function skinMaps() {
  return pending??=Promise.all([tiles('skins'),tiles('skins-fine')])
    .then(([wide,fine])=>({skinMap:{value:wide},skinFine:{value:fine}}))
    .catch(error=>{pending=null; throw error})
}

