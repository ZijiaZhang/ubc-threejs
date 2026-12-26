import * as T from 'three'
import { json, unpack } from './assets.js'
import { mobile } from './device.js'
import { outerOn, outerIndex, outerLoad } from './outer-files.js'

// A 6 m world grid, lamp records and four interleaved shadow maps per tile
// share one sampler. This fits the terrain pass on 16-sampler mobile GPUs.
// The streets of the outer map reach further north: metres from the first row
// of cells to z 0, and the number of rows.
// 1 while the lanterns burn. Eyes see little colour then, see nightly() in the woods.
export const darkness={value:0}
export const streetGrid=outerOn ? {north:1344,rows:680} : {north:720,rows:576}
const {north}=streetGrid, W=1024, H=streetGrid.rows, top=H+3, S=128
function bakeAtlas(lamps,depth) {
  if (lamps.length>W || depth.length!==lamps.length*S*S) throw Error('Streetlight depth data does not match the light positions')
  const rows=top+S*Math.ceil(lamps.length/32)
  const data=new Uint8Array(W*rows*4)
  const grid=new Map()
  for(const [i,[x,y,z,h,r,type,strength=1]] of lamps.entries()) {
    const j=4*(H*W+3*i), south=Math.round((z+north)*20)
    function word(k,num) {
      if(num<0 || num>65535) throw Error('Streetlight coordinate exceeds the encoding range')
      data[k]=num&255
      data[k+1]=num>>8
    }
    word(j,Math.round((x+640)*24))
    word(j+2,Math.round(y*512))
    word(j+4,south&65535)
    // A byte: a mast above 9.1 m counts as that high, or it would wrap to a low one.
    data[j+6]=Math.min(255,Math.round(h*28))
    data[j+7]=Math.round(r*500)
    data[j+8]=type
    data[j+9]=south>>16
    data[j+10]=Math.round(100*strength)
    const u=(x+640)/6-.5,v=(z+north)/6-.5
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
  for(const [x,y,z,h,r,type,strength,halo] of lamps) {
    offsets.push(x,y-(type===0 || type===4 ? .02 : .042),z)
    profiles.push(halo ?? r,type)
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
        bool globe=profile.y<.5 || profile.y>3.5;
        tint=profile.y>1.5 && !globe?vec3(1.,.61,.28):vec3(1.,.72,.41);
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

// The lanterns of the outer map with their shadows, see tools/outer/load/lamps.py:
// eight numbers each, then the depths as differences along every row.
async function outerLamps() {
  if (!outerOn || !(await outerIndex()).files['lamps.bin']) return null
  const buffer=await outerLoad('lamps.bin'), [magic,n,side]=new Uint32Array(buffer,0,3)
  if (magic!==0x314D4C4F || side!==S) throw Error('Not a list of lanterns')
  const rows=new Float32Array(buffer,12,8*n), depth=new Uint8Array(buffer,12+32*n)
  for (let k=0;k<depth.length;k++) if (k%S) depth[k]+=depth[k-1]
  return {lamps:Array.from({length:n},(_,i)=>[...rows.subarray(8*i,8*i+8)]),depth}
}

export function streetLighting(scene) {
  const uniforms={afterDark:{value:0},streets:{value:null}}
  let halo,lamps,live=null
  async function select(night) {
    if(night) {
      // The list and its depth maps are one pair: an old one beside a new one
      // stops the night. Raise the word in both whenever either file changes.
      lamps ??= await json('./finishes/street-lamps.json?v=ground25')
      if(!live) {
        // The night of the campus does not wait for, or depend on, the rest.
        const [depth,extra]=await Promise.all([unpack('./finishes/lamp-depth.bin?v=ground25'),
          outerLamps().catch(error=>{console.warn('The lanterns of the outer map stay dark',error);return null})])
        let all=lamps, maps=new Uint8Array(depth)
        if(extra) {
          all=[...lamps,...extra.lamps]
          maps=new Uint8Array(all.length*S*S)
          maps.set(new Uint8Array(depth))
          maps.set(extra.depth,depth.byteLength)
        }
        live=bakeAtlas(all,maps)
        if(!halo) scene.add(halo=glow(all))
      }
    }
    if(halo) halo.visible=night
    if(!night && mobile) {
      live?.dispose()
      live=null
    }
    uniforms.streets.value=night ? live : null
    uniforms.afterDark.value=darkness.value=night?1:0
  }
  return {uniforms,select}
}

export const streetShader = /* glsl */ `
  uniform float afterDark;
  uniform highp sampler2D streets;
  vec4 lampData(ivec2 address) { return floor(texelFetch(streets,address,0)*255.+.5); }
  vec4 recordAt(int i) { return lampData(ivec2(i%1024,${H}+i/1024)); }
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
    ivec2 o=ivec2(((id>>2)&7)*128,${top}+(id>>5)*128);
    int c=id&3;
    float bias=.09+range*(.012+.04*(1.-nl));
    return mix(mix(lampTap(o,uv,c,range,bias),lampTap(o,uv+ivec2(1,0),c,range,bias),f.x),
               mix(lampTap(o,uv+ivec2(0,1),c,range,bias),lampTap(o,uv+ivec2(1),c,range,bias),f.x),f.y);
  }
  vec3 streetLight(vec3 p,vec3 n,vec3 base,out vec3 emission) {
    vec3 result=vec3(0.);
    emission=vec3(0.);
    ivec2 cell=ivec2(floor((p.xz+vec2(640.,${north}.))/6.));
    if(any(lessThan(cell,ivec2(0)))||any(greaterThanEqual(cell,ivec2(512,${H})))) return result;
    cell.x*=2;
    vec4 low=lampData(cell),high=lampData(cell+ivec2(1,0));
    if(low.x==0. && high.x==0.) return result;
    ivec4 lamps=ivec4(low+high*256.)-1;
    for(int k=0;k<4;k++){
      int id=lamps[k];
      if(id<0) break;
      vec4 a=recordAt(3*id), b=recordAt(3*id+1), e=recordAt(3*id+2);
      vec3 center=vec3((a.x+256.*a.y)/24.-640.,(a.z+256.*a.w)/512.,(b.x+256.*b.y+65536.*e.y)/20.-${north}.);
      vec3 d=center-p;
      float h=b.z/28.,r=b.w/500.;
      float reach=min(24.,3.*h+3.);
      float d2=dot(d,d);
      if(d2>reach*reach) continue;
      float type=e.x;
      float distanceToBulb=sqrt(max(d2,.0001));
      vec3 L=d/distanceToBulb;
      bool globe=type<.5;
      // 4: a lantern on a street. Its glass throws most of the light sideways,
      // and some up into the crowns, until its lid ends it.
      bool post=type>2.5 && type<3.5, lantern=type>3.5;
      vec3 rgb=type>1.5 && !lantern?vec3(1.,.555,.234):vec3(1.,.678,.37);
      float radial=length(d.xz);
      // Restrict emission to the diffuser, not the stem or upper metal shell.
      bool lens=globe ? radial<r+.028 && abs(d.y)<r+.035 :
        (radial<r+.03 && abs(d.y)<.072 && n.y<-.28);
      if(post && r>.12 && radial<r+.03 && d.y<.04 && d.y> -1.72) lens=true;
      if(lens) emission+=rgb*(globe ? 2.15 : 4.25);
      if(distanceToBulb<r) continue;
      float cutoff=1.-smoothstep(.4*reach,reach,distanceToBulb);
      float nl=max(0.,dot(n,L));
      #ifdef LEAVES
        // Leaves hang at every angle and let light through: the near side of a crown glows.
        if(lantern) { nl=.5+.5*dot(n,L); nl*=.5*nl; }
      #endif
      float beam=globe ? .41+.59*max(0.,L.y) : smoothstep(.025,.49,L.y);
      if(post) beam=.35+.65*smoothstep(-.2,.44,L.y);
      if(lantern) beam=smoothstep(-.75,-.25,L.y)*(1.5-.95*max(L.y,0.));
      if(beam<=0.) continue;
      float visibility=1.;
      if(d.y>.02) visibility=lampShadow(id,-d,distanceToBulb,nl);
      float power=(globe||lantern?.55:post?.44:.82)*h*h*e.z*.01;
      #ifdef LEAVES
        // no leaf beside the glass burns out
        float irradiance=power*beam*cutoff/(d2+3.5);
      #else
        float irradiance=power*beam*cutoff/(d2+.24);
      #endif
      vec3 halfWay=normalize(L+normalize(cameraPosition-p));
      float sheen=.044*pow(max(dot(halfWay,n),0.),22.);
      result+=rgb*irradiance*(visibility*nl*(base+sheen)+.034*base);
    }
    return result;
  }
`
