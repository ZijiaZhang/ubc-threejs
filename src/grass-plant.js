// The mown lawn is planted by the card. First it draws the ground of a square from straight above, not as a picture but as facts: how high
// it lies, which way it slopes, whether it is lawn and how far the edge is. Then it throws the tufts of the cells of this square on it, asks
// the map of the lawns (grass-map.js) how each of them is, and counts them. Script did this tuft by tuft, asking the triangles of the
// terrain: 1 s of work after a jump, and up to 1.2 s without a picture (user, 2026-12-31). Here it is told only how many there are.
import { DataTexture, FloatType, RGBAFormat, ShapeUtils, Vector2 } from 'three/webgpu'
import { mobile } from './device.js'
import { rough } from './tier.js'
import { HEALTH, LEAVES, OPEN, SPAN, STAND, STEP, maps } from './grass-map.js'
import { fence, nitobe } from './nitobe-area.js'
import { TURF, near, pitchBuffer } from './pitch.js'

// Points of the square, cells in one go, and the most tufts of all of them together.
const SIDE=512, MOST=64, ROOM=64*762, LEVELS=[-200,600]
// Few blades stand on a phone: there the lawn is half as uneven, and not at all at Low.
const LESS=rough() ? 0 : mobile ? .5*OPEN : OPEN

const seen=/* wgsl */`
struct Square {corner:vec2f,size:f32,reserve:f32}
@group(0) @binding(0) var<uniform> square:Square;
struct Out {@builtin(position) at:vec4f,@location(0) y:f32,@location(1) n:vec2f,@location(2) @interpolate(flat) kind:u32,@location(3) verge:f32,@location(4) margin:f32}
@vertex fn corner(@location(0) p:vec3f,@location(1) n:vec4f,@location(2) finish:vec2u,@location(3) margin:f32)->Out {
  let q=(p.xz-square.corner)/square.size;
  return Out(vec4f(q.x*2.-1.,1.-q.y*2.,(p.y-${LEVELS[0]}.)/${LEVELS[1]}.,1.),p.y,n.xz,finish.x,f32(finish.y)/255.,margin);
}
@fragment fn point(v:Out)->@location(0) vec4f {
  return vec4f(v.y,v.n,select(-1.,floor(clamp(v.margin,0.,1.)*1000.)+clamp(v.verge,0.,.99),v.kind==5u));
}`

const code=/* wgsl */`
struct Cell {corner:vec2f,size:f32,square:f32,origin:vec2f,side:u32,fringe:u32,base:u32,number:u32,seed:u32,pitch:u32}
struct Site {corner:vec2f,cells:vec2f,oaks:vec4f}
@group(0) @binding(0) var<uniform> cell:Cell;
@group(0) @binding(1) var<uniform> site:Site;
@group(0) @binding(2) var<storage,read_write> tufts:array<mat4x4f>;
@group(0) @binding(3) var<storage,read_write> counts:array<atomic<i32>>;
@group(0) @binding(4) var ground:texture_2d<f32>;
@group(0) @binding(5) var oaks:texture_2d<f32>;
@group(0) @binding(6) var<storage,read> sheets:array<u32>;
@group(0) @binding(7) var<storage,read> pitch:array<u32>;
@group(0) @binding(8) var<storage,read> small:array<u32>;
${HEALTH}
${STAND}
${LEAVES}
${TURF}
var<private> state:u32;
fn random()->f32 {
  state=state*747796405u+2891336453u;
  let w=((state>>((state>>28u)+4u))^state)*277803737u;
  return f32(((w>>22u)^w)>>8u)/16777216.;
}
fn start(seed:u32) {state=seed;_=random();}
fn sheet(x:i32,y:i32,n:i32)->vec4f {return unpack4x8unorm(sheets[3*(y*i32(site.cells.x)+x)+n]);}
fn blend(xz:vec2f,n:i32)->vec4f {
  let q=clamp((xz-site.corner)/${STEP}.-.5,vec2f(0),site.cells-1.001); let c=floor(q); let t=q-c; let i=vec2i(c);
  return mix(mix(sheet(i.x,i.y,n),sheet(i.x+1,i.y,n),t.x),mix(sheet(i.x,i.y+1,n),sheet(i.x+1,i.y+1,n),t.x),t.y);
}
fn wave(x:i32,y:i32)->vec4f {return unpack4x8unorm(small[(y&511)*512+(x&511)]);}
fn fine(p:vec2f)->vec4f {
  let q=p*${512/SPAN}.-.5; let c=floor(q); let t=q-c; let i=vec2i(c);
  return mix(mix(wave(i.x,i.y),wave(i.x+1,i.y),t.x),mix(wave(i.x,i.y+1),wave(i.x+1,i.y+1),t.x),t.y);
}
fn bits(v:f32,top:f32)->f32 {return round(clamp(v,0.,1.)*top);}
// The four numbers of a matrix that are always 0, 0, 0 and 1 carry what a tuft has in common: 24 bits in each, read by sod-gpu.js.
fn say(x:f32,z:f32)->vec4f {
  let xz=vec2f(x,z); let p=vec2f(x,-z);
  let a=blend(xz,0); let b=blend(xz,1);
  let d=fine(p); let e=fine(p+vec2f(3.7,11.3));
  let own=fract(sin(dot(p,vec2f(12.9898,78.233)))*43758.5453)-.5;
  let h=lawnHealth(a,b,d); let s=lawnStand(b,d,own);
  let open_=clamp((s.x*.80+max(s.z*.12,s.w*.06))*${LESS.toFixed(4)},0.,.92)*(1.-.6*h.w);
  let gaps=max(max(smoothstep(.45,.95,a.z),.9*h.z),open_); let high=mix(1.,s.y-.07*s.z,${Math.min(1,LESS).toFixed(4)});
  let c=vec2i(clamp((xz+(e.zw-.5)*3.-site.corner)/${STEP}.,vec2f(0),site.cells-1.)); let fallen=lawnLeaves(sheet(c.x,c.y,2),fine(p+vec2f(17.1,5.9)));
  let tint=sqrt(fallen.rgb);
  return vec4f(
    bits(h.x,255.)+256.*bits(h.y,255.)+65536.*bits(gaps,255.),
    bits(h.w,255.)+256.*bits(e.y,255.)+65536.*bits(high/1.5,255.),
    bits(tint.r,15.)+16.*bits(tint.g,15.)+256.*bits(tint.b,15.)+4096.*bits(fallen.a,63.)+262144.*bits(s.z,63.),
    bits(e.x,255.)+256.*bits(d.w,255.)+65536.*min(254.,bits(s.w,255.)));
}
// The same for a tuft of an artificial pitch (gpu-fields.js paints the ground there by the same waves): 255 in the last place says that it is one.
fn slab(p:vec2f)->f32 {
  let c=floor(p); let f=p-c; let t=f*f*(3.-2.*f);
  let a=vec4f(c.x,c.x+1.,c.x,c.x+1.); let b=vec4f(c.y,c.y,c.y+1.,c.y+1.);
  let x=fract(a*.1031); let y=fract(b*.1030); let z=fract(a*.0973); let d=x*(y+33.33)+y*(z+33.33)+z*(x+33.33);
  let h=fract((x+y+2.*d)*(z+d));
  return mix(mix(h.x,h.y,t.x),mix(h.z,h.w,t.x),t.y);
}
fn sayTurf(x:f32,z:f32,place:u32)->vec4f {
  let p=vec2f(x,z); let wide=slab(p*.21); let mid=slab(p*1.3+19.); let e=fine(vec2f(x+3.7,11.3-z));
  let roll=fract(sin(floor(dot(p,vec2f(.883,-.469))/4.57)*78.233)*43758.5453);
  let shade=(1.+(roll-.5)*.06+(wide-.5)*.20+(mid-.5)*.12)*(1.+(slab(p*4.3+31.)-.5)*.30);
  return vec4f(0.,256.*bits(smoothstep(.50,.80,wide*.55+mid*.45),255.),bits(shade-.5,255.)+256.*bits(fract(slab(p*1.9+7.)*2.+slab(p*.23)*2.),255.)+65536.*f32(place),
    bits(e.x,255.)+256.*bits(e.y,255.)+65536.*255.);
}
// The bare ring round the trunks of Main Mall, as oakBeds() in ground.js has it.
fn growth(x:f32,z:f32)->f32 {
  let r=site.oaks;
  if (r.z<1.) {return 1.;}
  let q=vec2f(x-10.44009164,z+55.54872128);
  let i=vec2i(floor(vec2f(.88294759*q.x-.46947156*q.y,-.46947156*q.x-.88294759*q.y)/2.)-r.xy); let wide=i32(r.z);
  if (any(i<vec2i(0)) || i.x>=wide || i.y>=i32(r.w)) {return 1.;}
  var at=i.y*wide+i.x; var density=1.;
  for (var k=0;k<16;k++) {
    let t=textureLoad(oaks,vec2i(at%wide,at/wide),0);
    if (t.z<=0.) {break;}
    let d=vec2f(x,-z)-t.xy; let away=length(d);
    if (away<2.1) {
      let gap=away-t.z;
      if (gap<.12) {return 0.;}
      let angle=atan2(d.y,d.x); let phase=t.x*.714-t.y*1.439; let bend=sin(3.*angle-phase); let flare=pow(max(0.,sin(5.*angle+phase+.87*bend)),3.);
      density=min(density,smoothstep(.30,1.28,gap/(.22+.7*t.z)-.14*bend-.38*flare));
    }
    if (t.w<1.) {break;}
    at=i32(t.w);
  }
  return density;
}
fn put(x:f32,z:f32,fact:vec4f,span:f32,height:f32,turn:f32) {
  let n=vec3f(fact.y,sqrt(max(0.,1.-fact.y*fact.y-fact.z*fact.z)),fact.z);
  // The fact is that of the middle of its point; along the slope to the tuft itself.
  let step=cell.square/${SIDE}.; let middle=(floor((vec2f(x,z)-cell.origin)/step)+.5)*step+cell.origin;
  stand(x,z,fact.x-dot(n.xz,vec2f(x,z)-middle)/n.y,n,span,height,turn,say(x,z));
}
fn stand(x:f32,z:f32,y:f32,n:vec3f,span:f32,height:f32,turn:f32,tell_:vec4f) {
  let k=atomicAdd(&counts[4u*cell.number],1);
  atomicMin(&counts[4u*cell.number+1u],i32(floor(y*64.))); atomicMax(&counts[4u*cell.number+2u],i32(ceil(y*64.)));
  let a=turn*6.2831853; let u=vec3f(cos(a),0.,-sin(a)); let v=vec3f(sin(a),0.,cos(a)); let w=vec3f(n.z,0.,-n.x);
  let tell=tell_;
  tufts[cell.base+u32(k)]=mat4x4f(vec4f((u+cross(w,u)+cross(w,cross(w,u))/(1.+n.y))*span,tell.x),vec4f(n*height,tell.y),
    vec4f((v+cross(w,v)+cross(w,cross(w,v))/(1.+n.y))*span,tell.z),vec4f(x,y,z,tell.w));
}
fn fact(x:f32,z:f32)->vec4f {return textureLoad(ground,clamp(vec2i((vec2f(x,z)-cell.origin)/cell.square*${SIDE}.),vec2i(0),vec2i(${SIDE-1})),0);}
@compute @workgroup_size(64) fn plant(@builtin(global_invocation_id) id:vec3u) {
  let mown=cell.side*cell.side; var n=id.x;
  if (n<mown) {
    // In no order, so that the first half of them is a thinner lawn and not half of one.
    n=(n*1009u+cell.seed%mown)%mown;
    start(cell.seed^(n*2654435769u));
    let x=cell.corner.x+(f32(n%cell.side)+random())/f32(cell.side)*cell.size; let z=cell.corner.y+(f32(n/cell.side)+random())/f32(cell.side)*cell.size;
    if (cell.pitch>0u) {
      // More evenly than on a lawn: no holes.
      let u=x+(.5-fract((x-cell.corner.x)/cell.size*f32(cell.side)))*.30*cell.size/f32(cell.side); let v=z+(.5-fract((z-cell.corner.y)/cell.size*f32(cell.side)))*.30*cell.size/f32(cell.side);
      let t=turfAt(u,v);
      if (t.kind>0u) {stand(u,v,t.y,normalize(vec3f(-t.slope.x,1.,-t.slope.y)),1.06+.18*random(),1.,random(),sayTurf(u,v,t.place));return;}
    }
    let f=fact(x,z);
    if (f.w<0.) {return;}
    // The authored verge can extend metres into a long triangle: near by the measured margin counts.
    let edge=select(fract(f.w),floor(f.w)/1000.,cell.fringe>0u);
    if (edge>.8 || dot(f.yz,f.yz)>.3759) {return;}
    // A narrow, slightly taller fringe before the cut edge of each path.
    let width=(1.-edge)*(.9+.32*random()); let height=(1.+1.25*edge-2.5*edge*edge)*(.77+.49*random()); let turn=random(); let dense=growth(x,z);
    if (fract(turn*23.)>=dense) {return;}
    put(x,z,f,width*(.40+.60*dense),height*(.56+.44*dense),turn);
  } else {
    // A second, finer scatter follows the lowered soil by the lip of a path and leaves bare patches there.
    let i=4u*(n-mown);
    if (i>=cell.fringe*cell.fringe) {return;}
    start(cell.seed^(i*2246822519u)^0x9aba125du);
    let x=cell.corner.x+(f32(i%cell.fringe)+random())/f32(cell.fringe)*cell.size; let z=cell.corner.y+(f32(i/cell.fringe)+random())/f32(cell.fringe)*cell.size;
    let f=fact(x,z); let margin=floor(f.w)/1000.; let d=.20*(1.-margin);
    if (f.w<0. || margin<=0. || d>=.174 || dot(f.yz,f.yz)>.3759) {return;}
    let patch_=.53+.31*sin(x*4.87+z*3.73)+.16*sin(15.64*x-9.85*z);
    if (d<.055-.049*patch_ || random()>(.12+.98*patch_)*growth(x,z)) {return;}
    let span=min(.84,d*6.+.34*patch_)*(.71+.35*random()); let height=(.78+.54*random())*(.80+.60*patch_);
    if (cell.pitch>0u && turfAt(x,z).kind>0u) {return;}
    put(x,z,f,span,height,random());
  }
}
// Tufts that script has planted (verges of the outer streets): only what the map says of them.
@compute @workgroup_size(64) fn tell(@builtin(global_invocation_id) id:vec3u) {
  if (id.x>=cell.side) {return;}
  let at=tufts[id.x][3].xz; let t=say(at.x,at.y);
  tufts[id.x][0].w=t.x; tufts[id.x][1].w=t.y; tufts[id.x][2].w=t.z; tufts[id.x][3].w=t.w;
}`

export const slots=(side,fringe)=>side*side+Math.ceil(fringe*fringe/4)

export function planter(renderer) {
  const {backend}=renderer, {device}=backend, KEEP=GPUBufferUsage.VERTEX|GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC|GPUBufferUsage.COPY_DST
  const module=device.createShaderModule({code}), looks=device.createShaderModule({code:seen})
  const plant=device.createComputePipeline({layout:'auto',compute:{module,entryPoint:'plant'}}), tell=device.createComputePipeline({layout:'auto',compute:{module,entryPoint:'tell'}})
  const from=device.createBindGroupLayout({entries:[{binding:0,visibility:GPUShaderStage.VERTEX,buffer:{hasDynamicOffset:true,minBindingSize:16}}]}), above=new Map()
  // three.js widens the two bytes of a finish to whole numbers, see createAttribute().
  const fact=wide=>{
    if (!above.has(wide)) above.set(wide,device.createRenderPipeline({layout:device.createPipelineLayout({bindGroupLayouts:[from]}),
      vertex:{module:looks,entryPoint:'corner',buffers:[['float32x3',12],['snorm8x4',4],[wide ? 'uint32x2' : 'uint8x2',wide ? 8 : 4],['float32',4]].map(([format,arrayStride],shaderLocation)=>({arrayStride,attributes:[{format,offset:0,shaderLocation}]}))},
      fragment:{module:looks,entryPoint:'point',targets:[{format:'rgba32float'}]},primitive:{cullMode:'none'},depthStencil:{format:'depth32float',depthWriteEnabled:true,depthCompare:'greater'}}))
    return above.get(wide)
  }
  const squares=device.createBuffer({size:256*2,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST}), squaresGroup=device.createBindGroup({layout:from,entries:[{binding:0,resource:{buffer:squares,size:16}}]})
  const facts=device.createTexture({label:'ground from above',size:[SIDE,SIDE],format:'rgba32float',usage:GPUTextureUsage.RENDER_ATTACHMENT|GPUTextureUsage.TEXTURE_BINDING}), factsView=facts.createView()
  const depth=device.createTexture({size:[SIDE,SIDE],format:'depth32float',usage:GPUTextureUsage.RENDER_ATTACHMENT}).createView()
  const site=device.createBuffer({size:32,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST}), none=new DataTexture(new Float32Array(4),1,1,RGBAFormat,FloatType)
  none.needsUpdate=true
  // Nitobe Memorial Garden has lawns of its own: a lid over it, so that none of ours is seen there.
  let lid=null
  if (nitobe) {
    const ring=fence.map(([x,z])=>new Vector2(x,z)), corners=new Float32Array(ShapeUtils.triangulateShape(ring,[]).flat().flatMap(i=>[fence[i][0],LEVELS[0]+LEVELS[1]-5,fence[i][1]]))
    const make=data=>{const b=device.createBuffer({size:data.byteLength,usage:GPUBufferUsage.VERTEX|GPUBufferUsage.COPY_DST});device.queue.writeBuffer(b,0,data);return b}
    const count=corners.length/3, empty=make(new Uint8Array(8*count))
    lid={count,corners:make(corners),empty,x0:-463,x1:-369,z0:-14,z1:140}
  }
  const view=t=>{
    if (!backend.get(t).texture) renderer.initTexture(t)
    return backend.get(t).texture.createView()
  }
  // The corners of the ground go to the card when it is first drawn; here it may be needed a moment earlier.
  function buffer(attribute,index=false) {
    const data=backend.get(attribute)
    if (!data.buffer) index ? backend.createIndexAttribute(attribute) : backend.createAttribute(attribute)
    return backend.get(attribute).buffer
  }
  const spare=[]
  let made=0
  const most=mobile ? 2 : 5
  const take=()=>spare.pop() ?? (made++,{
    tufts:device.createBuffer({size:64*ROOM,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC}),
    counts:device.createBuffer({size:16*MOST,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC|GPUBufferUsage.COPY_DST}),
    cells:device.createBuffer({size:256*MOST,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST}),
    read:device.createBuffer({size:16*MOST,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST})})
  function group(pipeline,cells,at,tufts,counts,oaks) {
    const entries=[{binding:0,resource:{buffer:cells,offset:256*at,size:48}},{binding:1,resource:{buffer:site}},{binding:2,resource:{buffer:tufts}},
      {binding:6,resource:{buffer:backend.get(maps.sheets).buffer}},{binding:8,resource:{buffer:backend.get(maps.small).buffer}}]
    if (counts) entries.push({binding:7,resource:{buffer:pitchBuffer(backend)}},{binding:3,resource:{buffer:counts}},{binding:4,resource:factsView},{binding:5,resource:oaks})
    return device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries})
  }
  function tellSite(rect) {
    device.queue.writeBuffer(site,0,new Float32Array([...maps.corner,maps.w,maps.h,rect?.x ?? 0,rect?.y ?? 0,rect?.z ?? 0,rect?.w ?? 0]))
  }
  const seed=(i,j,cell)=>(Math.imul(i,73856093)^Math.imul(j,19349663)^Math.imul(cell,83492791))>>>0
  return {
    free:()=>spare.length>0 || made<most,
    // square: {x,z,size}; cells: [{i,j,cell,side,fringe}]; meshes: the ground over it; oaks: {oakRect,oakPlot}. How many stand in each cell,
    // how high they lie, and a buffer of just these tufts.
    async plant(square,cells,meshes,oaks) {
      const s=take(), e=device.createCommandEncoder(), {oakRect,oakPlot}=oaks, trees=view(oakPlot.value ?? none)
      tellSite(oakPlot.value && oakRect.value)
      device.queue.writeBuffer(squares,0,new Float32Array([square.x,square.z,square.size,0]))
      const words=new ArrayBuffer(256*cells.length), F=new Float32Array(words), U=new Uint32Array(words)
      let base=0
      const pitch=+near(square.x,square.z,square.size)
      cells.forEach(({i,j,cell,side,fringe},n)=>{
        F.set([i*cell,j*cell,cell,square.size,square.x,square.z],64*n)
        U.set([side,fringe,base,n,seed(i,j,cell),pitch],64*n+6)
        cells[n].base=base
        base+=slots(side,fringe)
      })
      device.queue.writeBuffer(s.cells,0,words)
      device.queue.writeBuffer(s.counts,0,new Int32Array(4*cells.length).map((_,i)=>[0,2**30,-(2**30),0][i%4]))
      const look=e.beginRenderPass({colorAttachments:[{view:factsView,loadOp:'clear',storeOp:'store',clearValue:[0,0,0,-1]}],depthStencilAttachment:{view:depth,depthLoadOp:'clear',depthStoreOp:'discard',depthClearValue:0}})
      look.setBindGroup(0,squaresGroup,[0])
      for (const {geometry,userData} of meshes) {
        const {position,normal,finish,grassMargin}=geometry.attributes, last=buffer(finish)
        look.setPipeline(fact(last.size>=8*finish.count))
        ;[buffer(position),buffer(normal),last,buffer(grassMargin)].forEach((b,i)=>look.setVertexBuffer(i,b))
        look.setIndexBuffer(buffer(geometry.index,true),geometry.index.array.BYTES_PER_ELEMENT===4 ? 'uint32' : 'uint16')
        look.drawIndexed(Math.min(userData.walkable ?? Infinity,geometry.index.count))
      }
      if (lid && square.x<lid.x1 && square.x+square.size>lid.x0 && square.z<lid.z1 && square.z+square.size>lid.z0) {
        look.setPipeline(fact(true))
        ;[lid.corners,lid.empty,lid.empty,lid.empty].forEach((b,i)=>look.setVertexBuffer(i,b))
        look.draw(lid.count)
      }
      look.end()
      const pass=e.beginComputePass()
      pass.setPipeline(plant)
      cells.forEach(({side,fringe},n)=>{pass.setBindGroup(0,group(plant,s.cells,n,s.tufts,s.counts,trees));pass.dispatchWorkgroups(Math.ceil(slots(side,fringe)/64))})
      pass.end()
      e.copyBufferToBuffer(s.counts,0,s.read,0,16*cells.length)
      device.queue.submit([e.finish()])
      await s.read.mapAsync(GPUMapMode.READ,0,16*cells.length)
      const said=new Int32Array(s.read.getMappedRange(0,16*cells.length).slice(0)), copy=device.createCommandEncoder()
      s.read.unmap()
      const all=cells.map(({base},n)=>{
        const [count,low,high]=said.subarray(4*n)
        if (!count) return null
        const own=device.createBuffer({label:'tufts',size:64*count,usage:KEEP})
        copy.copyBufferToBuffer(s.tufts,64*base,own,0,64*count)
        return {count,low:low/64,high:high/64,buffer:own}
      })
      device.queue.submit([copy.finish()])
      spare.push(s)
      return all
    },
    // Matrices that script has made: a buffer of them with what the map says.
    dress(matrices,count) {
      const own=device.createBuffer({label:'tufts',size:64*count,usage:KEEP}), cells=device.createBuffer({size:256,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST}), e=device.createCommandEncoder()
      tellSite()
      device.queue.writeBuffer(own,0,matrices,0,16*count)
      device.queue.writeBuffer(cells,24,new Uint32Array([count]))
      const pass=e.beginComputePass()
      pass.setPipeline(tell)
      pass.setBindGroup(0,group(tell,cells,0,own))
      pass.dispatchWorkgroups(Math.ceil(count/64))
      pass.end()
      device.queue.submit([e.finish()])
      cells.destroy()
      return own
    },
  }
}
