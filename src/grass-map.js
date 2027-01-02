// The map of the lawns. What a lawn is like at a place stands on the card, a point every 2 m with three sheets, and the ground and every
// tuft read the same:
//   0 place   green foot of a bed | dryness | bare soil | dry patches from .3 to 1, 0 where a bed is mown grass    from cover.bin
//   1 stand   how thin | how low | clover | flowers (high: daisies, low: dandelions)
//   2 leaves  fallen leaves, colour and how many                                       from fall.bin
// A second map of 512 x 512 points that repeats every 32 m has four fine waves: what lies between the points of the first. Both are buffers
// and not textures, because the shader of the ground may read sixteen textures and does.
// The kinds are weights and not numbers of a kind, so that the card may blend them. The waves were worked out anew for every point of the
// ground before (19 noises) and once more in script for every tuft; the two first maps are now filled once, on the card, while the page loads.
// Whoever wants a lawn otherwise somewhere changes fill() or paints into the maps: nothing else has to know.
import * as T from 'three/webgpu'
import { float, int, ivec2, mix, storage, unpackUnorm4x8, vec2, vec4, wgslFn } from 'three/tsl'
import { cover, fall } from './beds.js'
import { mobile } from './device.js'
import { rough } from './tier.js'

const query=new URLSearchParams(globalThis.location?.search ?? ''), ask=name=>+(query.get(name) ?? 1)
// ?dry=0 to 2: how unhealthy; ?bloom, ?fall=0 to 3: flowers and leaves; ?open=0 to 1.5: how uneven the lawn stands.
export const DRY=ask('dry'), BLOOM=ask('bloom'), FALL=ask('fall'), OPEN=ask('open')
export const SPAN=32
const f=v=>v.toFixed(5)

// The one place where the maps are read. In WGSL, so that the shader of the ground (TSL) and the planting (grass-plant.js) share the text.
export const HEALTH=`fn lawnHealth(a:vec4f,b:vec4f,d:vec4f)->vec4f {
  // straw, on the way there (yellowish), thin to the bare soil, clover
  let much=a.y; let edge=.68-.44*much; let patch_=max(a.w-.3,0.)*(.54/.7)+d.x*.36+.05; let some=${f(Math.min(1,DRY*4))};
  let clover=smoothstep(.55,.70,b.z*.62+d.w*.38)*${f(Math.min(1,BLOOM))};
  // Green tufts stay between the dead ones, but for the driest strips. Clover stays green where the grass dries out.
  let tufts=max(smoothstep(.36,.62,d.y)*.72+.28,smoothstep(.62,.95,much));
  let straw=smoothstep(edge-.05,edge+.12,patch_)*(much*.45+.55)*tufts*some*(1.-.7*clover);
  let pale=max(smoothstep(edge-.22,edge+.03,patch_),smoothstep(.40,.68,d.y)*(much*.5+.35))*some*(1.-.6*clover);
  let thin=smoothstep(edge+.09,edge+.22,patch_)*smoothstep(.22,.55,much)*(1.-clover);
  return vec4f(straw,pale,thin,clover);
}`
export const STAND=`fn lawnStand(b:vec4f,d:vec4f,own:f32)->vec4f {
  // how open it stands, how high, daisies, dandelions. own: what a tuft has for itself, -.5 to .5
  let open_=smoothstep(.44,.74,b.x*.4+d.z*.6+own*.16);
  let high=1.34-.46*smoothstep(.26,.66,b.y*.4+d.z*.6+own*.24);
  let daisies=smoothstep(.57,.74,b.w*.6+d.z*.4)*${f(BLOOM)}; let dandelions=smoothstep(.55,.74,(1.-b.w)*.6+d.w*.4)*${f(BLOOM)};
  return vec4f(open_,high,daisies,dandelions);
}`
export const LEAVES=`fn lawnLeaves(c:vec4f,d:vec4f)->vec4f {
  // the wind sweeps them together
  let tint=c.rgb*c.rgb; let drift=d.y*.55+d.w*.45;
  return vec4f(mix(tint,vec3f(dot(tint,vec3f(.3,.6,.1))),.30)*.66,min(1.,c.a*(smoothstep(.30,.72,drift)*1.5+.18)*${f(FALL)}));
}`

const fill=/* wgsl */`
struct Map {corner:vec2f,cell:f32,coarse:f32,cells:vec2u,wide:vec2u,fallen:vec2u,reserve:vec2u}
@group(0) @binding(0) var<uniform> map:Map;
@group(0) @binding(1) var<storage,read> known:array<u32>;
@group(0) @binding(2) var<storage,read> lies:array<u32>;
@group(0) @binding(3) var<storage,read_write> sheets:array<u32>;
@group(0) @binding(4) var<storage,read_write> small:array<u32>;
fn cover(i:vec2i)->vec4f {let k=vec2u(clamp(i,vec2i(0),vec2i(map.wide)-1)); return unpack4x8unorm(known[k.y*map.wide.x+k.x]);}
fn hash(c:vec2f)->f32 {
  var h=fract(c.xyx*vec3f(.1031,.11369,.13787));
  h+=dot(h,h.yzx+19.19);
  return fract((h.x+h.y)*h.z);
}
fn curve(f:vec2f)->vec2f {return f*f*(3.-2.*f);}
fn noise(p:vec2f)->f32 {
  let c=floor(p); let t=curve(p-c);
  return mix(mix(hash(c),hash(c+vec2f(1,0)),t.x),mix(hash(c+vec2f(0,1)),hash(c+1.),t.x),t.y);
}
fn wave(p:vec2f,k:f32,s:f32)->f32 {return noise(p*k+s);}
// n waves across the picture: it goes on without a seam.
fn round_(uv:vec2f,n:f32,s:f32)->f32 {
  let p=uv*n; let c=floor(p); let t=curve(p-c); let e=(c+1.)%n;
  return mix(mix(hash(c+s),hash(vec2f(e.x,c.y)+s),t.x),mix(hash(vec2f(c.x,e.y)+s),hash(e+s),t.x),t.y);
}
@compute @workgroup_size(8,8) fn all_(@builtin(global_invocation_id) id:vec3u) {
  if (any(id.xy>=map.cells)) {return;}
  let way=(vec2f(id.xy)+.5)*map.cell; let p=(map.corner+way)*vec2f(1,-1);
  let q=way/map.coarse-.5; let c=vec2i(floor(q)); let t=q-floor(q);
  let v=mix(mix(cover(c),cover(c+vec2i(1,0)),t.x),mix(cover(c+vec2i(0,1)),cover(c+1),t.x),t.y);
  // No two lawns of a street are equally dry, and none is even: compared with street view of July and August, 2026-12-31.
  let much=min(1.,clamp(max(v.y,.12)+(wave(p,.023,51.)-.5)*.50+.09,.08,1.)*${f(DRY)});
  let to=3u*(id.y*map.cells.x+id.x);
  sheets[to]=pack4x8unorm(vec4f(v.x,much,v.z,select(.3+(wave(p,.13,3.)*.26+wave(p,.37,9.)*.28)*(.7/.54),0.,v.w>.35)));
  let weak=wave(p,.47,23.);
  sheets[to+1u]=pack4x8unorm(vec4f(weak,clamp(weak+(v.y-.3)*.35,0.,1.),wave(p,.29,7.),wave(p,.21,77.)));
  let l=min(vec2u(way/2.),max(map.fallen,vec2u(1))-1u);      // that one lies every 2 m
  sheets[to+2u]=select(0u,lies[l.y*map.fallen.x+l.x],map.fallen.x>0u);
}
@compute @workgroup_size(8,8) fn fine(@builtin(global_invocation_id) id:vec3u) {
  let uv=(vec2f(id.xy)+.5)/512.;
  small[id.y*512u+id.x]=pack4x8unorm(vec4f((round_(uv,42.,11.)*2.+round_(uv,138.,21.))/3.,(round_(uv,27.,61.)+round_(uv,86.,87.))*.5,round_(uv,54.,67.),round_(uv,61.,31.)));
}`

// Low on a phone: a point every 4 m, 6 MB on the card and not 24. The fine waves between the points stay as they are.
export const STEP=mobile && rough() ? 4 : 2
export let maps=null
export function grassMaps(renderer) {
  if (maps || !cover) return maps
  const {backend}=renderer, {device}=backend, w=Math.ceil(cover.w*cover.cell/STEP), h=Math.ceil(cover.h*cover.cell/STEP)
  const sheets=new T.StorageBufferAttribute(new Uint32Array(3*w*h),1), small=new T.StorageBufferAttribute(new Uint32Array(512*512),1), leaves=!!(fall && FALL)
  for (const a of [sheets,small]) backend.createStorageAttribute(a)
  const module=device.createShaderModule({code:fill}), e=device.createCommandEncoder(), used=[]
  const buffer=(data,usage)=>{const b=device.createBuffer({size:data.byteLength,usage:usage|GPUBufferUsage.COPY_DST});device.queue.writeBuffer(b,0,data);used.push(b);return {buffer:b}}
  const facts=new ArrayBuffer(48)
  new Float32Array(facts).set([cover.x0,cover.z0,STEP,cover.cell])
  new Uint32Array(facts).set([w,h,cover.w,cover.h,leaves ? fall.w : 0,leaves ? fall.h : 0],4)
  const write=(entryPoint,entries,x,y)=>{
    const pipeline=device.createComputePipeline({layout:'auto',compute:{module,entryPoint}}), pass=e.beginComputePass()
    pass.setPipeline(pipeline)
    pass.setBindGroup(0,device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries:entries.map(([binding,resource])=>({binding,resource}))}))
    pass.dispatchWorkgroups(Math.ceil(x/8),Math.ceil(y/8))
    pass.end()
  }
  const {STORAGE,UNIFORM}=GPUBufferUsage
  write('all_',[[0,buffer(facts,UNIFORM)],[1,buffer(cover.at,STORAGE)],[2,buffer(leaves ? fall.at : new Uint32Array(4),STORAGE)],[3,{buffer:backend.get(sheets).buffer}]],w,h)
  write('fine',[[4,{buffer:backend.get(small).buffer}]],512,512)
  device.queue.submit([e.finish()])
  for (const b of used) b.destroy()
  // They lie on the card now, and nobody here reads them.
  cover.at=null
  if (fall) fall.at=null
  maps={sheets,small,leaves,w,h,corner:[cover.x0,cover.z0]}
  return maps
}

// The same for the shader of the ground. xz: metres on the site; p: (x, -z), in which the fine waves are laid.
let map=null
const sheets=i=>unpackUnorm4x8((map??=storage(maps.sheets,'uint',3*maps.w*maps.h).toReadOnly()).element(i))
function sheet(xz,n) {
  const {w,h,corner}=maps, q=xz.sub(vec2(...corner)).div(STEP).sub(.5).clamp(vec2(0),vec2(w-1.001,h-1.001)).toVar(), c=q.floor().toVar(), t=q.sub(c).toVar(), i=int(c.y).mul(w).add(int(c.x)).mul(3).add(n).toVar()
  return mix(mix(sheets(i),sheets(i.add(3)),t.x),mix(sheets(i.add(3*w)),sheets(i.add(3*w+3)),t.x),t.y)
}
export const groundCover=xz=>sheet(xz,0).toVar()
let table=null
function fine(p) {
  table??=storage(maps.small,'uint',512*512).toReadOnly()
  const q=p.mul(512/SPAN).sub(.5).toVar(), c=q.floor().toVar(), t=q.sub(c).toVar(), i=ivec2(c).toVar()
  const at=(x,y)=>unpackUnorm4x8(table.element(i.y.add(y).bitAnd(511).mul(512).add(i.x.add(x).bitAnd(511))))
  return mix(mix(at(0,0),at(1,0),t.x),mix(at(0,1),at(1,1),t.x),t.y)
}
const health=wgslFn(HEALTH), stand=wgslFn(STAND), swept=wgslFn(LEAVES)
export function lawn(p,at) {
  const d=fine(p).toVar(), b=sheet(p.mul(vec2(1,-1)),1).toVar()
  return {state:health(at,b,d).toVar(),stand:stand(b,d,float(0)).toVar()}
}
export function fallen(p) {
  if (!maps.leaves) return vec4(0)
  // The cells of 2 m are frayed. Their colours must not run into one another.
  const fray=fine(p.add(vec2(3.7,11.3))).zw.sub(.5).mul(3).mul(vec2(1,-1)), xz=p.mul(vec2(1,-1)).add(fray), [x,z]=maps.corner
  const at=ivec2(xz.sub(vec2(x,z)).div(STEP).clamp(vec2(0),vec2(maps.w-1,maps.h-1))).toVar(), lies=sheets(at.y.mul(maps.w).add(at.x).mul(3).add(2))
  return swept(lies,fine(p.add(vec2(17.1,5.9))))
}
