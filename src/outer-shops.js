// The rooms behind the shop windows of the outer map. A shop pane (byte 242)
// has no colour of its own. Its three bytes say where the corner lies: red is
// the height above the shop floor in fiftieths of a metre plus 8 (0 and 255
// would be a dressed pane, see outer-panes.js), green the way along
// the front in twenty-fifths, blue which room it is: 0 to 7 what is sold,
// 8 lit at night, the rest the width in steps of half a metre from 3 m up. 7 is
// a blind, or with a width the face of a sign that is lit from inside.
// The ray from the eye goes on through the pane into a box with shelves, a
// counter, tables, lamps. gpu-outer-shops.js is the same for the node
// renderers. Keep them together.
export const shopShader = `
// Goods on shelves: rows of the same thing side by side, on boards.
vec3 shopGoods(vec2 p, float seed, vec2 size, float px) {
  float row=floor(p.y/size.y), y=p.y-row*size.y;
  float x=p.x/size.x+17.*skinHash(vec2(row,seed)).x, i=floor(x), f=x-i;
  vec2 own=skinHash(vec2(i,row+3.*seed)), lot=skinHash(vec2(floor(i*.29),5.*row+seed));
  float high=size.y*(.40+.42*lot.y+.08*own.x);
  // Amber, reds and plain white or brown packs, now and then a blue or a green.
  vec3 c=.5+.5*cos(6.2832*((lot.y>.90 ? .36 : lot.y>.80 ? .66 : .885+.14*lot.x)+vec3(0.,.33,.67)));
  c=mix(vec3(dot(c,vec3(.33))),c,.08+.62*fract(7.3*lot.x)+.1*own.y)*(.09+.44*fract(5.7*lot.y));
  c=mix(c,vec3(.42,.405,.375),.8*step(abs(y/high-.55),.17)*step(.4,lot.x));
  vec3 seen=mix(vec3(.050,.046,.040),c,step(y,high)*step(.06,f));
  seen=mix(seen,vec3(.36,.34,.31),step(y,.028));
  return mix(seen,vec3(.17,.155,.135),smoothstep(.3,1.1,px/size.x));
}
// at: along, up; d: the way of the ray along, up, in. Returns light, not colour.
vec3 shopRoom(vec2 at, float id, vec3 d, float metres, float day, float night) {
  float style=mod(id,8.), open=mod(floor(id/8.),2.), W=3.+.5*floor(id/16.), H=3.1;
  float D=style<.5 || style>3.5 && style<4.5 ? 5.2 : style>5.5 && style<6.5 ? 5.5 : 4.4;
  // Walls, floor; height of the shelves behind; the piece in the middle: how
  // far in, how high; lamps: colour.
  vec3 wall=vec3(.40,.37,.32), ground=vec3(.20,.175,.15), lamp=vec3(1.,.84,.64);
  float shelf=0., in2=2.3, high2=1.06, front=0.;
  if (style<.5) {wall=vec3(.36,.25,.155); ground=vec3(.12,.075,.045); lamp=vec3(1.,.75,.50); front=1.;}
  else if (style<1.5) {wall=vec3(.44,.43,.40); shelf=2.05; in2=1.9; high2=1.42; front=2.; lamp=vec3(.97,.96,.90);}
  else if (style<2.5) {wall=vec3(.42,.43,.43); ground=vec3(.13,.135,.14); lamp=vec3(.98,.95,.88);}
  else if (style<3.5) {wall=vec3(.48,.46,.43); shelf=1.55; in2=1.5; high2=1.38; lamp=vec3(1.,.90,.76); front=3.;}
  else if (style<4.5) {wall=vec3(.19,.112,.078); ground=vec3(.06,.045,.04); lamp=vec3(1.,.72,.47); front=1.;}
  else if (style<5.5) {wall=vec3(.40,.40,.39); shelf=2.3; in2=2.0; high2=1.15; front=2.; lamp=vec3(1.,.93,.82);}
  else if (style<6.5) {wall=vec3(.33,.30,.26); ground=vec3(.24,.22,.20); high2=0.; lamp=vec3(1.,.80,.56);}
  float px=.0013*metres/max(d.z,.25), hot=0.;
  float tb=D/d.z, tf=d.y<0. ? at.y/-d.y : (H-at.y)/max(d.y,1e-4), ts=d.x>0. ? (W-at.x)/d.x : at.x/max(-d.x,1e-4);
  float t=max(min(tb,min(tf,ts)),0.);
  vec3 p=vec3(at,0.)+d*t, colour=wall;
  vec2 q=p.xy, size=vec2(.085,.34);
  float goods=0., seed=floor(id/8.)+3.;
  if (t==tb) {
    goods=step(p.y,shelf)*step(.12,p.y);
    // Boards over the counter, a door to the back.
    if (shelf<.5 && style<5.5) {
      float text=mix(step(.62,fract(p.y*9.))*step(.35,skinHash(floor(p.xy*vec2(14.,9.))).x),.25,smoothstep(.02,.08,px));
      colour=mix(colour,mix(vec3(.035),vec3(.42,.39,.33),text),step(abs(p.y-2.28),.27)*step(.08,fract(p.x*.83)));
    }
    if (shelf<.5) colour=mix(colour,vec3(.055,.05,.045),step(abs(p.x-W*.78),.45)*step(p.y,2.05));
    else {
      // A painted board over the shelves with what is where.
      vec3 board=.5+.5*cos(6.2832*(.13*seed+vec3(0.,.33,.67)));
      float text=mix(step(.45,fract(p.y*5.6+.3))*step(.4,skinHash(floor(p.xy*vec2(11.,1.))).x),.3,smoothstep(.02,.08,px));
      colour=mix(colour,mix(mix(vec3(.12),board*.24,.6),vec3(.5,.48,.44),.7*text),step(abs(p.y-max(shelf+.3,2.42)),.17));
    }
    colour*=.86+.14*step(.1,p.y);
  } else if (t==tf) {
    if (d.y<0.) {
      vec2 tile=abs(fract(p.xz/.6)-.5);
      colour=ground*(1.-.35*step(.488,max(tile.x,tile.y))*(1.-smoothstep(.01,.05,px)))*(.92+.16*skinHash(floor(p.xz/.6)).x);
    } else {
      // Tubes behind white sheets in the ceiling, or small spots.
      colour=vec3(.46,.45,.43);
      vec2 cell=abs(vec2(fract(p.x/2.4)-.5,fract((p.z-.3)/1.7)-.5))*vec2(2.4,1.7);
      bool warm=style<.5 || style>3.5 && style<4.5 || style>5.5;
      hot=warm ? .9*(1.-smoothstep(.05,.09,length(cell))) : step(cell.x,.58)*step(cell.y,.15);
    }
  } else {
    q=p.zy;
    goods=step(p.y,shelf)*step(.12,p.y)*step(.9,p.z);
  }
  float z=p.z;
  // The piece in the middle, with a way round it.
  float t2=in2/d.z, t1=(front==1. ? .85 : front==3. ? .7 : .38)/d.z;
  vec2 m=at+d.xy*t2, n=at+d.xy*t1;
  if (t2<t && high2>0.) {
    float run=step(.16,fract(m.x/3.1+.13*seed));
    if (style<.5 || style>3.5) run=step(m.x,W*.66);
    if (m.y<high2 && run>.5) {
      bool rack=front>1.5;
      goods=rack ? step(.1,m.y) : 0.;
      q=m; z=in2;
      if (front==3.) size=vec2(.055,1.3);
      colour=mix(wall*.75,vec3(.30,.29,.27),step(high2-.05,m.y))*(.92+.08*step(.03,abs(fract(m.x*1.1)-.5)));
    } else if (front<1.5 && m.y<high2+.36 && run>.5 && abs(fract(m.x*.55)-.5)<.13) {colour=vec3(.03,.034,.038); goods=0.; z=in2;}
  }
  // What stands right behind the pane: tables and chairs, or goods.
  if (t1<t && front>0.) {
    if (front==1.) {
      float u=(fract(n.x/1.75+.21*seed)-.5)*1.75, c=abs(u)-.60, l=max(.018,px);
      bool table=abs(u)<.36 && abs(n.y-.735)<.018+.5*px || abs(u)<l*1.3 && n.y<.73;
      bool chair=abs(c)<.19 && (n.y>.43 && n.y<.47 || n.y>.66 && n.y<.88 && fract(n.y*11.)>.3) || abs(abs(c)-.18)<l && n.y<.88;
      if (table || chair) {colour=table ? vec3(.20,.13,.075) : vec3(.05,.036,.028); goods=0.; z=.8; hot=0.;}
    } else if (front==2.) {
      float h=.62+.5*floor(3.*skinHash(vec2(floor(n.x/1.15),seed)).x)*.5;
      if (n.y<h && fract(n.x/1.15)>.12) {goods=step(.05,n.y); q=n; size=vec2(.13,.31); z=.4; hot=0.;}
    } else if (front==3.) {
      // Figures with clothes on.
      float u=(fract(n.x/1.5+.3*seed)-.5)*1.5, wide=n.y>1.42 ? .075*step(n.y,1.68) : n.y>.75 ? .13+.10*smoothstep(1.0,1.36,n.y) : .15;
      if (abs(u)<wide && n.y>.12) {
        // Cloth is dark blue, grey, sand or rust.
        vec2 own=skinHash(vec2(floor(n.x/1.5+.3*seed),1.+step(1.02,n.y)));
        vec3 cloth=(own.y<.35 ? vec3(.055,.075,.13) : own.y<.6 ? vec3(.13,.13,.135) : own.y<.85 ? vec3(.34,.30,.23) : vec3(.26,.09,.055))*(.6+.8*own.x);
        colour=mix(vec3(.40,.385,.36),cloth,step(n.y,1.4)*step(.3,n.y))*(1.-.45*smoothstep(.3,1.,abs(u)/wide)); goods=0.; z=.7; hot=0.;
      }
    }
  }
  if (goods>.5) colour=shopGoods(q,seed+z,size,px);
  // Lamps that hang over the tables.
  float t3=1.45/d.z;
  vec2 h=at+d.xy*t3;
  if (t3<t && front==1.) {
    float u=(fract(h.x/1.25+.1*seed)-.5)*1.25, r=length(vec2(u,(h.y-2.12)*1.25));
    hot=max(hot,1.-smoothstep(.09,.10+px,r));
    colour=mix(colour,vec3(.03),step(abs(u),.006+.5*px)*step(2.2,h.y));
    colour+=.10*lamp*exp(-9.*r);
  }
  // Light: the lamps from above, the sky through the pane.
  // At dusk the eye is not yet used to the dark: the lamps are strongest then.
  vec3 light=lamp*(.55+.45*smoothstep(-.2,2.6,p.y))*(.9*open+.1)*(mix(.13,.36,night)+.9*night*(1.-night));
  // Pools of light under the small lamps.
  if (front==1. || style>5.5) light*=.62+.62*pow(.5+.5*cos(6.2832*(p.x/1.25+.1*seed)),2.)*smoothstep(-.6,2.,p.y);
  light+=vec3(.80,.92,1.05)*day*.30*exp(-.75*z)*(1.-.45*clamp(p.y/H,0.,1.));
  vec3 seen=colour*light+hot*lamp*(.95*open+.05)*mix(.9,1.2,night);
  // A blind let down, or the lit box of a sign: its width is its colour.
  if (style>6.5) {
    float k=floor(id/16.);
    vec3 sign=k<1.5 ? vec3(.80,.77,.70) : k<2.5 ? vec3(.62,.035,.025) : k<3.5 ? vec3(.035,.10,.36) : k<4.5 ? vec3(.03,.25,.10) : k<5.5 ? vec3(.80,.46,.04) : k<6.5 ? vec3(.72,.18,.02) : vec3(.03,.028,.026);
    float slat=.86+.14*smoothstep(.1,.5,fract(at.y/.05))*(1.-smoothstep(.006,.03,px));
    seen=k>.5 ? sign*(day*.30+(.95*open+.05)*mix(.18,.62,night)) : vec3(.42,.41,.38)*slat*(vec3(.80,.92,1.05)*day*.42+lamp*mix(.03,.10*open+.01,night));
  }
  return at.y>H && style<6.5 ? vec3(.02) : seen;
}
`
