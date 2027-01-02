// Light in the air for the trees, baked with all their leaves (tools/campus/air.py): a point every four metres over the campus at
// five heights above the foot of the trees, with the light from above, the light from below and the side it comes from. Leaves are
// not in the baked pictures of the surfaces: until now they had the same sky and the same ground everywhere, beside a tower as on
// the open lawn. The numbers say how much more or less there is than at the middle crown of the campus. ?air=0: without it.
import * as T from 'three/webgpu'
import { float, mix, texture3D, varying, vec3, vec4 } from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { json, unpack } from './assets.js'
import { backup } from './light-files.js'

const FOLDER='./air/'
const empty=()=>{const t=new T.Data3DTexture(new Uint8Array([128,128,128,128]),1,1,1);t.minFilter=t.magFilter=T.LinearFilter;t.generateMipmaps=false;t.unpackAlignment=1;t.needsUpdate=true;return t}
const high=empty(), low=empty(), frame=uniform(new T.Vector4(0,0,1,1)), steps=uniform(new T.Vector4(1,1,1,0))   // x0, z0, 1/width, 1/depth in metres | layers, first, step, on
let wanted=null, plan=null
export const airOn=new URLSearchParams(globalThis.location?.search).get('air')!=='0'

function put(t,bytes,w,h,d) {
  // A texture whose size changes is made anew on the card; the shaders keep the object.
  t.dispose();t.image={data:bytes,width:w,height:h,depth:d};t.needsUpdate=true
}
export async function selectAir(key) {
  if (!airOn || wanted===key) return
  wanted=key
  try {
    plan??=await json(FOLDER+'index.json')
    const bytes=new Uint8Array(await unpack(backup('air/'+key+'.bin'))), {w,h,layers}=plan, n=w*h*layers
    if (wanted!==key) return
    const [a,b]=[0,4].map(at=>{
      const out=new Uint8Array(4*n)
      for (let c=0;c<4;c++) { const from=(at+c)*n;for (let i=0;i<n;i++) out[4*i+c]=bytes[from+i] }
      return out
    })
    put(high,a,w,layers,h);put(low,b,w,layers,h)
    frame.value.set(plan.x0,plan.z0,1/(w*plan.cell),1/(h*plan.cell));steps.value.set(layers,plan.base,plan.step,1)
  } catch (e) { if (wanted===key) { steps.value.w=0;setTimeout(()=>{if (wanted===key) { wanted=null;selectAir(key) }},30000) } console.warn('light in the air',e.message) }
}
// at: a place in the crown; root: the foot of its tree. Read at the corners of the leaves, not on every point of the screen.
// open: how much of the sky the neighbouring trees leave, as reckoned so far. The baked light knows them, so it counts only without it;
// it travels inside the colours, because a surface may hand on sixteen values and no more.
export function airLight(at,root,open) {
  if (!airOn) return null
  const t=vec3(at.x.sub(frame.x).mul(frame.z),at.y.sub(root.y).sub(steps.y).max(0).div(steps.z).sqrt().add(.5).div(steps.x),at.z.sub(frame.y).mul(frame.w))
  const on=steps.w, still=vec4(.5)
  const dim=vec4(vec3(open ? mix(float(open),float(1),on).max(0).sqrt() : 1),1)
  const U=varying(mix(still,texture3D(high,t).level(0),on).mul(dim)), D=varying(mix(still,texture3D(low,t).level(0),on).mul(dim))
  return {on,toward:n=>{const v=mix(D.rgb,U.rgb,n.y.mul(.5).add(.5));return v.mul(v).mul(4).mul(n.x.mul(U.w.mul(2).sub(1)).add(n.z.mul(D.w.mul(2).sub(1))).add(1).max(.25))}}
}
