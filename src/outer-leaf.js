// The skin of clipped hedges and garden shrubs, kind 9 of the facades. There
// is no picture behind it: the facade shader has all of its sixteen textures
// in use. Boughs of half a metre, folds of ten centimetres and tufts of four
// carry single leaves that lie on the face like shingles. Noise in space, not
// on the face, so that a rounded shoulder or a hole has no seam. The loose
// leaves in front come from outer-coat.js.
//
// The colour of a tile is the mean colour of the hedge: the pattern keeps to it
// at every distance. It also chooses the leaf. Little blue for its green is
// cherry laurel, whose leaves are as long as a finger; more is cedar, box or
// yew. A hard choice: a size that slides from corner to corner would tear the
// pattern. gpu-outer-leaf.js is the same for the node renderers. Keep them
// together.
export const leafShader = `
vec3 leafHash(vec3 p) {
  p=mod(p,vec3(271.,283.,277.));
  p=fract(p*vec3(.1031,.1030,.0973));
  p+=dot(p,p.yxz+33.33);
  return fract((p.xxy+p.yxx)*p.zyx);
}
// Gradient noise about .5 with its slope in xyz.
vec4 leafFold(vec3 p) {
  vec3 i=floor(p), f=p-i, u=f*f*(3.-2.*f), d=6.*f*(1.-f);
  vec3 a=leafHash(i)-.5, b=leafHash(i+vec3(1.,0.,0.))-.5, c=leafHash(i+vec3(0.,1.,0.))-.5, e=leafHash(i+vec3(1.,1.,0.))-.5;
  vec3 g=leafHash(i+vec3(0.,0.,1.))-.5, h=leafHash(i+vec3(1.,0.,1.))-.5, k=leafHash(i+vec3(0.,1.,1.))-.5, l=leafHash(i+vec3(1.))-.5;
  vec4 low=vec4(dot(a,f),dot(b,f-vec3(1.,0.,0.)),dot(c,f-vec3(0.,1.,0.)),dot(e,f-vec3(1.,1.,0.)));
  vec4 high=vec4(dot(g,f-vec3(0.,0.,1.)),dot(h,f-vec3(1.,0.,1.)),dot(k,f-vec3(0.,1.,1.)),dot(l,f-1.));
  vec4 w=mix(low,high,u.z);
  vec2 v=mix(w.xz,w.yw,u.x);
  vec3 way=mix(mix(mix(a,b,u.x),mix(c,e,u.x),u.y),mix(mix(g,h,u.x),mix(k,l,u.x),u.y),u.z);
  vec4 rise=high-low;
  way+=d*vec3(mix(w.y-w.x,w.w-w.z,u.y),v.y-v.x,mix(mix(rise.x,rise.y,u.x),mix(rise.z,rise.w,u.x),u.y));
  return vec4(1.7*way,.5+1.7*mix(v.x,v.y,u.y));
}
// The leaf on top at a point of the face, out of eight that lie about it like
// shingles: how far out of its middle (1 at the edge, more in a gap, where it
// is the nearest one), and how far from the rib.
vec2 leafTop(vec3 p, vec3 N, vec3 grow, float slim, out vec3 own) {
  vec3 i=floor(p-.5), f=p-i;
  vec2 found=vec2(9.,1.);
  float most=-9.;
  own=vec3(.5);
  for (int k=0;k<8;k++) {
    vec3 o=vec3(float(k&1),float((k>>1)&1),float(k>>2)), r=leafHash(i+o);
    vec3 v=f-o-.15-.7*r, a=r.zxy-.5+grow;
    // Flat on the face, its point any way in it.
    a=normalize(a-N*dot(a,N));
    float deep=dot(v,N), u=dot(v,a), w=length(v-N*deep-a*u);
    // An egg: broadest before the middle.
    float reach=.72-.25*abs(deep), wide=max(slim*(reach-.35*u),.05), edge=length(vec2(u/reach,w/wide));
    float top=edge<1. ? r.x+r.y : -edge;
    if (top>most) {most=top; own=r; found=vec2(edge,w/wide);}
  }
  return found;
}
// Turned, so that the cells do not lie in rows along the hedge.
const mat3 LEAFTURN=mat3(.7071,-.4082,.5774,.0,.8165,.5774,-.7071,-.4082,.5774);
void outerLeaf(vec3 P, vec3 N, float metres, inout vec3 colour, out vec3 bend, inout float rough) {
  float broad=step(sqrt(max(colour.b,0.)/max(colour.g,.0001)),.385);
  // A cell holds one leaf: sprays of cedar three centimetres long, laurel nine.
  float size=mix(.023,.064,broad);
  // A face seen at a flat angle keeps the detail of its steep side: filtered by
  // the long side of the pixel alone it would end in upright streaks.
  float px=length(dFdx(P)), py=length(dFdy(P)), pixel=max(max(sqrt(px*py),.4*max(px,py)),metres*.0004);
  float near=1.-smoothstep(.30,1.05,pixel/size), tufts=1.-smoothstep(.4,1.2,pixel/.045);
  float middle=1.-smoothstep(.3,1.,pixel/.19), wide=1.-smoothstep(.3,1.,pixel/.45);
  vec4 heap=leafFold(P/.43), fold=leafFold(P/.115+heap.w*1.3), tuft=vec4(0.,0.,0.,.5);
  if (tufts>0.) tuft=leafFold(P/mix(.042,.075,broad)+fold.w*.8);
  float hollow=smoothstep(.20,.62,fold.w*.62+tuft.w*.38);
  float shade=mix(.90,.83,broad)*mix(1.,.36+1.02*hollow,middle)*mix(1.,.26+1.48*tuft.w,tufts)*mix(1.,.70+.64*heap.w,wide);
  // Here and there one looks between the twigs into the dark; the upper shoulders are new growth.
  shade*=1.-.50*middle*(1.-smoothstep(.30,.39,.62*fold.w+.38*tuft.w));
  shade*=1.+.22*max(N.y,0.)*smoothstep(.45,.75,tuft.w);
  bend=-(fold.xyz*(.40*middle)+heap.xyz*(.22*wide)+tuft.xyz*(.22*tufts));
  vec3 fresh=mix(vec3(.82,.93,1.),vec3(1.14,1.11,.92),clamp(heap.w*.6+(fold.w-.3)*middle,0.,1.));
  if (near>0.) {
    vec3 own;
    vec2 leaf=leafTop(LEAFTURN*(P/size)+(fold.xyz+heap.xyz)*mix(.45,.22,broad),LEAFTURN*N,LEAFTURN*vec3(0.,mix(.45,.20,broad),0.),mix(.60,.52,broad),own);
    float over=1.-smoothstep(.86,1.,leaf.x);
    // The leaves behind show in the gaps, in the shade of those in front.
    float lit=mix(.42+.36*own.y,.88+.50*own.z,over);
    shade*=mix(1.,lit*.97,near);
    fresh=mix(fresh,mix(vec3(.84,.94,1.02),vec3(1.24,1.10,.84),own.x),near*.5);
    // One scale in thirty is last year's: straw or rust.
    fresh=mix(fresh,vec3(1.75,1.02,.66),near*over*step(.965,own.y)*(1.-broad)*.8);
    bend+=near*(own-.5)*mix(.80,.66,broad);
    // The rib of a broad leaf.
    fresh+=near*broad*over*.26*(1.-smoothstep(.04,.16,leaf.y));
  }
  bend-=N*dot(bend,N);
  colour*=shade*fresh;
  rough=mix(.84,mix(.76,.66,broad),near);
}
`
