// The sea, its beaches, the bare cliffs and the floor of the wood above them.
// Everything is a function of the place on the map, the height over the sea and
// a few zone weights. Four computed reliefs (tools/shore/skins/reliefs.mjs) are
// loaded beside the scans that the ground shader already binds.
//
// Heights: the mean water level of the page is y = 0. The sea is a flat sheet
// at that height (surface kind 19). Its vertices carry the depth of the bed,
// and the shader paints the bed through the water. The beach (kind 9) starts
// at the same line with height 0, so one function covers both sides.
//
// Vertex attribute 'shore', four bytes, normalised:
//   x  on land forest floor, at sea depth of the bed below the sheet / DEPTH
//   y  cobble  z  clay  w  litter (weed, bark and sticks at the tide marks)
// Vertex attribute 'shade', four bytes, normalised, may be missing:
//   x  share of the sun that the ground itself lets through
//   y  .5 flat, less in hollows and at the foot of a bank, more on edges
// A mesh without it is open, deep sea.
export const DEPTH = 4

// Tide marks in metres over the sea. The bands shift by a few centimetres
// along the shore. Vancouver is about at mean sea level in this picture.
export const TIDE = { soaked:.16, damp:.92, wrack:1.42, storm:2.05 }

// ---------------------------------------------------------------- open sea --
// in:  p east/north metres, dx dy its derivatives, pixel their longest length,
//      coarse medium the noise fields of the ground shader, rake the
//      horizontal direction to the eye divided by the height of the eye
// out: tilt of the normal (east, north), roughness; returns the body colour
export const seaShader = /* glsl */ `
const vec4 SEA_X = vec4(.86,.47,.99,.12), SEA_Y = vec4(-.51,-.88,.12,-.99);
const vec4 SEA_K = vec4(1.21,1.93,2.94,4.62), SEA_W = vec4(3.445,4.351,5.370,6.732);
// Two-way loss of light in a metre of water, clear and with river silt.
vec3 seaLoss(float silt) { return mix(vec3(.62,.26,.31), vec3(.95,.80,1.35), silt); }
// Murky, brown-green water off the river mouth in the south, clearer in the bay.
float seaSilt(vec2 p) { return .60 - .46*smoothstep(-1300.,900.,p.y); }
// The low sun turns everything yellow that it mirrors. The sea keeps some of
// the blue overhead (seaHaze is only reddish in the evening).
vec3 seaBody(float silt) {
  return mix(vec3(.012,.043,.041), vec3(.058,.100,.072), silt) + vec3(0.,.060,.20)*smoothstep(1.2,1.8,seaHaze.r/seaHaze.b);
}

vec3 seaSurface(vec2 p, vec2 dx, vec2 dy, float pixel, float coarse, float medium,
                float silt, float t, vec2 rake, float reach, out vec2 tilt, out float rough) {
  // Cat's paws and slicks: long patches of more and less wind.
  float gust = groundNoise(vec2(dot(p,vec2(.0190,-.0113)), dot(p,vec2(.0052,.0088)))
                           + vec2(-.021,.004)*t);
  gust = mix(smoothstep(.12,.88,gust),.5,smoothstep(15.,90.,pixel));
  vec4 phase = (p.x*SEA_X + p.y*SEA_Y)*SEA_K - t*SEA_W
             + coarse*vec4(3.1,-2.3,1.7,-1.1) + medium*vec4(.4,1.1,-1.6,2.0);
  vec4 seen = 1. - smoothstep(vec4(.26), vec4(1.6), pixel*SEA_K);
  vec4 crest = cos(phase)*seen*vec4(.043,.047,.046,.040)*(.42+.95*gust)*reach;
  tilt = -vec2(dot(crest,SEA_X), dot(crest,SEA_Y));
  // Short chop from the grain of the gravel scan, in two drifting layers.
  float small = (1. - smoothstep(.024,.22,pixel))*max(reach,.55);
  if (small > 0.) {
    vec2 a = textureGrad(surfaceDetail,vec3(p*.163+vec2(-.087,.019)*t,2.),dx*.163,dy*.163).xy;
    vec2 q = vec2(.6*p.x-.8*p.y,.8*p.x+.6*p.y);
    vec2 b = textureGrad(surfaceDetail,vec3(q*.415+vec2(.023,-.142)*t,2.),
      vec2(.6*dx.x-.8*dx.y,.8*dx.x+.6*dx.y)*.415, vec2(.6*dy.x-.8*dy.y,.8*dy.x+.6*dy.y)*.415).xy - .5;
    tilt += ((a-.5) + .61*vec2(.6*b.x+.8*b.y,-.8*b.x+.6*b.y))*small*(.09+.13*gust);
  }
  // Waves below the size of a pixel. One looks mostly at the sides that
  // face the eye, so the sheet mirrors a higher and darker sky.
  float lost = (1. - dot(seen,vec4(.25)))*reach;
  tilt += rake/max(1.,length(rake))*(.72*lost+.28*reach)*(.10+.09*gust);
  rough = .085 + .055*gust*reach + .125*lost;
  return seaBody(silt)*(.86+.28*coarse);
}
`

// ------------------------------------------------------------------- shore --
// Metres and slope gain of the reliefs: sand, stones, litter, bank.
export const RELIEF = { size:[4.2,3,2.4,5], gain:[.62,.34,.55,.62] }

// Colour of the dry sand by place, as albedo. The coast runs from the south to
// the east with a rising sum of its east and north metres.
// The sun of the page is warm, so the stored colour is a little cooler.
const albedo = (hex,k) => [16,8,0].map((b,i) => (((hex>>b&255)/255+.055)/1.055)**2.4*k*[.96,1,1.10][i])
export const SAND = { wreck:albedo(0xa89b8a,.74), north:albedo(0xb8aa96,.70), banks:albedo(0xafa190,.76), oasis:albedo(0xc9bba5,.72) }
const vec = v => `vec3(${v.map(x=>x.toFixed(4))})`
export const placeShader = /* glsl */ `
vec3 shorePlace(vec2 p) {
  float along = p.x+p.y;
  vec3 sand = mix(${vec(SAND.wreck)},${vec(SAND.north)},smoothstep(-480.,-280.,along));
  sand = mix(sand,${vec(SAND.banks)},smoothstep(2520.,2720.,along));
  return mix(${vec(SAND.oasis)},sand,smoothstep(60.,170.,distance(p,vec2(-135.,-1228.))));
}`

export const shoreShader = phone => /* glsl */ `
// Needs noiseShader of shore-reliefs.js before it.
uniform highp sampler2DArray shoreReliefs;

// One of the four reliefs: slope east and north, tone, height. A slow field
// picks the offset, so the tile never repeats; next to a border between two
// offsets the higher of both wins, and stones stay whole.
vec4 shoreRelief(int k, vec2 q, vec2 dx, vec2 dy, float field) {
  float size = 1./vec4(${RELIEF.size.map(x=>x.toFixed(2))})[k], gain = 2./vec4(${RELIEF.gain.map(x=>x.toFixed(3))})[k];
  dx *= size; dy *= size;
  vec2 uv = q*size;
  float l = field*${phone ? '1.' : '5.'}, i = floor(l), f = l-i;
  vec4 a = textureGrad(shoreReliefs,vec3(uv+fract(vec2(.37,.71)*i),float(k)),dx,dy);
${phone ? '' : `  if (f>.76) {
    vec4 b = textureGrad(shoreReliefs,vec3(uv+fract(vec2(.37,.71)*(i+1.)),float(k)),dx,dy);
    a = mix(a,b,smoothstep(-.10,.10,(f-.88)*4.+.8*(b.a-a.a)));
  }
`}  return vec4((a.xy-.502)*gain,a.zw);
}

// Distance to the nearest of the four closest points, one per unit cell, in
// units of its own radius. seam is 0 where two of them touch.
float shoreCell(vec2 a, float size, out float seam) {
  vec2 cell = floor(a-.5);
  float best = 9.;
  seam = 9.;
  for (int i=0;i<4;i++) {
    vec2 c = cell + vec2(float(i&1),float(i>>1));
    vec2 r = groundHash(c+31.);
    vec2 d = a-c-.5-(r-.5)*.62;
    vec2 axis = vec2(cos(r.x*17.),sin(r.x*17.));
    d = vec2(dot(d,axis),dot(d,vec2(-axis.y,axis.x))*(1.15+.5*r.y));
    float l = length(d)/(size*(.62+.76*fract(r.x*7.+r.y*13.)));
    seam = min(seam,max(l,best));
    best = min(best,l);
  }
  seam -= best;
  return best;
}

// Sunlight that the waves gather on the bed: bright where two of the four
// closest points, each on its own small circle, are equally far.
float shoreLight(vec2 a, float t) {
  vec2 cell = floor(a-.5);
  float one = 9., two = 9.;
  for (int i=0;i<4;i++) {
    vec2 c = cell + vec2(float(i&1),float(i>>1));
    vec2 r = groundHash(c+73.);
    vec2 d = a-c-.5-.33*sin(6.283*r+t*(.7+.6*r.yx));
    float l = dot(d,d);
    two = min(two,max(one,l));
    one = min(one,l);
  }
  float seam = sqrt(two)-sqrt(one);
  return .0012/(.0012+seam*seam)+.38*(1.-smoothstep(0.,.50,seam));
}

// Water level that moves up and down the beach, two runs of different length.
// front: how fresh the tongue is. soak: the level that is still wet.
float shoreRun(vec2 p, float coarse, float medium, float t, out float front, out float soak) {
  float turn = 2.1*sin(dot(p,vec2(.061,.043))) + 1.7*sin(dot(p,vec2(-.037,.071))+1.3) + 2.2*coarse;
  vec2 u = fract(vec2(t/7.3+turn*.159, t/11.1+turn*.111+.37));
  vec2 rise = smoothstep(vec2(0.),vec2(.27),u), fall = 1.-smoothstep(vec2(.27),vec2(1.),u);
  vec2 run = rise*fall;
  vec2 wet = mix(max(run,.35*(1.-u/.27)), 1.-.65*smoothstep(vec2(.3),vec2(1.),u), step(vec2(.27),u));
  // The ground has faces of metres, so its height alone would draw straight edges.
  float lobe = -.050 + .030*(coarse-.5) + .030*(medium-.5) + .050*(shoreNoise(p*.67)-.5) + .034*(shoreNoise(p*2.5+9.)-.5);
  front = smoothstep(0.,.10,u.x)*(1.-smoothstep(.27,.66,u.x));
  soak = lobe + dot(wet,vec2(.085,.050)) + .010;
  return lobe + dot(run,vec2(.085,.050));
}

// Grey, blue-black, brown to salmon and white stones on one scale.
vec3 stoneTone(float t) {
  vec3 c = mix(vec3(.034,.038,.046),vec3(.205,.202,.192),smoothstep(.06,.44,t));
  c = mix(c,vec3(.218,.150,.108),smoothstep(.60,.65,t)*(1.-smoothstep(.76,.82,t)));
  return mix(c,vec3(.49,.47,.42),smoothstep(.79,.87,t));
}
// Soil, wet and dry leaves, fresh ones.
vec3 leafTone(float t) {
  vec3 c = mix(vec3(.013,.0095,.0065),vec3(.060,.036,.020),smoothstep(.04,.36,t));
  c = mix(c,vec3(.165,.098,.048),smoothstep(.36,.62,t));
  c = mix(c,vec3(.270,.185,.092),smoothstep(.62,.80,t));
  return mix(c,vec3(.110,.150,.036),smoothstep(.84,.90,t));
}

struct Shore { vec3 albedo; float rough; vec2 tilt; float stone; };
struct Spot { vec2 dx, dy; float pixel, coarse, medium, grain, age, wide; vec2 rake; float fall, slip; };

// Bare banks of silt and sand. Old rivers laid the sand in sets of one to four
// metres; in each the beds lean their own way. Rain cuts furrows where the
// face is nearly upright, below it lies loose sand.
void shoreBank(vec2 q, float h, vec2 dh, vec2 up, float steep, Spot s, float clay, float cavity, inout Shore o) {
  float hard = smoothstep(.70,1.15,steep), wall = smoothstep(1.15,1.65,steep), near = 1.-smoothstep(.022,.15,s.pixel);
  // Seen from the side: metres along the bank and up its face.
  bool east = abs(up.x)>abs(up.y);
  vec2 uv = vec2(east ? q.y : q.x,-1.22*h);
  vec2 ax = vec2(east ? s.dx.y : s.dx.x,-1.22*dh.x), ay = vec2(east ? s.dy.y : s.dy.x,-1.22*dh.y);
  vec4 cut = vec4(0.,0.,.5,.35);
  if (near>0.) {
    cut = shoreRelief(3,uv,ax,ay,s.wide);
    cut.xy *= near;
    cut.zw = mix(vec2(.5,.35),cut.zw,near);
  }
  float dip = h+.030*q.x-.021*q.y+.9*(s.wide-.5)+.10*(s.coarse-.5);
  float level = dip*.42+.75*shoreNoise(vec2(dip*.21,uv.x*.013+3.5)), set = floor(level);
  vec2 r = groundHash(vec2(set,31.)), k = groundHash(vec2(set,77.));
  float lean = step(.30,k.x)*(r.x<.5 ? -1. : 1.)*mix(.18,.46,fract(r.x*2.)), gap = mix(.07,.42,r.y*r.y);
  float line = (h+uv.x*lean+.14*(s.coarse-.5))/gap;
  float seen = 1.-smoothstep(.30,.90,max(abs(dh.x+lean*ax.x),abs(dh.y+lean*ay.x))/gap);
  float low = mix(.5,shoreNoise(vec2(line,set*7.3)),seen), high = mix(.5,shoreNoise(vec2(line+.45,set*7.3)),seen);
  vec3 pale = vec3(.345,.301,.250), tone = mix(vec3(.232,.206,.174),vec3(.352,.310,.262),smoothstep(.15,.80,.55*low+.45*fract(k.y*5.)));
  // Now and then a set of grey silt; four metres of it at the south end of the great cliff.
  float slab = (1.-smoothstep(-168.,-140.,q.y))*(1.-smoothstep(-620.,-580.,q.x))*smoothstep(-.4,.3,2.-abs(h-13.5-3.*(s.wide-.5)));
  tone = mix(tone,vec3(.150,.146,.138)*(.80+.40*low),max(.7*step(.82,fract(r.y*9.)),.9*slab));
  // The beds show where the face is steep; dust and slips veil them.
  float veil = smoothstep(.30,.62,.5*s.wide+.3*s.coarse+.2*shoreNoise(vec2(uv.x*.8,h*.12)));
  tone = mix(tone,pale*(.90+.20*shoreNoise(vec2(uv.x*.9+2.*s.coarse,h*.10))),(1.-hard)*.88+.34*veil*hard);
  // Iron runs out below the tighter beds and dries in long tongues.
  float weep = wall*smoothstep(.60,.86,shoreNoise(vec2(uv.x*.31+4.*s.wide,h*.09))*.62+.38*shoreNoise(vec2(uv.x*1.9,h*.23)));
  tone = mix(tone,tone*vec3(1.02,.76,.50),weep*(.25+.45*low));
  vec3 crumb = textureGrad(gritColor,uv*vec2(.83,.83),s.dx.yx*.83,s.dy.yx*.83).rgb/vec3(.262,.203,.142);
  tone *= mix(vec3(1.),crumb,.42*(1.-smoothstep(.02,.07,s.pixel)))*mix(1.,.62+.76*cut.z,.35+.65*wall);
  tone *= mix(1.,.82,smoothstep(.25,.85,cut.w)*wall);
  // A harder bed stands out as a small ledge with shade below it.
  tone *= 1.-.40*hard*smoothstep(.04,.42,high-low);
  tone *= mix(.70,1.10,smoothstep(.25,.65,cavity));
  vec2 side = east ? vec2(0.,1.) : vec2(1.,0.);
  vec2 tilt = -(cut.x*side*(.28+.55*wall)-cut.y*up*(.45+.35*wall));
  tilt += up*(low-high)*.95*hard;
  float on = smoothstep(mix(.34,.42,near),mix(.60,.52,near),clay+.42*(s.age-.5)+.22*(s.grain-.5)+.30*(cut.z-.5));
  o.albedo = mix(o.albedo,tone,on);
  o.tilt = mix(o.tilt,tilt+.25*o.tilt,on);
  o.rough = mix(o.rough,.92,on);
}

// Leaves, needles, soil and moss, and the strip that shoes keep open in it.
void shoreWood(vec2 q, float h, vec2 dh, vec2 up, float steep, Spot s, float forest, float trail, float cavity, inout Shore o) {
  // On a steep bank the map from above would smear the leaves.
  vec2 q0 = q;
  vec2 ax = s.dx, ay = s.dy, side = vec2(1.,0.), rise = vec2(0.,1.);
  if (steep>1.) {
    bool east = abs(up.x)>abs(up.y);
    q = vec2(east ? q.y : q.x,-1.22*h);
    ax = vec2(east ? ax.y : ax.x,-1.22*dh.x); ay = vec2(east ? ay.y : ay.x,-1.22*dh.y);
    side = east ? vec2(0.,1.) : vec2(1.,0.); rise = -up;
  }
  float near = 1.-smoothstep(.02,.075,s.pixel);
  vec4 leaf = vec4(0.,0.,.27,.5);
  if (near>0.) {
    leaf = shoreRelief(2,q,ax,ay,s.wide);
    leaf = mix(vec4(0.,0.,.27,.5),leaf,near);
  }
  vec3 chips = textureGrad(mulchColor,q*.61,ax*.61,ay*.61).rgb;
  // Many leaves have rotted dark already.
  float shed = .75*smoothstep(.36,.60,.6*s.medium+.4*s.grain);
  vec3 floor_ = leafTone(mix(min(leaf.z,.46),leaf.z,shed))*(.55+.9*leaf.w);
  floor_ = mix(floor_,chips*vec3(.60,.66,.62),.38);
  float moss = smoothstep(.56,.80,.55*s.coarse+.45*s.medium+.16*(s.grain-.5))*(1.-.6*near*smoothstep(.45,.7,leaf.z));
  floor_ = mix(floor_,vec3(.036,.050,.017)*(.6+.9*s.grain),moss*.52);
  floor_ *= mix(.50,1.25,smoothstep(.22,.74,.55*s.grain+.45*s.medium));
  // From afar moss and low plants close over it.
  floor_ *= mix(vec3(1.36,1.40,1.10),vec3(1.09,1.34,.78),smoothstep(.05,.15,s.pixel))*(.62+.5*s.age)*mix(.62,1.12,smoothstep(.2,.7,cavity));
  // Open slopes of the cliff are green with grass and horsetail, not brown.
  float turf = smoothstep(.35,.6,steep)*(1.-smoothstep(-620.,-560.,q0.x))*smoothstep(.012,.05,s.pixel);
  floor_ = mix(floor_,vec3(.066,.080,.034)*(.45+1.1*s.grain)*(.7+.6*s.medium),turf*.80);
  vec2 tilt = -(leaf.x*side+leaf.y*rise)*.8;
  float rough = .90;
  // Trodden: pale grit and dust, darker where it stays damp, leaves blown over
  // it from a ragged edge.
  float way = trail+.50*(s.grain-.5)+.34*(s.medium-.5)-.30*(leaf.w-.5)*near;
  float bare = smoothstep(.43,.64,way);
  if (bare>0.) {
    vec3 grit = textureGrad(gritColor,q*.74,ax*.74,ay*.74).rgb/vec3(.262,.203,.142);
    vec2 fine = textureGrad(surfaceDetail,vec3(q*.74,2.),ax*.74,ay*.74).xy*2.-1.;
    vec3 way_ = mix(vec3(.060,.045,.031),vec3(.158,.124,.090),smoothstep(.25,.8,.6*s.age+.4*s.grain))*mix(vec3(1.),grit,.75);
    float blown = near*smoothstep(.66,.74,leaf.w+.12*(1.-smoothstep(.6,1.,way)))*step(.3,leaf.z);
    floor_ = mix(floor_,mix(way_,floor_,blown*.9),bare);
    tilt = mix(tilt,mix(fine*.55,tilt,blown),bare);
    rough = .91;
  }
  // Up close the edge is made of single leaves.
  float on = smoothstep(mix(.36,.455,near),mix(.60,.505,near),forest+.34*(s.age-.5)+.26*(s.grain-.5)+.42*(leaf.w-.5)*near);
  o.albedo = mix(o.albedo,floor_,on);
  o.tilt = mix(o.tilt,tilt,on);
  o.rough = mix(o.rough,rough,on);
  o.stone *= 1.-on;
}

// Dry or drowned bed of the beach at map position q and height h.
// zones: cobble, clay, litter. up: direction of the rising beach.
Shore shoreBed(vec2 q, float h, vec2 dh, vec3 zones, float forest, float trail, float cavity, vec3 place, vec2 up, float steep, Spot s) {
  mat2 turn = mat2(.6,.8,-.8,.6);
  vec2 uv = turn*q*.57;
  // The mip levels flatten a relief by themselves; these only save the reads
  // where nothing is left of it.
  float fine = 1.-smoothstep(.008,.040,s.pixel), feet = 1.-smoothstep(.25,3.,s.pixel), near = 1.-smoothstep(.15,1.2,s.pixel);
  vec3 scan = textureGrad(gritColor,uv,turn*s.dx*.57,turn*s.dy*.57).rgb/vec3(.262,.203,.142);
  vec2 grit = transpose(turn)*(textureGrad(surfaceDetail,vec3(uv,2.),turn*s.dx*.57,turn*s.dy*.57).xy*2.-1.);
  float speck = scan.g-1.;
  Shore o;
  o.stone = 0.;
  o.rough = .93;
  o.tilt = grit*.34;

  // Streaks of dark mineral grains left along the contours, larger paler and
  // browner fields, and lines of former runs.
  float streak = shoreNoise(vec2(h*10.5+1.4*s.coarse,dot(q,vec2(.16,-.11))+3.*s.coarse));
  vec3 sand = place*(.80+.26*s.age+.16*s.wide);
  sand *= mix(vec3(1.),vec3(.66,.68,.73),smoothstep(.52,.86,streak)*(.30+.60*s.medium)*(1.-smoothstep(1.1,2.2,h)));
  sand = mix(sand,sand*vec3(1.08,1.01,.91),smoothstep(.45,.8,s.coarse));
  sand *= mix(vec3(1.),scan,.16+.26*fine);

  // Feet. Loose sand above the tide is pocked all over; on firm damp sand a
  // few lines of prints cross; the last tide has smoothed the rest.
  float loose = smoothstep(.95,1.55,h+.35*(s.coarse-.5))*(1.-.55*smoothstep(.15,.6,zones.x));
  float crowd = smoothstep(.40,.66,shoreNoise(q*.107+17.));
  float trod = max(loose*(.55+.45*crowd),smoothstep(.10,.45,h)*crowd*.42)*(1.-smoothstep(.5,.9,forest))*(1.-.9*smoothstep(.34,.66,steep));
  // Wheels of the beach tractor on the wide sand of Spanish Banks: pairs of
  // tracks with cross bars in long curves along the beach.
  if (q.x>1930. && q.x<2480. && trod>.05) {
    const vec2 along = vec2(.988,-.154), across = vec2(.154,.988);
    float a = dot(q,along), b = dot(q,across), rut = 0.;
    float wa = max(abs(dot(s.dx,along)),abs(dot(s.dy,along))), wb = max(abs(dot(s.dx,across)),abs(dot(s.dy,across)));
    vec4 lane = b-vec4(1521.,1531.,1542.,1556.)-6.*sin(a*.021+vec4(0.,2.1,4.2,6.3))-2.2*sin(a*.053+vec4(0.,4.,8.,12.));
    vec4 on = (1.-smoothstep(.18-.5*wb,.25+.5*wb,abs(abs(lane)-.9)))*vec4(.75,1.,.65,.85);
    rut = max(max(on.x,on.y),max(on.z,on.w))/(1.+1.6*wb)*smoothstep(1930.,1965.,q.x)*(1.-smoothstep(2420.,2480.,q.x))*smoothstep(.05,.3,trod);
    float turn_ = 6.283*fract(a/.12), bar = 1.-smoothstep(.6,2.2,52.36*wa);
    sand *= 1.-rut*(.19+.10*bar*sin(turn_));
    o.tilt += along*cos(turn_)*bar*rut*.22;
    trod *= 1.-.80*rut;
  }
  // Trodden sand is uneven at every size: the same relief four and nineteen
  // times as large carries on where a single step is less than a pixel.
  float cone = smoothstep(.32,.52,steep)*smoothstep(1.7,2.8,h)*(1.-smoothstep(.2,.5,forest));
  float uneven = max(trod,(1.-smoothstep(.5,.9,forest))*max(.30*(1.-smoothstep(.34,.66,steep)),.60*cone));
  if (s.pixel>.012 && uneven>0.) {
    float open_ = smoothstep(.012,.06,s.pixel)*uneven;
    vec4 heap = shoreRelief(0,turn*q*.241,turn*s.dx*.241,turn*s.dy*.241,s.coarse);
    o.tilt -= transpose(turn)*heap.xy*open_*.36;
    sand *= 1.+clamp((heap.z-.5)*1.3,-.24,.13)*open_;
    float field = textureGrad(shoreReliefs,vec3(q*.0127+.4,0.),s.dx*.0127,s.dy*.0127).z;
    sand *= 1.+clamp((field-.5)*.9,-.13,.10)*open_;
    // Of a rough surface one sees mostly the sides that face the eye.
    o.tilt += s.rake*smoothstep(.05,.6,s.pixel)*uneven*.13;
  }
  // Loose sand that has come down a cliff is dry, pale and grey. What still is
  // damp from the wall lies in tongues with ragged edges, clods on top of it.
  if (cone>0.) {
    sand = mix(sand,vec3(dot(sand,vec3(.3,.5,.2)))*vec3(1.07,1.,.90),.50*cone);
    float lobe = .62*shoreNoise(q*.23+vec2(h*.11,3.))+.38*shoreNoise(q*.9+h*.2);
    float clod = .6*shoreNoise(q*2.9+h*.7)+.4*shoreNoise(q*8.3+h*1.9);
    float lump = smoothstep(.60,.73,clod)*(1.-smoothstep(.12,.5,s.pixel))*cone;
    sand *= mix(vec3(1.),vec3(.81,.79,.75),cone*smoothstep(.46,.66,lobe)*.70)*(1.-.13*lump);
    o.tilt += up*lump*.24;
  }
  // Runnels here and there along the fall line. Their coordinate stays the same
  // down a slope, on a cone too; where the slope bends too much they would close to rings.
  float slide = cone*(1.-smoothstep(.30,1.1,s.slip));
  if (slide>0.) {
    bool east = abs(up.x)>abs(up.y);
    float c = s.fall, wc = 1.-smoothstep(.10,.45,s.pixel), broad_ = shoreNoise(vec2(c*.62,h*.19));
    float run = shoreNoise(vec2(c*1.7+1.6*shoreNoise(vec2(h*.7,c*.3)),h*.46+3.*broad_)), thread = mix(.5,shoreNoise(vec2(c*6.1+run,h*1.7)),wc);
    float open_ = slide*(.25+.75*smoothstep(.40,.66,shoreNoise(vec2(c*.41+7.,h*.31))));
    sand *= mix(1.,.86+.16*broad_+.10*run+.05*thread,open_);
    o.tilt += (east ? vec2(0.,1.) : vec2(1.,0.))*((run-.5)*.24+(thread-.5)*.12*wc)*open_;
  }
  if (feet>0. && trod>0.) {
    vec4 foot = shoreRelief(0,q,s.dx,s.dy,s.wide);
    o.tilt -= foot.xy*trod*feet*1.05;
    sand *= 1.+clamp((foot.z-.5)*1.5,-.42,.16)*trod*feet;
    // Crumbs of bark, chips and sticks: more of them where the sea sorts them.
    float gate = 1.02-.62*zones.z*(.35+.65*s.age)*smoothstep(.9,1.5,h);
    float chip = smoothstep(gate-.05,gate+.05,foot.w)*feet;
    vec3 bark = fract(foot.w*19.)<.62 ? vec3(.052,.036,.024) : vec3(.25,.215,.165);
    sand = mix(sand,bark*(.8+.4*s.grain),chip*.92);
    o.tilt = mix(o.tilt,o.tilt*.6,chip);
  }
  // Ripples along the beach: low and under water, in patches.
  float ripple = (1.-smoothstep(.03,.25,s.pixel))*(1.-.8*zones.x)*(1.-smoothstep(.15,.75,h+.5*(s.medium-.5)))
               * smoothstep(.34,.62,s.medium*.55+s.coarse*.45)*(1.-.7*trod);
  if (ripple>0.) {
    // The crests wander, fork and fade.
    float bend = shoreNoise(q*2.3+9.);
    ripple *= .30+1.1*bend;
    const vec4 rx = vec4(1.,.7071,0.,-.7071), ry = vec4(0.,.7071,1.,.7071);
    vec4 w = abs(up.x*rx+up.y*ry); w *= w; w *= w; w *= w;
    vec4 ph = (q.x*rx+q.y*ry)*78. + 6.5*s.medium + 7.5*bend + 1.1*s.grain + vec4(0.,1.7,3.1,4.4);
    vec4 m = w/dot(w,vec4(1.));
    // Each train of ripples lasts as long as its own crests can be told apart.
    m *= 1.-smoothstep(vec4(1.),vec4(2.8),78.*max(abs(s.dx.x*rx+s.dx.y*ry),abs(s.dy.x*rx+s.dy.y*ry)));
    vec4 c = sin(ph)*m;
    o.tilt += vec2(dot(c,rx),dot(c,ry))*.30*ripple;
    sand *= 1.+.13*ripple*dot(cos(ph),m);
  }
  o.albedo = sand;

  // Stones: single ones that look out of the sand, a pavement where the weight
  // is high. The height in the relief decides which show first.
  // The sea sorts them along the beach: gravel here, cobbles there, most of the
  // time big ones that lie in small ones, and bare places.
  float sort = shoreNoise(vec2(h*1.9+1.1*s.coarse,q.x*.031+q.y*.047+4.))*.72+.28*shoreNoise(q*.17+31.);
  float large = smoothstep(.34,.66,sort+.22*(s.grain-.5));
  float open_ = smoothstep(.32,.56,.55*shoreNoise(q*.071+53.)+.45*streak);
  // From .9 on the shingle is closed from the logs to the water.
  float closed = smoothstep(.76,.92,zones.x);
  open_ = mix(open_,1.,closed);
  float cobble = zones.x*(.26+.56*open_)+(.44*(s.age-.5)+.30*(s.medium-.5)+.20*(s.grain-.5))*(1.-.45*closed);
  float share = min(cobble,.50+.24*cobble)*(1.-smoothstep(.3,.6,forest))*(1.-.85*slide);
  // Loose pebbles, bits of shell and small wood, one to a cell of 11 cm.
  float gravel = clamp(zones.x*1.2+smoothstep(.60,.86,s.age+.18*(streak-.5))*.50,0.,1.)*(1.-smoothstep(.2,.5,zones.y))*(1.-smoothstep(.2,.5,forest))*(1.-.70*slide);
  if (s.pixel<.028) {
    vec2 a = q/.113, cell = floor(a), r = groundHash(cell+7.), k = groundHash(cell+91.);
    if (r.x<(.020+.60*gravel)*smoothstep(.40,.62,s.grain*.4+s.medium*.6+.35*gravel)) {
      float R = mix(.08,.30,k.x*k.x);
      vec2 axis = vec2(cos(k.y*6.283),sin(k.y*6.283));
      vec2 l = (fract(a)-.5-(vec2(r.y,fract(r.x*37.))-.5)*(1.-2.2*R))/R;
      l = vec2(dot(l,axis),dot(l,vec2(-axis.y,axis.x))*1.45);
      float e = length(l), soft = clamp(s.pixel/(.113*R),.08,.9);
      float on = (1.-smoothstep(1.-soft,1.+soft,e))*(1.-smoothstep(.018,.028,s.pixel));
      o.albedo *= 1.-.42*(1.-smoothstep(1.,1.7,e))*(1.-on);
      o.albedo = mix(o.albedo,stoneTone(fract(k.y*7.3))*(.82+.36*r.y+.25*speck),on);
      o.tilt = mix(o.tilt,(l.x*axis+l.y*vec2(-axis.y,axis.x))*.62+grit*.12,on);
      o.rough = mix(o.rough,.72,on);
      o.stone = on;
    }
  }
  if (share>.04) {
    // The height channel holds the rank of a point: above 1-w lies a share w.
    float cover = min(1.5*share*share,.84)*(.30+.70*smoothstep(.03,.30,zones.x));
    vec4 r = vec4(0.,0.,.40,.45);
    float on = cover;
    if (near>0.) {
${phone ? `      r = shoreRelief(1,q*2.,s.dx*2.,s.dy*2.,s.wide);
      float gate = 1.02-1.02*cover, soft = .035+1.6*s.pixel, stone = smoothstep(gate-soft,gate+soft,r.w);
      float foot = smoothstep(gate-.16,gate,r.w)*(1.-stone);` : `      r = shoreRelief(1,q*2.9,s.dx*2.9,s.dy*2.9,s.wide);
      float gate = 1.02-1.02*cover*(1.-.40*large), soft = .035+2.3*s.pixel, stone = smoothstep(gate-soft,gate+soft,r.w);
      float foot = smoothstep(gate-.16,gate,r.w)*(1.-stone);
      if (large>.02) {
        // The big ones, on a map turned against the first.
        vec4 c = shoreRelief(1,turn*q*1.13,turn*s.dx*1.13,turn*s.dy*1.13,s.coarse);
        gate = 1.03-.86*cover*large; soft = .03+.9*s.pixel;
        float over = smoothstep(gate-soft,gate+soft,c.w);
        c.xy = transpose(turn)*c.xy;
        r.w *= 1.-.55*smoothstep(gate-.20,gate,c.w)*(1.-over);
        r = mix(r,c,over);
        foot = max(foot,smoothstep(gate-.20,gate,c.w)*(1.-over));
        stone = max(stone,over);
      }`}
      on = mix(on,stone,near);
      // Grit instead of plain sand between them, shade and damp round each foot.
      o.albedo = mix(o.albedo,stoneTone(.55*r.z)*(.70+.5*s.grain),near*(1.-on)*smoothstep(.16,.52,share)*.72);
      o.albedo *= 1.-.38*near*foot*(1.-on);
      r = mix(vec4(0.,0.,.40,.45),r,near);
    }
    vec3 rock = mix(vec3(.150,.146,.137),stoneTone(r.z),near)*(.74+.44*s.age+.12*s.wide+.30*speck);
    rock *= mix(1.,.40+.68*smoothstep(.05,.75,r.w),near);
    // Salt and dust above the tide.
    rock = mix(rock,rock*.58+vec3(.098,.092,.080),smoothstep(.8,1.9,h)*.90);
    // Barnacles near the middle of the tide, brown weed and slime below.
    float barnacle = smoothstep(.60,.80,s.grain+.35*speck)*smoothstep(-.15,.25,h)*(1.-smoothstep(.75,1.15,h))*smoothstep(.35,.6,r.w);
    rock = mix(rock,vec3(.36,.35,.31),.55*barnacle);
    float slime = 1.-smoothstep(-.25,.60,h+.7*(s.medium-.5));
    rock = mix(rock,mix(vec3(.056,.056,.030),vec3(.110,.150,.036),smoothstep(.58,.84,s.age)*smoothstep(-.4,.1,h)),slime*(.22+.62*s.medium));
    o.albedo = mix(o.albedo,rock,on);
    o.tilt = mix(o.tilt,-r.xy*.95+grit*.10,on);
    o.rough = mix(o.rough,.78,on);
    o.stone = max(o.stone,on);
  }

  if (steep>.75 && zones.y+forest>.02) {
    vec2 face = vec2(abs(up.x)>abs(up.y) ? q.y : q.x,-1.22*h);
    float wall = smoothstep(.75,1.25,steep);
    s.medium = mix(s.medium,shoreNoise(face*1.153+5.),wall);
    s.grain = mix(s.grain,mix(.5,shoreNoise(face*9.481),1.-smoothstep(.035,.22,s.pixel)),wall);
    s.age = .60*s.coarse+.40*s.medium;
  }
  if (zones.y>.02) shoreBank(q,h,dh,up,steep,s,zones.y,cavity,o);
  if (forest>.02) shoreWood(q,h,dh,up,steep,s,max(forest,trail*.9),trail,cavity,o);
  return o;
}

// Weed, bark and twigs that the tide has left. Returns the cover.
float shoreWrack(vec2 q, float h, Spot s, float litter, out vec3 albedo, out vec2 tilt) {
  float swing = .11*sin(dot(q,vec2(.043,.029)))+.20*(s.coarse-.5)+.09*(s.medium-.5);
  // The last high tide, the last spring tide, and faint lines of the ebb.
  float last = 1.-smoothstep(.0,.075+.07*s.coarse,abs(h-${TIDE.wrack}-swing-.03*(s.grain-.5)));
  float storm = 1.-smoothstep(.0,.15,abs(h-${TIDE.storm}-1.3*swing));
  float ebb = (h-.22)*6.5+.55*s.coarse+.42*s.medium+.10*s.grain, line = abs(fract(ebb)-.5);
  float thin = (1.-smoothstep(.01,.10,line))*smoothstep(.2,.35,h)*(1.-smoothstep(1.05,1.3,h))
             * step(.35,fract(floor(ebb)*.618))*(1.-smoothstep(.015,.09,s.pixel));
  float amount = max(max(last*(.40+.62*s.age),storm*(.10+.75*s.age)),thin*(.12+.50*s.age))*litter;
  albedo = vec3(.05); tilt = vec2(0.);
  if (amount<=.02) return 0.;
  // Single scraps where there is little, a loose mat where there is much.
  vec2 uv = q*1.07;
  vec3 chips = textureGrad(mulchColor,uv,s.dx*1.07,s.dy*1.07).rgb;
  vec3 fibre = textureGrad(mulchDetail,uv,s.dx*1.07,s.dy*1.07).rgb;
  float blur = smoothstep(.02,.10,s.pixel);
  float scrap = mix(smoothstep(.045,.225,chips.r),.5,blur);
  float field = scrap*.52+s.grain*.30+s.medium*.18, gate = 1.02-.80*amount;
  float weed = smoothstep(gate-.05,gate+.09,field)*.92;
  float dry = smoothstep(${TIDE.wrack-.1},${TIDE.storm},h);
  albedo = mix(chips*vec3(.34,.44,.40)+vec3(.006,.007,.003),chips*vec3(.80,1.00,1.25),dry*smoothstep(.35,.75,s.grain));
  tilt = (fibre.xy*2.-1.)*.95;
  return weed;
}

// in:  p east/north metres, h height of the bed over the sea, dh its screen
//      derivatives, slope of the bed (gradient of h), zones = cobble, clay,
//      litter, view = eye minus point (east, north, up), t seconds
// out: albedo, roughness, tilt of the normal (east, north), foam cover,
//      water = 1 where the pixel shows the water sheet
void shoreFinish(vec2 p, float h, vec2 dh, vec2 slope, vec3 zones, float forest, float trail, float cavity, vec3 place,
                 vec3 view, vec2 dx, vec2 dy, float pixel, float coarse, float medium, float grain, float age, float t,
                 out vec3 albedo, out float rough, out vec2 tilt, out float foam, out float water) {
  // A negative trail marks the water of the creek: no tide and no waves there.
  float steep = length(slope), brook = max(-trail,0.), dark = 1.-smoothstep(.05,.15,seaHaze.g);
  trail = max(trail,0.);
  vec2 up = steep>1e-5 ? slope/steep : vec2(0.,1.);
  float front, soak;
  float level = shoreRun(p,coarse,medium,t,front,soak)*(1.-brook);
  front *= 1.-brook;
  float depth = level-h, blur = max(.0012,.75*pixel*steep);
  water = smoothstep(-blur,blur,depth);
  depth = max(depth,0.);
  foam = 0.;
  Spot s = Spot(dx,dy,pixel,coarse,medium,grain,age,shoreNoise(p*.043+vec2(11.3,4.7)),normalize(view.xy+1e-4),0.,0.);
  // A coordinate that stays the same down a slope or a cone, and how much it
  // still changes on a metre of the way down.
  vec2 fall = p-up*(h-5.)/max(steep,.5);
  s.fall = abs(up.x)>abs(up.y) ? fall.y : fall.x;
  vec2 dc = vec2(dFdx(s.fall),dFdy(s.fall));
  float area = dx.x*dy.y-dx.y*dy.x;
  s.slip = abs(dot(vec2(dc.x*dy.y-dc.y*dx.y,dc.y*dx.x-dc.x*dy.x),up))/max(abs(area),1e-9);

  // Refraction at the sheet: the bed is seen further on, below the surface.
  vec3 eye = normalize(view);
  float down = sqrt(1.-(1.-eye.z*eye.z)/1.77);
  vec2 bent = eye.xy*(depth/(1.33*down));
  float reach = smoothstep(.04,1.3,depth);
  // Every wave stirs up the mud of the river. Close to the sand the water is
  // milky and one does not see the bed at half a metre.
  float clear_ = seaSilt(p), stir = (1.-smoothstep(.10,1.25,depth))*mix(.60,1.,smoothstep(.16,.42,clear_))*(1.-brook);
  float silt = mix(clear_,1.,(1.-smoothstep(.2,2.8,depth))*mix(.6,1.,smoothstep(.16,.42,clear_)));
  vec3 loss = seaLoss(silt)*(1.+2.*brook)+vec3(2.5,2.3,3.0)*stir, body = vec3(0.);
  vec2 waves = vec2(0.);
  float gloss = .1;
  if (water>0.) {
    vec2 rake = view.xy/max(view.z,.05);
    body = seaSurface(p,dx,dy,pixel,coarse,medium,silt,t,rake,reach,waves,gloss);
    body = mix(body,vec3(.150,.158,.108)*(.86+.28*coarse),stir*.92);
    // Wavelets run up the beach. Their phase follows the travel time over
    // the bed, so the crests bend to the depth contours by themselves.
    float mean = max(-h,0.)+.02, root = sqrt(mean);
    float phase = 27.*root+2.9*t+1.7*coarse+1.3*medium+.9*sin(dot(p,vec2(.31,-.23)));
    float number = 13.5*steep/root;
    float shoal = smoothstep(.0,.09,mean)*(1.-smoothstep(.45,1.4,mean))*(1.-smoothstep(.3,1.6,pixel*number));
    // Where the bed is level its slope has no direction.
    shoal *= smoothstep(.006,.05,steep)*(1.-brook);
    waves -= up*(sin(phase)+.6*sin(2.*phase))*shoal*(.02+.17*age*age);
    // The last wavelets break in places.
    float crest = .5+.5*cos(phase-.5);
    crest *= crest*crest; crest *= crest;
    foam = crest*smoothstep(.03,.07,mean)*(1.-smoothstep(.13,.30,mean))*smoothstep(.42,.70,age)*(1.-smoothstep(.10,.5,pixel));
    // Breakers: three or four lines behind each other, steep in front and
    // fraying out behind, each torn in its own places.
    float roll = 6.5*root+.17*t+.35*coarse+1.6*shoreNoise(p*.043+vec2(3.7,8.1))+.34*shoreNoise(p*.31+2.)+.03*grain, row = floor(roll), back_ = roll-row;
    float torn = smoothstep(.34,.62,.72*shoreNoise(p*.085+row*vec2(3.7,1.9))+.28*shoreNoise(p*.41+row*vec2(1.3,5.1)));
    float broke = smoothstep(0.,.05,back_)*exp(-5.5*back_)*torn*smoothstep(.03,.10,mean)*(1.-smoothstep(.34,.62,mean));
    foam = max(foam,1.25*broke);
    waves -= up*(1.-smoothstep(.0,.14,abs(back_-.03)))*torn*.16*smoothstep(.04,.12,mean)*(1.-smoothstep(.4,.7,mean))*smoothstep(.004,.03,steep)*(1.-brook);
    foam *= 1.-brook;
    if (brook>0.) {
      // Dark clear water that slides over stones towards the sea.
      const vec2 flow = vec2(.42,.907);
      float a = dot(p,flow), c = dot(p,vec2(-flow.y,flow.x));
      body = mix(body,vec3(.040,.047,.040),brook);
      float curl = .56*shoreNoise(vec2(a*4.1-t*1.9,c*9.+3.))+.44*shoreNoise(vec2(a*5.-c*7.3-t*2.6,c*7.9+a*3.1)), fine_ = 1.-smoothstep(.006,.03,pixel);
      waves = mix(waves,vec2(-flow.y,flow.x)*((shoreNoise(vec2(a*1.7-t*.55,c*7.))-.5)*.46+(shoreNoise(vec2(a*13.-t*3.6,c*23.))-.5)*.34*fine_)+flow*(curl-.5)*.42,brook);
      waves *= 1.-.78*brook*smoothstep(.003,.030,pixel);
      // White water stands where the bed is rough, and flickers.
      foam = max(foam,brook*.62*smoothstep(.60,.80,shoreNoise(vec2(a*.8+9.,c*2.3)))*smoothstep(.46,.72,.55*curl+.45*shoreNoise(vec2(a*21.-t*5.2,c*17.))));
      // The edge runs out between the pebbles.
      water *= mix(1.,smoothstep(.004,.050,depth+.055*(grain-.5)+.030*(medium-.5)),brook);
    }
  }

  vec3 bed = body;
  float bedRough = .9;
  vec2 bedTilt = vec2(0.);
  vec3 through = exp(-loss*depth*(.5+.5/down));
  if (depth<=0. || through.g>.015) {
    vec2 q = p-bent+waves*depth*.45;
    Shore o = shoreBed(q,h,dh,zones,forest,trail,cavity,place,up,steep,s);
    float stone = o.stone;
    bed = o.albedo; bedRough = o.rough; bedTilt = o.tilt;
    vec3 litter; vec2 lie;
    float cover = h>.15 && h<2.6 ? shoreWrack(q,h,s,zones.z,litter,lie) : 0.;
    // Steep little faces see less of the sky.
    bed /= 1.+.20*dot(bedTilt,bedTilt);
    bed = mix(bed,litter,cover);
    bedTilt = mix(bedTilt,lie,cover);
    bedRough = mix(bedRough,.90,cover);

    // Wet from below. A mirror film right after a run, dark and glossy sand
    // above it, then damp and matt, then dry. Stones dry sooner. Water stays
    // in the shallow hollows of a flat beach.
    float edge = h+.26*(age-.5)+.04*(grain-.5);
    float film = 1.-smoothstep(soak-.012,soak+.030,h);
    float pool = (1.-smoothstep(.25,.60,h))*(1.-smoothstep(.10,.30,steep))*(1.-.8*smoothstep(.2,.6,zones.x))*smoothstep(.62,.70,1.-.62*coarse-.38*medium+.05*(grain-.5));
    film = max(film,pool*(1.-.8*stone));
    float sat = 1.-smoothstep(${(TIDE.soaked*.35).toFixed(3)},${(TIDE.soaked*2.2).toFixed(3)},edge);
    float damp = 1.-smoothstep(${(TIDE.damp*.42).toFixed(3)},${(TIDE.damp*1.18).toFixed(3)},edge+.12*stone);
    // The banks of the creek are wet from its water.
    float seep = trail*(1.-step(.02,forest));
    // It lies between pebbles and in the tracks of the water, never as one mirror.
    float gleam = sat*(1.-.75*min(seep*2.,1.));
    damp = max(damp,seep); sat = max(sat,smoothstep(.55,.95,seep));
    bed *= mix(vec3(1.),vec3(.565,.57,.54),damp);
    bed *= mix(vec3(1.),vec3(.67,.70,.67),max(sat,pool));
    bedRough = mix(bedRough,bedRough*.80,damp);
    bedRough = mix(bedRough,.36+.12*stone,gleam);
    bedRough = mix(bedRough,.20+.10*stone,film);
    bedTilt *= 1.-.35*sat*(1.-stone)-.62*film*(1.-.7*stone);
    // Green-brown film on the drowned bed, moving light from the waves.
    float sunk = smoothstep(.02,.5,depth);
    bed *= mix(vec3(1.),vec3(.74,.80,.66),sunk);
    // The sheet hides the normal of the bed, so paint its light: day, south-west.
    bed *= 1.+.55*smoothstep(0.,.05,depth)*clamp(dot(bedTilt,vec2(-.6,-.8)),-1.,1.);
${phone ? '' : `    float clear = sunk*(1.-smoothstep(.010,.050,pixel));
    if (clear>0.) {
      vec2 c = q*3.1+1.6*waves;
      c += .62*vec2(sin(c.y*1.31+.5*t+4.*medium),sin(c.x*1.13-.4*t+5.*coarse));
      c += .24*vec2(sin(c.y*3.7-.8*t),sin(c.x*3.3+.7*t));
      float net = shoreLight(c,t)*smoothstep(.15,.75,grain);
      bed *= 1.+(net*.70-.12)*(1.05-silt)*clear*(1.-smoothstep(.8,2.4,depth));
    }
`}  }

  // Froth: a bright line on a fresh tongue, then a net of bubbles that
  // thins out on the wet sand behind it.
  float lace = 1.-smoothstep(.035,.10,pixel);
  float strip = (1.-smoothstep(.004,.024+blur,depth))*water*front*smoothstep(.36,.60,age+.35*(grain-.5));
  float wake = water*(1.-smoothstep(.02,.085,depth))*(.25+.75*front)
             + (1.-water)*(1.-smoothstep(.0,.05,h-level))*step(h,soak)*.5;
  float net = .35;
  if (lace>0. && foam+wake>.01) {
    float seam;
    float d = shoreCell(p/.045+3.6*vec2(medium,coarse)+.6*vec2(grain,-grain)+up*level*14.,.62,seam);
    // The threads are made of bubbles and break into them as they age.
    float close_ = 1.-smoothstep(.004,.014,pixel), other;
    float bead = close_>0. ? mix(.55,1.-smoothstep(.35,.95,shoreCell(p/.011+vec2(coarse,medium)*5.,.8,other)),close_) : .55;
    net = mix(net,max(smoothstep(.70,1.06,d)*(.30+.70*bead),.30*(1.-smoothstep(.01,.10,seam))*bead)*smoothstep(.38,.86,.7*grain+.3*age+.20*front)*.72,lace);
  }
  strip *= mix(.55,.30+.70*smoothstep(.20,.60,net+.3*(grain-.3)),lace);
  foam = clamp(max(strip,max(foam*(.35+.9*net),wake*net*smoothstep(.46,.82,age+.3*(medium-.5))*.55)),0.,1.);

  albedo = mix(bed,mix(body,bed,through),water);
  // Skin of the water over a few millimetres is as rough as the bed.
  float skin = smoothstep(.0,.02,depth);
  rough = mix(bedRough,mix(.09,gloss,reach),water*(.35+.65*skin));
  tilt = mix(bedTilt,mix(bedTilt*.25,waves,skin),water);
  // At night the sand is grey, not green, and the crests hardly shine.
  albedo = mix(albedo,vec3(.72,.70,.64),foam*(.92-.28*dark));
  albedo *= mix(vec3(1.),vec3(1.,.955,1.03),dark);
  rough = mix(rough,.62,foam);
}
`
