import { leafShader } from './outer-leaf.js'
import { shopShader } from './outer-shops.js'
import { paneShader } from './outer-panes.js'

// What the houses of the outer map are clad with: siding, shingles, boards,
// stone, render, panels (kind 12), asphalt shingles (13), cedar shakes, tiles
// and standing seams (14). Drawn from metres on the face; the facade shader
// has no texture unit left for scans of their own, and courses must follow
// eaves that lie in every direction.
//
// The lowest bit of red, green and blue says which pattern (gate/skins.md):
//   12: 0 lap siding 11 cm, 1 lap siding 20 cm, 2 wall shingles, 3 board and
//       batten, 4 fieldstone, 5 ledgestone, 6 stucco, 7 panels
//   13: 1 laminated instead of three-tab, 2 old; 4 split concrete blocks,
//       5 slabs of 1.2 x .6 m, 6 smooth concrete blocks, 7 tiles of 15 cm
//   14: 0 shake, 1 flat tile, 2 barrel tile, 3 standing seam, +4 old
// Old roofs carry streaks of algae and, most on the north side, moss.
// gpu-outer-skins.js is the same for the node renderers. Keep them together.
export const noiseShader = `
// Two independent values in 0..1 for a cell.
vec2 skinHash(vec2 a) {
  vec3 p=fract(mod(a,vec2(1021.,1019.)).xyx*vec3(.1031,.1030,.0973));
  p+=dot(p,p.yzx+33.33);
  return fract((p.xx+p.yz)*p.zy);
}
vec2 skinNoise(vec2 p) {
  vec2 i=floor(p), f=p-i;
  f=f*f*(3.-2.*f);
  return mix(mix(skinHash(i),skinHash(i+vec2(1.,0.)),f.x),mix(skinHash(i+vec2(0.,1.)),skinHash(i+1.),f.x),f.y);
}
`
export const skinShader = `
// How much of the pixel y-r..y+r lies between a and b, and the plain mean
// once the pixel has outgrown the pitch.
float skinBand(float y, float a, float b, float r, float pitch) {
  float cover=clamp((min(y+r,b)-max(y-r,a))/(2.*r),0.,1.);
  return mix((b-a)/pitch,cover,1.-smoothstep(.3,.75,2.*r/pitch));
}
// Rounded field stones: way to the middle, how far from the joint, number.
vec4 skinStone(vec2 p) {
  vec2 c=floor(p), f=p-c, way=vec2(0.), cell=c;
  float first=9., second=9.;
  for (int k=0;k<9;k++) {
    vec2 n=c+vec2(float(k%3)-1.,float(k/3)-1.), v=n-c+.14+.72*skinHash(n)-f;
    float d=dot(v,v);
    if (d<first) {second=first; first=d; way=v; cell=n;}
    else second=min(second,d);
  }
  return vec4(way,sqrt(second)-sqrt(first),skinHash(cell+7.3).x);
}
// Direct3D writes every call out in place and keeps both sides of each
// branch. So the branches only choose numbers; each noise, course and piece is
// worked out once, whatever the material.
void outerSkin(int kind, int look, vec3 P, vec3 dx, vec3 dy, vec3 N, float metres,
               inout vec3 colour, out vec3 bend, inout float rough, inout float metal) {
  vec3 T=dot(N.xz,N.xz)<.0004 ? vec3(1.,0.,0.) : normalize(vec3(N.z,0.,-N.x));
  vec3 B=cross(N,T);
  vec2 st=vec2(dot(T,P),dot(B,P));
  vec2 r=.5*(abs(vec2(dot(T,dx),dot(B,dx)))+abs(vec2(dot(T,dy),dot(B,dy))))+.0002;
  float pixel=max(r.x,r.y), fine=1.-smoothstep(.002,.009,pixel);
  // One number for each pattern: 0 to 7 on walls, 8 three-tab, 9 laminated,
  // 10 shake, 11 flat tile, 12 barrel tile, 13 standing seam, 14 to 17 blocks.
  int what=kind==12 ? look : kind==13 ? (look>3 ? 10+look : 8+(look&1)) : 10+(look&3);
  bool wall=kind==12 || what>13;
  float old=wall ? 0. : kind==13 ? float(look>>1) : float(look>>2);

  // Course height, width of a piece, how uneven the widths are, shift from
  // course to course.
  vec4 grid=vec4(.20,3.66,0.,7.);
  // Half width of the joint; how dark the joint, the course line and how
  // different the pieces.
  vec4 dark=vec4(.0015,.5,.56,.055);
  float lap=.015, foot=.005;
  if (what==0) {grid.x=.114; lap=.011;}
  else if (what==2) {grid=vec4(.145,.135,.62,9.); dark=vec4(.0022,.55,.56,.30); lap=.010; foot=.021;}
  else if (what==3) {grid=vec4(9.,.305,0.,0.); dark=vec4(0.,0.,0.,.16);}
  else if (what>3 && what<8) dark=vec4(0.);
  else if (what==8) {grid=vec4(.143,.305,0.,.08); dark=vec4(.004,.5,.50,.15); lap=.005;}
  else if (what==9) {grid=vec4(.143,.21,.8,9.); dark=vec4(.003,.45,.50,.10); lap=.008;}
  else if (what==10) {grid=vec4(.235,.165,.75,9.); dark=vec4(.005,.60,.52,.42); lap=.022; foot=.034;}
  else if (what==11) {grid=vec4(.33,.315,0.,0.); dark=vec4(.004,.55,.58,.13); lap=.020;}
  else if (what==12) {grid=vec4(.36,.245,0.,0.); dark=vec4(0.,0.,.50,.24); lap=.024;}
  else if (what==13) {grid=vec4(9.,.42,0.,0.); dark=vec4(0.,0.,0.,.05);}
  else if (what==14) {grid=vec4(.203,.406,0.,0.); dark=vec4(.005,.40,.36,.13); lap=.010;}
  else if (what==15) {grid=vec4(.60,1.20,0.,0.); dark=vec4(.003,.42,.42,.07); lap=.006;}
  else if (what==16) {grid=vec4(.203,.406,0.,0.); dark=vec4(.004,.24,.22,.06); lap=.008;}
  else if (what==17) {grid=vec4(.15,.15,0.,0.); dark=vec4(.0025,-.5,-.5,.12); lap=.005;}
  bool upright=what==3 || what==13;
  float row=upright ? 0. : floor(st.y/grid.x), y=st.y-row*grid.x;
  // No two boards are quite as wide as each other.
  float x=(st.x+(what==3 ? .030*sin(st.x*1.7)+.012*sin(st.x*4.1+2.) : 0.))/grid.y+grid.w*skinHash(vec2(row,3.)).x+(what==8 || what==11 || what>13 && what<17 ? .5*mod(row,2.) : 0.);
  float i=floor(x), f=x-i;
  float from=grid.z*(skinHash(vec2(i,row)).y-.5), to=1.+grid.z*(skinHash(vec2(i+1.,row)).y-.5);
  bool before=f<from, after=f>to;
  float next=grid.z*(skinHash(vec2(before ? i-1. : i+2.,row)).y-.5);
  float left=before ? f+1.-next : after ? f-to : f-from, right=before ? from-f : after ? 2.+next-f : to-f;
  i+=before ? -1. : after ? 1. : 0.;
  float gap=min(left,right)*grid.y, resolved=1.-smoothstep(.28,.75,r.x/grid.y);
  vec2 own=skinHash(vec2(i,row+11.)), other=skinHash(vec2(i,row+23.));
  if (what==2 || what==10) foot*=other.x;
  float top=dark.z*skinBand(y,grid.x-lap,grid.x,r.y,grid.x), low=skinBand(y,0.,foot,r.y,grid.x);
  float joint=dark.y*(1.-smoothstep(dark.x-r.x,dark.x+r.x,gap))*min(1.,2.*dark.x/r.x);
  float shade=1.+dark.w*(own.x-.5)*(what<2 ? 1. : resolved), seam=max(top,joint);

  // Years: broad clouds, runs of rain, spots.
  vec2 broad=skinNoise(st*.43+vec2(5.,11.)), half_=skinNoise(st*1.25+vec2(31.5,48.9));
  float cloud=.06+.51*broad.x+.37*half_.x;
  vec2 run=skinNoise(wall ? vec2(st.x*2.1,st.y*.21) : vec2(st.x*1.4,st.y*.13));
  vec2 spots=skinNoise(wall ? vec2(st.x*11.3,st.y*.62) : st*5.7);
  // Rain leaves narrow runs a metre long, in groups, and pale and dark clouds.
  if (wall) shade*=(1.-(what==6 ? .11 : .19)*smoothstep(.42,.80,run.x)*smoothstep(.34,.86,spots.x))*(.88+.20*cloud);

  // Grain and a coarser one: where to read them, how much they shade, how
  // much they turn the surface.
  vec2 at=st*140., by=st*23., grit=vec2(0.), rub=vec2(0.), slope=vec2(0.);
  float ga=0., ma=0.;
  vec3 tint=vec3(1.);
  if (what<3) {
    at=st*(what==2 ? vec2(150.,11.) : vec2(9.,140.));
    ga=.10*fine;
    shade*=what==2 ? 1.-.35*low*(1.-smoothstep(.02,.06,r.y)) : 1.+.10*low;
    slope=vec2(what==2 ? .10*(own.x-.5) : 0.,.10-.55*low*(1.-smoothstep(.02,.05,r.y)));
  } else if (upright) {
    // Battens on boards, ribs on sheet: they rise, and throw a line of shade.
    float d=f*grid.y, w=what==3 ? .048 : .026, s=what==3 ? .010 : .016;
    float edge=skinBand(d,w,w+s,r.x,grid.y);
    shade*=(1.-(what==3 ? .50-.24*smoothstep(.008,.03,pixel) : .34)*edge)*(1.+.07*skinBand(d,0.,w,r.x,grid.y));
    slope.x=.78*(skinBand(d,w-.008,w+.004,r.x,grid.y)-skinBand(d,-.004,.007,r.x,grid.y));
    if (what==3) {
      at=st*vec2(95.,3.1)+own.x*40.;
      by=vec2(own.x*50.,st.y*.6);
      ga=.22*(1.-smoothstep(.004,.02,pixel));
      ma=.06;
      seam=edge;
    } else {
      at=vec2(i*3.7,st.y*1.1);
      grit.y=.05;
      shade*=.93+.14*cloud;
      rough=.46;
      metal=.32;
    }
  } else if (what==4) {
    vec4 s=skinStone(st/vec2(.36,.25));
    float seen=1.-smoothstep(.05,.16,pixel), mortar=(1.-smoothstep(.05,.13,s.z))*seen;
    tint=mix(vec3(1.12,1.,.86),vec3(.90,.98,1.10),fract(s.w*91.7));
    tint=mix(mix(vec3(1.),tint*(.72+.62*s.w),seen),vec3(.66,.64,.60),mortar);
    shade*=mix(.95,1.,seen);
    slope=-(seen-mortar)*s.xy*vec2(.55,.75);
    at=st*57.+s.w*30.;
    by=st*22.+s.w*30.;
    ga=.14*(seen-mortar);
    ma=.24*(seen-mortar);
    grit=vec2(.18*(seen-mortar));
    rub=vec2(.30*(seen-mortar));
    seam=mortar;
  } else if (what==5) {
    // Blocks of .62 x .30 m, each split into one to three courses and those
    // into one or two stones, so that no joint runs far.
    vec2 q=vec2(st.x/.62,st.y/.30);
    q.x+=.5*mod(floor(q.y),2.)+.3*skinHash(vec2(floor(q.y),8.)).x;
    vec2 c=floor(q), g=q-c;
    float n=1.+floor(2.99*skinHash(c).x), k=floor(g.y*n), v=fract(g.y*n)*.30/n;
    float cut=.25+.5*skinHash(c+vec2(k,19.)).x, side=step(cut,g.x);
    float edge=min(min(abs(g.x-cut),min(g.x,1.-g.x))*.62,min(v,.30/n-v)), seen=1.-smoothstep(.03,.12,pixel);
    vec2 id=skinHash(c*3.+vec2(k*7.+side,n));
    float line=(1.-smoothstep(.0035-pixel,.0035+pixel,edge))*min(1.,.007/pixel);
    tint=mix(vec3(1.),mix(vec3(1.10,1.,.88),vec3(.92,.99,1.08),id.y)*(.74+.52*id.x),seen);
    shade*=1.-.68*line;
    slope=seen*(fract(id*53.7)-.5)*.34;
    at=st*vec2(26.,75.)+id.x*50.;
    by=st*vec2(10.,29.)+id.x*50.;
    ga=.16*seen;
    ma=.26*seen;
    grit=vec2(.16*seen);
    rub=vec2(.22*seen);
    seam=line;
  } else if (what==6) {
    // Dashed render: grit, trowel marks and old repairs.
    float near=1.-smoothstep(.0015,.006,pixel);
    at=st*170.;
    by=st*46.;
    ga=.13*near;
    ma=.05;
    grit=vec2(.14*near);
    rub=vec2(.10*(1.-smoothstep(.002,.008,pixel)));   // or a low sun makes pebbles of it
    shade*=1.+.055*smoothstep(.62,.635+pixel,broad.y)-.05*smoothstep(.36,.345-pixel,broad.y);
    tint=mix(vec3(1.),vec3(.965,.98,.94),smoothstep(.45,.8,cloud));
  } else if (what==7) {
    vec2 q=st/vec2(1.22,2.44), c=floor(q), d=(.5-abs(q-c-.5))*vec2(1.22,2.44);
    vec2 j=(1.-smoothstep(.004-r,.004+r,d))*min(vec2(1.),.008/r), id=skinHash(c);
    seam=max(j.x,j.y);
    shade*=(1.-.62*seam)*(1.+.04*(id.x-.5));
    slope=(id-.5)*.035;
    rough=.55;
  } else if (what<10) {
    float near=1.-smoothstep(.0012,.004,pixel), raised=what==9 ? step(.48,own.x) : 0.;
    if (what==9) {
      shade*=1.+(raised*.17-.09)*resolved;
      joint*=1.-raised;
    }
    at=floor(st*230.);
    ga=.34*near;
    grit=vec2(.5*near);
    ma=.09*(1.-smoothstep(.006,.03,pixel));
    // Every bundle comes from the mill a little different.
    shade*=.95+.10*skinHash(floor(vec2(st.x*.52+row*.31,row*.25))).x;
    // Now and then a few courses were laid again, with shingles that match no more.
    vec2 patch_=vec2(st.x/2.3,row/9.), again=skinHash(floor(patch_)+41.), inner=abs(fract(patch_)-.5);
    float repaired=step(again.x,.055)*step(inner.x,.24+.22*again.y)*step(inner.y,.34);
    shade*=1.+repaired*(again.y>.5 ? .20 : -.20);
    slope.y=.03;
  } else if (what==10) {
    at=vec2(st.x*120.+own.x*90.,st.y*4.);
    ga=.42*(1.-smoothstep(.004,.02,pixel));
    grit.x=.35*fine;
    shade*=(1.-.60*low*resolved)*(1.-.12*smoothstep(.5,.9,y/grid.x));
    tint=mix(vec3(1.),mix(vec3(1.10,1.,.88),vec3(.93,1.,1.06),own.y),resolved*.8);
    slope=vec2((own.x-.5)*.34,.09)*resolved;
  } else if (what==11) {
    ga=.10*fine;
    slope=vec2((f-.5)*.16,.05+.10*(own.x-.5))*resolved;
  } else if (what>13) {
    // Split blocks are all grit, the others nearly smooth.
    float near=1.-smoothstep(.002,.010,pixel), split=what==14 ? 1. : 0.;
    at=st*mix(110.,62.,split);
    by=st*mix(17.,24.,split);
    ga=mix(.09,.26,split)*near;
    ma=mix(.06,.22,split)*(1.-smoothstep(.012,.05,pixel));
    grit=vec2(mix(.08,.42,split)*near);
    rub=vec2(mix(.05,.40,split)*near);
    slope=(own-.5)*.03*resolved;
    if (what==17) rough=.42;
  } else {
    shade*=mix(.80,.42+.58*sin(3.14159*f),resolved);
    slope=vec2(-cos(3.14159*f)*.95*resolved,.05);
  }
  vec2 grain=skinNoise(at)-.5, tufts=skinNoise(by);
  shade*=(1.-top)*(1.-joint)*(1.+ga*grain.x+ma*(tufts.x-.5));
  slope+=grit*grain+rub*(tufts-.5);

  // Everything stays darker and greener where the sun never dries it.
  float north=wall ? smoothstep(.2,.8,-N.z) : smoothstep(-.12,.42,-N.z);
  if (wall) tint*=mix(vec3(1.),vec3(.92,.955,.88),north*smoothstep(.42,.75,cloud));
  float roof=wall || what==13 ? 0. : 1.;
  shade*=mix(1.,(1.-(.10+.24*old)*smoothstep(.48,.86,run.x))*(.92+.16*cloud+.05*old*(spots.x-.5)),roof);
  float moss=roof*old*smoothstep(.56,.80,cloud*.72+.20*spots.x+.10*tufts.x+.20*north+.14*min(1.,seam*4.)*(1.-smoothstep(.02,.08,pixel))-.06);
  // Lichen, pale and round, on roofs that are dry enough for it.
  float lichen=roof*old*fine*(1.-north)*smoothstep(.80,.84,tufts.y)*.45;
  colour*=tint*shade;
  colour=mix(colour,vec3(.36,.37,.30),lichen);
  colour=mix(colour,mix(vec3(.050,.066,.020),vec3(.135,.158,.052),tufts.x*.7+spots.x*.3),moss*.88);
  slope=mix(slope,1.3*(tufts-.5),moss*(1.-smoothstep(.008,.05,pixel)));
  rough=mix(rough,1.,roof*max(moss,.4));
  bend=T*slope.x+B*slope.y;
}
// Plain render, timber, brick and stone of the same houses: rain and years.
float outerWear(vec3 P, vec3 N) {
  vec2 st=vec2(dot(normalize(vec3(N.z,0.,-N.x)+vec3(1e-4,0.,0.)),P),P.y);
  float up=smoothstep(.5,.8,abs(N.y));
  vec2 run=skinNoise(up>.5 ? P.xz*1.3 : vec2(st.x*2.9,st.y*.3)), broad=skinNoise(mix(st,P.xz,up)*.6);
  float thin=mix(skinNoise(vec2(st.x*11.3,st.y*.62)).x,.75,up);
  return (1.-mix(.19,.12,up)*smoothstep(.42,.80,run.x)*smoothstep(.34,.86,thin))*(.89+.21*(.7*broad.x+.3*run.y));
}
`

// Turns the facade shader of buildings.js into that of the outer map. The
// campus never sees these patterns: its shader stays as it was.
export function dressShader(shader) {
  // gpu-architecture.js only asks for the uniforms.
  if (!shader.vertexShader.includes('vFinish = vec4(pow(')) return;
  shader.vertexShader='varying float vLook; varying vec4 vShop;\n'+shader.vertexShader.replace('vFinish = vec4(pow(',`
      vec3 looks=mod(floor(finish.rgb*255.+.5),2.);
      vLook=looks.r+2.*looks.g+4.*looks.b;
      vShop=vec4(finish.rgb,floor(finish.a*255.+.5)==242. ? 1. : 0.);
      if (vShop.a>.5) tag=1.;
      vFinish = vec4(pow(`);
  // Dressed panes carry their own measure in red and green, see outer-panes.js.
  shader.vertexShader=shader.vertexShader.replace('vec3(2.2)),tag);',`vec3(2.2)),tag);
      vec2 corner=floor(finish.rg*255.+.5), more=mod(corner,8.);
      if ((tag==1. || tag>15.) && finish.b>.5 && all(greaterThan(abs(corner-127.5),vec2(120.)))) {
        vFinish.rgb=vec3((corner-more)/248.,finish.b);
        vLook=-9.-more.x-8.*more.y;
      }`);
  // Panes without a lamp stay dark here; on campus they glow a little.
  const branch='} else if(kind == 2) {', glow='if (nightMode>0. && !occupied) {', pane='if(kind == 1) {';
  const glass=/\/\*glass\*\/[^]*?\/\*end of glass\*\//;
  if (![branch,glow,pane,'float joint = max(coverage.x,coverage.y)*mask;','float vision = 0.;','bool walked = ',
    'if(outside>.004) {','float own = float(taken)*(1.-nightMode);'].every(s=>shader.fragmentShader.includes(s)) || !glass.test(shader.fragmentShader)) throw Error('The facade shader has changed');
  shader.fragmentShader=shader.fragmentShader
    .replace('void main() {',`varying float vLook; varying vec4 vShop;\n${skinShader}\n${paneShader}\n${leafShader}\n${shopShader}\nvoid main() {`)
    .replace('float vision = 0.;',`float vision = 0.;
      if (vFinish.a>240.5) totalEmissiveRadiance += vec3(2.,1.2,.54)*evening;   // the glass of a porch lamp
      vec3 skinDx=dFdx(vCampus), skinDy=dFdy(vCampus), skinBend=vec3(0.);
      vec4 paneSpread=vec4(dFdx(vFinish.rg),dFdy(vFinish.rg));
      float paneClear=1., paneSun=1.;
      bool shop=vShop.a>.5;
      if (shop) {
        // Behind a shop window lies its own room, see outer-shops.js.
        vec3 eye=normalize(cameraPosition-vCampus);
        float id=floor(vShop.b*255.+.5);
        paneClear=mod(id,8.)>6.5 && id>15.5 ? .12 : 1.;
        totalEmissiveRadiance+=shopRoom(vShop.gr*vec2(10.2,5.1)-vec2(0.,.16),id,
          vec3(-dot(eye,T),-dot(eye,B),max(dot(eye,N),.12)),distanceM,1.-evening,max(nightMode,.8*evening));
      }`)
    .replace('bool occupied = vFinish.a > 15.;','bool occupied = vFinish.a > 15.5;')
    // Walks out there are drawn by the ground.
    .replace('bool walked = ','bool walked = false && ')
    // The skins have their own wear.
    .replace('if(outside>.004) {','if(false) {')
    // Its panes that are not dressed have no blinds.
    .replace('float own = float(taken)*(1.-nightMode);','float own = 0.;')
    .replace('diffuseColor.rgb = vFinish.rgb;','diffuseColor.rgb = shop ? vec3(.008) : vFinish.rgb;')
    .replace('if(opacity==1. && abs(N.y)<.15','if(!shop && opacity==1. && abs(N.y)<.15')
    .replace(pane,`if(kind == 1 && vLook < -5.) {
        // The step from pixel to pixel comes from the view: 900 m from the origin
        // the difference of two world positions is too coarse to count panes with.
        vec3 paneLamp, paneDx=dFdx(-vViewPosition)*mat3(viewMatrix), paneDy=dFdy(-vViewPosition)*mat3(viewMatrix);
        outerPane(vFinish.rgb,int(-8.5-vLook),paneSpread,vCampus,paneDx,paneDy,N,normalize(cameraPosition-vCampus),floor((vFinish.a-9.)/32.),
                  occupied ? (nightMode>0. ? 1. : 3.2*evening) : 0.,diffuseColor.rgb,paneLamp,skinBend,paneClear,paneSun);
        totalEmissiveRadiance += paneLamp;
        normal = normalize(normal+mat3(viewMatrix)*skinBend);
        roughnessFactor = mix(.5,.12,paneClear);
        metalnessFactor = 0.;
      } else ${pane}`)
    // The panoramas of the campus know nothing of these streets, and the low
    // sun in them set whole house fronts on fire.
    // 15 is the paint of a car: no metal, a clear coat that mirrors sky and street.
    .replace(glass,`if ((kind==1 || kind==15) && opacity==1.) {
        vec3 V = normalize(vViewPosition);
        vec3 R = transformDirectionByInverseViewMatrix(reflect(-V,normal),viewMatrix);
        float edge = 1.-abs(dot(V,normal));
        vec4 street = paneStreet(vCampus,N,R,evening,nightMode,.5*(length(skinDx)+length(skinDy)));
        vec3 above = vec3(.5);
        #ifdef USE_ENVMAP
          // The sky as it is drawn, not dimmed as it is for light.
          above = getIBLRadiance(V,normal,.10)*(nightMode>0. ? .84 : mix(2.6,3.7,min(1.,evening*2.)));
          float sun = max(above.r,max(above.g,above.b));
          above *= min(1.,.95/max(sun,.001));
          above = .9*mix(above,vec3(dot(above,vec3(.3,.6,.1))),max(.3,.45*smoothstep(.3,.95,sun)*evening));
        #endif
        outgoingLight = mix(outgoingLight,mix(street.rgb,above,street.a),kind==15 ? .05+.55*pow(edge,4.) : paneClear*mix(.15+.85*pow(edge,3.2),.04+.96*pow(edge,5.),smoothstep(.08,.25,N.y)));   // car windows lean and are dark
      }`)
    .replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
      reflectedLight.directDiffuse *= paneSun;`)
    .replace(branch,`} else if(kind == 9) {
        outerLeaf(vCampus,N,distanceM,diffuseColor.rgb,skinBend,roughnessFactor);
        diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.85,1.,.95)*dot(diffuseColor.rgb,vec3(.25,.60,.15)),.6*nightMode);
        normal = normalize(normal+mat3(viewMatrix)*skinBend);
      } else if(kind == 15) {
        roughnessFactor = .34;
      } else if(kind >= 12 && kind <= 14) {
        roughnessFactor = .84;
        outerSkin(kind,int(vLook+.5),vCampus,skinDx,skinDy,N,distanceM,
                  diffuseColor.rgb,skinBend,roughnessFactor,metalnessFactor);
        normal = normalize(normal+mat3(viewMatrix)*skinBend);
      ${branch}`)
    .replace(glow,'if (false) {')
    // Leaves scatter and shingles are all edges: with the sheen of a smooth
    // surface every hedge has a white rim against the sun, every roof is pale.
    .replace('#include <lights_physical_fragment>',`#include <lights_physical_fragment>
      int coat = int(vFinish.a+.5);
      if (coat==9 || coat>=12 && coat<=14 && metalnessFactor<.1) {
        material.specularF90=coat==9 ? .12 : .2;
        material.specularColor*=.6;
        material.specularColorBlended*=.6;
      }`)
    // From a few steps on, joints melt into the colour of the wall; what is
    // left is that no brick has the colour of the next.
    .replace('float joint = max(coverage.x,coverage.y)*mask;',`float joint = mix(.13,max(coverage.x,coverage.y),1.-smoothstep(.0035,.010,max(aa.x,aa.y)))*mask;`)
    .replace('vec3(.29,.264,.224),joint*.76','vec3(.235,.212,.182),joint*.76')
    // The scan of all plain surfaces is concrete and has the marks of its formwork: hardly any of it on white paint.
    .replace('float amount = layer==0 ? .41 : layer==1 ? .81 : .66;','float amount = layer==0 ? .41 : layer==1 ? .81 : .66;\n        if(kind==0) amount *= 1.-.75*smoothstep(.44,.62,min(vFinish.r,min(vFinish.g,vFinish.b)));')
    // The round edges of a brick end where a pixel holds half a centimetre: beyond, they are stripes.
    .replace('detail.rg += bevel*(.72*mask);','bevel *= .6*(1.-smoothstep(.0012,.005,max(aa.x,aa.y)));\n          detail.rg += bevel*(.72*mask);')
    // Rooms 1, 4 and 6 have curtains when lit, the others are open: shops use those.
    .replace('float folds = .82',`if (occupied && fract(floor((vFinish.a-9.)/32.)*.618+.24)<.63) curtain=0.;
          float folds = .82`)
    .replace('int layer = kind==4',`diffuseColor.rgb *= outerWear(vCampus,N);
        int layer = kind==4`);
}
