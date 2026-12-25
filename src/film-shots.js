// The film as data: one evening, two parts.
//
// "picture": four slow moves in the middle of the campus, with cuts between
// them. Everything they show is loaded before the first of them, so this part
// measures drawing.
// "travel": the last of them goes on without a cut. The camera lifts out of the
// oaks, flies down Main Mall to the Rose Garden and settles there. Nothing on
// that way was prepared, so this part measures loading.
//
// Each shot: where the camera goes (path), what it looks at (aim) or how far it
// turns off its own heading (turn, tilt), the lens (fov, degrees upright on a
// wide screen), how long, and how it eases in and out (see film-rail.js).
// path and aim keys are [x east, metres above the datum, z south]. The datum is
// the ground at datum.x/z, read from the page when the film starts; datum.y here
// is that height on 2026-12-24 (fixed: a built level such as a pool).
import {pose,speedAt,railLength} from './film-rail.js'

const M=(s,off=0)=>[-87.5+.472*s+.882*off,-70+.882*s-.472*off]      // along Main Mall: s grows southward, off = metres east of its middle
const mall=(s,off,h)=>{const [x,z]=M(s,off);return [x,h,z]}
const along=(x,z,fx,fz,d,h)=>[x+fx*d,h,z+fz*d]

const P0=[-42.64,-2.01,.809,-.588], P4=[-57.33,1.65,-.907,.421], P5=[-197.35,-287.86,-.47,-.883]   // Library Garden, Koerner, Rose Garden: place and facing
const C=[29.63,-45.40], axis=[.87,-.49]                                // Buck Fountain and the line to the Barber portal
const pool=(d,h)=>[C[0]-axis[0]*d,h,C[1]-axis[1]*d]

// The walk starts here and at this time of day, see entry.js. The pose keeps a
// camera that the link may name (?view=, ?pose=) out of the film.
export const opening={place:0,light:'gold',pose:{x:P0[0],z:P0[1],yaw:Math.atan2(-P0[2],-P0[3]),pitch:0}}

const clock={id:'clock',part:'picture',name:'Ladner Clock Tower',caption:'Library Garden',seconds:8,cut:true,
  datum:{x:P0[0],z:P0[1],y:89.5},
  path:[along(...P0,-4,1.0),along(...P0,0,2.2),along(...P0,4,3.9),along(...P0,9,5.5)],
  aim:[[14,9,-55],[12,15,-55.5]],fov:[56,50],ease:[.15,.15],drift:.15,seed:1}
const fountain={id:'fountain',part:'picture',name:'Buck Fountain',caption:'Irving K. Barber Learning Centre',seconds:8,cut:true,
  datum:{x:C[0],z:C[1],y:86.637,fixed:true},
  path:[pool(9.5,.7),pool(5.5,.7),pool(3,.9)],aim:[[50,5,-57],[50,8.5,-57]],fov:[50,54],ease:[.1,.35],drift:.12,seed:2}
const koerner={id:'koerner',part:'picture',name:'Koerner Library',caption:'Glass at sunset',seconds:6,cut:true,
  datum:{x:P4[0],z:P4[1],y:89.56},
  path:[along(...P4,-8,1.4),along(...P4,1,2.0)],aim:[[-80,7,11.6],[-80,8,11.6]],fov:[48,46],ease:[.1,0],drift:.1,seed:3}
// No drift here: the flight takes this camera over as it is.
const oaks={id:'mall',part:'picture',name:'Main Mall',caption:'Under 214 red oaks',seconds:9,cut:true,
  datum:{x:M(140,3)[0],z:M(140,3)[1],y:89.6},
  path:[mall(149,3,1.1),mall(140,3.5,1.6),mall(131,4,2.4)],turn:[14,20],tilt:[3,7],fov:[52,50],ease:[.35,0]}

// The flight. Its first key is the last of the shot before, its second lies on
// the same line, and its first speed, turn, tilt and lens are read from that
// shot's last picture: the two are one move.
//
// Keys are [s, off, height]: along the mall, east of its middle, metres above
// the ground level that belongs to that stretch. Up to the last oaks that is the
// level of the mall (the datum above), in the garden the level of its terrace,
// and it changes over between s = −150 and −215, where the camera is ten metres
// and more above everything.
// - It stays under the crowns until s = 125, then rises where they stand 12 m
//   apart, and is above the tallest of them (27.8 m) from s = 20 on.
// - The flagpole (21 m, at s = −182, 1.8 m east of the middle) passes 6.8 m to
//   the right, its flag on the far side.
// - The last four keys are the line of the Rose Garden terrace. The terrace
//   ends 9 m beyond the place of that name in a wall whose top is 1.4 m above
//   the paving, with the roof of the parkade behind it (7 m deep). A camera
//   that stops over the paving has that wall across its picture, on an upright
//   phone across the lower third. So the camera stays 7 m up, goes on over the
//   wall and comes to rest 30 m beyond the place, 12 m above the lawn below:
//   nothing but the lawn, the roofs, the sea and the mountains is ahead of it.
const terrace={x:P5[0],z:P5[1],y:82.57}
const over=s=>{const t=Math.min(1,Math.max(0,(-150-s)/65));return t*t*(3-2*t)}     // share of the terrace level in the ground level at s
const key=(s,off,h)=>[...M(s,off),h,over(s)]
const garden=(d,h)=>[P5[0]+P5[2]*d,P5[1]+P5[3]*d,h,1]              // d metres down the garden's axis from the place of that name
const keys=[
  key(131,4,2.4),key(120.2,4.6,3.36),key(108,3.2,5.2),key(94,1.2,8.6),key(78,0,14.5),key(58,0,22.5),key(34,-.5,29.5),key(5,-1.5,34),
  key(-30,-3,35),key(-70,-4.5,31),key(-110,-5.5,24.5),key(-150,-5.5,17.5),key(-182,-5,14.6),key(-206,-1.8,12.5),key(-226,2.6,8),
  garden(-4,7.6),garden(10,7.1),garden(22,7),garden(30,7),
]
const last=pose(oaks,oaks.seconds,0,{still:true}), deg=180/Math.PI
const flight={id:'flight',part:'travel',name:'Main Mall to the Rose Garden',caption:'One take · nothing on the way was loaded ahead',seconds:31,
  datum:oaks.datum,datumTo:terrace,
  keys,
  ahead:30,fov:[[0,50],[2.5,50],[10.5,58],[31,58]],
  // Where the fast part ends: from here on the camera is no faster than a visitor who runs (4.25 m/s).
  arrive:21,arrival:{name:'Rose Garden',caption:'The sea and the mountains to the north'}}

// Heights of the keys become heights in the world. `level` gives the ground at a
// datum, or nothing while that ground is not loaded. Returns what pose() takes
// as base. The flight has two levels and is laid out again when one changes.
export function settle(shot,level=()=>null) {
  const read=datum=>datum.fixed ? datum.y : level(datum) ?? datum.y
  if (!shot.keys) return read(shot.datum)
  const a=read(shot.datum), b=read(shot.datumTo)
  if (shot.levels?.[0]!==a || shot.levels?.[1]!==b) {
    shot.levels=[a,b]
    shot.path=shot.keys.map(([x,z,h,w])=>[x,a+(b-a)*w+h,z])
    shot.rail=undefined
  }
  return 0
}
settle(flight)

// Speeds by the second. The cruise is the one free number: it is chosen so that
// the way made good in 31 s is the length of the path, and comes to 34 m/s.
{
  const first=speedAt(oaks,oaks.seconds), length=railLength(flight)
  const paces=cruise=>[[0,first],[4,6],[9.5,cruise],[13.5,cruise],[18,9.5],[flight.arrive,4.25],[26.5,4.25],[31,0]]
  const made=cruise=>{
    const list=paces(cruise)
    return list.slice(1).reduce((sum,[t,v],i)=>sum+(t-list[i][0])*(v+list[i][1])/2,0)
  }
  flight.speed=paces((length-made(0))/(made(1)-made(0)))
  // It looks where the shot before looked, to the left of its way and up into
  // the crowns, then ahead and a little down, and at the end 3.6 degrees under
  // the level: the far shore lies a little above the middle of the picture.
  const head=pose({...flight,rail:undefined,turn:0,tilt:0},0,0,{still:true})
  const turn=Math.atan2(Math.sin(last.yaw-head.yaw),Math.cos(last.yaw-head.yaw))*deg
  flight.turn=[[0,turn],[6,0]]
  flight.tilt=[[0,last.pitch*deg],[4,4.5],[8,-3.5],[11,-8.5],[17,-9],[21,-6.5],[26,-4.4],[31,Math.atan2(-9-4,207.8)*deg]]
  flight.rail=undefined
}

export const shots=[clock,fountain,koerner,oaks,flight]
// Seconds the last picture stays before the result.
export const hold=3
export const length=shots.reduce((sum,shot)=>sum+shot.seconds,0)
