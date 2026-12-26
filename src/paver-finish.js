import { features } from './features.js'

// Individual site pavers already contain the joint, the bevel and their own
// stone colour. Keep wear in the Garden frame, in metres, as on the terrain.
export const paverShader = /* glsl */ `
uniform sampler2D paverWear;

vec2 paverHash(vec2 q) {
  vec3 h = fract(q.xyx * vec3(.1031,.1030,.0973));
  h += dot(h, h.yzx + 33.33);
  return fract((h.xx + h.yz) * h.zy);
}

float paverNoise(vec2 q) {
  vec2 c=floor(q), u=fract(q);
  u=u*u*(3.-2.*u);
  vec2 x=vec2(1.,0.);
  return mix(mix(paverHash(c).x, paverHash(c+x).x, u.x),
             mix(paverHash(c+x.yx).x, paverHash(c+1.).x, u.x),u.y);
}

void weatherPaver(vec3 p, vec4 edge, sampler2D stone, sampler2D stoneN, vec3 stoneMean,
                  inout vec3 albedo, inout vec3 normal, inout float rough) {
  const mat2 garden=mat2(.88294759,-.46947156,.46947156,.88294759);
  vec2 g=garden*(p.xz*vec2(1.,-1.) - vec2(10.44009164,55.54872128));
  vec2 gx=dFdx(g), gy=dFdy(g);
  vec3 px=dFdx(p), py=dFdy(p);
  vec2 dx=dFdx(edge.xz), dy=dFdy(edge.xz);
  float det=dx.x*dy.y-dy.x*dx.y;
  float pixel=max(length(gx),length(gy));
  float closeUp=1.-smoothstep(.0035,.016,pixel);
  float nearView=1.-smoothstep(.016,.075,pixel);

  // The exported split normals are rounded over entire smooth-shaded
  // quads. Restore the face plane and reserve the roll for the real arris.
  vec3 face=cross(px,py);
  face *= inversesqrt(max(1.e-20,dot(face,face)));
  normal=mat3(viewMatrix)*face;
  if (abs(face.y)<.24) {
    albedo*=vec3(.74,.68,.61);
    rough=.86;
    return;
  }

  vec3 wear=textureGrad(paverWear,g/5.83,gx/5.83,gy/5.83).rgb;
  float run=paverNoise(g*.36);
  float soil=paverNoise(g*2.57);
  float grit=.5, sand=.5;
  if (nearView>0.) grit=mix(.5,paverNoise(g*31.7),nearView);
  if (closeUp>0.) sand=mix(.5,paverNoise(g*168.),closeUp);
  float sediment=smoothstep(.31,.86,wear.g+.22*(run-.5)+.14*(soil-.5));
  float fissure=wear.b*closeUp*(.79+.36*soil);
  float fine=.39*(grit-.5)+.73*(sand-.5);
  vec2 size=edge.xz+edge.yw;
  float deposit=0., damage=0., bevel=0.;
  vec3 tilt=vec3(0.);
  // A cut top can occupy two different packets. Use its original quarry
  // tint instead of a reconstructed centre so both pieces agree exactly.
  vec2 batch=.5+.5*sin(vec2(dot(albedo,vec3(54.,178.,39.)),
                            dot(albedo,vec3(132.,31.,106.))));
  // The same mesh can contain cut units with no recoverable rectangle.
  // Leave their outlines alone and retain all the scan and weather detail.
  if (${features.paverEdges} && min(size.x,size.y)>.028 && abs(det)>1.e-12) {
    vec3 a=normalize((px*dy.y-py*dx.y)*sign(det));
    vec3 b=normalize((py*dx.x-px*dy.x)*sign(det));
    float width=clamp(min(size.x,size.y)*.025,.0027,.0044);
    float loss=wear.r*wear.r*clamp(min(size.x,size.y)*.12,.014,.032)
              *(.36+.64*batch.x)*closeUp;
    vec2 aa=max(vec2(.0005),.5*(abs(dx)+abs(dy)));
    vec2 d=max(vec2(0.),min(edge.xz,edge.yw)+.0024*fine);
    vec2 side=sign(edge.xz-edge.yw);
    vec2 chip=1.-smoothstep(vec2(loss)-aa,vec2(loss+.002)+aa,d);
    damage=max(chip.x,chip.y)*smoothstep(.0002,.004,loss);
    vec2 r=1.-smoothstep(vec2(loss)-aa,vec2(loss+width)+aa,d);
    // On a spalled edge the chamfer retreats to the fracture line.
    // Keep the exposed bed almost level so a large chip cannot shade
    // as one continuous steep, black facet.
    r*=smoothstep(vec2(loss-width)-aa,vec2(loss)+aa,d);
    r*=min(vec2(1.),width/(2.*aa))*closeUp;
    bevel=max(r.x,r.y);
    tilt=(a*side.x*r.x+b*side.y*r.y)*(.33-.09*damage);
    vec2 dust=1.-smoothstep(vec2(loss),vec2(loss+.021)+aa,d);
    deposit=max(dust.x,dust.y)*nearView;
  }

  // Offset neighbouring pieces across the concrete scan to break up form
  // marks. Screen gradients stay in metres and do not span tile boundaries.
  const mat2 turn=mat2(.6,.8,-.8,.6);
  vec2 uv=turn*g*.76+batch*.8;
  vec2 sx=turn*gx*.76, sy=turn*gy*.76;
  vec3 scan=textureGrad(stone,uv,sx,sy).rgb/stoneMean;
  vec2 bump=textureGrad(stoneN,uv,sx,sy).rg-.5;
  // Suppress the shuttering lines of the wall scan in both its colour and
  // normal map. They are unrelated to the joints in this pavement.
  vec2 spacing=vec2(.25,.5);
  vec2 marks=abs(fract((uv-vec2(.014,.211))/spacing+.5)-.5)*spacing;
  float skin=smoothstep(.004,.022,min(marks.x,marks.y));
  bump*=skin;
  float flake=skin*clamp(dot(scan-1.,vec3(.31,.52,.17)),-.28,.32);
  float aggregate=clamp(1.29*flake+.74*fine,-.39,.48);
  float dirt=clamp(.16*run+.18*soil+.58*sediment+deposit*(.14+.26*grit),0.,1.);
  float damp=max(deposit,damage)*smoothstep(.34,.95,.73*sediment+.37*soil);
  albedo *= 1.+nearView*(aggregate+.115*(batch.x-.5))+.22*(soil-.5);
  albedo *= mix(vec3(1.08,1.08,1.07),vec3(.54,.46,.39),dirt);
  vec3 exposed=vec3(.112,.098,.084)*(.91+.37*grit+1.3*aggregate);
  albedo=mix(albedo,exposed,damage);
  albedo*=1.-fissure*vec3(.55,.61,.67);
  albedo*=1.-.26*damp+.052*bevel;
  vec2 slope=transpose(garden)*transpose(turn)*bump*(1.95+.93*damage)*nearView;
  slope+=transpose(garden)*vec2(sand-.5,grit-.5)*.175;
  vec3 relief=tilt+vec3(slope.x,0.,-slope.y);
  normal=normalize(normal+mat3(viewMatrix)*relief);
  rough=clamp(.69+.24*aggregate+.12*(batch.y-.5)+.10*deposit+.16*damage+
              .097*fissure-.24*damp-.065*sediment-.063*bevel,.37,.94);
}

// Modelled roads, walks and treads have no finish of their own: grey faces that look
// up, not white paint, timber or turf. See gpu-architecture.js, keep them together.
bool isPoured(vec3 base) {
  float palest=max(base.r,max(base.g,base.b));
  return palest<=.5 && palest-min(base.r,min(base.g,base.b))<=palest*.42;
}

// After weatherPaver. Less dirt than on a slab, and asphalt is grey all through.
void pouredPaving(vec3 base, bool plain, vec3 normal, inout vec3 albedo) {
  const vec3 tone=vec3(.2126,.7152,.0722);
  float palest=max(base.r,max(base.g,base.b)), spread=palest-min(base.r,min(base.g,base.b));
  if (plain && spread<=.02 && palest<=.25) {
    vec3 relief=(vec4(normal,0.)*viewMatrix).xyz;
    float worn=dot(albedo,tone)/max(.001,dot(base,tone))-1.;
    albedo=base*(1.+.42*worn+.9*clamp(relief.x+relief.z,-.25,.25))*(1.-.22*smoothstep(.11,.21,palest));
  } else albedo=mix(albedo,base,.38);
}
`;
