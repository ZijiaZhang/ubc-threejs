// One shared material family for every loose or built thing on the shore:
// driftwood, stones, rubble, stairs, towers, rafts, ships.
//
// Vertex attributes
//   ink         u8 x 4 normalised   colour (sRGB) and the code byte of the face:
//                                   bits 0-4 material, 5-6 grain axis, 7 moss
//   bakedLight  u8 x 4 normalised   bounce rgb, sky. Per vertex on unique
//                                   meshes, per instance on instanced ones.
//   uv          f32 x 2             only for grain axis 3 and for pictures
//   tint        u8 x 4 normalised   per instance: rgb 128 = 1, a = any number
//                                   that shifts the scan from piece to piece
// gpu-shore-skins.js holds the same shader for the node renderers.
import * as T from 'three'
import { mobile } from './device.js'
import { fast } from './fast.js'
import { seaHaze } from './far-sea.js'
import { greySheet, noiseMap, noiseShader } from './shore-reliefs.js'
import { offer, standIn } from './kinds.js'

export const SKINS = ['driftwood','bark','cut end','squared timber','angular rubble','rounded stone',
  'board-marked concrete','painted concrete','rusted steel','painted metal','plain','rope','canvas',
  'grit fill','lamp','weed']

// tools/shore/skins/skins.py: slope across, slope down, brightness of
// 0 wood, 1 bark, 2 stone, 3 rust. Metres across and down, gain of the slope.
export const SKIN_SIZE=[[.6,1.2],[1,2],[.9,.9],[.8,.8]], SKIN_GAIN=[1.5,1.5,1.2,.7]
export const skins=greySheet('skins',[128,128,128])

const family = new Map()
// Stands in for the picture, so that a wall with one needs no other program.
// The node renderers write another shader for a picture without a filter, so with
// ?fast=1 its one point is filtered like a real picture and stays what it is.
export const noPicture=new T.DataTexture(new Uint8Array(4),1,1)
if (fast) noPicture.magFilter=noPicture.minFilter=T.LinearFilter
noPicture.needsUpdate=true

// instanced: the mesh is an InstancedMesh with a 'tint'.
// far: moved to the far plane and paled by the air, for ships.
// picture: a texture shown on material 7 from uv.
export function thingsMaterial({instanced=false,far=false,picture=null}={}) {
  const key=[instanced,far,picture?.uuid??''].join(':')
  if (family.has(key)) return family.get(key)
  const material=new T.MeshStandardMaterial({roughness:.86})
  family.set(key,material)
  material.name='Shore things'
  material.userData.vertexLight=true
  material.shoreThing={instanced,far,picture}
  material.defaultAttributeValues={uv:[0,0]}
  material.customProgramCacheKey=()=>'shore-things:'+[instanced,far]
  material.onBeforeCompile=(shader,renderer)=>{
    skins.load(renderer).catch(error=>console.warn('The things of the shore stay plain',error))
    // The uniform object is shared, so the loaded file reaches every material.
    Object.assign(shader.uniforms,{shoreSkins:skins.uniform,shoreNoiseMap:{value:noiseMap},seaHaze:{value:seaHaze}})
    if (!instanced && !far) shader.uniforms.shorePicture={value:picture??noPicture}
    shader.vertexShader=`
      attribute vec4 ink;
      ${instanced?'attribute vec4 tint;':''}
      varying vec3 vInk, vSpot, vPiece, vFace, vAxisX, vAxisY, vSite;
      varying vec4 vKind;
      varying vec2 vWear;
    `+shader.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      vInk = pow(ink.rgb,vec3(2.2))${instanced?'*tint.rgb*(255./128.)':''};
      float code = floor(ink.a*255.+.5);
      float piece = ${instanced?'floor(tint.a*255.+.5)':'0.'};
      vKind = vec4(mod(code,32.),mod(floor(code/32.),4.),step(127.5,code),fract(piece*.37));
      // Metres on the thing itself: the grain of a stone does not grow with it.
      vec3 thingScale = ${instanced?'vec3(length(instanceMatrix[0].xyz),length(instanceMatrix[1].xyz),length(instanceMatrix[2].xyz))':'vec3(1.)'};
      vSpot = position*thingScale;
      vPiece = vSpot+piece*vec3(.731,.417,.583);
      vFace = normal/thingScale;
      vWear = ${instanced?'(uv-.5)*thingScale.xy+.5':'uv'};
      mat4 stand = modelMatrix${instanced?'*instanceMatrix':''};
      vSite = (stand*vec4(position,1.)).xyz;
      vAxisX = normalize((viewMatrix*vec4(stand[0].xyz,0.)).xyz);
      vAxisY = normalize((viewMatrix*vec4(stand[1].xyz,0.)).xyz);`)
    if (far) shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`
      #include <project_vertex>
      // Beyond the 900 m of the camera, but in front of the ridges.
      gl_Position.z = gl_Position.w*(1.-.02/(1500.+length(mvPosition.xyz)));`)
    shader.fragmentShader=(far ? ships : things(!instanced))+shader.fragmentShader
      .replace('#include <color_fragment>',`
        thingFace();
        diffuseColor.rgb = thingColor;`)
      .replace('#include <roughnessmap_fragment>','float roughnessFactor = thingRough;')
      .replace('#include <normal_fragment_maps>',`
        #include <normal_fragment_maps>
        {
          vec3 bent = thingBump.x*vAxisX+thingBump.y*vAxisY+thingBump.z*cross(vAxisX,vAxisY);
          normal = normalize(normal-bent+normal*dot(bent,normal));
        }`)
      .replace('#include <emissivemap_fragment>','totalEmissiveRadiance += thingGlow;')
      .replace('#include <lights_fragment_maps>',`
        #include <lights_fragment_maps>
        #if defined( RE_IndirectDiffuse )
          irradiance *= thingLift;
          iblIrradiance *= thingLift;
        #endif`)
    if (far) shader.fragmentShader=shader.fragmentShader.replace('#include <fog_fragment>',
      'gl_FragColor.rgb = mix(gl_FragColor.rgb,airHaze(),1.-.95*exp(-.00005*length(vViewPosition)));')
  }
  return material
}

const head = noiseShader+/* glsl */ `
uniform vec3 seaHaze;
varying vec3 vInk, vSpot, vPiece, vFace, vAxisX, vAxisY, vSite;
varying vec4 vKind;
varying vec2 vWear;
vec3 thingColor, thingBump, thingGlow;
float thingRough, thingLift = 1.;
float thingPatch(vec2 a, vec2 b, float fit, float k) {
  float r = fit>0. ? shoreNoise(a*k) : 0.;
  return fit<1. ? mix(shoreNoise(b*k+.37),r,fit) : r;
}
float thingHash(vec2 p) {
  vec3 h = fract(p.xyx*vec3(.1031,.1130,.1370));
  h += dot(h,h.yzx+33.33);
  return fract((h.x+h.y)*h.z);
}
`

// Ships lie half a kilometre away: paint, rust in streaks, a dark water line.
const ships = head+/* glsl */ `
void thingFace() {
  int kind = int(vKind.x+.5);
  float broad = shoreNoise(vec2(vSite.x+vSite.z*.6,vSite.z-vSite.x*.35)*.09+vSite.y*vec2(.07,.13));
  float drip = smoothstep(.62,.9,shoreNoise(vec2((vSite.x+vSite.z)*.8,vSite.y*.07)));
  thingColor = vInk*(.84+.30*broad);
  if (kind==8 || kind==9) thingColor = mix(thingColor,vec3(.13,.055,.022),drip*.45);
  thingColor *= mix(.45,1.,smoothstep(.2,1.4,vSite.y));
  thingBump = vec3(0.);
  thingRough = .78;
  // Full lamps at night, a third of them in the evening (its haze is reddish).
  thingGlow = kind==14 ? vInk*7.*max(1.-smoothstep(.05,.15,seaHaze.g),.33*smoothstep(1.2,1.8,seaHaze.r/seaHaze.b)) : vec3(0.);
}
`

// With ?fast=1, see kinds.js: loose things as shore-things.js makes them, and on
// the beaches the built ones of shore-built.js, among them the towers with their
// painting and the ships.
offer('things',where=>{
  const body={position:'f32x3',normal:'i8x4n',ink:'u8x4n'}, worn={...body,uv:'f32x2'}, light={bakedLight:'u8x4n'}
  const loose=thingsMaterial({instanced:true}), each={...light,tint:'u8x4n'}
  const list=[body,worn].map(layout=>standIn('Shore things',loose,layout,{each,instances:true,casts:true}))
  if (where!=='shore') return list
  const picture=new T.Texture()
  picture.colorSpace=T.SRGBColorSpace
  picture.flipY=false
  const built=thingsMaterial()
  return [...list,...[body,worn].map(layout=>standIn('Shore built',built,{...layout,...light},{casts:true})),
    standIn('Shore built with a picture',thingsMaterial({picture}),{...worn,...light},{casts:true}),
    standIn('Shore ship',thingsMaterial({far:true}),{...body,...light},{receives:false})]
})

const things = picture => head+/* glsl */ `
precision highp sampler2DArray;
uniform sampler2DArray shoreSkins;
${picture ? 'uniform sampler2D shorePicture;' : ''}
// xy slope across and down, z brightness, 1 on average.
vec3 thingSkin(int k, vec2 q, vec2 dx, vec2 dy) {
  const vec2 size[4] = vec2[4](${SKIN_SIZE.map(s=>`vec2(${s.map(v=>v.toFixed(2))})`)});
  const float gain[4] = float[4](${SKIN_GAIN.map(v=>v.toFixed(2))});
  vec3 t = textureGrad(shoreSkins,vec3(q/size[k],float(k)),dx/size[k],dy/size[k]).rgb;
  return vec3((t.xy*2.-1.004)*gain[k],t.z*2.);
}
// A trunk splits along the grain as it dries. Checks that wander, open and
// close: a metres along, c across it, px one pixel across. Returns how much of
// the pixel lies in a check, and the slope of its sides.
vec2 thingCheck(float a, float c, float lane, float run, float wide, float px, float one) {
  float l = c/lane+one*7.31, i = floor(l);
  float open_ = smoothstep(.46,.80,shoreNoise(vec2(a/run+i*5.17+one*43.,i*3.)));
  float d = (l-i-.5-.52*(shoreNoise(vec2(a/run*1.1+i*9.7,i*2.+31.))-.5))*lane+wide*.9*(shoreNoise(vec2(a*21.,i*5.+13.))-.5);
  float w = wide*open_, soft = .6*px+.0005;
  float dark = (1.-smoothstep(w-soft,w+soft,abs(d)))*min(1.,w/soft);
  return vec2(dark,clamp(d/(w+soft),-1.,1.)*dark);
}
void thingFace() {
  int kind = int(vKind.x+.5), axis = int(vKind.y+.5);
  vec3 q = vPiece, qx = dFdx(vPiece), qy = dFdy(vPiece), n = normalize(vFace);
  vec2 wx = dFdx(vWear), wy = dFdy(vWear);
  vec3 world = (vec4(cross(vAxisX,vAxisY)*n.z+vAxisX*n.x+vAxisY*n.y,0.)*viewMatrix).xyz;
  float pixel = max(length(qx),length(qy)), y = vSite.y, up = world.y;
  vec3 tone = vInk, bump = vec3(0.);
  float b = 1., rough = .88;
  thingGlow = vec3(0.);
  bool wood = kind==0 || kind==1 || kind==3, mineral = kind>=4 && kind<=7 || kind==13;
  // Patches a hand to a few metres wide, for everything that weather does. A
  // wall that faces one way would draw this map out into streaks: there a
  // second one, leaning the other way, takes over.
  vec2 field = vec2(vSite.x+vSite.z*.6-y*.31,vSite.z-vSite.x*.35+y*.85), other = vec2(vSite.x-vSite.z*.6+y*.31,vSite.z+vSite.x*.35+y*.85);
  float fit = smoothstep(.25,.55,abs(.82*world.x-.74*world.z)+abs(world.y));
  float broad = thingPatch(field,other,fit,1.7), spots = thingPatch(field,other,fit,13.7);

  if (wood || kind==11 || kind==15) {
    int layer = kind==1 ? 1 : 0;
    float scale = kind==11 ? 3. : 1.;
    // Metres along and across the grain, for what is too long for the scan.
    vec2 run = vec2(0.), runx = run, runy = run;
    vec3 over = vec3(0.);
    if (axis==3) {
      vec3 s = thingSkin(layer,vWear.yx*scale+vKind.w,wx.yx*scale,wy.yx*scale);
      // Directions of the wear map on the object.
      vec3 along = qx*wy.y-qy*wx.y, across = qy*wx.x-qx*wy.x;
      float turn = sign(wx.x*wy.y-wx.y*wy.x);
      over = turn*normalize(across+1e-9);
      bump = s.x*over+turn*s.y*normalize(along+1e-9);
      b = s.z;
      run = vWear; runx = wx; runy = wy;
    } else {
      // Two maps along the grain, seen from the two sides.
      vec3 a = axis==0 ? vec3(1.,0.,0.) : axis==1 ? vec3(0.,1.,0.) : vec3(0.,0.,1.);
      vec3 e = axis==0 ? vec3(0.,1.,0.) : vec3(1.,0.,0.), f = axis==2 ? vec3(0.,1.,0.) : vec3(0.,0.,1.);
      float we = pow(abs(dot(n,e)),5.)+1e-4, wf = pow(abs(dot(n,f)),5.)+1e-4;
      we /= we+wf;
      vec3 s = vec3(0.,0.,1.), t = s;
      if (we>.03) s = thingSkin(layer,vec2(dot(q,f),dot(q,a))*scale,vec2(dot(qx,f),dot(qx,a))*scale,vec2(dot(qy,f),dot(qy,a))*scale);
      if (we<.97) t = thingSkin(layer,vec2(dot(q,e),dot(q,a))*scale+.37,vec2(dot(qx,e),dot(qx,a))*scale,vec2(dot(qy,e),dot(qy,a))*scale);
      bump = we*(s.x*f+s.y*a)+(1.-we)*(t.x*e+t.y*a);
      b = mix(t.z,s.z,we);
      over = we>.5 ? f : e;
      run = vec2(dot(q,a),dot(q,over)); runx = vec2(dot(qx,a),dot(qx,over)); runy = vec2(dot(qy,a),dot(qy,over));
    }
    if (kind==0) {
      // Salt and sun turn it silver from above, its belly stays brown and damp.
      // The grain of the scan ends before the pixels draw it out into strokes.
      float px = max(abs(runx.y),abs(runy.y)), keep = 1.-smoothstep(.007,.026,pixel), one = vKind.w;
      run.y += run.x*(one-.5)*.16;
      b = mix(1.,b,keep);
      bump *= keep;
      float grey = dot(tone,vec3(.3,.5,.2)), sun = smoothstep(-.9,.35,up+.7*(broad-.5));
      // Under the grey skin the wood is still brown, in long tongues.
      float fibre = shoreNoise(vec2(run.x*1.9,run.y*37.+one*7.)), worn = shoreNoise(vec2(run.x*.62+one*31.,run.y*9.+one*17.))*.65+.35*fibre;
      // Cedar and fir that came down last winter keep their own colour much longer.
      float hued = smoothstep(.40,.64,1.-tone.b/max(tone.r,.001));
      tone = mix(tone,vec3(grey)*vec3(1.05,1.03,.98),(.50+.40*sun)*(1.-.66*hued)*smoothstep(.08,.55,worn+.25*(one-.5)));
      tone *= mix(vec3(.86,.82,.76),vec3(1.),sun)*(.86+.28*broad)*(.80+.40*worn);
      tone *= .45+.55*b*b;
      // Even bleached wood is a middle grey beside the sand.
      float pale = dot(tone,vec3(.3,.5,.2));
      tone *= 1.26/(1.+1.2*pale)*(1.-.20*sun*smoothstep(.10,.32,pale));
      vec2 check = thingCheck(run.x,run.y,.17,1.5,.0085,px,one);
      vec2 thin = thingCheck(run.x,run.y+.07,.037,.45,.0024,px,one+.37);
      // Rails and posts are thinner and dried without splitting so deep.
      float hard = axis==3 ? 1. : .45;
      tone *= (1.-.80*hard*check.x)*(1.-.62*hard*thin.x);
      bump += over*(1.5*hard*check.y+.9*hard*thin.y+.75*(fibre-.5)*(1.-smoothstep(.008,.03,px)));
    } else if (kind==1) {
      tone = mix(tone,vec3(dot(tone,vec3(.3,.5,.2)))*vec3(1.08,.99,.88),.45);
      tone *= mix(.35,1.2,smoothstep(.35,1.25,b))*(.75+.5*broad);
      rough = .95;
    } else if (kind==3) {
      tone = mix(tone,vec3(dot(tone,vec3(.3,.5,.2)))*vec3(1.05,1.02,.97),.30*smoothstep(.2,.9,up))*(.24+.76*b*b)*(.78+.44*broad);
      // Rust runs from old bolts.
      tone *= mix(vec3(1.),vec3(.72,.46,.30),smoothstep(.80,.93,shoreNoise(vec2(field.x*2.3,field.y*.9)))*.7);
      bump *= .6;
    } else if (kind==11) {
      vec3 a = axis==0 ? vSpot.xyz : axis==1 ? vSpot.yzx : vSpot.zxy;
      float lay = axis==3 ? vWear.x/.045+vWear.y*9. : a.x/.045+atan(a.z,a.y)/6.283;
      float strand = mix(.5+.5*sin(18.85*lay),.6,smoothstep(.004,.016,pixel));
      tone *= (.40+.75*strand)*(.7+.3*b);
      bump *= .4;
    } else {
      tone *= (.55+.45*b)*(.6+.8*spots)*mix(vec3(1.),vec3(1.25,1.05,.6),smoothstep(.5,.8,broad)*.5);
      bump *= .5;
      rough = mix(.38,.8,smoothstep(1.,2.2,y));
    }
  } else if (kind==2) {
    // Rings round the heart. Years in the salt turn the cut grey, and a few
    // checks run from somewhere inside to the bark, wider on their way.
    vec2 c = axis==0 ? vSpot.yz : axis==1 ? vSpot.xz : axis==2 ? vSpot.xy : vWear-.5;
    float r = length(c), angle = atan(c.y,c.x)+vKind.w*6.283;
    float wave = r+.006*sin(angle*3.)+.004*sin(angle*7.+2.);
    float ring = mix(.5+.5*sin(wave*(520.+160.*sin(wave*23.))),.5,smoothstep(.0025,.009,pixel));
    // Thin rings, the strokes of the saw and pores, up close.
    float close_ = 1.-smoothstep(.0012,.005,pixel), saw = dot(c,vec2(cos(vKind.w*50.),sin(vKind.w*50.)));
    ring += close_*(.55*pow(.5+.5*sin(wave*1900.+9.*shoreNoise(c*31.)),3.)+.50*shoreNoise(vec2(saw*420.,dot(c,vec2(19.))))+.7*shoreNoise(c*390.)-.75);
    float sector = angle*.955, one = floor(sector), h = thingHash(vec2(one,3.+floor(vKind.w*61.)));
    float wander = (shoreNoise(vec2(r*11.,one*5.3+vKind.w*40.))-.5)*.075+(shoreNoise(vec2(r*47.,one*3.1))-.5)*.016;
    float gap = abs((fract(sector)-.5+.62*(h-.5))*r/.955+wander*smoothstep(0.,.12,r));
    float split = (1.-smoothstep(.2,1.,gap/(.0012+.024*max(0.,r-.10*fract(h*7.))+pixel*.6)))*smoothstep(.10*fract(h*7.),.10*fract(h*7.)+.05,r)*step(.42,fract(h*13.));
    float fuzz = shoreNoise(c/max(r,.004)*5.+r*vec2(5.,3.)+one);
    tone = mix(tone,vec3(dot(tone,vec3(.3,.5,.2)))*vec3(1.04,1.,.93),.35+.55*fract(vKind.w*3.7));
    tone *= .86*(.84+.17*ring)*mix(.78,1.,smoothstep(0.,.05,r))*(1.-.78*split)*(.60+.34*broad+.14*fuzz+.34*shoreNoise(vec2(wave*46.,vKind.w*19.)))*(.88+.24*spots);
    // The mesh meets in one point at the heart. Light the face as nearly flat,
    // or its corners look like the folds of an umbrella.
    if (axis<3) {
      vec3 a = axis==0 ? vec3(1.,0.,0.) : axis==1 ? vec3(0.,1.,0.) : vec3(0.,0.,1.);
      float lean = dot(a,n);
      bump -= a*(.93*sign(lean)/max(abs(lean),.25));
    }
    bump += (fuzz-.5)*.12*vec3(1.,-1.,1.);
    rough = .92;
  } else if (mineral || kind==8 || kind==9 || kind==12) {
    int layer = kind==8 || kind==9 ? 3 : 2;
    float scale = kind==13 ? 2.6 : kind==5 ? 1.7 : 1.;
    // Phones read one side only, and two in the narrow seam where they meet.
    vec3 w = pow(abs(n),vec3(${mobile?'8.':'5.'}));
    w /= w.x+w.y+w.z;
    b = 0.;
    float seen = 0.;
    vec3 s;
    // Rock breaks in broad faces: half the fine grain, and the same map four times larger.
    float coarse = kind==4 ? ${mobile?'0.':'1.-smoothstep(.02,.06,pixel)'} : 0.;
    if (w.x>${mobile?'.28':'.04'}) {
      s = thingSkin(layer,q.zy*scale,qx.zy*scale,qy.zy*scale);
      if (coarse>0.) s = mix(s,s*vec3(.42,.42,1.)+vec3(.95,.95,0.)*thingSkin(layer,q.zy*.21+.53,qx.zy*.21,qy.zy*.21),coarse);
      bump += w.x*vec3(0.,s.y,s.x); b += w.x*s.z; seen += w.x;
    }
    if (w.y>${mobile?'.28':'.04'}) {
      s = thingSkin(layer,q.xz*scale+.31,qx.xz*scale,qy.xz*scale);
      if (coarse>0.) s = mix(s,s*vec3(.42,.42,1.)+vec3(.95,.95,0.)*thingSkin(layer,q.xz*.21+.17,qx.xz*.21,qy.xz*.21),coarse);
      bump += w.y*vec3(s.x,0.,s.y); b += w.y*s.z; seen += w.y;
    }
    if (w.z>${mobile?'.28':'.04'}) {
      s = thingSkin(layer,q.xy*scale+.67,qx.xy*scale,qy.xy*scale);
      if (coarse>0.) s = mix(s,s*vec3(.42,.42,1.)+vec3(.95,.95,0.)*thingSkin(layer,q.xy*.21+.83,qx.xy*.21,qy.xy*.21),coarse);
      bump += w.z*vec3(s.x,s.y,0.); b += w.z*s.z; seen += w.z;
    }
    b = seen>0. ? b/seen : 1.;
    // The grains look at the side that faces out, so that they never smear into lines.
    vec2 grain = w.y>max(w.x,w.z) ? q.xz : w.x>w.z ? q.zy : q.xy;
    if (kind==4) {
      // Granite and basalt, washed for years: pale and cool, a little rust.
      float grey = dot(tone,vec3(.3,.5,.2));
      tone = mix(tone,vec3(grey)*vec3(.97,1.,1.04),.72);
      // Contact shadows are off on phones unless somebody turns them on (features.js),
      // so the same tone looks paler there.
      tone *= ${mobile?'.74':'.90'}*(.50+.50*b*b)*(.80+.40*broad)*mix(vec3(1.),vec3(.95,1.,1.07),smoothstep(.45,.75,spots)*.5);
      tone = mix(tone,tone*vec3(1.12,.86,.62),smoothstep(.70,.80,shoreNoise(field*.9+21.)*.7+.3*spots)*.55);
      // No stone out here is white: salt, dust and lichen dull the palest.
      tone /= 1.+1.5*max(0.,dot(tone,vec3(.3,.5,.2))-.27);
      // Black and white grains of the granite, for a hand's distance.
      tone *= 1.+.75*(shoreNoise(grain*170.)-.5)*(1.-smoothstep(.0015,.006,pixel));
      bump *= ${mobile?'.62':'.80'};
      rough = .90;
    } else if (kind==5) {
      // Worn smooth: speckles, now and then a vein.
      float vein = shoreNoise(vec2(dot(q,vec3(9.,13.,5.)),dot(q,vec3(2.,-1.5,3.))));
      float speck = shoreNoise(grain*230.)*(1.-smoothstep(.0015,.006,pixel));
      tone = mix(tone,vec3(dot(tone,vec3(.3,.5,.2)))*vec3(1.01,1.,.98),.40)*mix(1.,b*b,.65)*(.80+.24*spots);
      // Granite: black and white grains on a third of them.
      tone *= 1.+step(.66,vKind.w)*(1.1*smoothstep(.62,.80,speck)-.55*(1.-smoothstep(.16,.30,speck))*step(.001,speck));
      tone = mix(tone,vec3(.46,.45,.42),(1.-smoothstep(.0,.03,abs(vein-.5)))*step(.92,fract(vKind.w*3.1))*.6);
      tone /= 1.+1.7*max(0.,dot(tone,vec3(.3,.5,.2))-.25);
      bump *= .22;
      rough = .74;
    } else if (kind==6 || kind==7) {
      // Boards left their edges and their grain. Rain draws dark runs.
      float board = q.y/.148, edge = abs(fract(board)-.5), one = thingHash(vec2(floor(board),7.));
      float side = abs(n.x)>abs(n.z) ? q.z : q.x, flat_ = abs(n.y);
      float line = smoothstep(.5-.018-pixel*3.4,.5-.004,edge)*(1.-flat_)*(1.-smoothstep(.02,.08,pixel));
      // The joints are open for a hand, then closed again.
      line *= smoothstep(.34,.66,shoreNoise(vec2(side*2.3+one*17.,floor(board)*1.7)));
      // One board stood half a centimetre prouder than the next.
      float lip = (1.-flat_)*(1.-smoothstep(.006,.03,pixel))*smoothstep(.40,.49,edge)*sign(fract(board)-.5)*(one-thingHash(vec2(floor(board)+sign(fract(board)-.5),7.)));
      // Pores of air, three to ten millimetres.
      vec2 hole = (abs(n.y)>.7 ? q.xz : vec2(side,q.y))/.043, at = floor(hole), dice = vec2(thingHash(at+3.),thingHash(at+71.));
      float far_ = length(fract(hole)-.5-(dice-.5)*.7)*.043, wide = mix(.0015,.005,fract(dice.x*9.)), pore = (1.-smoothstep(wide*.7,wide+.5*pixel,far_))*step(.45,dice.y)*(1.-smoothstep(.0015,.005,pixel));
      float runs = smoothstep(.45,.85,shoreNoise(vec2(side*5.3,y*.35))*.65+.35*broad)*(1.-flat_);
      tone *= (.66+.34*b)*(.88+.24*one)*(.80+.36*broad)*(1.-.50*line)*(1.-.38*runs)*(1.-.62*pore);
      // A gap in the skin shows gravel here and there, hardly any where people walk.
      float gap = smoothstep(.80,.88,thingPatch(field,other,fit,3.1)+.12*(b-1.))*(1.-.82*smoothstep(.75,.95,n.y));
      tone = mix(tone,vec3(.20,.185,.165)*b*b,gap*.6);
      bump *= .20+.6*gap;
      bump.y -= .9*lip;
      rough = .90;
${picture ? `
      if (kind==7) {
        vec4 paint = textureGrad(shorePicture,vWear,wx,wy);
        // Old paint: it lets go where the concrete does and along the boards.
        float hold = paint.a*(1.-.85*gap)*(1.-.60*line)*(1.-.5*smoothstep(.62,.78,spots*.5+broad*.5));
        tone = mix(tone,paint.rgb*(.62+.38*b)*(.86+.2*broad),hold);
        rough = mix(rough,.62,hold);
      }` : ''}
    } else if (kind==8) {
      float flake = smoothstep(.75,1.15,b);
      tone *= mix(vec3(.50,.36,.32),vec3(1.40,1.08,.80),flake)*(.70+.6*broad);
      rough = .92;
    } else if (kind==9) {
      float gone = smoothstep(.56,.70,broad*.55+spots*.25+.20*smoothstep(.75,1.15,b));
      float drip = smoothstep(.62,.9,shoreNoise(vec2(field.x*7.,y*.6)))*.35;
      tone = mix(tone*(.86+.2*spots),mix(vec3(.055,.024,.012),vec3(.20,.085,.030),smoothstep(.75,1.15,b)),max(gone,drip));
      bump *= .25+.75*gone;
      rough = mix(.46,.90,gone);
    } else if (kind==12) {
      float weave = mix(sin(dot(q,vec3(2900.,0.,1700.)))*sin(q.y*3100.),0.,smoothstep(.0008,.003,pixel));
      tone *= (.72+.3*b+.12*weave)*(.70+.5*broad);
      bump *= .5;
      rough = .94;
    } else {
      // Gravel pressed into a tread, leaves and dust between.
      tone = mix(tone,vec3(.215,.165,.112),.55)*(.10+.90*b*b*b)*(.70+.6*spots);
      tone = mix(tone,vec3(.075,.050,.028),smoothstep(.60,.80,broad*.6+spots*.4)*.6);
      rough = .93;
    }
  } else if (kind==14) {
    thingGlow = vInk*7.*(1.-smoothstep(.05,.15,seaHaze.g));
    rough = .35;
  } else tone *= .84+.30*broad;

  // The sea. Wet to a little over half a metre, damp above, green and brown
  // growth below, barnacles on what is hard.
  float level = y+.45*(broad-.5)+.12*(spots-.5);
  if (level<1.5 && kind!=14) {
    float damp = 1.-smoothstep(.35,1.30,level), wet = 1.-smoothstep(.05,.45,level);
    tone *= mix(vec3(1.),vec3(.55,.53,.50),damp);
    // The film of water breaks on the grain: only patches of it shine.
    rough = mix(rough,mix(.70,mix(.52,.32,smoothstep(.50,.80,spots)),wet),damp);
    if (kind!=15) {
      // A closed dark belt of weed up to the mean of the tides, patches above it.
      float grow = (kind==5 ? .72 : 1.)*(1.-smoothstep(.10,.85,level))*max(smoothstep(.22,.60,spots*.5+broad*.5),1.-smoothstep(.02,.38,level));
      tone = mix(tone,mix(vec3(.030,.040,.020),vec3(.075,.102,.042),smoothstep(.40,.75,broad+.2*up)),grow*.80);
      bump *= 1.-.4*grow;
    }
    if (mineral || kind==8 || kind==9 || kind==3) {
      // Barnacles sit in patches of a hand or two, not one by one.
      float crust = smoothstep(.54,.66,.55*thingPatch(field+.7,other,fit,4.3)+.30*broad+.15*spots)*smoothstep(-.10,.12,level)*(1.-smoothstep(.55,.85,level));
      vec3 side = abs(n);
      vec2 skin = side.y>max(side.x,side.z) ? q.xz : side.x>side.z ? q.zy : q.xy;
      float shell = mix(smoothstep(.56,.70,shoreNoise(skin*108.)*.80+shoreNoise(skin*31.+5.)*.20),.28,smoothstep(.006,.02,pixel));
      tone = mix(tone,vec3(.42,.415,.385),crust*(.35+.65*shell)*.75);
      rough = mix(rough,.90,crust*.8);
    }
  }
  // Out of its reach: salt, then lichen on stone, moss where the maker says so.
  if (y>2.2 && (kind==4 || kind==6)) {
    // Two maps, turned against each other: a slope that one draws long, the other cuts.
    vec2 cross_ = vec2(vSite.y*1.05+vSite.x*.55-vSite.z*.25,vSite.x*.80+vSite.z*.75-vSite.y*.20);
    float dry = smoothstep(2.2,3.4,y), crust = smoothstep(.56,.68,shoreNoise(field*6.1)*.34+shoreNoise(cross_*5.7)*.40+shoreNoise(cross_*17.3)*.26);
    float iron = smoothstep(.70,.76,shoreNoise(field*2.3+9.)*.5+shoreNoise(cross_*2.9)*.5);
    tone = mix(tone,mix(vec3(.40,.41,.37),vec3(.30,.20,.085),iron),dry*crust*.42);
  }
  if (vKind.z>.5) {
    float cushion = smoothstep(.30,.62,up*.45+spots*.35+broad*.35);
    tone = mix(tone,vec3(.050,.078,.014)*(.55+.9*spots),cushion*.88);
    bump *= 1.-.6*cushion;
    rough = mix(rough,.96,cushion);
  }
  // Little colour is left to the eye at night.
  tone = mix(tone,vec3(dot(tone,vec3(.3,.5,.2)))*vec3(.95,1.,1.08),.55*(1.-smoothstep(.05,.15,seaHaze.g)));
  thingColor = max(tone,vec3(.004));
  thingBump = bump;
  thingRough = rough;
  // Bright sand throws light at the sides and the belly. The bake keeps one
  // mean value for a whole piece, so the lower half would be too dark.
  float day = smoothstep(.05,.15,seaHaze.g)*(1.-.62*smoothstep(1.2,1.8,seaHaze.r/seaHaze.b));
  float amount = kind<=3 ? 1.4 : kind==4 || kind==5 ? .5 : 0.;
  amount *= 1.-smoothstep(5.,11.,y);
  thingLift = 1.+amount*(.10+1.05*day)*(1.-.8*max(up,0.));
}
`
