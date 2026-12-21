import * as T from 'three'
import { unpack } from './assets.js'

// The west entrance occupies the top-left corner of the full atlas.
// Dusk loads that rectangle alone. Both bind to the existing streets slot.
export async function loadBakedLamps(key) {
  if (key !== 'night' && key !== 'gold') return null
  const night = key === 'night'
  const [w, h] = night ? [4096, 3968] : [2277, 97]
  const bytes = await unpack(night ? './finishes/baked-lamps.bin' : './finishes/baked-portal.bin')
  if (bytes.byteLength !== w*h*4) throw Error('灯光烘焙图尺寸错误')
  const atlas = new T.DataTexture(new Uint8Array(bytes), w, h)
  atlas.minFilter = atlas.magFilter = T.LinearFilter
  // The static atlas never changes. Context recovery reloads the scene.
  atlas.onUpdate = () => { atlas.image.data = null; atlas.onUpdate = null }
  atlas.needsUpdate = true
  return atlas
}

// Requires the streets sampler and afterDark uniform from street-light.js.
// The fixed light field stores a signed directional moment and a diffuse
// floor. No lamp positions, depth comparisons or beam profiles are needed
// to shade a receiving surface.
export const bakedLampShader = /* glsl */ `
  vec4 fixedLampData(ivec2 at) {
    return floor(texelFetch(streets,at,0)*255.+.5);
  }
  ivec2 fixedLampCell(ivec2 cell) {
    if(any(lessThan(cell,ivec2(0))) || any(greaterThanEqual(cell,ivec2(512,576))))
      return ivec2(0);
    int i=cell.x+512*cell.y;
    vec4 info=fixedLampData(ivec2(i%4096,97+i/4096));
    return ivec2(info.rb+256.*info.ga);
  }
  float fixedLampEnergy(vec2 px, vec3 n) {
    vec2 size=vec2(textureSize(streets,0));
    vec4 e=textureLod(streets,(px+.5)/size,0.)*255.;
    vec3 v=e.rgb-128.;
    vec3 direction=sign(v)*(exp2(abs(v)*.1)-1.)/128.;
    return max(0.,dot(direction,n))+(exp2(e.a*.04)-1.)/1024.;
  }
  vec2 lampVolumeUV(int page,vec2 local) {
    return vec2((page%455)*9,1744+(page/455)*9)+local*(8./6.);
  }
  float lampSlice(int slot,int layer,vec2 local,vec3 n) {
    if(layer==0) {
      vec2 px=vec2((slot%163)*25,169+(slot/163)*25)+4.*local;
      return fixedLampEnergy(px,n);
    }
    return fixedLampEnergy(lampVolumeUV(11*slot+layer,local),n);
  }
  vec3 bakedLampLight(vec3 p,vec3 n,vec3 base) {
    vec3 energy=vec3(0.);
    if(all(lessThanEqual(abs(p-vec3(50.5,88.,-57.5)),vec3(8.5,5.,12.)))) {
      vec2 st=(p.xz-vec2(42.,-69.5))*4.;
      float layer=clamp((p.y-83.)*3.2,0.,32.);
      vec2 uv=st+vec2(69.*min(floor(layer),31.),0.);
      float flux=mix(fixedLampEnergy(uv,n),fixedLampEnergy(uv+vec2(69.,0.),n),
                     layer-min(floor(layer),31.));
      energy=flux*vec3(1.,.61,.31);
    }
    if(afterDark<.5) return .53*base*energy;
    vec2 world=p.xz+vec2(640.,720.);
    ivec2 cell=ivec2(floor(world/6.));
    int slot=fixedLampCell(cell).x-1;
    if(slot<0) return base*energy;
    vec2 local=world-vec2(cell)*6.;
    vec2 address=lampVolumeUV(slot*11,local);
    vec4 chart=textureLod(streets,(address+.5)/vec2(4096.,3968.),0.);
    float height=p.y-dot(chart.rg,vec2(255.,255./256.));
    if(height>=10.2 || height<=-1.5) return base*energy;
    // Invert h(k)=.28k+.058k². The 25 cm floor chart joins ten
    // progressively wider-spaced slices above the surveyed ground.
    float k=clamp((sqrt(.0784+.232*max(0.,height))-.28)/.116,0.,10.);
    int low=min(9,int(k));
    float beam=lampSlice(slot,low,local,n);
    if(k>float(low)) beam=mix(beam,lampSlice(slot,low+1,local,n),k-float(low));
    float warm=mix(chart.b,chart.a,smoothstep(0.,2.85,height));
    vec3 tint=mix(vec3(1.,.678,.37),vec3(1.,.555,.234),warm);
    beam*=smoothstep(-1.5,-.45,height)*(1.-smoothstep(8.6,10.2,height));
    return base*(energy+beam*tint);
  }

  // A sparse lookup selects only the closest diffuser. Cells containing
  // more than one fitting reference a precomputed nearest-lens map.
  vec3 bakedLens(vec3 p,vec3 n) {
    if(afterDark<.5) return vec3(0.);
    vec2 world=p.xz+vec2(640.,720.);
    ivec2 cell=ivec2(floor(world/6.));
    int id=fixedLampCell(cell).y;
    if(id==0) return vec3(0.);
    if(id>=32768) {
      int tile=id-32768;
      ivec2 at=ivec2(2304+48*(tile%37),1+48*(tile/37));
      ivec2 xy=clamp(ivec2((world-vec2(cell)*6.)*8.),ivec2(0),ivec2(47));
      vec2 pair=fixedLampData(at+xy).rg;
      id=int(pair.x+256.*pair.y);
    }
    vec4 a=fixedLampData(ivec2(2304+2*(id-1),0));
    vec4 b=fixedLampData(ivec2(2305+2*(id-1),0));
    vec3 d=vec3((a.x+256.*a.y)/24.-640.,(a.z+256.*a.w)/512.,
                (b.x+256.*b.y)/20.-720.)-p;
    float r=b.z/500., radial=length(d.xz);
    bool globe=b.w<.5;
    bool lens=globe ? radial<r+.028 && abs(d.y)<r+.035 :
      (radial<r+.03 && abs(d.y)<.072 && n.y<-.28);
    if(b.w>2.5 && r>.12 && radial<r+.03 && d.y<.04 && d.y> -1.72) lens=true;
    vec3 tint=b.w>1.5 ? vec3(1.,.555,.234) : vec3(1.,.678,.37);
    return lens ? tint*(globe ? 2.15 : 4.25) : vec3(0.);
  }
`
