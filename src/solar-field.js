import * as T from 'three'
import {json,unpack} from './assets.js'
import {mobile} from './device.js'

const root='./finishes/solar/'
const side=512, bytes=side*side*2
const versionTag='?grid=128-32-10-5'
const offsets=[0,128,256]
const reach=mobile ? [340,112,55] : [670,202,104]
const priority=[4.2,1.75,1]
const slots=mobile ? 32 : 88

// The first two layers are reserved for page addresses and the preintegrated
// directional lighting table. Coarse visibility stays resident in every
// direction. Fine pages never require another texture unit.
async function depth(url,w,h,rank=0) {
  const src=new Uint16Array(await unpack(url,rank))
  if(src.length!==w*h) throw Error('光照分块尺寸不匹配 '+url)
  for(let k=0;k<src.length;k+=w)
    for(let i=k+1;i<k+w;i++) src[i]+=src[i-1]
  return new Uint8Array(src.buffer)
}

export async function solarBank(key,point) {
  const index=await json(root+'index.json'+versionTag)
  const {base,levels,origin,u,v,d}=index.lights[key]
  const {width,height,step}=base
  const cols=Math.ceil(width/side), rows=Math.ceil(height/side)
  const start=2+cols*rows
  if(index.tile!==side || index.border!==2 || start+slots>255 || levels.length!==offsets.length)
    throw Error('光照分块布局不兼容')
  const [coarse,sky]=await Promise.all([
    depth(root+key+'/base.bin'+versionTag,width,height), unpack(root+key+'/sky.bin')
  ])
  if(sky.byteLength!==bytes) throw Error('天空辐照度表尺寸不匹配')
  const data=new Uint8Array(bytes*(start+slots))
  data.set(new Uint8Array(sky),bytes)
  for(let y=0;y<height;y++) for(let col=0;col<cols;col++) {
    const offset=(2+Math.floor(y/side)*cols+col)*bytes+2*(y%side)*side
    const a=2*(y*width+col*side)
    data.set(coarse.subarray(a,a+2*Math.min(side,width-col*side)),offset)
  }
  const texture=new T.DataArrayTexture(data,side,side,start+slots)
  texture.format=T.RGFormat
  texture.magFilter=texture.minFilter=T.LinearFilter
  // Streaming may finish before the first render. Upload the entire bank
  // once (including the lighting LUT) before enabling per-layer uploads.
  let uploaded=false
  texture.onUpdate=()=>{uploaded=true}
  texture.needsUpdate=true
  const pages=[]
  levels.forEach(({tiles,step},level)=>{
    const span=step*(side-4)
    for(const [x,y] of tiles) {
      if(x<0 || y<0 || x>=side || y+offsets[level]>=(offsets[level+1]??side)) throw Error('光照分块坐标无效')
      pages.push({span,x:(x+.5)*span,y:(y+.5)*span,level,
        url:root+key+'/'+level+'-'+x+'-'+y+'.bin'+versionTag,
        address:2*(x+side*(y+offsets[level]))})
    }
  })
  const resident=new Map()
  let stopped=false,dirty=false,first=true,revision=0
  const uniforms={
    solarField:texture,
    solarU:new T.Vector4(...u,-origin[0]),
    solarV:new T.Vector4(...v,-origin[1]),
    solarD:new T.Vector3(...d),
    solarSize:new T.Vector4(width,height,cols,step),
    solarScale:new T.Vector4(levels[0].step,levels[1].step,index.scale,index.offset),
    solarFine:levels[2].step
  }
  function load(tile,rank) {
    if(resident.has(tile)) return
    if(!tile.pending) tile.pending=depth(tile.url,side,side,rank).then(buffer=>{
      if(stopped || !tile.wanted) return
      let slot=start+resident.size
      if(resident.size===slots) {
        let victim
        for(const other of resident.keys()) {
          if(!other.wanted && (!victim || other.distance>victim.distance)) victim=other
        }
        if(!victim) return
        slot=resident.get(victim)
        data[victim.address]=0
        resident.delete(victim)
      }
      data.set(buffer,slot*bytes)
      resident.set(tile,slot)
      data[tile.address]=slot
      if(!first) {
        if(uploaded) {
          texture.addLayerUpdate(slot)
          texture.addLayerUpdate(0)
        }
        texture.needsUpdate=true
        dirty=true
      }
    }).finally(()=>{tile.pending=null})
    return tile.pending
  }
  function project(axis,{x,y,z}) {
    const elevation=Number.isFinite(y)&&y>0 ? y : 85
    return axis[0]*x+axis[1]*elevation+axis[2]*z
  }
  async function prepare(position,initial=false) {
    const id=++revision
    const a=project(u,position)-origin[0], b=project(v,position)-origin[1]
    const wanted=[]
    for(const tile of pages) {
      const dx=Math.abs(tile.x-a), dy=Math.abs(tile.y-b)
      const distance=Math.hypot(Math.max(0,dx-.5*tile.span),Math.max(0,dy-.5*tile.span))
      tile.wanted=false
      tile.distance=distance
      if(distance < reach[tile.level]) {
        tile.score=distance/priority[tile.level]+.005*(dx+dy)
        wanted.push(tile)
      }
    }
    wanted.sort((a,b)=>a.score-b.score)
    if(wanted.length>slots) wanted.length=slots
    for(const t of wanted)t.wanted=true
    if(initial) {
      await Promise.all(wanted.filter(t=>t.distance<Math.min(45,.65*t.span)).map(t=>load(t,0)))
      first=false
    }
    // Prioritise the walking surface. Do not queue an entire region ahead
    // of the next turn or map jump. Older in-flight tiles are safe to drop.
    let next=0
    async function worker(){
      while(!stopped && id===revision && next<wanted.length) {
        const tile=wanted[next++]
        try {await load(tile,1)}
        catch(error) {if(!stopped)console.warn('暂用基础光照',tile.url,error)}
      }
    }
    for(let i=0;i<(mobile?2:4);i++) worker()
  }
  function dispose(){stopped=true;texture.dispose()}
  try {await prepare(point,true)} catch(error){dispose();throw error}
  return {key,uniforms,prepare,dispose,changed(){const value=dirty;dirty=false;return value}}
}

export function solarUniforms() {
  return {solarField:{value:null},solarU:{value:new T.Vector4()},solarV:{value:new T.Vector4()},
    solarD:{value:new T.Vector3()},solarSize:{value:new T.Vector4()},solarScale:{value:new T.Vector4()},solarFine:{value:0}}
}

export const solarShader=/* glsl */`
  uniform highp sampler2DArray solarField;
  uniform vec4 solarU,solarV,solarSize,solarScale;
  uniform vec3 solarD;
  uniform float solarFine;
  int solarPage(vec2 coord,float pitch,int offset) {
    ivec2 cell=ivec2(floor(coord/(508.*pitch)));
    return int(texelFetch(solarField,ivec3(cell.x,cell.y+offset,0),0).r*255.+.5);
  }
  float solarTap(ivec2 px,int layer,vec2 delta,vec2 slope,float elevation,float bias) {
    if(layer==0) {
      px=clamp(px,ivec2(0),ivec2(solarSize.xy)-1);
      layer=2+px.x/512+int(solarSize.z)*(px.y/512);
      px=px%512;
    }
    vec2 rg=texelFetch(solarField,ivec3(px,layer),0).rg;
    float blocker=dot(rg,vec2(255.,65280.))/solarScale.z-solarScale.w;
    float margin=elevation+dot(slope,delta)-blocker;
    // Keep the full half-step quantization error in the lit interval.
    return smoothstep(-bias,-max(.15*bias,.5/solarScale.z+.0005),margin);
  }
  float solarVisibility(vec3 p,vec3 n) {
    vec4 world=vec4(p,1.);
    vec2 pos=vec2(dot(solarU,world),dot(solarV,world));
    if(any(lessThan(pos,vec2(0.)))||any(greaterThanEqual(pos,solarSize.xy*solarSize.w))) return 1.;
    float pitch=solarFine;
    int layer=solarPage(pos,pitch,${offsets[2]});
    if(layer==0) {
      pitch=solarScale.y;
      layer=solarPage(pos,pitch,${offsets[1]});
    }
    if(layer==0) {
      pitch=solarScale.x;
      layer=solarPage(pos,pitch,0);
    }
    if(layer==0) pitch=solarSize.w;
    vec2 coord=pos/pitch;
    if(layer!=0) coord=mod(coord,508.)+2.;
    vec2 f=fract(coord-.5);
    ivec2 px=ivec2(floor(coord-.5));
    // Reconstruct the local receiver plane at each filtering tap so slopes
    // and the sides of buildings do not shadow themselves.
    float nl=dot(n,solarD);
    float inv=sign(nl)/max(abs(nl),.18);
    vec2 slope=vec2(0.,solarV.y)-vec2(dot(n,solarU.xyz),dot(n,solarV.xyz))*solarD.y*inv;
    slope=clamp(slope,vec2(-2.),vec2(2.))*pitch;
    float bias=.014+pitch*(.18+.12*(1.-abs(nl)));
    return mix(
      mix(solarTap(px,layer,-f,slope,p.y,bias),
          solarTap(px+ivec2(1,0),layer,vec2(1.,0.)-f,slope,p.y,bias),f.x),
      mix(solarTap(px+ivec2(0,1),layer,vec2(0.,1.)-f,slope,p.y,bias),
          solarTap(px+ivec2(1),layer,vec2(1.)-f,slope,p.y,bias),f.x),f.y);
  }
`
