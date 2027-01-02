// On computers every still picture with small copies is packed on the card at the moment it arrives: a compute shader writes it as BC7, a
// quarter of the memory, into a texture that takes its place before anything is drawn with it. (Phones cannot read BC7: pack-pictures.js.)
// Two ways of BC7 are used, whichever comes closest to the 16 points of a block: one line of colours with 16 steps (6), or three channels on one
// line and the fourth by itself, 4 steps each (5): the rim of a leaf, a normal. Pictures whose points are still kept here (somebody will change
// them) stay as they are. ?bc7=0: none of this.
import { mobile } from './device.js'
import { has, r187, usual } from './gpu-internals.js'

const code=/* wgsl */`
struct Job {w:u32,h:u32,at:u32,row:u32,layer:u32,light:u32,x:u32,y:u32}
@group(0) @binding(0) var source:texture_2d_array<f32>;
@group(0) @binding(1) var<storage,read_write> blocks:array<vec4u>;
@group(0) @binding(2) var<uniform> job:Job;
const W4=array<f32,16>(0,4,9,13,17,21,26,30,34,38,43,47,51,55,60,64);
const W2=array<f32,4>(0,21,43,64);
var<private> px:array<vec4f,16>;
var<private> ix:array<u32,16>;
var<private> out:vec4u;
fn put(at:u32,n:u32,v:u32) {
  let i=at>>5u; let s=at&31u;
  out[i]|=v<<s;
  if (s+n>32u) {out[i+1u]|=v>>(32u-s);}
}
// The two ends of the line that fits the points best. use: which channels count.
struct Ends {a:vec4f,b:vec4f}
fn ends(use_:vec4f)->Ends {
  var mean=vec4f(0); var low=vec4f(255); var high=vec4f(0);
  for (var i=0u;i<16u;i++) {mean+=px[i];low=min(low,px[i]);high=max(high,px[i]);}
  mean/=16.;
  var m=mat4x4f();
  for (var i=0u;i<16u;i++) {let d=(px[i]-mean)*use_;m+=mat4x4f(d*d.x,d*d.y,d*d.z,d*d.w);}
  var v=(high-low)*use_;
  if (dot(v,v)<.25) {return Ends(mean*use_,mean*use_);}
  // Start from the column of the channel that changes most.
  let s=vec4f(m[0][0],m[1][1],m[2][2],m[3][3]); let most=max(max(s.x,s.y),max(s.z,s.w));
  if (s.x==most) {v=m[0];} else if (s.y==most) {v=m[1];} else if (s.z==most) {v=m[2];} else {v=m[3];}
  for (var k=0;k<6;k++) {v=m*v;let l=length(v);if (l<1e-6) {break;} v/=l;}
  v/=max(length(v),1e-6);
  var t0=0.; var t1=0.;
  for (var i=0u;i<16u;i++) {let t=dot(px[i]-mean,v);t0=min(t0,t);t1=max(t1,t);}
  return Ends(clamp((mean+t0*v)*use_,vec4f(0),vec4f(255)),clamp((mean+t1*v)*use_,vec4f(0),vec4f(255)));
}
// Way 6: seven bits a channel and one more that all four share.
fn seven(e:vec4f,opaque_:bool)->vec4f {
  let b=clamp(round((e-1.)/2.),vec4f(0),vec4f(127))*2.+1.;
  if (opaque_) {return b;}
  let a=clamp(round(e/2.),vec4f(0),vec4f(127))*2.;
  return select(b,a,dot(a-e,a-e)<dot(b-e,b-e));
}
fn pick(a:vec4f,b:vec4f)->f32 {
  let d=b-a; let dd=max(dot(d,d),1e-6); var error=0.;
  for (var i=0u;i<16u;i++) {
    let t=clamp(dot(px[i]-a,d)/dd,0.,1.)*15.; var best=1e9; var k=0u;
    for (var j=max(0,i32(t)-0);j<=min(15,i32(t)+1);j++) {
      let c=floor((a*(64.-W4[j])+b*W4[j]+32.)/64.)-px[i]; let e=dot(c,c);
      if (e<best) {best=e;k=u32(j);}
    }
    ix[i]=k;error+=best;
  }
  return error;
}
fn fit()->Ends {       // the ends that suit the chosen steps best (least squares)
  var aa=0.; var ab=0.; var bb=0.; var p=vec4f(0); var q=vec4f(0);
  for (var i=0u;i<16u;i++) {let w=W4[ix[i]]/64.;let u=1.-w;aa+=u*u;ab+=u*w;bb+=w*w;p+=u*px[i];q+=w*px[i];}
  let det=aa*bb-ab*ab;
  if (det<1e-3) {return Ends(vec4f(-1),vec4f(-1));}
  return Ends(clamp((p*bb-q*ab)/det,vec4f(0),vec4f(255)),clamp((q*aa-p*ab)/det,vec4f(0),vec4f(255)));
}
fn way6(opaque_:bool)->f32 {
  var e=ends(vec4f(1)); var least=1e9; var A=vec4f(0); var B=vec4f(0); var keep:array<u32,16>;
  for (var turn=0;turn<3;turn++) {
    let a=seven(e.a,opaque_); let b=seven(e.b,opaque_); let error=pick(a,b);
    if (error<least) {least=error;A=a;B=b;keep=ix;} else {break;}
    if (error==0.) {break;}
    e=fit();
    if (e.a.x<0.) {break;}
  }
  if (keep[0]>7u) {let t=A;A=B;B=t;for (var i=0u;i<16u;i++) {keep[i]=15u-keep[i];}}
  let a=vec4u(A); let b=vec4u(B);
  out=vec4u(0);
  put(0u,7u,64u);
  for (var c=0u;c<4u;c++) {put(7u+14u*c,7u,a[c]>>1u);put(14u+14u*c,7u,b[c]>>1u);}
  put(63u,1u,a.x&1u);put(64u,1u,b.x&1u);
  put(65u,3u,keep[0]);
  for (var i=1u;i<16u;i++) {put(64u+4u*i,4u,keep[i]);}
  return least;
}
// Way 5. One channel has changed places with alpha and goes by itself.
var<private> ic:array<u32,16>;
var<private> ia:array<u32,16>;
fn wide(v:vec4f)->vec4f {let q=vec4u(clamp(round(v*127./255.),vec4f(0),vec4f(127)));return vec4f((q<<vec4u(1))|(q>>vec4u(6)));}
fn swapped(v:vec4f,turn:u32)->vec4f {
  switch turn {case 1u:{return v.wyzx;} case 2u:{return v.xwzy;} case 3u:{return v.xywz;} default:{return v;}}
}
fn way5(turn:u32,limit:f32)->f32 {
  for (var i=0u;i<16u;i++) {px[i]=swapped(px[i],turn);}
  let e=ends(vec4f(1,1,1,0)); var a=wide(e.a); var b=wide(e.b);a.w=0.;b.w=0.;
  var lo=255.; var hi=0.;
  for (var i=0u;i<16u;i++) {lo=min(lo,px[i].w);hi=max(hi,px[i].w);}
  lo=round(lo);hi=round(hi);
  var error=0.;
  for (var i=0u;i<16u;i++) {
    var bc=1e9; var ba=1e9;
    for (var j=0u;j<4u;j++) {
      let c=floor((a.xyz*(64.-W2[j])+b.xyz*W2[j]+32.)/64.)-px[i].xyz; let ec=dot(c,c); if (ec<bc) {bc=ec;ic[i]=j;}
      let d=floor((lo*(64.-W2[j])+hi*W2[j]+32.)/64.)-px[i].w; if (d*d<ba) {ba=d*d;ia[i]=j;}
    }
    error+=bc+ba;
  }
  for (var i=0u;i<16u;i++) {px[i]=swapped(px[i],turn);}
  if (error>=limit) {return error;}
  if (ic[0]>1u) {let t=a;a=b;b=t;for (var i=0u;i<16u;i++) {ic[i]=3u-ic[i];}}
  if (ia[0]>1u) {let t=lo;lo=hi;hi=t;for (var i=0u;i<16u;i++) {ia[i]=3u-ia[i];}}
  out=vec4u(0);
  put(0u,6u,32u);put(6u,2u,turn);
  for (var c=0u;c<3u;c++) {put(8u+14u*c,7u,u32(a[c])>>1u);put(15u+14u*c,7u,u32(b[c])>>1u);}
  put(50u,8u,u32(lo));put(58u,8u,u32(hi));
  put(66u,1u,ic[0]);put(97u,1u,ia[0]);
  for (var i=1u;i<16u;i++) {put(65u+2u*i,2u,ic[i]);put(96u+2u*i,2u,ia[i]);}
  return error;
}
@compute @workgroup_size(8,8) fn pack(@builtin(global_invocation_id) id:vec3u) {
  let b=id.xy;
  if (b.x*4u>=job.w||b.y*4u>=job.h) {return;}
  var opaque_=true;
  for (var i=0u;i<16u;i++) {
    let at=min(b*4u+vec2u(i&3u,i>>2u),vec2u(job.w,job.h)-1u);
    var v=textureLoad(source,at,job.layer,0);
    // The view hands out light; the picture is written as it came.
    if (job.light==1u) {let c=v.rgb;v=vec4f(select(1.055*pow(max(c,vec3f(1e-9)),vec3f(1./2.4))-.055,12.92*c,c<=vec3f(.0031308)),v.a);}
    px[i]=round(clamp(v,vec4f(0),vec4f(1))*255.);
    if (px[i].w<255.) {opaque_=false;}
  }
  var least=way6(opaque_); var best=out;
  if (least>16.) {
    for (var turn=0u;turn<4u;turn++) {
      if (opaque_&&turn==0u) {continue;}
      let e=way5(turn,least);
      if (e<least) {least=e;best=out;}
    }
  }
  blocks[job.at+b.y*job.row+b.x]=best;
}`

export async function packOnCard(renderer) {
  const {backend}=renderer, textures=renderer._textures, device=backend.device
  if (mobile || new URLSearchParams(location.search).get('bc7')==='0' || !device?.features.has('texture-compression-bc')) return
  if (!r187 || !has(backend,'generateMipmaps') || !has(textures,'updateTexture')) return usual('the packing of pictures')
  // A card or browser that does not take the shader keeps its pictures as they come.
  device.pushErrorScope('validation')
  const pipeline=device.createComputePipeline({layout:'auto',compute:{module:device.createShaderModule({code}),entryPoint:'pack'}})
  const wrong=await device.popErrorScope()
  if (wrong) return console.warn('Pictures stay as they come',wrong.message)
  // Normals of rough things, every point another way, lose too much (less than 34 dB, measured 2026-12-31): they stay as they come.
  const rough=/(moss|litter|gravel|bark-(grey|fir|cedar|smooth|cherry))-n\.|(mulch|paving)-detail/
  const packed=new WeakMap()
  let saved=0, count=0, fresh=0, reuse=null
  function fits(t,g) {
    if (t.isCompressedTexture || t.isRenderTargetTexture || t.isStorageTexture || t.isCubeTexture || t.isVideoTexture || t.isData3DTexture || t.isFramebufferTexture || t.isCanvasTexture) return false
    if (t.isDataTexture || t.isDataArrayTexture || !t.generateMipmaps || t.userData.stream) return false
    if (!g?.format.endsWith('-srgb') && (!t.userData.file || rough.test(t.userData.file))) return false
    return !!g && /^rgba8unorm/.test(g.format) && g.dimension==='2d' && g.width>=128 && g.height>=64 && g.width%4===0 && g.height%4===0 && g.mipLevelCount>1 && g.sampleCount===1
  }
  function pack(t,data) {
    const g=data.texture, {width,height,mipLevelCount:levels,depthOrArrayLayers:layers}=g, light=g.format.endsWith('-srgb')
    const jobs=[]
    let size=0
    for (let l=0;l<levels;l++) {
      const w=Math.max(1,width>>l), h=Math.max(1,height>>l), across=Math.ceil(w/4), down=Math.ceil(h/4), row=Math.ceil(across/16)*16
      jobs.push({w,h,across,down,row,at:size})
      size+=row*down
    }
    const old=packed.get(t)?.own, own=old&&old===reuse?old:device.createTexture({label:g.label,size:[width,height,layers],mipLevelCount:levels,format:'bc7-rgba-unorm'+(light?'-srgb':''),usage:GPUTextureUsage.TEXTURE_BINDING|GPUTextureUsage.COPY_DST|GPUTextureUsage.COPY_SRC})
    const blocks=device.createBuffer({size:16*size,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC})
    const words=new Uint32Array(64*levels*layers)
    for (let k=0;k<layers;k++) jobs.forEach(({w,h,row,at},l)=>words.set([w,h,at,row,k,+light,0,0],64*(k*levels+l)))
    const says=device.createBuffer({size:words.byteLength,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST})
    device.queue.writeBuffer(says,0,words)
    const e=device.createCommandEncoder(), views=jobs.map((_,l)=>g.createView({dimension:'2d-array',baseMipLevel:l,mipLevelCount:1}))
    for (let k=0;k<layers;k++) {
      const pass=e.beginComputePass()
      pass.setPipeline(pipeline)
      jobs.forEach(({across,down},l)=>{
        pass.setBindGroup(0,device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries:[{binding:0,resource:views[l]},{binding:1,resource:{buffer:blocks}},{binding:2,resource:{buffer:says,offset:256*(k*levels+l),size:32}}]}))
        pass.dispatchWorkgroups(Math.ceil(across/8),Math.ceil(down/8))
      })
      pass.end()
      jobs.forEach(({across,down,row,at},l)=>e.copyBufferToTexture({buffer:blocks,offset:16*at,bytesPerRow:16*row,rowsPerImage:down},{texture:own,mipLevel:l,origin:[0,0,k]},[4*across,4*down,1]))
    }
    device.queue.submit([e.finish()])
    data.texture=own
    blocks.destroy()
    says.destroy()
    globalThis.packCheck?.(t,g,own)
    if (!globalThis.packCheck) g.destroy()
    fresh=16*size*layers
    packed.set(t,{version:t.version,own})
    if (own!==old) count++
  }
  const made=backend.generateMipmaps
  backend.generateMipmaps=function(texture,...more) {
    made.call(this,texture,...more)
    const data=backend.get(texture)
    if (fits(texture,data.texture)) try {pack(texture,data)} catch (error) {console.warn('A picture stays as it is',error)}
  }
  // New points for a packed picture: they arrive in an ordinary one and are packed into the same place. Nothing that is drawn with it in the
  // same picture of the screen may find it gone.
  const update=textures.updateTexture
  textures.updateTexture=function(texture,options) {
    fresh=0
    const was=packed.get(texture), data=was && was.version!==texture.version && backend.get(texture)
    if (data && data.texture===was.own) {
      const o=was.own, plain=device.createTexture({size:[o.width,o.height,o.depthOrArrayLayers],mipLevelCount:o.mipLevelCount,format:o.format.replace('bc7-rgba','rgba8'),usage:GPUTextureUsage.TEXTURE_BINDING|GPUTextureUsage.COPY_DST|GPUTextureUsage.COPY_SRC|GPUTextureUsage.RENDER_ATTACHMENT})
      data.texture=plain
      reuse=o
      let generation
      try {generation=update.call(this,texture,options)}
      finally {
        reuse=null
        if (data.texture===plain) {data.texture=o;plain.destroy()}      // no new points came after all
      }
      return generation
    }
    const generation=update.call(this,texture,options)
    if (fresh) {
      // three.js has counted by the format of the file.
      const {memoryMap,memory}=renderer.info, was=memoryMap?.get(texture)
      if (typeof was==='number' && was>fresh) {memoryMap.set(texture,fresh);memory.total-=was-fresh;memory.texturesSize-=was-fresh;saved+=was-fresh}
      fresh=0
    }
    return generation
  }
  globalThis.packedPictures=()=>({count,saved:Math.round(saved/1048576),waiting:0})
}
