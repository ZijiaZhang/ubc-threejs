// Gardens and streets of the homes in classic WebGL: lawns between green and
// dry, clover, daisies, fallen leaves, and what lies on the streets, from old
// asphalt with sealed cracks to curbs, slabs and brick drives.
// gpu-outer-paving.js holds the same for node materials.
//
// state: sky seen past the new houses, green (or age of asphalt), litter,
// wear of a lawn (or moss on stone). way: metres along and across.

// pitch along and across, half joint, bond, base colour, variation of a stone
export const LOOKS={
  31:[[2.4,9],.0042,0,[.300,.274,.226],.15],
  32:[[1.5,9],.0048,0,[.312,.281,.232],.11],
  34:[[.206,.104],.0027,.5,[.33,.255,.20],.20],
  35:[[3.1,3.4],.0065,0,[.33,.285,.225],.06],
  36:[[.66,.47],.0095,.38,[.185,.197,.200],.24],
  38:[[2.9,2.6],.0055,0,[.345,.330,.298],.07],
}
// Street asphalt in sunlight is neutral grey; the big roads in the woods are a little warmer. TARRY moves
// the map of sealed streets so that Kings Road is one of them and Knox Road is not.
export const ROAD_TINT=[3.15,3.20,3.24], BIG_TINT=[3.30,3.20,2.98], TARRY=[14.7,151]
const v=a=>`vec${a.length}(${a.map(x=>x.toFixed(4)).join(',')})`

// One fallen leaf per cell, by chance. Far away only its share of the ground.
export const leafShader=/* glsl */ `
float fallen(vec2 p, float size, float chance, float pixel, out float tone) {
  vec2 cell = floor(p/size), h = groundHash(cell+19.), r = groundHash(cell+71.);
  float a = 6.283*r.x, l = size*(.24+.17*r.y);
  vec2 d = (fract(p/size)-.5-(h-.5)*.42)*size;
  d = vec2(cos(a)*d.x+sin(a)*d.y, cos(a)*d.y-sin(a)*d.x);
  float y = clamp(d.x/l,-1.,1.), aa = max(pixel*.7,.0012);
  float body = 1.-smoothstep(-aa,aa,abs(d.y+.12*l*y*y)-l*.44*(1.-y*y)*(1.-.25*y));
  tone = fract(17.31*h.x+5.17*r.y);
  float there = step(fract(29.7*h.y+7.3*r.x),chance)*body*step(abs(d.x),l);
  return mix(there,chance*.13,smoothstep(.012,.04,pixel));
}
vec3 leafColour(float t) {
  return t<.45 ? mix(vec3(.105,.058,.024),vec3(.20,.118,.045),t/.45) :
    t<.8 ? mix(vec3(.27,.165,.065),vec3(.36,.235,.06),(t-.45)/.35) : mix(vec3(.19,.075,.028),vec3(.17,.19,.05),(t-.8)/.2);
}
`

export const gardenShader=/* glsl */ `
// Under the woods the chips of the campus beds turn into brown soil, needles, leaves and some moss.
vec3 woodFloor(vec3 albedo, vec4 state, vec2 p, float coarse, float medium, float grain, float pixel) {
  float on = smoothstep(.76,.92,min(state.z,state.w)), t, u;
  if (on <= 0.) return albedo;
  float chips = dot(albedo,vec3(.3,.5,.2))/.10;
  vec3 floor_ = mix(vec3(.100,.066,.040),vec3(.062,.043,.028),smoothstep(.35,.65,medium))*(.45+.45*chips+.35*grain);
  floor_ = mix(floor_,vec3(.045,.070,.020)*(.6+.8*grain),.8*smoothstep(.60,.80,coarse+.45*(medium-.5)+.25*(grain-.5)));
  float many = .10+.42*smoothstep(.35,.65,medium);
  float a = fallen(p,.115,many,pixel,t), b = fallen(p*mat2(.8,.6,-.6,.8)+3.7,.083,many,pixel,u);
  floor_ = mix(floor_,leafColour(.62*t)*(.55+.4*grain),a*.8);
  floor_ = mix(floor_,leafColour(.62*u)*(.55+.4*grain),b*.8);
  return mix(albedo,floor_,on);
}
// A trail under the trees is trodden earth, needles and leaves where nobody walks.
vec3 woodPath(vec3 albedo, vec4 state, vec2 p, float coarse, float medium, float grain, float pixel, inout float rough) {
  float on = smoothstep(.62,.86,min(state.z,state.w));
  if (on <= 0.) return albedo;
  vec3 trod = vec3(.150,.106,.068)*(.35+3.1*dot(albedo,vec3(.3,.5,.2)))*(.75+.4*grain);
  float off = smoothstep(.46,.70,.6*groundNoise(p*.8)+.4*groundNoise(p*3.1));
  rough = mix(rough,.95,on);
  return mix(albedo,mix(trod,woodFloor(trod,vec4(1.),p,coarse,medium,grain,pixel),.14+.8*off),on);
}
vec3 paleRoad(vec3 albedo, vec4 state, float medium, float coarse, inout float rough) {
  float old = .88*smoothstep(.14,.40,state.y)*(1.-smoothstep(.012,.05,state.z)), worn = mix(.072,dot(albedo,vec3(.3,.5,.2)),.62);
  rough = mix(rough,max(rough,.94),old);
  return mix(albedo,vec3(worn)*${v(BIG_TINT)}*(.90+.11*medium+.09*coarse)-.004,old);
}
void gardenLawn(vec3 blades, vec4 state, vec2 p, float coarse, float medium, float grain, float pixel, float closeUp,
            inout vec3 albedo, inout float rough, inout vec2 slope) {
  float spots = groundNoise(p*.83+17.), wide = groundNoise(p*.137+5.);
  float lush = smoothstep(.20,.66,state.y+.44*(coarse-.5)+.34*(medium-.5)+.36*(spots-.5)+.20*(grain-.5));
  float grey = dot(blades,vec3(.35,.5,.15));
  // The scan itself is a dry lawn: warm it for straw, pull red out for green.
  vec3 straw = mix(vec3(grey),blades,.78)*vec3(1.05,1.05,.66)*(.80+.30*grain+.16*spots);
  vec3 fresh = mix(vec3(grey),blades,.72)*vec3(.40,.88,.15)*(.78+.34*grain+.22*medium);
  fresh *= mix(vec3(1.),vec3(1.24,1.04,.86),smoothstep(.35,.8,wide));
  float clover = smoothstep(.52,.76,groundNoise(p*.37+41.)+.22*(medium-.5)+.10*(grain-.5))*lush;
  vec3 leaf = vec3(.092,.150,.028)*(.72+.56*grain);
  if (closeUp > 0.) {
    // The cells wander, or a lawn seen from close by looks woven.
    vec2 c = p*mat2(.88,.47,-.47,.88)/.031+2.1*vec2(groundNoise(p*8.3),groundNoise(p*8.3+37.))+.7*vec2(groundNoise(p*23.),groundNoise(p*23.+19.)), h = groundHash(floor(c));
    leaf *= mix(1.,1.24-.62*smoothstep(.30,.52,length(fract(c)-.5-(h-.5)*.35)),closeUp);
  }
  fresh = mix(fresh,leaf,clover*.66);
  albedo = mix(straw,fresh,lush);
  // Daisies stand where the clover is, and in drifts of their own.
  float drift = max(clover,smoothstep(.60,.74,groundNoise(p*.53+77.)))*lush*state.y;
  if (drift > .01 && pixel < .05) {
    vec2 c = p/.085, h = groundHash(floor(c)+7.);
    float d = length(fract(c)-.5-(h-.5)*.6)*.085, on = step(h.x*.6+h.y*.4,.25*drift), aa = max(pixel*.6,.0008);
    float head = on*(1.-smoothstep(.0105-aa,.0105+aa,d))*min(1.,.0105/aa);
    albedo = mix(albedo,mix(vec3(.72,.71,.63),vec3(.62,.40,.04),1.-smoothstep(.003,.0045,d)),head*.9);
  }
  float bare = smoothstep(.60,.92,state.w+.30*(spots-.5)+.34*(grain-.5)+.22*(medium-.5));
  vec3 soil = mix(vec3(.118,.083,.053),vec3(.070,.049,.032),smoothstep(.45,.8,state.z))*(.72+.55*grain)*(.85+.3*spots);
  albedo = mix(albedo,soil,bare*.88);
  rough = mix(rough,.94,bare);
  slope *= 1.-.45*bare;
  if (state.z > .01) {
    float t, u, thin = .35+.65*smoothstep(.35,.65,spots);
    float a = fallen(p,.125,state.z*thin,pixel,t), b = fallen(p*mat2(.8,.6,-.6,.8)+3.7,.094,.8*state.z*thin,pixel,u);
    albedo = mix(albedo,leafColour(t)*(.8+.4*grain),a);
    albedo = mix(albedo,leafColour(u)*(.8+.4*grain),b);
  }
}
`

export const pavingShader=/* glsl */ `
// Turns a slope along and across the way into one along the axes of the map.
vec2 toMap(vec2 s, vec2 px, vec2 py, vec2 wx, vec2 wy) {
  float det = px.x*py.y-px.y*py.x;
  if (abs(det) < 1e-12) return vec2(0.);
  vec2 a = vec2(wx.x*py.y-wy.x*px.y, wy.x*px.x-wx.x*py.x)/det;
  vec2 b = vec2(wx.y*py.y-wy.y*px.y, wy.y*px.x-wx.y*py.x)/det;
  return s.x*a/max(1e-4,length(a))+s.y*b/max(1e-4,length(b));
}
float seam(float d, float w, float aa) { return clamp((w+aa-d)/(2.*aa),0.,1.)*min(1.,1.5*w/aa); }

// How far from the next crack of a crazed surface, in cells.
float crazed(vec2 p) {
  vec2 cell = floor(p), f = fract(p);
  float a = 9., b = 9.;
  for (int j = -1; j < 2; j++) for (int i = -1; i < 2; i++) {
    vec2 g = vec2(i,j), r = g+.1+.8*groundHash(cell+g)-f;
    float d = dot(r,r);
    if (d < a) { b = a; a = d; } else b = min(b,d);
  }
  return sqrt(b)-sqrt(a);
}

// Old street asphalt: lanes of different years with a joint between them,
// crazed where wheels run, cut open and closed again, the gutter full of dirt.
void oldRoad(vec2 w, vec2 p, vec2 fw, float old, float edge, vec4 state, float medium, float grain, float coarse, float pixel,
             inout vec3 albedo, inout float rough, inout vec2 slope) {
  float close = 1.-smoothstep(.0028,.014,pixel), grit = groundNoise(w*61.)*(1.-smoothstep(.006,.02,pixel));
  float side = step(0.,w.y), at = w.x/43.+.37*side, bay = floor(at);
  vec2 year = groundHash(vec2(bay,side+61.));
  // The campus scan brings half of its light and dark, near by more: then one sees the stones.
  float worn = mix(.072,dot(albedo,vec3(.3,.5,.2)),.52+.26*close);
  albedo = mix(albedo,vec3(worn)*${v(ROAD_TINT)}*(.90+.11*medium+.09*coarse)*(.925+.15*year.x)+.046*grit-.020,old);
  rough = mix(rough,max(rough,.94),old*.95);
  // In some streets every crack was sealed with a broad band of tar, in others none.
  float sealed = smoothstep(.55,.61,groundNoise(p*.0091+${v(TARRY)}));
  float jog = .05*(groundNoise(vec2(w.x*.55,4.))-.5)+.036*(groundNoise(vec2(w.x*3.1,9.))-.5)+.02*(groundNoise(vec2(w.x*11.,2.))-.5);
  float ragged = .55+.9*groundNoise(w*7.)+.5*(grit-.3);
  // The joint down the middle, and shorter ones where the lanes were widened.
  float end = w.x+.4*ragged;
  vec2 run = groundHash(vec2(floor(end/11.),floor(w.y/1.9)+30.)), middle = groundHash(vec2(floor(end/9.),12.));
  float lane = abs(mod(w.y+1.6*jog+.6*(run.y-.5),1.9)-.95), band = max(sealed*step(middle.y,.62)*.052,.0045);
  float tar = seam(abs(w.y+jog),band*ragged,max(fw.y*.6,.002))*step(middle.x,.86);
  float has = step(run.x,.05+.14*old);
  tar = max(tar,seam(lane,max(sealed*.045,.0040)*ragged*has,max(fw.y*.6,.002))*has);
  // Cracks across, one lane or both, and where one year's asphalt ends.
  float q = w.x+.16*(groundNoise(vec2(w.y*.9,floor(w.x/6.5)*3.1))-.5)+.13*(groundNoise(vec2(w.y*3.7,w.x*.1))-.5)+.05*(groundNoise(vec2(w.y*9.1,5.))-.5)+.016*(groundNoise(vec2(w.y*31.,8.))-.5);
  vec2 rung = groundHash(vec2(floor(q/6.5),11.));
  float across = abs(fract(q/6.5)-.5-.5*(rung.y-.5))*6.5;
  float part = smoothstep(-.4,.2,(rung.y>.5?w.y:-w.y)+4.*fract(rung.x*7.7)-1.2);
  tar = max(tar,seam(across,max(sealed*step(fract(rung.x*31.),.7)*.050,.0036)*ragged,max(fw.x*.6,.002))*step(rung.x,.10+.40*old)*part);
  tar = max(tar,seam(min(fract(at),1.-fract(at))*43.,.006*ragged,max(fw.x*.6,.002)));
  // A net of cracks: fine in the wheel tracks of one stretch, blocks of metres in the next.
  float weak = smoothstep(.55,.70,groundNoise(w*vec2(.13,.55)+90.)+.10*(old-.5)+.07*(1.-smoothstep(.3,.9,abs(abs(w.y)-1.5))));
  if (weak > 0. && pixel < .05) {
    float size = year.y < .55 ? .27 : 1.9;
    vec2 bent = w/size+.16*vec2(groundNoise(w*6.1),groundNoise(w*6.1+31.))/size*.3+.05*vec2(groundNoise(w*23.),groundNoise(w*23.+31.))/size*.3;
    tar = max(tar,seam(crazed(bent)*size*.5,.0021*ragged,max(pixel*.6,.0014))*weak*(year.y < .55 ? .85 : 1.));
  }
  // A trench that was closed again covers what was there. Its asphalt is younger, or paler.
  vec2 cut = floor(vec2(w.x/19.,side)), pick = groundHash(cut+51.);
  vec2 box = abs(vec2(fract(w.x/19.)*19.-5.-9.*pick.y,abs(w.y)-1.75))-vec2(.9+3.4*fract(pick.y*9.)*fract(pick.x*31.),.55+.75*fract(pick.x*13.));
  float d = max(box.x,box.y)+.02*(groundNoise(w*3.)-.5), on = step(pick.x,.30)*old, aa = max(pixel,.004), inside = on*(1.-smoothstep(-aa,aa,d));
  tar = max(tar*(1.-inside*.9),on*seam(abs(d),max(sealed*.026,.0045)*ragged,aa*.6))*old*(.74+.4*groundNoise(w*vec2(1.3,1.9)+60.));
  albedo *= 1.-inside*(.30*fract(pick.y*17.)-.05);
  albedo = mix(albedo,vec3(.040,.040,.041),min(1.,tar)*(.78+.2*grain));
  rough = mix(rough,.74,tar*sealed*.7);
  slope *= 1.-.7*tar*sealed;
  // Hairline cracks between them, too fine to be worth sealing.
  float hair = textureGrad(surfaceDetail,vec3(w/4.1,2.),vec2(dFdx(w.x),dFdx(w.y))/4.1,vec2(dFdy(w.x),dFdy(w.y))/4.1).a*(1.-smoothstep(.006,.03,pixel));
  albedo *= 1.-.75*hair*old*smoothstep(.28,.60,coarse+.3*(medium-.5))*(1.-inside);
  // Wheels keep the lanes clean and a little darker, parked cars drip.
  albedo *= 1.-.07*old*(1.-smoothstep(.25,.6,abs(abs(w.y)-1.15)));
  albedo *= 1.-.17*old*smoothstep(.66,.84,groundNoise(w*vec2(.62,1.3)+5.)*.8+.2*grain)*(1.-smoothstep(.5,1.1,abs(abs(w.y)-2.3)));
  if (state.w > .5) {
    // The village has a gutter of rough concrete between asphalt and curb.
    float lip = smoothstep(.235,.262,edge), silt = groundNoise(w*vec2(.7,3.)+20.);
    vec3 poured = vec3(.272,.250,.208)*(.62+.62*grain)*(.80+.32*medium)*(1.-.30*silt);
    float joint = seam(abs(fract(w.x/3.)-.5)*3.,.004,max(fw.x*.6,.0015));
    albedo = mix(albedo,mix(poured,vec3(.05,.042,.032),joint*.7),lip);
    albedo *= 1.-.55*seam(abs(edge-.245),.012,max(fwidth(edge)*.6,.004));
    rough = mix(rough,.88,lip);
  }
  // Dust of the wheels lies pale beside the curb.
  albedo = mix(albedo,albedo*1.16+vec3(.022,.018,.012),old*smoothstep(.02,.40,edge+.25*(medium-.5)*step(.01,edge)));
  float dirt = smoothstep(.30,.95,edge*(.62+.75*grain)+.35*(medium-.5)*step(.01,edge));
  albedo = mix(albedo,vec3(.072,.056,.038)*(.6+.8*grain),dirt*.80);
  float moss = smoothstep(.62,.9,edge*.75+.55*(coarse-.5)+.35*(grain-.5)+.35*min(state.w,.3));
  albedo = mix(albedo,vec3(.050,.072,.022)*(.7+.6*grain),moss*.75);
  rough = mix(rough,.93,max(dirt,moss));
}

void paving(int k, vec2 w, vec2 p, float edge, vec4 state, vec2 px, vec2 py, float coarse, float medium, float grain, float pixel, float closeUp,
            inout vec3 albedo, inout float rough, inout vec2 slope) {
  vec2 wx = dFdx(w), wy = dFdy(w), fw = abs(wx)+abs(wy);
  float fine = max(length(wx),length(wy));
  if (k == 30 || k == 33) {
    if (k == 30) oldRoad(w,p,fw,state.y,edge,state,medium,grain,coarse,pixel,albedo,rough,slope);
    else {
      albedo = mix(albedo,vec3(mix(.072,dot(albedo,vec3(.3,.5,.2)),.65))*vec3(2.70,2.70,2.66),.30+.70*state.y);
      float hair = textureGrad(surfaceDetail,vec3(w/3.3,2.),wx/3.3,wy/3.3).a*(1.-smoothstep(.006,.03,pixel));
      albedo *= 1.-.6*hair*smoothstep(.35,.7,medium);
      float crumb = smoothstep(.45,.95,edge*(.6+.7*grain)+.4*(medium-.5));
      albedo = mix(albedo,vec3(.082,.063,.042)*(.6+.8*grain),crumb*.8);
      albedo *= 1.-.30*smoothstep(.60,.78,groundNoise(w*vec2(.45,1.7)+8.))*(1.-smoothstep(.3,.9,abs(w.y)));
      rough = mix(rough,.92,crumb);
    }
  } else if (k == 37) {
    vec2 uv = p/1.7;
    vec3 chips = textureGrad(mulchColor,uv,px/1.7,py/1.7).rgb;
    float trod = 1.-smoothstep(.2,.75,edge+.5*(medium-.5));
    vec3 soil = vec3(.165,.118,.076)*(.70+.6*grain)*(.8+dot(chips,vec3(1.6)));
    albedo = mix(chips*vec3(.80,.86,.84),soil,trod*state.y*.85+.1);
    slope = (textureGrad(mulchDetail,uv,px/1.7,py/1.7).xy*2.-1.)*(.75-.45*trod);
    rough = .93;
  } else if (k >= 31 && k < 40) {
    vec2 pitch = ${v(LOOKS[32][0])}; float joint = ${LOOKS[32][1]}, bond = 0., vary = ${LOOKS[32][4]}; vec3 base = ${v(LOOKS[32][3])};
    ${[31,34,35,36,38].map(k=>`if (k == ${k}) { pitch = ${v(LOOKS[k][0])}; joint = ${LOOKS[k][1]}; bond = ${LOOKS[k][2].toFixed(2)}; vary = ${LOOKS[k][4]}; base = ${v(LOOKS[k][3])}; }`).join('\n    ')}
    if (k == 34) base = state.y < .02 ? vec3(.262,.256,.243) : state.y < .5 ? mix(vec3(.30,.268,.232),vec3(.36,.275,.205),state.y*2.) : mix(vec3(.30,.175,.118),vec3(.215,.115,.082),state.y*2.-1.);
    else base *= .80+.42*state.y;
    vec2 q = w;
    if (k == 39) { pitch = vec2(.68,9.); base = ${v(LOOKS[36][3])}*1.15; vary = .2; q.y += 4.5; }
    if (k == 36) q += .055*(vec2(groundNoise(w*2.3),groundNoise(w*2.3+31.))-.5);
    if (k == 38 || k == 35) q.y += pitch.y*.5;
    if (k == 31 || k == 32) q.y += 3.;
    q /= pitch;
    q.x += bond*(k == 36 ? groundHash(vec2(floor(q.y),3.)).x*2.6 : mod(floor(q.y),2.));
    vec2 cell = floor(q), pick = groundHash(cell+float(k)), other = groundHash(cell+113.);
    vec2 u = fract(q), d = min(u,1.-u)*pitch, aa = max(fw*.6,vec2(.0007));
    float far = 1.-smoothstep(.10,.55,fine/min(pitch.x,pitch.y));
    float gap = max(seam(d.x,joint,aa.x),seam(d.y,joint,aa.y))*mix(.55,1.,far);
    float near = min(d.x,d.y);
    // Grains of the cast stone, from the scan of grit at two scales.
    vec2 uv = w/1.21+pick*float(k!=35), vv = w/.43;
    float scan = dot(textureGrad(gritColor,uv,wx/1.21,wy/1.21).rgb,vec3(.3,.5,.2))/.196;
    float small = mix(1.,dot(textureGrad(gritColor,vv,wx/.43,wy/.43).rgb,vec3(.3,.5,.2))/.196,closeUp);
    vec3 relief = textureGrad(surfaceDetail,vec3(vv,2.),wx/.43,wy/.43).rgb;
    float share = k == 35 ? .85 : k == 34 ? .30 : .42;
    float fines = clamp((scan-1.)*share+(small-1.)*share*.62,-.42,.5);
    albedo = base*(1.+fines)*(1.+far*vary*(2.*pick.x-1.))*(1.+far*vec3(.06,.01,-.05)*(2.*pick.y-1.));
    albedo *= .84+.17*medium+.15*coarse;
    // Now and then a stone was replaced.
    if (k == 31 || k == 32) albedo = mix(albedo,vec3(.44,.43,.395)*(1.+.5*fines),step(other.x,k == 31 ? .06 : .05)*.85);
    float silt = textureGrad(surfaceDetail,vec3(w/5.83,1.),wx/5.83,wy/5.83).a;
    float stain = smoothstep(.36,.86,silt+.30*(medium-.5)+.25*(coarse-.5));
    albedo *= mix(vec3(1.),vec3(.60,.545,.47),stain*(k == 34 ? .45 : .72));
    float rim = (k == 34 ? exp(-near/.007) : exp(-near/.024)*(.5+.7*grain))*far;
    albedo *= 1.-(k == 34 ? .22 : .40)*rim;
    // Cracks run through some slabs from joint to joint.
    float crack = 0.;
    if (k == 32 || k == 38 || k == 31) {
      float bend = .16*(groundNoise(w*3.1)-.5)+.05*(groundNoise(w*11.)-.5);
      float line = k == 31 ? abs((u.x-.2-.6*other.y)*pitch.x+bend) : abs((u.x-.5)*pitch.x+(w.y-.6)*(other.y*2.4-1.2)+bend);
      crack = seam(line,.0022,max(fine*.6,.0007))*step(other.y+.0*other.x,1.)*step(fract(other.x*7.13),k == 31 ? .5 : .26);
      crack = max(crack,.8*textureGrad(surfaceDetail,vec3(w/3.7+.3,2.),wx/3.7,wy/3.7).a*(1.-smoothstep(.004,.02,pixel))*step(.62,other.x));
    }
    if (k == 31) {
      // Lower down the face it is dirty, the arris is knocked off here and there.
      float face = smoothstep(.012,.055+.085*medium,w.y+.05*(grain-.5)), knock = smoothstep(.62,.80,groundNoise(vec2(w.x*7.,3.))+.35*(grain-.5))*(1.-smoothstep(.012,.035,abs(w.y-.125)));
      albedo *= mix(vec3(.38,.335,.265),vec3(1.),face);
      albedo = mix(albedo,vec3(.215,.18,.135)*(1.+fines),knock*.8);
    }
    if (k == 35) albedo *= mix(vec3(.72,.70,.66),vec3(1.25,1.18,1.06),smoothstep(-.15,.25,fines));
    vec3 filled = mix(vec3(.052,.044,.033),vec3(.050,.070,.024),smoothstep(.40,.72,medium*.7+state.w*.6))*(.6+.8*grain);
    if (k == 34) filled = mix(vec3(.16,.135,.10),filled,smoothstep(.35,.75,state.w+.5*(medium-.5)));
    albedo = mix(albedo,filled,max(gap,crack*.85));
    // Soil and grass creep in from the border, moss likes the shade.
    float creep = smoothstep(.46,.98,edge*(.58+.72*grain)+.42*(medium-.5));
    if (k != 31) albedo = mix(albedo,vec3(.085,.069,.044)*(.6+.8*grain),creep*.72);
    float moss = smoothstep(.60,.88,state.w*.62+.30*rim+.34*edge*float(k!=31)+.50*(coarse-.5)+.42*(medium-.5)+.24*(grain-.5)+(k == 31 ? .34*groundNoise(vec2(w.x*.4,6.))-.075 : 0.));
    albedo = mix(albedo,vec3(.058,.076,.026)*(.62+.72*grain),moss*.78);
    if (k == 38) albedo *= 1.-.32*smoothstep(.62,.80,groundNoise(w*vec2(.40,1.5)+8.))*(1.-smoothstep(.3,1.,abs(w.y)));
    // The surface: grain, the round of the joint, each stone a little askew.
    vec2 bump = (relief.xy*2.-1.)*(k == 34 ? .30 : k == 35 ? .85 : .46)*(.35+.65*closeUp);
    vec2 away = sign(u-.5)*vec2(1.-smoothstep(joint,joint+.006,d.x),1.-smoothstep(joint,joint+.006,d.y))*far;
    bump += .55*away*(1.-gap)+(k == 34 || k == 36 ? .075 : .02)*(2.*other-1.)*far;
    slope = toMap(bump*(1.-.6*max(moss,creep)),px,py,wx,wy);
    rough = clamp(.80+.25*(relief.z-.769)-.10*fines+.10*max(moss,creep)+.06*stain,.55,.96);
  }
  float litter = state.z*(k == 30 ? .06+.94*edge : k == 31 ? .25 : .30+.70*edge);
  if (litter > .004 && k < 40) {
    float t, u, thin = smoothstep(.25,.65,medium*.6+coarse*.4);
    vec2 at = k == 31 ? w : p;
    float a = fallen(at,.118,litter*thin,fine,t), b = fallen(at*mat2(.8,.6,-.6,.8)+3.7,.087,litter*.8*thin,fine,u);
    albedo = mix(albedo,leafColour(t)*(.8+.4*grain),a);
    albedo = mix(albedo,leafColour(u)*(.8+.4*grain),b);
  }
  if (k == 41) {
    // A grate: a frame, bars across, dark between them and dirt on top.
    vec2 q = vec2(.31,.20)-abs(w);
    float aa = max(fine,.0008), bars = smoothstep(.013-aa,.013+aa,abs(fract(w.x/.052)-.5)*.052)*step(.03,min(q.x,q.y))*step(.012,abs(w.y));
    albedo = mix(vec3(.150,.132,.112)*(.7+.6*grain),vec3(.008),mix(bars,.45*step(.03,min(q.x,q.y)),smoothstep(.006,.02,fine)));
    albedo = mix(albedo,vec3(.085,.066,.044)*(.6+.8*grain),smoothstep(.5,.85,medium+.4*(grain-.5))*.8);
    rough = .7;
    slope = vec2(0.);
  }
  if (k == 42) {
    // The lid of a water meter, half under the grass.
    vec2 q = vec2(.23,.15)-abs(w);
    float rim = min(q.x,q.y), aa = max(fine,.0008);
    albedo = vec3(.265,.245,.205)*(.75+.5*grain)*(.7+.5*state.y);
    albedo = mix(albedo,vec3(.03,.026,.02),seam(abs(rim-.032),.0035,aa)+seam(length(w-vec2(.14,0.)),.011,aa));
    albedo = mix(albedo,vec3(.060,.085,.028)*(.6+.8*grain),1.-smoothstep(.004,.030,rim+.030*(grain-.5)));
    rough = .9;
    slope = vec2(0.);
  }
  if (k == 43) {
    // Paint that tyres have worn down to the stones.
    float kept = (1.-smoothstep(.35,.75,.45*grain+.55*medium+.35*(state.y-.5)))*.75+.12;
    albedo = mix(vec3(mix(.072,dot(albedo,vec3(.3,.5,.2)),.52))*${v(ROAD_TINT)},(state.w > .5 ? vec3(.58,.36,.045) : vec3(.60,.585,.53))*(.8+.3*grain),kept);
    rough = mix(max(rough,.9),.72,kept);
  }
  if (k == 40) {
    // An iron cover with rows of holes, rusty and pale from wheels.
    float r = length(w), aa = max(fine,.0008);
    vec2 g = w/.066;
    g.x += .5*mod(floor(g.y),2.);
    float raised = 1.-(1.-smoothstep(.012-aa,.012+aa,length(fract(g)-.5)*.066))*step(r,.255);
    albedo = mix(vec3(.042,.036,.030),vec3(.190,.170,.148)*(.72+.35*medium),mix(raised,.9,smoothstep(.006,.02,fine)))*(.75+.5*grain);
    albedo = mix(albedo,vec3(.022),seam(abs(r-.285),.008,aa));
    if (r > .30) albedo = vec3(.11,.105,.098)*(.7+.5*grain);
    rough = mix(.78,.52,raised);
    slope = vec2(0.);
  }
}
`
