// What lies beyond the sea: Vancouver Island, Bowen, the Howe Sound gap, the
// North Shore and the towers of the city, in three layers of one 4096 x 1
// profile. Takes the place of the ridges in horizon.js when the shore is on.
// It also holds the air of the shore: how far the wood stays dark, and the
// haze over the water.
import * as T from 'three'
import { coastDistance, seaHaze } from './far-sea.js'
import { outerOn } from './outer-files.js'
import { features } from './features.js'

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
const WOOD={sun:new T.Color(0x4a5e58),gold:new T.Color(0x7a6156),dawn:new T.Color(0x6a7274),night:new T.Color(0x101a26)}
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
let reach=0, set=0
export function shoreAir(fog,position,light) {
  // The haze switch, and the view from above: who flies high looks down through clear air, as in the real
  // pictures from there. gpu-renderer.js sets the reach of the ground (745 or 555 m); it is kept here.
  if (+fog.far!==set) reach=+fog.far
  fog.far=set=features.haze===false ? 9000 : reach+12*Math.max(0,position.y-105)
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

