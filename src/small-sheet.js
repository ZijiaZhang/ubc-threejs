// One picture for all small things: boards, coats of paint, zinc, rust, chips, screws and
// stickers, about a millimetre a pixel. The two finest levels of a model say with a uv which part
// of it lies on them (tools/lod-small/FORMAT.md), and only a few metres from the eye anything
// reads it (gpu-small.js). Further away the picture is
// the one without it: every part has the mean colour of the corners it lies on.
//
// Two layers in one texture, so it takes one place among the sixteen of a shader.
//   0  rgb a factor of light, (byte/128)^2.2; alpha the roughness, a factor byte/128, but in parts
//      with holes how much of the pixel is there
//   1  r and a the slope along u and v, coded as v*|v| with v=(byte-128)/127
// Made by tools/lod-small/pack-sheet.py.
import * as T from 'three'
import { binary } from './assets.js'
import { mobile } from './device.js'
import { smallTextures } from './detail-size.js'
import { features } from './features.js'

const FOLDER='./props/small/', VERSION='?v=2', SIDE=2048
const nothing=new T.DataArrayTexture(new Uint8Array([128,128,128,128,128,128,128,128]),1,1,2)
nothing.needsUpdate=true

// share: rises from 0 to 1 when the picture has come. full, gone: metres from the eye to where
// it shows wholly, and from where on nothing of it does.
export const sheet={map:{value:nothing},share:{value:0},full:mobile ? 5 : 6.5,gone:mobile ? 9 : 12}

// How strong each effect is.
export const strength={
  relief:1,          // slopes of the picture: grain, cracks, orange peel, welds
  colour:1,          // its light and dark
  gloss:1,           // its scratches and rubbed places in the reflection
  dust:.18,          // on faces that look up. More turns tyres and saddles brown
  water:.14,         // marks down upright faces
}
// A scratch in dark paint is as pale as one in light paint: what brightens starts from this colour at least.
export const FLOOR=.045
// The colour of dust, and how rough a part with the picture is by its finish: paint and plastic, metal, stone, timber.
export const dustColour=[.155,.149,.137], roughness=[.58,.40,.86,.80]

// Share of the open sky that a face sees, by the height of its normal: a top all of it, an upright side half.
// The last .08 are those of the baked light (gpu-field.js).
export const openness=up=>up.mul(.46).add(.54)


function read(parts,side) {
  return new Promise((resolve,reject)=>{
    const worker=new Worker(new URL('./sheet-pixels.js',import.meta.url),{type:'module'})
    const end=(done,value)=>{
      worker.terminate()
      done(value)
    }
    worker.onmessage=({data})=>data.error ? end(reject,Error(data.error)) : end(resolve,data.bytes)
    worker.onerror=()=>end(reject,Error('No worker'))
    worker.postMessage({parts,side},parts)
  })
}
async function load(priority) {
  const parts=await Promise.all(['colour','last','across','along'].map(name=>binary(FOLDER+'sheet-'+name+'.webp'+VERSION,priority)))
  // Whoever wants the small pictures takes it at half the size: 11 MB instead of 45.
  const side=smallTextures ? SIDE/2 : SIDE
  const map=new T.DataArrayTexture(await read(parts,side),side,side,2)
  map.generateMipmaps=true
  map.minFilter=T.LinearMipmapLinearFilter
  map.magFilter=T.LinearFilter
  map.onUpdate=()=>{map.image.data=null}
  map.needsUpdate=true
  map.wrapS=T.RepeatWrapping
  map.anisotropy=mobile ? 4 : 8
  sheet.map.value=map
}

let asked=null, again=0
export function askForSheet(priority) {
  if (!features.textures || performance.now()<again) return null
  return asked??=load(priority).catch(error=>{
    console.warn('Could not load the picture of the small things. Retrying later.',error)
    asked=null
    again=performance.now()+20000
  })
}
// Before every picture. It comes in within a second, at once behind the loading screen.
let before=0
export function showSheet(now,jump) {
  if (sheet.map.value===nothing || sheet.share.value===1) before=now
  else {
    sheet.share.value=jump ? 1 : Math.min(1,sheet.share.value+Math.min(100,now-before)/1000)
    before=now
  }
}
