// What lies beyond the sea: Vancouver Island, Bowen, the Howe Sound gap, the
// North Shore and the towers of the city, in three layers of one 4096 x 1
// profile. Takes the place of the ridges in horizon.js when the shore is on.
// It also holds the air of the shore: how far the wood stays dark, and the
// haze over the water.
import * as T from 'three'
import { air, airShader } from './air.js'
import { coastDistance, seaHaze } from './far-sea.js'
import { outerOn } from './outer-files.js'

// Outline in degrees over the horizontal, seen from 65 m over the sea. Bearings
// run clockwise from north. Peaks after OpenStreetMap (ODbL), rounded, with
// guessed saddles.
const FAR=[[-135,.15],[-128,.1],[-118,.25],[-111,.3],[-106,.55],[-103.5,.75],[-102.8,1],[-101.2,.72],[-99.9,.66],[-96,.3],[-90,.12],
  [-80,.02],[-60,.05],[-52,.3],[-47,1],[-43.8,2.25],[-42.4,1.7],[-41,1.75],[-38,1.83],[-36,1.7],[-33.2,2.21],[-31.6,2.03],[-29.8,1.97],
  [-26.7,1.93],[-25.1,1.8],[-23.4,2.08],[-19,1.5],[-15,1.55],[-11.8,2.24],[-9,1.6],[-6,1.6],[-2.9,2.17],[-.5,1.7],[3,2.2],[6,3.18],[7.2,3.56],
  [8.2,3.2],[9.5,4.02],[11.2,4.33],[12.4,3.6],[12.8,3.7],[13.2,4.26],[13.6,3.6],[14.2,4.15],[14.8,3.5],[17,3.5],[19.3,2.95],[22,3.33],[24,3.25],
  [26.6,2.86],[28.8,2.81],[31.2,2.15],[34.6,2.21],[39.5,3.35],[42.6,3.2],[45.1,3.04],[48.9,2.9],[52.3,2.6],[53.6,2.72],[55.7,2.45],[57.2,2.75],
  [59.4,2.96],[61,2.88],[62.2,2.6],[63.3,2.5],[65,1.8],[67.5,1.97],[69.9,1.96],[75,1.55],[80.6,1.45],[84,.9],[90,.4],[105,.1]]
const MID=[[-135,-1],[-20,-1],[-18.5,.4],[-16.6,1.32],[-14.8,.8],[-12.5,-.6],[-3,-.6],[-1,.35],[.5,.9],[2,2.75],[3.3,3.07],[5,3.45],[7,3.7],[8.5,4.1],
  [10.3,4.85],[10.6,4.96],[11.6,4.65],[12.6,4.4],[14,4.65],[15.2,4.97],[15.6,4.93],[16.7,4.62],[18,4.66],[19.6,4.8],[21,4.5],[21.9,4.27],[23,3.6],
  [24.5,2.95],[26.5,2.5],[29,2.2],[32,2.25],[34,2.9],[35.7,3.74],[36.8,4.12],[37.6,4.26],[38.6,3.55],[40,3.2],[41.2,3.94],[42.9,3.97],[44.6,3.5],
  [45.8,3.68],[47.4,3.05],[49.6,3.37],[51,2.6],[52,2.4],[54.1,2.42],[56,1.7],[59,1.5],[63,1.35],[66,1],[70,.7],[76,.5],[84,.45],[88.9,.6],[92,.3],[105,.1]]
const NEAR=[[-135,-1],[-54,-.6],[-52.5,.5],[-51.7,.95],[-49,1.1],[-46,1.3],[-43.5,2],[-41.5,2.44],[-40.4,2.39],[-38.8,1.85],[-37,1.3],[-35,1],[-32,.8],
  [-29,.7],[-26,.85],[-24,1],[-22.4,1.21],[-21,.7],[-19.8,.05],[-18.6,-.6],[-9.4,-.6],[-8.4,-.3],[-7,0],[-5.5,.43],[-4,.3],[-2,.35],[1,.55],[4,.9],[8.5,1.51],
  [12,1.3],[16,1.35],[20,1.2],[25,.85],[30,.5],[33,.35],[38,.6],[43,.7],[48,.6],[52,.45],[57,.5],[60,.3],[62,.1],[63.4,.18],[66,.22],[69,.18],[72,.1],[74,.05],[105,.02]]

export const START=-135, SPAN=240, TALL=.1
export function skyline() {
  const width=4096, pixels=new Uint8Array(4*width)
  const hash=n=>{const v=Math.sin(n*127.1)*43758.5453;return (v-Math.floor(v))*2-1}
  const noise=x=>{const i=Math.floor(x),t=x-i;return T.MathUtils.lerp(hash(i),hash(i+1),t*t*(3-2*t))}
  const teeth=(x,octaves)=>{let r=0;for(let k=0,a=1;k<octaves;k++,a*=.55,x*=2.17)r+=a*(1-2*Math.abs(noise(x+k*17)));return r}
  function along(points,x,distance) {
    let k=1
    while (k<points.length-1 && points[k][0]<x) k++
    const [a,p]=points[k-1], [b,q]=points[k], t=T.MathUtils.clamp((x-a)/(b-a),0,1)
    const deg=p+(q-p)*(.35*t+.65*t*t*(3-2*t))
    return Math.tan(deg*Math.PI/180)+65/distance
  }
  for (let i=0;i<width;i++) {
    const x=START+(i+.5)/width*SPAN
    const rough=v=>Math.min(1,Math.max(0,v)/.045)
    const far=along(FAR,x,28000), mid=along(MID,x,19000)
    let near=along(NEAR,x,12200)
    // Low roofs of the city. The shader draws the towers.
    if (x>76.6 && x<87.9) near=Math.max(near,.0034+.0007*(hash(Math.floor(i/3)*3.7)+1))
    const rows=[far+.0030*rough(far-.002)*teeth(x*.9,5),mid+.0016*rough(mid)*teeth(x*1.1+40,5),near+.0006*rough(near)*teeth(x*2.3+90,4)]
    rows.forEach((v,k)=>{pixels[4*i+k]=Math.round(255*T.MathUtils.clamp(v/TALL,0,1))})
    pixels[4*i+3]=Math.round((hash(i)+1)*127.5)
  }
  const map=new T.DataTexture(pixels,width,1)
  map.minFilter=map.magFilter=T.LinearFilter
  map.needsUpdate=true
  return map
}

// ------------------------------------------------------------ air of the shore --
// A wooded point at the end of what the page draws.
const WOOD={sun:new T.Color(0x4a5e58),gold:new T.Color(0x7a6156),night:new T.Color(0x101a26)}
// The fog hides where the streamed campus ends. Between houses it may start at
// 48 m. On an open shore that turns the wood into pale ghosts: there it only
// takes the last stretch, and its colour is that of a far wood.
// The streets and woods round the campus want the same air as the shore, the
// campus keeps its own: x of the line between them, north to south.
const EAST=[[-60,230],[60,600],[1400,600],[1800,250]]
function eastAir(x,z) {
  let k=1
  while (k<EAST.length-1 && z>EAST[k][0]) k++
  const [a,b]=[EAST[k-1],EAST[k]]
  return T.MathUtils.smoothstep(x-T.MathUtils.lerp(a[1],b[1],T.MathUtils.clamp((z-a[0])/(b[0]-a[0]),0,1)),0,200)
}
export function shoreAir(fog,position,light) {
  const near=Math.max(1-T.MathUtils.smoothstep(coastDistance(position.x,position.z),160,460),outerOn ? eastAir(position.x,position.z) : 0)
  fog.near=T.MathUtils.lerp(fog.far>600?48:39,.6*fog.far,near)
  fog.color.copy(seaHaze).lerp(WOOD[light] ?? WOOD.sun,near)
}

// Colours of the far, middle and near layer by day, evening and night.
export const TONES={
  day:[[.250,.340,.465],[.108,.152,.210],[.058,.084,.108]],
  gold:[[.420,.335,.330],[.175,.140,.158],[.086,.073,.084]],
  night:[[.011,.021,.046],[.006,.012,.026],[.003,.007,.015]],
}

export function farShore(scene,settlement) {
  const v=c=>`vec3(${c.map(x=>x.toFixed(3))})`, tone=k=>`(night>0. ? ${v(TONES.night[k])} : mix(${v(TONES.day[k])},${v(TONES.gold[k])},dusk))`
  const material=new T.ShaderMaterial({
    side:T.BackSide, depthWrite:false, blending:T.CustomBlending,
    blendSrc:T.SrcAlphaFactor, blendDst:T.OneMinusSrcAlphaFactor, blendSrcAlpha:T.OneFactor,
    uniforms:{
      profile:{value:skyline()}, dusk:{value:0}, night:{value:0}, tide:{value:0},
      sun:{value:air.sun}, observer:{value:new T.Vector3()},
    },
    vertexShader:`
      varying vec3 ray;
      void main(){
        ray = vec3(position.x,position.y*.205-.065,position.z);
        gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * ray,1.);
        // Same far depth as the HDR background. Every campus surface wins.
        gl_Position.z = gl_Position.w;
      }`,
    fragmentShader:`
      varying vec3 ray;
      uniform vec3 sun, observer;
      ${airShader}
      uniform float dusk, night, tide;
      uniform sampler2D profile;
      ${settlement}
      float speck(vec2 p) {
        vec3 h = fract(p.xyx*vec3(.1031,.11369,.13787));
        h += dot(h,h.yzx+19.19);
        return fract((h.x+h.y)*h.z);
      }
      float valley(vec2 p) {
        vec2 c = floor(p), f = fract(p);
        f = f*f*(3.-2.*f);
        return mix(mix(speck(c),speck(c+vec2(1.,0.)),f.x),mix(speck(c+vec2(0.,1.)),speck(c+1.),f.x),f.y);
      }
      // Spurs that run down from the crest and spread. x and y in degrees,
      // y downwards from the crest.
      float spurs(vec2 p) {
        p.x += 1.5*(valley(vec2(p.x*.5,p.y*.9))-.5)*p.y+.22*(valley(p*vec2(2.1,2.6))-.5);
        return valley(vec2(p.x*.62,p.y*.55))*.95
             + (1.-abs(2.*valley(vec2(p.x*1.2+7.,p.y*1.2))-1.))*.34
             + valley(vec2(p.x*4.1+3.,p.y*4.6))*.17;
      }
      // Towers of the city, highest in the middle, two rows one behind the other.
      // Gives how much of the pixel they cover and their own number.
      vec3 row(float bearing, float level, float blur, float wide, float seed) {
        float x = bearing*wide+seed, i = floor(x), r = speck(vec2(i,seed)), s = speck(vec2(i,seed+4.7)), edge = degrees(blur)*wide*.5;
        float off = (bearing-82.5)/2.9, tall = exp(-off*off), top = .0030+.0034*s*(.4+.6*tall)+step(.24,r)*(.0172*r*r*tall+.0030*r);
        float across = fract(x)-.5+(s-.5)*.16;
        return vec3((1.-smoothstep(-edge,edge,abs(across)-.27-.16*s))*smoothstep(-blur,blur,top-level),r,step(.12*(s-.3),across));
      }
      void main(){
        vec2 direction = normalize(ray.xz);
        vec3 haze = airHaze(mat3(viewMatrix)*vec3(direction.x,0.,direction.y),sun,night>0. ? 2. : dusk);
        float elevation = ray.y / length(ray.xz);
        float az = atan(direction.x,-direction.y);
        float u = (az + radians(${-START}.))/radians(${SPAN}.);
        float span = smoothstep(.0,.05,u)*(1.-smoothstep(.93,.995,u));
        float lateral = dot(observer.xz,vec2(-direction.y,direction.x));
        float h = max(observer.y,0.);
        float blur = max(.00065,fwidth(elevation));
        float shore = -h/10500.;
        float t = u+lateral/76000.;
        float bearing = t*${SPAN}.-${-START}.;
        float alpha = span;
        vec3 col;
        if(elevation < shore) {
          // far-sea.js draws the water. A little mist lies on it, less at night.
          col = haze;
          alpha *= (night>0. ? .18 : .05)*exp2((elevation-shore)*260.);
        } else {
          vec3 crest = texture2D(profile,vec2(t,.5)).rgb*${TALL};
          crest -= h/vec3(28000.,19000.,12200.);
          vec3 visible = smoothstep(vec3(-blur),vec3(blur),crest-elevation);
          vec3 rear = vec3(0.), fore = vec3(0.);
          if (abs(bearing-82.2)<5.7) {
            rear = row(bearing,elevation+h/12200.,blur,8.9,3.1);
            fore = row(bearing,elevation+h/12200.,blur,6.3,8.6);
          }
          alpha *= max(max(visible.x,visible.y),max(visible.z,max(rear.x,fore.x)));
          // Forested slopes with the light from the south-west.
          float front = max(visible.y,visible.z);
          float below = degrees(mix(crest.x,mix(crest.y,crest.z,visible.z),front)-elevation);
          vec2 at = vec2(bearing+31.*visible.z+13.*front,max(below,0.));
          float relief = spurs(at)-spurs(at-vec2(.24,-.10));
          float shade = 1.+clamp(relief*.66,-.18,.18)*mix(.7,1.,front)+(valley(at*vec2(9.,13.))-.5)*.10*front-.06*exp2(-below*3.)*front;
          vec3 far = ${tone(0)}, mid = ${tone(1)}, near = ${tone(2)};
          // Bare rock on the high ranges.
          if (night==0.) far = mix(far,far*vec3(1.20,1.14,1.08),smoothstep(.9,.0,below)*valley(at*vec2(5.,3.)));
          col = mix(mix(far,mid,visible.y),near,visible.z)*shade;
          // The city stands pale before the hills.
          float city = smoothstep(76.4,77.,bearing)*(1.-smoothstep(87.3,88.,bearing));
          if (night==0.) {
            vec3 wall = mix(vec3(.30,.34,.40),vec3(.20,.17,.19),dusk);
            col = mix(col,wall*(.80+.40*speck(floor(vec2(bearing*17.,3.)))),city*visible.z);
            // The low sun lights the west side of some of them.
            #define FACADE(t) mix(wall*(.52+.86*fract(t.y*7.3))*(.86+.24*t.z),vec3(.66,.43,.27),dusk*step(.74,fract(t.y*13.7))*(1.-.7*t.z))
            col = mix(col,mix(FACADE(rear),haze,.24),rear.x);
            col = mix(col,mix(FACADE(fore),haze,.08),fore.x);
            // Houses climb a third of the slope of West and North Vancouver, in quarters with wood between.
            float climb = degrees(elevation-shore);
            float homes = smoothstep(-7.,-3.,bearing)*(1.-smoothstep(44.,62.,bearing))*(1.-smoothstep(.25,1.75,climb))*(1.-smoothstep(.0012,.0032,blur));
            if (homes>0.) {
              float quarter = valley(vec2(bearing*.62,climb*1.7+4.));
              float house = smoothstep(.58,.86,valley(vec2(bearing*13.,climb*27.))+.55*(quarter-.55));
              col = mix(col,mix(vec3(.40,.43,.46),vec3(.52,.37,.28),dusk),homes*house*front*.46);
            }
          } else col = mix(col,near*1.5,max(rear.x,fore.x));
          // The Island is far away and mostly air.
          col = mix(col,haze,.42*(1.-smoothstep(-66.,-50.,bearing)));
          col = mix(col,haze,(night>0. ? .12 : .10)*exp2(-(elevation-shore)*95.));
        }
        if (night>0. && abs(elevation-shore)<.066) {
          float rise = elevation-shore;
          float north = smoothstep(-9.,-2.,bearing)*(1.-smoothstep(58.,66.,bearing));
          float downtown = smoothstep(76.,78.,bearing)*(1.-smoothstep(86.,89.,bearing));
          float hills = smoothstep(4.,12.,bearing)*(1.-smoothstep(44.,56.,bearing));
          // Quarters with dark wood and water between them. Few lamps on the islands.
          float air = north;
          north *= .10+1.15*smoothstep(.30,.68,valley(vec2(bearing*.95,2.3)));
          hills *= .15+1.10*smoothstep(.35,.70,valley(vec2(bearing*.70,7.9)));
          float isles = smoothstep(-128.,-122.,bearing)*(1.-smoothstep(-96.,-90.,bearing))+smoothstep(-52.,-50.,bearing)*(1.-smoothstep(-24.,-20.,bearing));
          float glow = exp2(-abs(rise-.003)*150.);
          col += vec3(.026,.014,.005)*glow*max(.55*air+.25*min(north,1.),1.6*downtown);
          if (rise>=0.) {
            col += settlement(t,rise-.0014,blur,.62*north+.95*downtown+.035*isles,0.);
            col += settlement(t,rise-.0052,blur,.42*north+.9*downtown,37.37);
            col += settlement(t,rise-.0104,blur,.30*hills+.55*downtown,119.68);
            col += settlement(t,rise-.0170,blur,.16*hills,211.13);
            // The lit ski runs of Grouse Mountain.
            float run = bearing-45.7-11.*(rise-.05)+.035*sin(rise*300.), up = smoothstep(.036,.040,rise)*(1.-smoothstep(.060,.063,rise));
            col += vec3(.95,.92,.80)*.30*up*exp2(-run*run*420.)*(.45+.55*sin(rise*5200.));
          } else {
            float ripple = texture2D(profile,vec2(t+rise*.81+tide,.5)).a;
            col += settlement(t,0.,blur,.62*north+.95*downtown,0.)*(.06+.20*ripple)/.18;
          }
        }
        gl_FragColor = vec4(col,alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  })
  const geometry=new T.CylinderGeometry(1,1,2,72,1,true,Math.PI*75/180,Math.PI*240/180)
  const horizon=new T.Mesh(geometry,material)
  horizon.name='North Shore • distant relief'
  horizon.frustumCulled=false
  horizon.renderOrder=1000
  scene.add(horizon)
  return {
    update(position,light) {
      shoreAir(scene.fog,position,light)
      material.uniforms.tide.value=Math.sin(performance.now()*.00055)*.0013
      material.uniforms.observer.value.copy(position)
      material.uniforms.dusk.value=light==='gold' ? 1 : 0
      material.uniforms.night.value=light==='night' ? 1 : 0
    },
  }
}
