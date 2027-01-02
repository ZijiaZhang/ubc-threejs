// The sun's shadows beyond the live shadow map, prepared by tools/campus/sun_far.py.
//
// The sun stands still by day and at sunset, so one picture of the campus seen
// from it holds for the whole period. Each texel is one ray of sunlight and says
// at which height above the sea that ray ends: what lies lower on it is in the
// shade. A height needs eight bits, and level ground gets no stripes however low
// the sun stands.
//
// A street tile or the terrain has all sixteen textures that a WebGPU shader may
// have, so the picture is a buffer, four texels to a number. WebGL 2 has no such
// buffers: there, and before the file has come, the distance is sunlit as before.
import { StorageBufferAttribute, Vector4 } from 'three/webgpu'
import { Fn, If, float, int, ivec2, mix, normalWorld, storage, uint, vec2, vec4 } from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { json, unpack } from './assets.js'
import { mobile } from './device.js'
import { backup } from './light-files.js'

const FOLDER='./finishes/sun-far/', FADE=700
const across=uniform(new Vector4()), up=uniform(new Vector4())
// Texels in a row and in a column, metres off the surface, and how much of it holds
const shape=uniform(new Vector4(4,1,0,0))
// Phones take every second texel each way.
const texels=mobile ? 3072*1536 : 6144*3072
let table=null, buffer=null, wanted=null, asked=null, since=0

export const farSunFits=builder=>!(builder.renderer.backend.device?.limits.maxStorageBuffersPerShaderStage<1)
export const farSunReady=()=>shape.value.w>0

// 1 in the sun, 0 in the shade
export const farSun=Fn(([place])=>{
  buffer??=new StorageBufferAttribute(new Uint32Array(texels/4),1)
  table??=storage(buffer,'uint',texels/4).toReadOnly()
  const lit=float(1).toVar()
  const p=vec4(place.add(normalWorld.mul(shape.z)),1).toVar()
  const at=vec2(p.dot(across),p.dot(up)).sub(.5).toVar(), low=at.floor().toVar(), part=at.sub(low).toVar()
  If(shape.w.greaterThan(0).and(low.x.greaterThanEqual(0)).and(low.y.greaterThanEqual(0))
    .and(low.x.lessThan(shape.x.sub(1))).and(low.y.lessThan(shape.y.sub(1))),()=>{
    const cell=ivec2(low).toVar(), row=int(shape.x).div(4)
    const tap=(i,j)=>{
      const x=cell.x.add(i), word=table.element(cell.y.add(j).mul(row).add(x.shiftRight(uint(2))))
      const code=float(word.shiftRight(uint(x.bitAnd(3)).mul(uint(8))).bitAnd(uint(255))).toVar()
      // Half a metre a step from thirty metres on, and nothing in the way of the ray for zero
      return code.lessThan(.5).select(1,p.y.sub(code.mul(.5).add(30)).mul(2).add(.5).saturate())
    }
    const a=mix(tap(0,0),tap(1,0),part.x), b=mix(tap(0,1),tap(1,1),part.x)
    lit.assign(mix(1,mix(a,b,part.y),shape.w))
  })
  return lit
})

export function selectFarSun(key) {
  wanted=key==='night' ? null : key
  if (asked!==wanted) {
    asked=null
    shape.value.w=since=0
  }
}
// Every picture. The file is asked for with the first one, behind all that the
// place itself needs.
export function drawFarSun() {
  if (!buffer) return
  if (wanted && asked!==wanted) {
    const key=asked=wanted
    Promise.all([json(key==='dawn' ? './finishes/dawn/sun-far/index.json' : FOLDER+'index.json',2),unpack(backup((key==='dawn' ? 'dawn/' : '')+'sun-far/'+key+(mobile ? '-small' : '')+'.bin'),2)]).then(([{maps},bytes])=>{
      if (asked!==key) return
      const {size,u,v,sun:[azimuth,elevation]}=maps[key], [w,h]=size.map(n=>mobile ? n/2 : n)
      if (bytes.byteLength!==w*h || w*h>texels) throw Error('The size of '+key)
      const a=azimuth*Math.PI/180, e=elevation*Math.PI/180, su=w/(u[1]-u[0]), sv=h/(v[1]-v[0])
      across.value.set(-Math.sin(a)*su,0,Math.cos(a)*su,-u[0]*su)
      up.value.set(-Math.cos(a)*Math.sin(e)*sv,Math.cos(e)*sv,-Math.sin(a)*Math.sin(e)*sv,-v[0]*sv)
      shape.value.set(w,h,1/su,0)
      buffer.array.set(new Uint32Array(bytes))
      buffer.needsUpdate=true
      since=performance.now()
    }).catch(error=>{
      console.warn('No prepared sun shadows',error)
      setTimeout(()=>{if (asked===key && !since) asked=null},30000)
    })
  }
  if (since) shape.value.w=Math.min(1,Math.max(.01,(performance.now()-since)/FADE))
}
