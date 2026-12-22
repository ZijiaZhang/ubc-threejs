import * as T from 'three'
import { roomFile, unpack } from './assets.js'

// The materials of the rooms. Each is a few numbers on top of the shared tiles
// of tools/campus/room_skins.py, so a new building adds no textures. All
// lengths are metres along and across the grain, which the model states for
// every face as u, v or z of the building.
//   tile size along, across, layer, contrast
//   slope, roughness, gloss contrast, clouds
//   joints every, across every, width, darkness
//   what use has left: stains, scratches, dirt low on a wall, light on the relief
// A negative first joint staggers the pieces at random and varies their tone.
const WOOD=0, CONCRETE=1, PAINT=2, WEAVE=3, VENEER=4
const kinds={
  paint:   [.4,.4,PAINT,.5,    .5,.60,.3,.06,     0,0,0,0,             .05,.25,.25,.5],
  gloss:   [.4,.4,PAINT,.1,    .05,.17,.2,.06,    0,0,0,0,             .04,.35,.15,0],
  plaster: [.4,.4,PAINT,1,     .8,.84,.5,.10,     0,0,0,0,             .07,.30,.55,.9],
  polished:[.68,.68,CONCRETE,.7,.10,.20,.5,.22,   3.02,3.02,.004,.45,  .20,.55,.4,0],
  terrazzo:[.68,.68,CONCRETE,.4,.05,.19,.4,.14,   0,0,0,0,             .10,.55,.3,0],
  stone:   [.68,.68,CONCRETE,.9,.2,.34,.5,.24,    0,0,0,0,             .20,.45,.3,0],
  concrete:[.68,.68,CONCRETE,1.2,1.,.78,.6,.20,   2.4,1.2,.006,.30,    .30,.15,.5,1],
  cast:    [.68,.68,CONCRETE,1.2,1.,.78,.6,.20,   0,0,0,0,             .30,.15,.5,1],
  block:   [.5,.5,PAINT,1.4,   1.2,.86,.4,.09,    .4,.1,.010,.62,      .10,.12,.6,1],
  tile:    [.4,.4,PAINT,.2,    .1,.20,.2,.05,     .6,.3,.004,.35,      .06,.2,.4,0],
  glulam:  [2,.4,WOOD,1,       .7,.50,.8,.12,     -3.1,.04,.0008,.30,  .10,.25,.35,.8],
  boards:  [2,.4,WOOD,1,       .7,.44,.8,.10,     -3.4,.12,.0018,.38,   .10,.1,.2,.8],
  slats:   [2,.4,WOOD,.8,      .8,.60,.6,.08,     -3.6,.043,.012,.80,  .06,.05,.1,.6],
  veneer:  [.6,.6,VENEER,.42,  .3,.40,.6,.07,     0,0,0,0,             .06,.45,.4,.6],
  panels:  [.6,.6,VENEER,.42,  .3,.45,.6,.08,     2.4,.36,.006,.70,    .08,.3,.45,.6],
  laminate:[.6,.6,VENEER,.30,  .2,.36,.6,.05,     0,0,0,0,             .06,.6,.3,.5],
  fabric:  [.096,.096,WEAVE,.8,1,.95,.3,.16,      0,0,0,0,             .12,.1,.3,.8],
  carpet:  [.4,.4,WEAVE,.7,    1,.97,.2,.25,      0,0,0,0,             .22,.1,.2,.8],
  ribbed:  [.4,.4,WEAVE,.4,    .6,.90,.3,.25,     0,.024,.009,.6,      .20,.1,.2,.6],
  grooved: [.68,.68,CONCRETE,.6,.3,.62,.4,.16,    0,.07,.005,.55,      .18,.4,.3,.5],
  steel:   [2,.2,WOOD,.10,     .05,.30,.35,.06,   0,0,0,0,             .06,.5,.25,0],
}
const ROW=4

export function skinRows(names) {
  return names.flatMap(name=>{
    const row=kinds[name]
    if (!row) throw Error('Unknown room material: '+name)
    return [0,4,8,12].map(i=>new T.Vector4(...row.slice(i,i+4)))
  })
}

// One copy for every room. It stays, like the scans of the campus.
let tiles
export function skinMap() {
  return tiles??=unpack(roomFile('skins.bin'),1).then(buffer=>{
    const planes=new Uint8Array(buffer), n=512*512, layers=planes.length/(4*n), data=new Uint8Array(planes.length)
    for (let layer=0;layer<layers;layer++) for (let c=0;c<4;c++) {
      const from=(4*layer+c)*n
      for (let i=0;i<n;i++) data[4*(layer*n+i)+c]=planes[from+i]
    }
    const map=new T.DataArrayTexture(data,512,512,layers)
    map.wrapS=map.wrapT=T.RepeatWrapping
    map.magFilter=T.LinearFilter
    map.minFilter=T.LinearMipmapLinearFilter
    map.anisotropy=4
    map.generateMipmaps=true
    map.onUpdate=()=>{map.image.data=null}
    map.needsUpdate=true
    return map
  }).catch(error=>{tiles=null; throw error})
}

// p and n in u, v and height. grain is 0, 1 or 2 for u, v and height.
export const skinShader=count=>/* glsl */ `
  uniform highp sampler2DArray skinMap;
  uniform vec4 skinRows[${ROW*count}];
  float skinHash(vec2 p) {
    vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
  }
  void roomSkin(vec3 p,vec3 n,float kind,float grain,inout vec3 color,out vec3 rise,out float rough,out float gloss,out float relief) {
    int row=${ROW}*int(kind+.5);
    vec4 A=skinRows[row],B=skinRows[row+1],C=skinRows[row+2],D=skinRows[row+3];
    // Only smooth materials mirror the room. The choice is the material's, not
    // the pixel's, which would speckle.
    gloss=1.-smoothstep(.42,.60,B.y);
    n=abs(n);
    // The two axes of the surface, the one closer to the grain first.
    vec3 along,across;
    if (n.z>max(n.x,n.y)) { along=vec3(1,0,0); across=vec3(0,1,0); }
    else if (n.x>n.y) { along=vec3(0,1,0); across=vec3(0,0,1); }
    else { along=vec3(1,0,0); across=vec3(0,0,1); }
    vec3 axis=grain<.5?vec3(1,0,0):grain<1.5?vec3(0,1,0):vec3(0,0,1);
    if (dot(axis,across)>.5) { vec3 swap=along; along=across; across=swap; }
    // Shift by the third axis, so that opposite and parallel faces differ, but
    // never on a round number, where whole walls would flicker.
    float third=max(n.x,max(n.y,n.z))>.99?floor(dot(p,cross(along,across))*2.+.137):0.;
    vec2 g=vec2(dot(along,p),dot(across,p)),gx=dFdx(g),gy=dFdy(g),foot=abs(gx)+abs(gy);
    vec2 pitch=vec2(C.x==0.?1.e4:abs(C.x),C.y==0.?1.e4:C.y);
    bool random=C.x<0.;
    float line=floor(g.y/pitch.y);
    vec2 cell=g/pitch+vec2(C.x==0.?.5:0.,0.);
    if (random) cell.x+=skinHash(vec2(line,7.+third));
    float pick=C.y>0.?skinHash(vec2(line+3.*third,floor(cell.x)+31.)):.5;
    vec2 d=(.5-abs(fract(cell)-.5))*pitch,aa=max(foot*.5,vec2(1.e-5));
    vec2 cover=max(min(d+aa,vec2(.5*C.z))-max(d-aa,vec2(-.5*C.z)),0.)/(2.*aa);
    vec2 resolve=1.-smoothstep(vec2(.25),vec2(.6),foot/pitch);
    vec2 seam=mix(vec2(C.z)/pitch,cover,resolve);
    if (C.y==0.) seam=vec2(0.);
    if (C.x==0.) seam.x=0.;
    float joint=1.-(1.-seam.x)*(1.-seam.y);
    vec2 uv=g/A.xy+vec2(7.31,3.77)*(random?pick:0.)+vec2(.37,.61)*third;
    vec4 near=textureGrad(skinMap,vec3(uv,A.z),gx/A.xy,gy/A.xy);
    // Years of use, on five metres that turn against the building: stains,
    // worn patches, scratches, dust.
    const mat2 turn=mat2(.6,.8,-.8,.6);
    vec4 worn=textureGrad(skinMap,vec3(turn*g/5.3+.17*third,5.),turn*gx/5.3,turn*gy/5.3);
    float stain=worn.r*2.-1.,dust=worn.a*2.-1.,scratch=worn.b*D.y;
    float shade=max(.05,1.+(near.r*2.-1.)*A.w+dust*B.w+stain*D.x+(pick-.5)*(random?.26:.07)*resolve.y);
    // Late wood is not only darker but redder.
    vec3 tint=A.z<.5||A.z>3.5?pow(vec3(shade),vec3(.8,1.15,1.6)):vec3(shade);
    // Shoes, trolleys and mops leave their mark on the lowest part of a wall.
    float low=n.z<.5?exp(-max(p.z,0.)*7.)*D.z*clamp(.55+.9*dust-.7*stain,0.,1.4):0.;
    tint*=mix(vec3(1.),vec3(.50,.45,.39),min(low,.85));
    tint*=mix(vec3(1.),n.z>.5&&A.z>.5&&A.z<1.5?vec3(.55,.52,.48):vec3(1.16,1.14,1.10),min(scratch,1.));
    vec2 s=(near.gb-.5)*B.x;
    rise=along*s.x+across*s.y;
    relief=D.w;
    rough=clamp(B.y+(near.a-.5)*B.z*2.+joint*.25+(worn.g*2.-1.)*D.x*.45+dust*B.w*.3+scratch*.22,.08,1.);
    color*=tint*(1.-joint*C.w);
  }
`
