// Where the shoots of the trees at hand stand, worked out by the card itself: once for a shoot, when its tree comes near, instead
// of once for each of its hundred corners in every picture. At the library that was half the time of the near leaves. The same
// sums as in workOut (nitobe.js), which does it on the processor for phones and shared chips: at a cut of the film, where a hundred
// trees arrive at once, that took 50 to 100 ms.
import { StorageBufferAttribute } from 'three/webgpu'

export const card={backend:null}      // set by gpu-renderer.js
const ROWS=5, STEP=256
const code=`
@group(0) @binding(0) var<uniform> p:array<vec4f,8>;
@group(0) @binding(1) var<storage,read> list:array<vec4f>;
@group(0) @binding(3) var<storage,read_write> to:array<vec4f>;
@group(0) @binding(4) var<storage,read> there:array<u32>;
fn hash(u:u32) -> f32 {
  let state=u*747796405u+2891336453u;
  let word=((state>>((state>>28u)+4u))^state)*277803737u;
  return f32((word>>22u)^word)/4294967296.;
}
@compute @workgroup_size(64) fn main(@builtin(global_invocation_id) id:vec3u) {
  if (id.x>=u32(p[6].w)) { return; }
  let i=there[u32(p[5].z)+id.x];
  let root=p[0].xyz; let hs=p[0].w; let turn=p[1].xy; let seed=p[2].y; let rise=p[2].w; let lean=p[3].xy; let wide2=p[3].zw;
  let over=p[4].xy; let shape=p[4].z; let loose=p[4].w; let big=p[5].x; let sooner=p[5].w; let sky=p[6].xyz;
  let H=p[7].y; let R=p[7].z; let hh=hs*H;
  let own=u32(floor(seed*65536.))*2654435761u;
  let A=list[3u*i]; let T=list[3u*i+1u]; let C=list[3u*i+2u];
  let g=floor(A.w/20.); let rest=A.w-20.*g; let kind=floor(rest/2.); let limb=own+u32(g)*73u; let on=g>.5;
  let phi=select(0.,(hash(limb+1u)-.5)*loose*1.9,on); let c=cos(phi); let s=sin(phi);
  let long=select(1.,(hash(limb+2u)-.5)*loose*.62+1.,on); let lift=select(0.,(hash(limb+3u)-.5)*loose*.5,on);
  let psi=atan2(turn.y,turn.x); let h=(phi+psi)/2.; let ch=cos(h); let sh=sin(h); let ct=cos(phi+psi); let st=sin(phi+psi);
  let x0=A.x*c+A.z*s; let z0=A.z*c-A.x*s; let x=turn.x*x0+turn.y*z0; let z=turn.x*z0-turn.y*x0;
  let r=length(A.xz); let t=A.y/H;
  let wide=((t-.5)*shape*1.1*smoothstep(0.,.3,r/R)+1.)*long; let y1=A.y+r*lift;
  let y=select(y1,y1+y1*(1.-y1/H)*rise,y1>0.)*hs; let up=max(0.,y); let f=pow(up/hh,1.4)*hh; let edge=min(1.2,r/R);
  let sway=min(1.,up*.25)*hh*.002;
  var q=vec4f(ch*T.x+sh*T.z,ch*T.y+sh*T.w,ch*T.z-sh*T.x,ch*T.w-sh*T.y);
  q=q*(select(1.,-1.,q.w<0.)/length(q));
  let w=5u*(u32(p[7].x)+id.x);
  to[w]=vec4f(x*wide*wide2.x+lean.x*f+over.x*edge+sin(y*.9+seed*40.)*sway+root.x,y+root.y,
    z*wide*wide2.y+lean.y*f+over.y*edge+sin(y*.8+seed*71.)*sway+root.z,256.*sooner+8.*kind+(rest-2.*kind)*big+.001);
  to[w+1u]=vec4f(q.xyz,A.y);
  let open=select(select(mix(sky.y,sky.z,min(1.,(t-.62)/.3)),mix(sky.x,sky.y,(t-.3)/.32),t<.62),sky.x,t<.3);
  to[w+2u]=vec4f(C.x*ct+C.z*st,C.y,C.z*ct-C.x*st,C.w*select(sqrt(open),1.,sky.x==1.));
  to[w+3u]=vec4f(root,p[2].x);
  to[w+4u]=vec4f(p[1].zw,hs,length(turn));
}`
const made=new WeakMap(), waiting=[]
let pipe, sheet, table, numbers, listed
// A table for so many shoots, as an attribute three.js can read from: no copy of it is kept in the memory of the page.
export function shootsTable(size) {
  const {device}=card.backend, attribute=new StorageBufferAttribute(new Float32Array(4),4)
  table=device.createBuffer({label:'shoots at hand',size:16*ROWS*size,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST})
  card.backend.get(attribute).buffer=table
  return attribute
}
function copied(data) {
  let b=made.get(data)
  if (!b) {
    b=card.backend.device.createBuffer({size:Math.ceil(data.byteLength/16)*16,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST})
    card.backend.device.queue.writeBuffer(b,0,data)
    made.set(data,b)
  }
  return b
}
export const forget=()=>{waiting.length=0}
// row: the tree, see workOut. there: the numbers of the shoots it has; from `at` on the table holds them.
export const placeShoots=(row,list,there,at,H,R)=>{if (there.length) waiting.push([row,list,there,at,H,R])}
// Before the picture that draws them.
export function shootsPlaced() {
  if (!waiting.length) return
  const {device}=card.backend, count=waiting.length
  pipe??=device.createComputePipeline({layout:'auto',compute:{module:device.createShaderModule({code}),entryPoint:'main'}})
  if (!(sheet?.length>=STEP/4*count)) {
    numbers?.destroy()
    sheet=new Float32Array(STEP/4*Math.max(64,Math.ceil(count*1.5)))
    numbers=device.createBuffer({size:sheet.byteLength,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST})
  }
  const all=waiting.reduce((n,w)=>n+w[2].length,0)
  if (!(listed?.size>=4*all)) {
    listed?.destroy()
    listed=device.createBuffer({size:4*Math.max(65536,Math.ceil(all*1.5)),usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST})
  }
  const numbered=new Uint32Array(all)
  let from=0
  const encoder=device.createCommandEncoder({label:'shoots at hand'}), pass=encoder.beginComputePass()
  pass.setPipeline(pipe)
  waiting.forEach(([row,list,there,at,H,R],k)=>{
    const o=STEP/4*k, n=there.length
    for (let i=0;i<27;i++) sheet[o+i]=row[i]??(i>23?1:0)
    sheet[o+22]=from;sheet[o+27]=n;sheet[o+28]=at;sheet[o+29]=H;sheet[o+30]=R
    numbered.set(there,from)
    from+=n
    pass.setBindGroup(0,device.createBindGroup({layout:pipe.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer:numbers,offset:STEP*k,size:128}},
      {binding:1,resource:{buffer:copied(list)}},{binding:3,resource:{buffer:table}},{binding:4,resource:{buffer:listed}}]}))
    pass.dispatchWorkgroups(Math.ceil(n/64))
  })
  pass.end()
  device.queue.writeBuffer(numbers,0,sheet,0,STEP/4*count)
  device.queue.writeBuffer(listed,0,numbered)
  device.queue.submit([encoder.finish()])
  waiting.length=0
}
