import * as T from 'three'
import { fast } from './fast.js'
import { onceUploaded } from './gpu-release.js'
import { roomFile } from './assets.js'
import { mobile } from './device.js'
import { smallTextures } from './detail-size.js'

// The materials of the rooms. Each is a few numbers on top of the shared tiles
// of tools/campus/room_skins.py, so a new building adds no textures. All
// lengths are metres along and across the grain, which the model states for
// every face as u, v or z of the building.
//   tile size along, across, layer, contrast
//   slope, roughness, gloss contrast, clouds
//   joints every, across every, width, darkness
//   what use has left: stains, scratches, dirt low on a wall, light on the relief
//   strips of the tile: first, height, how many; depth of the joints
//   metal, sheen of cloth, mirrors its room, difference between pieces
// A negative first joint staggers the pieces at random. Where strips are given,
// every piece shows one of them, so that neighbouring boards differ. Without
// strips the first number is the shift of every other course.
const CONCRETE=0, FLOOR=1, WOOD=2, GYPSUM=3, CLOTH=4, CARPET=5, WEAR=6, CHIPS=7
const kinds={
  paint:   [.5,.5,GYPSUM,.05,    .35,.46,.12,.03,   0,0,0,0,             .015,.22,.35,.5,  0,0,0,.001,          0,0,.18,.02],
  gloss:   [.5,.5,GYPSUM,.02,    .05,.17,.07,.03,   0,0,0,0,             .02,.35,.2,0,     0,0,0,.001,          0,0,.8,.02],
  plaster: [.5,.5,GYPSUM,.09,    .5,.72,.2,.05,     0,0,0,0,             .02,.22,.5,.9,    0,0,0,.001,          0,0,.45,.03],
  polished:[3.4,3.4,FLOOR,.20,   .03,.16,.14,.10,   3.02,3.02,.004,.5,   .08,.45,.4,0,     0,0,0,.001,          0,0,1,.05],
  terrazzo:[.5,.5,CHIPS,.24,     .02,.15,.2,.05,    0,0,0,0,             .05,.45,.3,0,     0,0,0,.001,          0,0,1,0],
  stone:   [3.4,3.4,FLOOR,.24,   .04,.30,.2,.10,    0,0,0,0,             .06,.40,.3,0,     0,0,0,.001,          0,0,1,.10],
  concrete:[2.71,2.71,CONCRETE,.42,1.,.72,.5,.08,   2.44,1.22,.004,.45,  .07,.15,.4,1,     0,0,0,.002,          0,0,.5,.14],
  cast:    [2.71,2.71,CONCRETE,.66,1.,.72,.5,.08,   1.22,2.44,.004,.45,  .07,.15,.4,1,     0,0,0,.002,          0,0,.5,.14],
  block:   [.5,.5,CHIPS,.40,     1.6,.84,.3,.05,    .4,.1,.008,.55,      .05,.12,.5,1,     0,0,0,.004,          0,0,.45,.13],
  // The brick of the campus once more, see buildings.js, with its pale mortar
  brick:   [.5,.5,CHIPS,.30,     1.2,.84,.3,.05,    .228,.079,.009,-.3,  .05,.08,.4,1,     .5,0,0,.004,         0,0,.40,.34],
  tile:    [.5,.5,GYPSUM,.05,    .1,.16,.2,.04,     .6,.3,.004,.45,      .03,.2,.4,0,      0,0,0,.0015,         0,0,1,.07],
  glulam:  [3.2,1.28,WOOD,.62,   .35,.40,.2,.05,    -1.7,.042,.0006,.30, .03,.2,.3,.7,     0,.03125,8,.0006,    0,0,1,.34],
  boards:  [3.2,1.28,WOOD,.60,   .35,.34,.2,.05,    -2.6,.13,.0012,.45,  .03,.2,.25,.7,    .25,.125,2,.001,     0,0,1,.26],
  slats:   [3.2,1.28,WOOD,.55,   .4,.55,.35,.04,    -2.9,.043,.012,.88,  .02,.05,.1,.6,    0,.03125,8,.04,      0,0,.8,.30],
  veneer:  [2.4,1.2,WOOD,.34,    .2,.34,.2,.03,     -1e4,.6,0,0,         .02,.3,.4,.6,     .5,.5,1,.001,        0,0,1,.10],
  panels:  [2.4,1.2,WOOD,.44,    .2,.38,.2,.04,     -2.4,.6,.005,.75,    .02,.2,.4,.6,     .5,.5,1,.002,        0,0,1,.16],
  laminate:[.5,.5,GYPSUM,.03,    .08,.32,.08,.02,   0,0,0,0,             .01,.4,.3,.3,     0,0,0,.001,          0,0,.8,.03],
  fabric:  [.16,.16,CLOTH,.36,   1.6,.92,.3,.08,    0,0,0,0,             .05,.06,.25,.9,   0,0,0,.001,          0,.32,.3,.06],
  carpet:  [.5,.5,CARPET,.55,    2.2,.95,.2,.08,    .5,.5,.0015,.25,     .10,.05,.2,.9,    0,0,0,.001,          0,.18,.2,.07],
  ribbed:  [.5,.5,CARPET,.5,     1.5,.90,.3,.10,    0,.024,.009,.6,      .10,.05,.2,.7,    0,0,0,.006,          0,.12,.3,.05],
  grooved: [2.71,2.71,CONCRETE,.25,.4,.50,.4,.06,   0,.07,.005,.6,       .06,.35,.3,.6,    0,0,0,.003,          0,0,.9,.05],
  steel:   [2.4,1.2,WOOD,.03,    .02,.30,.25,.03,   0,0,0,0,             .02,.5,.2,0,      .5,.5,1,.001,        1,0,1,.05],
  marble:  [1.6,1.6,CHIPS,2.2,   0,.15,.10,.04,     0,0,0,0,             .05,.45,.3,0,     0,0,0,.001,          0,0,1,0],
  rubber:  [.5,.5,CHIPS,.62,     .03,.27,.12,.02,   0,0,0,0,             .035,.40,.30,0,   0,0,0,.001,          0,0,.9,0],
  timber:  [3.2,1.28,WOOD,.85,   1.1,.78,.3,.12,    0,0,0,0,             .12,.10,.35,1,    0,0,0,.002,          0,0,.35,.22],
  // Slats on edge in front of a dark ground, drawn on one flat face. As solids
  // they flickered in stripes from the next room on. A joint deeper than 5 cm
  // is such a gap: its sides and its ground are found along the ray.
  laths:   [3.2,1.28,WOOD,.55,   .3,.50,.2,.05,     0,.152,.054,.93,     .02,.05,.1,.6,    .5,.125,4,.07,       0,0,.8,.30],
  battens: [3.2,1.28,WOOD,.50,   .3,.55,.2,.05,     0,.2,.15,.95,        .02,.05,.1,.6,    .5,.125,4,.12,       0,0,.6,.26],
  palings: [3.2,1.28,WOOD,.50,   .3,.50,.2,.05,     0,.125,.081,.95,     .02,.10,.2,.6,    .5,.125,4,.055,      0,0,.6,.26],
}
export const ROW=6      // numbers of a kind, in fours
// On white walls the reflection is hardly seen and costs a phone two reads.
const dull=new Set(['plaster','block','brick','concrete','cast','fabric','carpet','ribbed','timber'])
// Buildings whose finishes shine less than elsewhere: roughness and how much
// they mirror. The panorama of a room knows nothing of what stands in the way,
// so a window showed on every oiled panel and as white wedges on dark slate.
const calmer={
  ALRD:{veneer:[.6,.12],terrazzo:mobile ? [.55,.45] : [.22,1]},
  GWHB:{veneer:[.5,.4]},
  ANGU:{veneer:[.6,.2]},
}

export function skinRows(names,code) {
  return names.flatMap(name=>{
    const row=kinds[name]?.slice(), calm=calmer[code]?.[name]
    if (!row) throw Error('Unknown room material: '+name)
    if (calm) [row[5],row[22]]=calm
    if (mobile) row[22]=dull.has(name) ? 0 : name==='paint' ? -row[22] : row[22]
    return Array.from({length:ROW},(_,i)=>new T.Vector4(...row.slice(4*i,4*i+4)))
  })
}

// The rows as a picture. As uniforms they would not leave room for the rest in
// the 224 that WebGL 2 promises, and some phones have no more.
export function skinTable(rows) {
  const map=new T.DataTexture(new Float32Array(rows.flatMap(row=>row.toArray())),ROW,rows.length/ROW,T.RGBAFormat,T.FloatType)
  map.needsUpdate=true
  return map
}

// Every plane of a tile is a grey picture of its own, see room_skins.py.
async function tiles(name) {
  const file=name+(smallTextures ? '-s' : '')+'.webp', response=await fetch(roomFile(file))
  if (!response.ok) throw Error(file+' · HTTP '+response.status)
  const image=await createImageBitmap(await response.blob(),{premultiplyAlpha:'none',colorSpaceConversion:'none'})
  const n=image.width/4, layers=image.height/n, data=new Uint8Array(4*n*n*layers)
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=n
  const context=canvas.getContext('2d',{willReadFrequently:true,alpha:false})
  for (let layer=0;layer<layers;layer++) for (let plane=0;plane<4;plane++) {
    context.drawImage(image,-plane*n,-layer*n)
    const from=context.getImageData(0,0,n,n).data
    for (let i=0,to=4*layer*n*n+plane;i<from.length;i+=4,to+=4) data[to]=from[i]
  }
  image.close()
  canvas.width=canvas.height=0
  const map=new T.DataArrayTexture(data,n,n,layers)
  map.wrapS=map.wrapT=T.RepeatWrapping
  map.magFilter=T.LinearFilter
  map.minFilter=T.LinearMipmapLinearFilter
  map.anisotropy=smallTextures ? 2 : 8
  map.generateMipmaps=true
  if (fast) onceUploaded(map)
  else map.onUpdate=()=>{map.image.data=null}
  map.needsUpdate=true
  return map
}
// One copy for every room. It stays, like the scans of the campus.
let pending
export function skinMaps() {
  return pending??=Promise.all([tiles('skins'),tiles('skins-fine')])
    .then(([wide,fine])=>({skinMap:{value:wide},skinFine:{value:fine}}))
    .catch(error=>{pending=null; throw error})
}

// p and n in u, v and height, eye towards the visitor. code is the attribute
// grain of room-traces.js in bytes.
export const skinShader=/* glsl */ `
  uniform highp sampler2DArray skinMap,skinFine,roomUse;
  uniform highp sampler2D skinTable;
  uniform vec4 roomPaths,roomLevels;
  // What a surface mirrors when seen straight on, and the glow of cloth at its rim
  vec3 skinF0,skinSheen;
  float skinHash(vec2 p) {
    vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
  }
  // The share of a pixel that a line of this width covers
  vec2 skinLine(vec2 d,vec2 aa,float width) {
    return max(min(d+aa,vec2(.5*width))-max(d-aa,vec2(-.5*width)),0.)/(2.*aa);
  }
  void roomSkin(vec3 p,vec3 n,vec3 eye,vec4 code,float alloy,inout vec3 color,out vec3 rise,out float rough,out float gloss,out float relief) {
    float first=floor(code.x+.5),second=floor(code.y+.5),sort=floor(first/32.),piece=floor(second/4.)/64.,grain=mod(second,4.);
    #define ROW(i) texelFetch(skinTable,ivec2(i,mod(first,32.)+.5),0)
    vec4 A=ROW(0),B=ROW(1),C=ROW(2),D=ROW(3),E=ROW(4),F=ROW(5);
    float height=p.z-dot(code.zw,vec2(.256,.001))+10.;
    float under=n.z*sign(dot(eye,n));       // below -.5 for a ceiling
    bool narrow=abs(sort-1.)<.5,large=abs(sort-2.)<.5,leaf=abs(sort-3.)<.5;
    n=abs(n);
    bool upright=n.z<.5,wood=abs(A.z-2.)<.5&&F.x<.5,formed=A.z<.5&&C.x>0.,slab=A.z<1.5&&C.x>0.;
    // The two axes of the surface, the one closer to the grain first.
    vec3 along,across;
    if (n.z>max(n.x,n.y)) { along=vec3(1,0,0); across=vec3(0,1,0); }
    else if (n.x>n.y) { along=vec3(0,1,0); across=vec3(0,0,1); }
    else { along=vec3(1,0,0); across=vec3(0,0,1); }
    vec3 axis=grain<.5?vec3(1,0,0):grain<1.5?vec3(0,1,0):vec3(0,0,1);
    if (dot(axis,across)>.5) { vec3 swap=along; along=across; across=swap; }
    // Shift by the third axis, so that opposite and parallel faces differ, but
    // never on a round number, where whole walls would flicker, and not on
    // a round column, which would show it in stripes.
    float third=max(n.x,max(n.y,n.z))>.99&&sort<3.5?floor(dot(p,cross(along,across))*2.+.137):0.;
    vec2 g=vec2(dot(along,p),dot(across,p)),gx=dFdx(g),gy=dFdy(g),foot=abs(gx)+abs(gy),aa=max(foot*.5,vec2(1.e-5));
    // Timber ceilings are pressed from narrow lamellas in panels of 1.2 m.
    float panel=0.;
    if (wood&&E.x>.1&&E.x<.4&&under<-.5) { C.x=-1.9; C.y=.031; C.z=.0007; E=vec4(0.,.03125,8.,E.w); panel=1.22; }
    // Columns, beams, stairs and ceilings come out of one form.
    if (formed&&!large) C.xyz=vec3(0.);
    vec2 pitch=vec2(C.x==0.?1.e4:abs(C.x),C.y==0.?1.e4:C.y);
    bool random=C.x<0.;
    float line=floor(g.y/pitch.y),own=skinHash(vec2(line+3.*third,53.+64.*piece));
    if (random&&pitch.x<99.) pitch.x*=.6+.8*own;
    vec2 cell=g/pitch+vec2(C.x==0.?.5:0.,0.);
    if (random) cell.x+=skinHash(vec2(line,7.+third));
    else if (E.z<.5) cell.x+=E.x*mod(line,2.);
    // Fingers join the ends of two lamellas, as long as one can tell them apart.
    if (wood&&pitch.y<.05) cell.x+=(abs(fract(g.y/.0062)-.5)-.25)*.026/pitch.x*(1.-smoothstep(.0015,.004,foot.y));
    float pick=skinHash(vec2(line+3.*third,floor(cell.x)+31.+64.*piece*(C.x==0.||random?1.:0.)));
    vec2 part=fract(cell)-.5,d=(.5-abs(part))*pitch;
    vec2 resolve=1.-smoothstep(vec2(.25),vec2(.6),foot/pitch);
    vec2 seam=mix(vec2(C.z)/pitch,skinLine(d,aa,C.z),resolve);
    if (C.y==0.) seam.y=0.;
    if (C.x==0.) seam.x=0.;
    // A joint has rounded edges. Up close they tilt, from afar they cancel out,
    // or the light that they mirror would show as rings.
    bool deep=E.w>.05;
    float round_=deep?.002:E.w;
    vec2 bevel=C.z>0.?-sign(part)*(1.-smoothstep(vec2(.5*C.z),vec2(.5*C.z+round_)+foot,d))*min(vec2(1.),round_/(round_+foot))*.6*resolve*step(vec2(1.e-6),seam):vec2(0.);
    if (panel>0.) {
      float edge=abs(fract(g.y/panel)-.5);
      seam.y=max(seam.y,skinLine(vec2((.5-edge)*panel),aa.yy,.004).x*1.5);
    }
    // One looks into a gap between slats only from below. At a flat angle the
    // side of the next slat closes it.
    float flat_=abs(dot(eye,across))/max(abs(dot(eye,cross(along,across))),.05);
    float sides=E.w>.01&&!deep?min(.92,flat_*1.1*(1.-exp(-.9/max(flat_,.02)))):0.;
    seam=min(seam,vec2(1.));
    float joint=(1.-(1.-seam.x)*(1.-seam.y))*(1.-sides);
    vec2 uv,shift=vec2(7.31,3.77)*(random||slab||narrow?pick:0.)+vec2(.37,.61)*third;
    vec4 near;
    if (E.z>0.) {
      float room=max(0.,E.y*A.y-pitch.y),other=fract(pick*17.3+piece*5.7);
      uv=vec2(g.x/A.x+shift.x+piece*3.7+(E.z<1.5?own*1.9:0.),E.x+E.y*floor(other*E.z)+(room*fract(pick*7.9)+min(fract(g.y/pitch.y)*pitch.y,E.y*A.y))/A.y);
    } else {
      // Carpet tiles are laid with a quarter turn.
      bool turned=abs(A.z-5.)<.5&&C.x>0.&&mod(line+floor(cell.x),2.)>.5;
      uv=(turned?g.yx:g)/A.xy+shift+piece*vec2(1.7,2.3)*(large?0.:1.);
      if (turned) { gx=gx.yx; gy=gy.yx; }
    }
    if (A.z<2.5) near=textureGrad(skinMap,vec3(uv,A.z),gx/A.xy,gy/A.xy);
    else near=textureGrad(skinFine,vec3(uv,A.z-3.),gx/A.xy,gy/A.xy);
    // Years of use, on five metres that turn against the building: stains,
    // worn patches, scratches, dust.
    const mat2 turn=mat2(.6,.8,-.8,.6);
    vec4 worn=textureGrad(skinFine,vec3(turn*g/5.3+.17*third,${WEAR-3}.),turn*gx/5.3,turn*gy/5.3);
    vec4 floors=step(abs(roomLevels-(p.z-height)),vec4(.4));
    vec2 use=dot(floors,vec4(1.))>.5?textureLod(roomUse,vec3((p.xy-roomPaths.xy)*roomPaths.zw,dot(floors,vec4(0.,1.,2.,3.))),0.).rg:vec2(.4,0.);
    float stain=worn.r*2.-1.,dust=worn.a*2.-1.,patch_=worn.g*2.-1.;
    // People scratch what they reach, the floor where they walk, a wall where
    // chairs and bags touch it.
    float back=upright?smoothstep(.66,.74,height)*(1.-smoothstep(.90,1.,height)):0.;
    float reach=upright?(1.-smoothstep(1.1,1.9,height))*(.35+1.4*back+.9*(1.-smoothstep(.1,.35,height))):under<-.5?0.:height<.3?.2+1.3*use.r:.8;
    float scratch=min(1.,worn.b*D.y*reach);
    float shade=max(.05,1.+(near.r*2.-1.)*A.w+dust*B.w+stain*D.x+(pick-.5)*F.w*mix(1.,resolve.y,step(.001,C.y)));
    // Late wood is not only darker but warmer. A few lamellas are pale sapwood.
    vec3 tint=vec3(shade);
    if (wood) {
      tint=pow(tint,vec3(.90,1.06,1.30));
      if (F.w>.2) tint*=mix(vec3(1.),vec3(1.10,1.13,1.10),smoothstep(.80,.86,fract(pick*11.7))*resolve.y);
      if (dot(axis,n)>.8&&!(narrow&&E.z<1.5)) tint*=vec3(.76,.72,.66);
    }
    // Shoes and mops soil the lowest hand's breadth, hands the leaf of a door
    // and the wall beside it.
    float low=upright?exp(-max(height,0.)*13.)*D.z*clamp(.75+.9*dust-.7*stain,0.,1.5)*step(-.3,height):0.;
    float hand=upright?max(leaf?.8:0.,use.g)*smoothstep(.70,1.,height)*(1.-smoothstep(1.15,1.5,height))*clamp(.35+1.5*patch_+.6*dust,0.,1.):0.;
    float bright=dot(color,vec3(.2126,.7152,.0722));
    tint*=mix(vec3(1.),vec3(.52,.48,.43),min(low+.22*hand*smoothstep(.1,.5,bright),.85));
    tint*=mix(vec3(1.),n.z>.5&&!wood&&bright>.12?vec3(.66,.64,.61):bright<.12?vec3(1.7):vec3(.80,.78,.75),scratch);
    // Edges are touched most. The varnish goes first, then the colour lightens.
    float rubbed=narrow&&F.x<.5&&height<1.6?clamp(.55+.9*patch_+.5*dust,0.,1.):0.;
    tint*=1.+rubbed*(wood?.16:.10);
    float walked=n.z>.5&&under>.5&&height<.3?use.r:0.;
    if (abs(A.z-4.5)<1.) tint*=1.-.16*walked;       // carpet gets darker, a hard floor dull
    // The tie holes of the form, some filled with mortar. Water ran out of a few.
    if (formed&&large&&upright&&foot.x+foot.y<.05) {
      vec2 w=vec2(n.x>n.y?p.y:p.x,p.z),h=(fract(w/.61)-.5)*.61;
      float id=skinHash(floor(w/.61)+vec2(17.*third,5.)),r=length(h),soft=.5*max(foot.x,foot.y)+.0007;
      float filled=step(.80,id),hole=1.-smoothstep(-soft,soft,r-mix(.0125,.027,filled)),ring=1.-smoothstep(0.,soft+.0022,abs(r-mix(.0125,.027,filled)));
      tint*=1.+hole*mix(-.42,.10,filled)-ring*mix(.30,.14,filled);
      near.gb+=(1.-filled)*ring*(along.z>.5?h.yx:h)/max(r,1.e-4)*.12;
      float run=step(id,.10)*exp(-h.x*h.x/.00012)*smoothstep(-.30,-.03,h.y)*step(h.y,0.);
      tint*=1.-.16*run;
    }
    vec2 s=(near.gb-.5)*B.x+bevel;
    rise=along*s.x+across*s.y;
    relief=D.w;
    float metal=max(F.x,.7*alloy*smoothstep(.10,.26,bright)*step(abs(A.z-3.),.5));
    rough=clamp(B.y+(near.a-.5)*B.z*2.+joint*.25+patch_*D.x*.6+dust*B.w*.4+scratch*.2
      +walked*(.05+.06*patch_)*step(B.y,.5)-hand*.12+rubbed*.08,.08,1.);
    if (F.x>.5) rough=clamp(rough+.025*patch_+.015*dust,.12,.8);
    float dark=C.w;
    if (deep) {
      // How far in the ray meets the side of the next slat, as a share of the
      // depth, 1 on the ground. Light falls off quickly in there. From afar the
      // mean over the width of the gap.
      float reach_=flat_*E.w/C.z,q=(.5-sign(dot(eye,across))*sign(part.y)*d.y/C.z)/max(reach_,1.e-3);
      q=clamp(q,0.,1.);
      dark*=mix(reach_>1.?1./reach_-1./(3.*reach_*reach_):1.-reach_/3.,q*(2.-q),1.-smoothstep(.2,.7,foot.y/C.z));
      dark=mix(.42,1.,dark);
    }
    color*=tint*(1.-joint*dark);
    skinF0=mix(vec3(.04),min(color*1.6,vec3(.92)),metal);
    skinSheen=color*F.y;
    color*=1.-.70*metal;
    gloss=F.z>=0.?F.z:-F.z*max(metal,1.-smoothstep(.08,.25,bright));
    gloss*=(1.-joint*.8)*(under<-.5&&!wood&&F.x<.5?.25:1.); // nobody polishes a ceiling
  }
`
