// One picture for all small things: boards, coats of paint, zinc, rust, chips, screws and
// stickers, about a millimetre a pixel. The two finest levels of a model say with a uv which part
// of it lies on them (tools/lod-small/FORMAT.md), and only a few metres from the eye anything
// reads it (gpu-small.js, and props.js for the original renderer). Further away the picture is
// the one without it: every part has the mean colour of the corners it lies on.
//
// Two layers in one texture, so it takes one place among the sixteen of a shader.
//   0  rgb a factor of light, (byte/128)^2.2; alpha the roughness, a factor byte/128, but in parts
//      with holes how much of the pixel is there
//   1  r and a the slope along u and v, coded as v*|v| with v=(byte-128)/127
// Made by tools/lod-small/pack-sheet.py. Phones get it with blocks of 8 x 8, 2.8 MB on the card.
import * as T from 'three'
import { binary, unpackMesh } from './assets.js'
import { mobile } from './device.js'
import { smallTextures } from './detail-size.js'
import { features } from './features.js'
import { packedTexture } from './astc-textures.js'

const FOLDER='./props/small/', VERSION='?v=2', PHONE=8, SIDE=2048
const nothing=new T.DataArrayTexture(new Uint8Array([128,128,128,128,128,128,128,128]),1,1,2)
nothing.needsUpdate=true

// share: rises from 0 to 1 when the picture has come. full, gone: metres from the eye to where
// it shows wholly, and from where on nothing of it does.
export const sheet={map:{value:nothing},share:{value:0},full:mobile ? 5 : 6.5,gone:mobile ? 9 : 12}

// How strong each effect is, for both renderers.
export const strength={
  relief:1,          // slopes of the picture: grain, cracks, orange peel, welds
  colour:1,          // its light and dark
  gloss:1,           // its scratches and rubbed places in the reflection
  dust:.18,          // on faces that look up. More turns tyres and saddles brown
  water:.14,         // marks down upright faces
}
// A scratch in dark paint is as pale as one in light paint: what brightens starts from this colour at least.
export const FLOOR=.045
// The colour of dust, and how rough a part with the picture is by its finish: paint and plastic, metal, stone, timber.
export const dustColour=[.155,.149,.137], roughness=[.58,.40,.86,.80]

// Share of the open sky that a face sees, by the height of its normal: a top all of it, an upright side half.
// The last .08 are those of the baked light (gpu-field.js).
export const openness=up=>up.mul(.46).add(.54)

// The same for the original renderer, in place of gpu-small.js. wear: the soil of the paving.
const number=v=>v.toFixed(4), colour=v=>'vec3('+v.map(number).join()+')'
export const sheetShader=`
  uniform highp sampler2DArray smallSheet;
  uniform float smallShare;
  float smallNear(vec3 P) {return 1.-smoothstep(${number(sheet.full)},${number(sheet.gone)},distance(P,cameraPosition));}
  // Whether there is a hole at this place. at: u, v, how far along, holes; uv and its slopes.
  bool smallHole(vec3 P,vec4 at,vec2 uv,vec2 du,vec2 dv) {
    if (at.w<.5) return false;
    float dots=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    float many=max(length(du),length(dv))*2048.;
    float limit=mix(.5,at.w>1.5 ? .3 : dots*.96+.02,smoothstep(1.2,3.,many));
    float share=at.w>1.5 ? smallNear(P)*smallShare : smallShare;
    return textureGrad(smallSheet,vec3(uv,0.),du,dv).a<limit || dots>share-.002;
  }
  void smallFinish(vec3 P,vec3 px,vec3 py,vec3 n,vec4 at,vec2 uv,vec2 du,vec2 dv,int kind,vec3 base,sampler2D wear,
                   inout vec3 color,inout vec3 normal,inout float rough) {
    float close=smallNear(P);
    if (close<=0.) return;
    float on=at.y>8. ? close*smallShare : 0.;
    if (on>0.) {
      vec4 c=textureGrad(smallSheet,vec3(uv,0.),du,dv);
      vec2 v=(textureGrad(smallSheet,vec3(uv,1.),du,dv).ra*255.-128.)/127.;
      vec2 slope=v*abs(v)*on*${number(strength.relief)};
      float way=sign(du.x*dv.y-dv.x*du.y);
      vec3 T=(px*dv.y-py*du.y)*way, B=(py*du.x-px*dv.x)*way;
      T*=inversesqrt(max(1.e-24,dot(T,T)));
      B*=inversesqrt(max(1.e-24,dot(B,B)));
      vec3 flat_=normalize(mat3(viewMatrix)*n)*(gl_FrontFacing ? 1. : -1.);
      normal=normalize(mix(normal,flat_,on)-mat3(viewMatrix)*(T*slope.x+B*slope.y));
      vec3 factor=mix(vec3(1.),pow(c.rgb*1.9922,vec3(2.2)),on*${number(strength.colour)});
      color=mix(color,base,on);
      color=color*min(factor,1.)+max(color,vec3(${number(FLOOR)}))*max(factor-1.,0.);
      float own=kind==2 ? ${number(roughness[1])} : kind==4 ? ${number(roughness[2])} : kind==5 ? ${number(roughness[3])} : kind==1 ? rough : ${number(roughness[0])};
      rough=mix(rough,own*mix(1.,at.w>.5 ? 1. : c.a*1.9922,${number(strength.gloss)}),on);
    }
    if (kind>5 || kind==1) return;
    vec2 q,qx,qy;
    if (n.y>.7) {q=P.xz/.9; qx=px.xz/.9; qy=py.xz/.9;}
    else {
      bool east=abs(n.x)>abs(n.z);
      q=vec2(east ? P.z : P.x,P.y)/vec2(.55,6.);
      qx=vec2(east ? px.z : px.x,px.y)/vec2(.55,6.);
      qy=vec2(east ? py.z : py.x,py.y)/vec2(.55,6.);
    }
    float g=textureGrad(wear,q,qx,qy).g;
    float dust=smoothstep(.55,.95,n.y)*(smoothstep(.32,.60,g)*.75+.25)*close*${number(strength.dust)};
    float water=(1.-smoothstep(.35,.6,abs(n.y)))*smoothstep(.40,.68,g)*smoothstep(0.,.2,abs(abs(n.x)-abs(n.z)))*close*${number(strength.water)};
    color=mix(color,${colour(dustColour)},dust+water)*(1.-water*.4);
    rough=clamp(rough+(dust+water)*.5,.05,1.);
  }`

function read(parts,side) {
  return new Promise((resolve,reject)=>{
    const worker=new Worker(new URL('./sheet-pixels.js',import.meta.url),{type:'module'})
    const end=(done,value)=>{
      worker.terminate()
      done(value)
    }
    worker.onmessage=({data})=>data.error ? end(reject,Error(data.error)) : end(resolve,data.bytes)
    worker.onerror=()=>end(reject,Error('No worker'))
    worker.postMessage({parts,side},parts)
  })
}
async function load(priority) {
  const files=Array.from({length:PHONE},(_,i)=>FOLDER+'sheet.astc.'+i+'.bin'+VERSION)
  let map=await packedTexture('small things',[SIDE,SIDE,2,files,8],priority,unpackMesh)
  if (!map) {
    const parts=await Promise.all(['colour','last','across','along'].map(name=>binary(FOLDER+'sheet-'+name+'.webp'+VERSION,priority)))
    // Whoever wants the small pictures and has no such blocks takes it at half the size: 11 MB instead of 45.
    const side=smallTextures ? SIDE/2 : SIDE
    map=new T.DataArrayTexture(await read(parts,side),side,side,2)
    map.generateMipmaps=true
    map.minFilter=T.LinearMipmapLinearFilter
    map.magFilter=T.LinearFilter
    map.onUpdate=()=>{map.image.data=null}
    map.needsUpdate=true
  }
  map.wrapS=T.RepeatWrapping
  map.anisotropy=mobile ? 4 : 8
  sheet.map.value=map
}

let asked=null, again=0
export function askForSheet(priority) {
  if (!features.textures || performance.now()<again) return null
  return asked??=load(priority).catch(error=>{
    console.warn('Could not load the picture of the small things. Retrying later.',error)
    asked=null
    again=performance.now()+20000
  })
}
// Before every picture. It comes in within a second, at once behind the loading screen.
let before=0
export function showSheet(now,jump) {
  if (sheet.map.value===nothing || sheet.share.value===1) before=now
  else {
    sheet.share.value=jump ? 1 : Math.min(1,sheet.share.value+Math.min(100,now-before)/1000)
    before=now
  }
}
