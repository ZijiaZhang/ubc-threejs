import * as T from 'three'
import { json, unpack } from './assets.js'
import { mobile } from './device.js'

// A 6 m world grid, lamp records and four interleaved shadow maps per tile
// share one sampler. This fits the terrain pass on 16-sampler mobile GPUs.
const W=1024, H=576, top=H+3, S=128
function bakeAtlas(lamps,depth) {
  if (lamps.length>W || depth.length!==lamps.length*S*S) throw Error('Streetlight depth data does not match the light positions')
  const rows=top+S*Math.ceil(lamps.length/32)
  const data=new Uint8Array(W*rows*4)
  const grid=new Map()
  for(const [i,[x,y,z,h,r,type]] of lamps.entries()) {
    const j=4*(H*W+3*i)
    function word(k,num) {
      if(num<0 || num>65535) throw Error('Streetlight coordinate exceeds the encoding range')
      data[k]=num&255
      data[k+1]=num>>8
    }
    word(j,Math.round((x+640)*24))
    word(j+2,Math.round(y*512))
    word(j+4,Math.round((z+720)*20))
    data[j+6]=Math.round(h*28)
    data[j+7]=Math.round(r*500)
    data[j+8]=type
    const u=(x+640)/6-.5,v=(z+720)/6-.5
    // A cutoff shoulder ensures negligible energy at a cell boundary.
    const reach=Math.min(24,3*h+3)
    const radius=(reach+4.25)/6
    for(let b=Math.ceil(v-radius);b<=v+radius;b++) for(let a=Math.ceil(u-radius);a<=u+radius;a++) {
      const d2=(a-u)**2+(b-v)**2
      if(d2>radius*radius || a<0 || b<0 || a>=512 || b>=H) continue
      const key=512*b+a
      if(!grid.has(key)) grid.set(key,[])
      grid.get(key).push({id:i+1,score:d2/Math.max(1,h*h)})
    }
    const ox=((i>>2)&7)*S,oy=top+(i>>5)*S
    for(let p=i*S*S,b=0;b<S;b++) for(let a=0;a<S;a++)
      data[((oy+b)*W+ox+a)*4+(i&3)]=depth[p++]
  }
  for(const [k,items] of grid) {
    items.sort((a,b)=>a.score-b.score)
    for(let j=0;j<Math.min(4,items.length);j++) {
      data[k*8+j]=items[j].id&255
      data[k*8+j+4]=items[j].id>>8
    }
  }
  const tex=new T.DataTexture(data,W,rows)
  tex.needsUpdate=true
  return tex
}

// Each fixture has a lens on the authored mesh. The additional soft halo is
// depth tested and attenuates with distance, including in the low preset.
function glow(lamps) {
  const base=new T.PlaneGeometry(1,1)
  const g=new T.InstancedBufferGeometry()
  g.index=base.index
  g.setAttribute('position',base.attributes.position)
  const offsets=[],profiles=[]
  for(const [x,y,z,h,r,type] of lamps) {
    offsets.push(x,y-(type===0 ? .02 : .042),z)
    profiles.push(r,type)
  }
  g.setAttribute('origin',new T.InstancedBufferAttribute(new Float32Array(offsets),3))
  g.setAttribute('profile',new T.InstancedBufferAttribute(new Float32Array(profiles),2))
  g.instanceCount=lamps.length
  const m=new T.ShaderMaterial({
    transparent:true,blending:T.AdditiveBlending,depthWrite:false,
    vertexShader:`
      attribute vec3 origin;
      attribute vec2 profile;
      varying vec2 disk;
      varying vec3 tint;
      varying float attenuation;
      void main(){
        vec4 eye=viewMatrix*vec4(origin,1.);
        float d=length(eye.xyz);
        float width=profile.x*6.5+.15;
        float size=max(width,d*.013);
        disk=position.xy*2.;
        bool globe=profile.y<.5;
        tint=profile.y>1.5?vec3(1.,.61,.28):vec3(1.,.72,.41);
        attenuation=(1.-smoothstep(120.,290.,d))*min(1.,width/size);
        attenuation*=globe ? 1. : smoothstep(-.09,.14,(origin.y-cameraPosition.y)/max(d,.01));
        eye.xyz-=normalize(eye.xyz)*(globe?profile.x*1.02:.065);
        eye.xy+=position.xy*size;
        gl_Position=projectionMatrix*eye;
        if(attenuation<.001) gl_Position=vec4(2.,2.,2.,1.);
      }`,
    fragmentShader:`
      varying vec2 disk;
      varying vec3 tint;
      varying float attenuation;
      void main(){
        float r=length(disk);
        if(r>=1.) discard;
        float energy=.135*exp(-r*5.)+.35*exp(-r*r*99.);
        gl_FragColor=vec4(tint*energy*(1.-r)*attenuation,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  const lights=new T.Mesh(g,m)
  lights.frustumCulled=false
  lights.name='Campus luminaires'
  return lights
}

export function streetLighting(scene) {
  const uniforms={afterDark:{value:0},streets:{value:null}}
  let halo,lamps,live=null
  async function select(night) {
    if(night) {
      lamps ??= await json('./finishes/street-lamps.json')
      if(!live) live=bakeAtlas(lamps,new Uint8Array(await unpack('./finishes/lamp-depth.bin')))
      if(!halo) scene.add(halo=glow(lamps))
    }
    if(halo) halo.visible=night
    if(!night && mobile) {
      live?.dispose()
      live=null
    }
    uniforms.streets.value=night ? live : null
    uniforms.afterDark.value=night?1:0
  }
  return {uniforms,select}
}

export const streetShader = /* glsl */ `
  uniform float afterDark;
  uniform highp sampler2D streets;
  vec4 lampData(ivec2 address) { return floor(texelFetch(streets,address,0)*255.+.5); }
  vec4 recordAt(int i) { return lampData(ivec2(i%1024,576+i/1024)); }
  float lampTap(ivec2 origin,ivec2 uv,int channel,float range,float bias) {
    float t=texelFetch(streets,origin+clamp(uv,ivec2(0),ivec2(127)),0)[channel];
    return smoothstep(range-bias,range-.05*bias,t*t*24.);
  }
  float lampShadow(int id,vec3 d,float range,float nl) {
    // Octahedral projection of the downward hemisphere. Four-tap PCF
    // softens quantization while keeping occlusion locked to the world.
    vec2 q=vec2(d.x+d.z,d.z-d.x)/dot(abs(d),vec3(1.))*64.+63.5;
    ivec2 uv=ivec2(floor(q));
    vec2 f=fract(q);
    ivec2 o=ivec2(((id>>2)&7)*128,579+(id>>5)*128);
    int c=id&3;
    float bias=.09+range*(.012+.04*(1.-nl));
    return mix(mix(lampTap(o,uv,c,range,bias),lampTap(o,uv+ivec2(1,0),c,range,bias),f.x),
               mix(lampTap(o,uv+ivec2(0,1),c,range,bias),lampTap(o,uv+ivec2(1),c,range,bias),f.x),f.y);
  }
  vec3 streetLight(vec3 p,vec3 n,vec3 base,out vec3 emission) {
    vec3 result=vec3(0.);
    emission=vec3(0.);
    ivec2 cell=ivec2(floor((p.xz+vec2(640.,720.))/6.));
    if(any(lessThan(cell,ivec2(0)))||any(greaterThanEqual(cell,ivec2(512,576)))) return result;
    cell.x*=2;
    vec4 low=lampData(cell),high=lampData(cell+ivec2(1,0));
    if(low.x==0. && high.x==0.) return result;
    ivec4 lamps=ivec4(low+high*256.)-1;
    for(int k=0;k<4;k++){
      int id=lamps[k];
      if(id<0) break;
      vec4 a=recordAt(3*id), b=recordAt(3*id+1);
      vec3 center=vec3((a.x+256.*a.y)/24.-640.,(a.z+256.*a.w)/512.,(b.x+256.*b.y)/20.-720.);
      vec3 d=center-p;
      float h=b.z/28.,r=b.w/500.;
      float reach=min(24.,3.*h+3.);
      float d2=dot(d,d);
      if(d2>reach*reach) continue;
      float type=recordAt(3*id+2).x;
      float distanceToBulb=sqrt(max(d2,.0001));
      vec3 L=d/distanceToBulb;
      bool globe=type<.5;
      bool post=type>2.5;
      vec3 rgb=type>1.5?vec3(1.,.555,.234):vec3(1.,.678,.37);
      float radial=length(d.xz);
      // Restrict emission to the diffuser, not the stem or upper metal shell.
      bool lens=globe ? radial<r+.028 && abs(d.y)<r+.035 :
        (radial<r+.03 && abs(d.y)<.072 && n.y<-.28);
      if(post && r>.12 && radial<r+.03 && d.y<.04 && d.y> -1.72) lens=true;
      if(lens) emission+=rgb*(globe ? 2.15 : 4.25);
      if(distanceToBulb<r) continue;
      float cutoff=1.-smoothstep(.4*reach,reach,distanceToBulb);
      float nl=max(0.,dot(n,L));
      float beam=globe ? .41+.59*max(0.,L.y) : smoothstep(.025,.49,L.y);
      if(post) beam=.35+.65*smoothstep(-.2,.44,L.y);
      if(beam<=0.) continue;
      float visibility=1.;
      if(d.y>.02) visibility=lampShadow(id,-d,distanceToBulb,nl);
      float power=(globe?.55:post?.44:.82)*h*h;
      float irradiance=power*beam*cutoff/(d2+.24);
      vec3 halfWay=normalize(L+normalize(cameraPosition-p));
      float sheen=.044*pow(max(dot(halfWay,n),0.),22.);
      result+=rgb*irradiance*(visibility*nl*(base+sheen)+.034*base);
    }
    return result;
  }
`
