// The windows of the outer map. Nothing stands behind their glass, so the pane
// draws what one sees from the street: a blind or curtains, a dim room that
// moves behind the frame, and in the glass the sky over the other side of the
// street. By day no lamp is on, and what hangs there is white or grey.
//
// A dressed pane (tools/outer/homes/parts.py) has no colour of its own but
// numbers. Red and green run from 0 to 248 across it and from sill to head,
// and both carry three bits more, the same in all four corners:
//   blue    128 + hangs + 8*lights + 32*cloth
//   red     + bars        green   + paint + 4 if the casing is drawn as well
//   hangs   0 nothing, 1 slats down, 2 slats part of the way, 3 drapes at the
//           sides, 4 net, 5 drapes shut, 6 a plain blind part of the way
//   lights  0 one, 1 two side by side, 2 two above each other, 3 a low one
//           over a high one
//   cloth   0 white, 1 grey, 2 cream, 3 dark; and how far a blind is down
//   bars    0 none, 1 small panes in the upper light, 2 small panes all over,
//           3 a lattice, 4 upright bars in the upper light, 5 lights of about
//           1.2 x 1.5 m, 6 narrow lights at both sides, 7 three lights
//   paint   of frame and bars: 0 white, 1 dark, 2 grey, 3 no frame
// The frame and its bars are drawn, not built: they are flat on a real window
// too, and drawn ones do not flicker far away. Panes with other colours keep
// them and only get the reflection.
// gpu-outer-panes.js is the same for the node renderers. Keep them together.
// Needs skinHash and skinNoise of outer-skins.js.
export const paneShader = `
// How much of d-r..d+r lies on a line of half width h around 0.
float paneLine(float d, float h, float r) { return clamp((h+r-abs(d))/(2.*r),0.,1.)*min(1.,h/r); }
// The same for a rim of width w along the edge the pane ends at.
float paneRim(float d, float w, float r) { float from=max(d-r,0.); return clamp((min(d+r,w)-from)/max(d+r-from,1e-5),0.,1.); }
// code: red and green from 0 to 1, blue as it comes. more: bars + 8*(paint and
// casing). spread: change of red and green over one pixel, right and down.
// lit: 0 dark, 1 a lamp is on. clear: how much of the pixel is glass. sunny:
// how much of the sun meets something there; of the room behind only a little.
void outerPane(vec3 code, int more, vec4 spread, vec3 P, vec3 dx, vec3 dy, vec3 N, vec3 eye, float room, float lit,
               out vec3 colour, out vec3 lamp, out vec3 bend, out float clear, out float sunny) {
  vec3 T=normalize(vec3(N.z,0.,-N.x)+vec3(1e-5,0.,0.));
  int number=int(code.b*255.+.5)-128, hangs=number&7, lights=(number>>3)&3, cloth=(number>>5)&3;
  int bars=more&7, paint=(more>>3)&3;
  vec2 q=code.rg, size=clamp(vec2(length(vec2(dot(T,dx),dot(T,dy))),length(vec2(dx.y,dy.y)))
                             /max(vec2(length(spread.xz),length(spread.yw)),vec2(1e-5)),.2,8.);
  float pixel=.5*(length(dx)+length(dy)), front=max(dot(N,eye),.2);
  vec2 r=.5*(abs(vec2(dot(T,dx),dx.y))+abs(vec2(dot(T,dy),dy.y)))+1e-4;
  float rim=paint==3 ? 0. : more>31 ? .145 : .055;
  vec2 seed=skinHash(vec2(float(number)+.5,room*7.+3.)), at=(q-.5)*size, into=-vec2(dot(T,eye),eye.y)/front;

  // Every light of a window sits a little differently in its frame, and
  // sealed glass is hollow by a hair, which bends what it mirrors.
  float light=lights==1 ? step(.5,q.x) : lights==2 ? step(.5,q.y) : lights==3 ? step(.72,q.y) : 0.;
  vec2 lean=(skinHash(vec2(float(number)+31.*light,room+11.))-.5)*.026+(q-.5)*vec2(.010,.012);
  bend=T*lean.x+vec3(0.,lean.y,0.);

  // The cloth hangs a hand behind the glass.
  vec2 s=at+.07*into, w=s/(size-2.*rim)+.5;
  float drop=.28+.17*float(cloth)+.12*seed.x, side=.05+(.10+.09*seed.x)*size.x;
  float inside=hangs==1 || hangs==4 ? 1. : hangs==2 || hangs==6 ? (w.y-1.+drop)*size.y : hangs==5 ? abs(w.x-.46-.08*seed.y)*size.x-.012
              : hangs==3 ? side-min(w.x,1.-w.x)*size.x+.03*sin(4.*w.y+seed.y*6.) : -1.;
  float cover=smoothstep(-.5*pixel-.004,.5*pixel+.004,inside)*(hangs==4 ? .74 : 1.);
  bool slats=hangs==1 || hangs==2, drapes=hangs>2 && hangs<6;
  float slat=fract(s.y/.05), fold=.5+.5*sin(38.*s.x+1.7*sin(9.*s.x+6.*seed.x)+.7*sin(23.*s.x));
  float weave=slats ? mix(.90,1.-.42*smoothstep(.66,.95,slat)+.05*slat,1.-smoothstep(.007,.022,pixel))
             : drapes ? mix(.80,.60+.40*fold,1.-smoothstep(.02,.07,pixel))*(.93+.07*sin(4.3*s.x+seed.y*9.)) : 1.;
  vec3 stuff=cloth==0 ? vec3(.66,.655,.635) : cloth==1 ? vec3(.46,.47,.48) : cloth==2 ? vec3(.58,.55,.50) : vec3(.32,.31,.295);
  // The frame shades what is close behind it.
  weave*=mix(.52,1.,smoothstep(-.01,.13,min(min(w.x,1.-w.x)*size.x,(1.-w.y)*size.y)));

  // The room: a box, its ceiling a little over the window.
  float deep=3.3+1.9*seed.y, high=.5*size.y+.26, low=high-2.5;
  float up=into.y>1e-3 ? (high-at.y)/into.y : 99., down=into.y<-1e-3 ? (low-at.y)/into.y : 99.;
  float depth=min(deep,min(up,down)), far_=depth/deep;
  vec2 hit=at+depth*into, blot=skinNoise(vec2(hit.x*1.25+seed.x*40.,hit.y*1.7+room*9.));
  bool ceiling=up<min(deep,down), ground=down<min(deep,up);
  // Things stand against the wall up to one's chest.
  float things=ceiling || ground ? 0. : 1.-smoothstep(-.05,.12,hit.y-low-.45-1.1*blot.y);
  float surface=ceiling ? .100 : ground ? .045 : mix(.030+.075*blot.x,.022,things);
  colour=mix(surface*mix(1.35,.42,far_)*vec3(1.,.96,.90),stuff*weave,cover)*.76;

  lamp=vec3(0.);
  if (lit>0.) {
    float kind=fract(room*.618+.24);
    vec3 warm=room==5. ? vec3(.86,.92,1.) : mix(vec3(1.,.63,.33),vec3(1.,.80,.56),kind);
    warm*=mix(vec3(1.),vec3(1.,.72,.42),clamp(lit-1.,0.,1.));   // to an eye that is used to daylight
    vec2 bulb=vec2((seed.x-.5)*.5*size.x,high-.55-.9*seed.y);
    vec2 off=hit-bulb, shade=at+into*deep*.62-bulb;
    float pool=exp(-.7*dot(off,off)), glow=exp(-1.1*dot(s-bulb,s-bulb));
    float open=ceiling ? .19 : ground ? .06 : mix(.13+.07*blot.x,.028,things);
    open=open*(.55+1.1*pool)+(seed.y>.45 ? 1.1*(1.-smoothstep(.09,.13,length(shade*vec2(.8,1.)))) : 0.);
    float behind=(.085+.10*glow)*(.55+.8*stuff.g)*weave*(slats ? .9+.6*smoothstep(.80,.95,slat)*(1.-smoothstep(.007,.022,pixel)) : 1.);
    lamp=warm*(.72+.62*fract(room*.391+.29))*mix(open,behind,cover)*lit;
  }

  // The frame, what parts the lights, and the bars within a light.
  vec2 edge=min(q,1.-q)*size;
  float solid=rim>0. ? max(paneRim(edge.x,rim,r.x),paneRim(edge.y,rim,r.y)) : 0.;
  bool upper=lights==0 || (lights==2 ? q.y>.5 : lights==3 ? q.y>.72 : true);
  vec2 one=vec2(lights==1 ? .5*size.x : size.x,lights==2 ? .5*size.y : lights==3 ? (upper ? .28 : .72)*size.y : size.y);
  vec2 from=vec2(lights==1 && q.x>.5 ? .5*size.x : 0.,lights==2 && upper ? .5*size.y : lights==3 && upper ? .72*size.y : 0.);
  if (lights==1) solid=max(solid,paneLine(at.x,.035,r.x));
  if (lights>1) solid=max(solid,paneLine(q.y*size.y-(lights==2 ? .5 : .72)*size.y,.025,r.y));
  float slim=min(.62,.22*size.x);
  if (bars==6) solid=max(solid,paneLine(edge.x-slim,.030,r.x));
  if (bars==7) solid=max(solid,max(paneLine(abs(at.x)-size.x/6.,.038,r.x),paneLine((q.y-.32)*size.y,.02,r.y)));
  if (bars>0 && bars<6 && (bars==2 || bars==3 || bars==5 || upper)) {
    vec2 cell=bars==5 ? vec2(1.15,1.5) : bars==3 ? vec2(.17,.24) : vec2(.30,bars==4 ? 9. : .38);
    vec2 many=max(vec2(1.),floor(one/cell+.437)), pitch=one/many, z=(q*size-from)/pitch;
    vec2 d=abs(fract(z+.5)-.5)*pitch;
    float h=bars==5 ? .028 : .011;
    solid=max(solid,max(paneLine(d.x,h,r.x),paneLine(d.y,h,r.y)));
  }
  clear=1.-solid;
  sunny=mix(mix(.14,1.,cover),1.,solid);
  colour=mix(colour,paint==0 ? vec3(.74,.735,.705) : paint==1 ? vec3(.040,.036,.034) : vec3(.27,.265,.255),solid);
  lamp*=clear;
}
// What glass mirrors: the other side of the street, painted on a wall 17 m in
// front of it. Colour, and how much of the sky is left over it. R points away
// from the pane, time is evening .. of the lamps, 0 by day.
vec4 paneStreet(vec3 P, vec3 N, vec3 R, float evening, float night, float pixel) {
  vec3 T=normalize(vec3(N.z,0.,-N.x)+vec3(1e-5,0.,0.));
  float far_=17./max(dot(R,N),.09), feet=min(cameraPosition.y-1.65,P.y-1.);
  vec2 q=vec2(dot(T,P)+dot(R,T)*far_+N.x*37.,P.y-feet+R.y*far_);
  float blur=pixel*far_*.35;
  vec2 crowns=skinNoise(vec2(q.x*.12,3.5+N.z*2.)), clumps=mix(skinNoise(q*vec2(.45,.6)),vec2(.5),smoothstep(.8,3.,blur));
  vec2 leaves=mix(skinNoise(vec2(q.x*1.6+q.y*1.2,q.y*1.8-q.x*1.1)+clumps*2.2),vec2(.5),smoothstep(.2,.8,blur));
  float top=3.4+11.*crowns.x*sqrt(crowns.x)+2.4*(clumps.x-.5)+1.1*(leaves.x-.5), tree=1.-smoothstep(top-.2-blur,top+.2+blur,q.y);
  // A house with a gable between the trees, a pale strip of road and lawn below.
  float plot=floor(q.x/15.), away=abs(q.x/15.-plot-.5)*15.;
  vec2 own=skinHash(vec2(plot,N.x*5.+9.));
  float house=step(.35,own.x)*(1.-smoothstep(4.8,5.+blur,away))*(1.-smoothstep(0.,.2+blur,q.y-3.-2.2*own.y-.4*(4.8-away)))
             *smoothstep(.40,.46,.62*crowns.y+.26*clumps.y+.12*leaves.y);
  vec3 green=mix(vec3(.022,.030,.014),vec3(.105,.125,.060),leaves.y*(.4+.9*clumps.y));
  vec3 street=mix(green,vec3(.52,.50,.46)*(.45+.75*own.y),house);
  street=mix(street,vec3(.19,.195,.17),1.-smoothstep(.0,.5+blur,q.y));
  vec3 light=night>0. ? vec3(.010,.013,.020) : mix(vec3(1.),vec3(.52,.40,.31),smoothstep(0.,.5,evening));
  return vec4(street*light,(1.-tree)*(1.-house));
}
`
