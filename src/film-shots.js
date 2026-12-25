// The film as data: one evening, one take, two parts.
//
// "pass": a slow move through the middle of the campus, never faster than a
// visitor who runs. It begins low over the water of Buck Fountain with the
// Learning Centre behind it, draws back along the axis of the Library Garden
// while the clock tower comes into the picture, crosses the garden, turns to
// the glass front of Koerner Library as it reaches Main Mall, and turns north
// under the oaks. Only its first picture is made ready behind the title card;
// while the film shows the fountain, what lies further along this part is
// fetched ahead of the camera (take.street and take.ground below).
// "flight": the same camera goes on without a cut. It speeds up, lifts out of
// the oaks, flies down Main Mall to the Rose Garden and settles beyond it.
// Nothing on that way is loaded ahead, only the place where it ends
// (take.rest), so this part measures loading.
//
// The take is one rail (film-rail.js): where the camera goes (keys), how fast
// by the second (speed), what it looks at by the second (gaze) and for how
// much of the look (gazeShare), then how far it tilts off its own heading
// (tilt), and the lens (fov, degrees upright on a wide screen).
import {speedAt,railLength} from './film-rail.js'

const M=(s,off=0)=>[-87.5+.472*s+.882*off,-70+.882*s-.472*off]      // along Main Mall: s grows southward, off = metres east of its middle
const P4=[-57.33,1.65], P5=[-197.35,-287.86,-.47,-.883]             // Koerner Library; Rose Garden: place and facing
const C=[29.63,-45.40], axis=[.87,-.49]                              // Buck Fountain and the line to the Barber portal

// The walk is started at the listed place by the fountain, at this time of day
// (entry.js): what its own loading makes ready there is what the first picture
// shows, ten metres further on. The pose keeps a camera that the link may name
// (?view=, ?pose=) out of the film.
export const opening={place:1,light:'gold',pose:{x:22.45,z:-35.09,yaw:-.87692,pitch:0}}

// Three ground levels; y here is each of them on 2026-12-25. The water is a
// built level (fixed). The other two are read from the ground of the page
// behind the title card, and where that ground is not loaded yet the number
// here stands. The mall's, 85 m from the start, is read on until the take is
// `until` seconds old, just before the camera begins to go by it; the
// terrace's is not read again, because asking a phone for ground far from the
// visitor costs it a frame. A key is [x, z, metres above the level, which
// level]: 0 the water of the fountain, 1 Main Mall, 2 the terrace of the Rose
// Garden, and a number between two of them for the ground between, where the
// camera is high above everything anyway.
const FLIGHT=43, END=68            // seconds: where the flight begins, where the take ends
const water={x:C[0],z:C[1],y:86.637,fixed:true}
const mall={x:M(60)[0],z:M(60)[1],y:89.46,until:6}
const terrace={x:P5[0],z:P5[1],y:82.57,until:0}
const pool=(d,h)=>[C[0]-axis[0]*d,C[1]-axis[1]*d,h,0]              // d metres from the middle of the pool toward the garden
const over=s=>{const t=Math.min(1,Math.max(0,(-150-s)/65));return t*t*(3-2*t)}     // share of the terrace level in the ground level at s
const key=(s,off,h)=>[...M(s,off),h,1+over(s)]
const garden=(d,h)=>[P5[0]+P5[2]*d,P5[1]+P5[3]*d,h,2]              // d metres down the garden's axis from the place of that name

// The pass.
// - The pool is 7.3 m wide on this line; the first key is over its west edge,
//   0.85 m above the water. The camera stays that low past the small tree at
//   the pool's corner (its crown begins 2.4 m up) and then rises.
// - The line of the fountain and the portal runs on along the north wall of
//   the History and Dialogue Centre, through a row of four young trees. The
//   camera keeps eight metres north of them, crosses the pond ten metres up,
//   passes 1.6 m over the parapet of the mall's terrace (1.07 m high) and is
//   2.2 m above the paving at the place called Library Garden.
// - There it is on the axis of Koerner Library, turns right in the middle of
//   the mall and goes north between the two rows of oaks, 12 m from either.
const pass=[
  pool(3.6,.85),pool(8,.8),pool(12.5,1),[12.5,-38.6,1.9,0],[4,-36.5,2.3,.2],[-6,-31.5,2.4,.4],[-17,-24,2.6,.6],[-27.5,-15,2.7,.8],
  [-36.5,-7,2.9,1],[-42.64,-2.01,2.2,1],[-49.5,-.3,1.85,1],key(71,-1.5,1.8),key(62,-1,1.85),key(50,0,2),key(36,0,2.4),
]
// The flight. Keys are [s, off, height]: along the mall, east of its middle,
// metres above the ground level of that stretch, which changes over from the
// mall to the terrace between s = −150 and −215.
// - It stays under the crown of the wide oak at s = 3 (from 6.7 m up, reaching
//   to 1.8 m from the middle) and rises in the gap behind it. Further north
//   the crowns leave nine metres and more free in the middle at every height.
// - The flagpole (21 m, at s = −182, 1.8 m east of the middle) passes 6.8 m to
//   the right and below, its flag on the far side.
// - The last six keys are the line of the Rose Garden. Its terrace ends 9 m
//   beyond the place of that name in a wall, with the roof of the parkade
//   behind it (7 m deep). A phone that arrives fast has the slab of that roof
//   and of the terrace before their paving, and its page light, which reaches
//   40 m from the camera and is at full strength within 18 m, makes a slab
//   without paving black. So the camera crosses terrace and roof 28 m above
//   them and looks out rather than down: whatever of them is in the picture,
//   upright or wide, is more than 40 m away (tools/film-rail-test.mjs). It
//   comes down only over the lawn beyond and rests 58 m beyond the place,
//   11 m above the terrace level and 17 m above the lawn, with the terrace
//   behind it and the lawn, the roofs, the sea and the mountains ahead.
const flight=[
  key(20,-.5,3),key(3,-.5,4.4),key(-17,-1,9),key(-40,-1,15.5),key(-70,-2,21.5),key(-100,-3.5,24),key(-125,-5,22),key(-150,-5.5,19.5),
  key(-182,-5,25),key(-206,-2.5,28),key(-226,1.5,28.2),garden(0,27.8),garden(16,26.6),garden(30,21),garden(44,14),garden(54,11.3),garden(58,11),
]

// Speeds by the second: a stroll at the fountain, a runner's 4 m/s across the
// garden, slow before the glass, and never more than a runner's 4.25 m/s
// before the flight. The cruise of the flight is the one free number: it is
// chosen so that the way made good is the length of the rail, and comes to
// 23 m/s.
const paces=cruise=>[[0,.3],[3,1.3],[7,1.8],[10,4],[21,4],[25,2.4],[28,2.2],[31,2.2],[35,3.2],[39,4.1],[FLIGHT,4.25],
  [46,9],[50,cruise],[55.5,cruise],[60,13],[63,9],[65.5,4.25],[END,0]]

export const take={id:'take',seconds:END,
  datums:[water,mall,terrace],keys:[...pass,...flight],
  // What it looks at, [second, [x, y in the world, z]]: the portal of the
  // Learning Centre across the water; the clock tower; the north bank of the
  // garden and the old buildings across the mall, in passing; the glass front
  // of Koerner Library. Then it lets go and looks where it flies.
  gaze:[[0,[50,92,-57]],[6.5,[50,95,-57]],[15.5,[11.5,100,-55.5]],[19.5,[-28,93,-60]],[23.5,[-75,93,-35]],[28,[-80,97.5,11.6]],[32,[-80,98,11.6]]],
  gazeShare:[[0,1],[30,1],[38,0]],
  ahead:30,
  // Up into the crowns on the mall; in the flight ahead and down at the mall,
  // then out over the garden, 3 to 4 degrees under the level: the far shore
  // lies a little above the middle of the picture.
  tilt:[[0,0],[35,0],[39,4],[44,4.5],[48,-3],[51,-8],[53.5,-8.5],[57,-3.2],[61,-3.2],[END,-3.6]],
  fov:[[0,50],[7,50],[13,54],[21,54],[28,48],[32,48],[38,52],[FLIGHT,50],[45,50],[53,58],[END,58]],
  parts:[
    {id:'pass',from:0,name:'Through the centre'},
    {id:'flight',from:FLIGHT,name:'Main Mall to the Rose Garden'},
  ],
  // The names of the places, each as the camera reaches it.
  captions:[
    {at:.8,seconds:5.5,name:'Buck Fountain',words:'Irving K. Barber Learning Centre'},
    {at:11.5,seconds:5.5,name:'Ladner Clock Tower',words:'Library Garden'},
    {at:25.5,seconds:5.5,name:'Koerner Library',words:'Glass at sunset'},
    {at:35,seconds:5.5,name:'Main Mall',words:'Under 214 red oaks'},
    {at:FLIGHT+.5,seconds:5,name:'To the Rose Garden',words:'Only its end is loaded ahead'},
    {at:61.5,seconds:6.5,name:'Rose Garden',words:'The sea and the mountains to the north',arrival:true},
  ],
  // The one reflection map a phone has, by stretch: the pool's own for as long
  // as water or the Learning Centre is in the picture, Koerner's from the
  // moment the camera looks north over the garden (no glass and no water near
  // in that picture) until it has turned up the mall, then the nearest, as on
  // a walk.
  maps:[{at:0,hold:{x:C[0],z:C[1]}},{at:20,hold:{x:P4[0],z:P4[1]}},{at:34,hold:null}],
  // Seconds by which the point the walk loads around runs ahead of the camera
  // (film.js). None while the camera draws back from what it shows and looks
  // across the garden to its right; a second and a half from the moment it
  // looks where it goes, toward Koerner Library and then up the mall; none
  // again when the flight begins, which is to find its way unprepared.
  // At a runner's pace that is 6.4 m: no more than the 4 m by which a phone
  // keeps what lies around the camera wider than what it loads around the
  // point, and the 2.4 m the camera makes good in the 0.6 s before a phone
  // lets go of what it does not see. So nothing is fetched and dropped again.
  lead:[[0,0],[22,0],[26,1.5],[39,1.5],[FLIGHT,0]],
  // Where the fast part ends: from here on the camera is no faster than a visitor who runs (4.25 m/s).
  arrive:65.5,
  // What the film asks of the walk's loading beyond what a walker gets
  // (film.js lookAhead(), cues() and depart(); main.js keepStreet, ahead,
  // aimGround; terrain-cells.js aim()). On a phone on a slow line the court before Koerner
  // Library was shards over a dark bed and half of it black, and the flight
  // ended over ground of a few large triangles. So:
  // - From the first frame the packed files of the street along the pass are
  //   fetched in the order of the rail by one transfer of the film's own, and
  //   the ground within `ground` metres of the rail counts as near.
  // - The court is the one place on the way that is laid in loose pavers. Its
  //   eight files are named here. The two large ones are fetched with the
  //   first frame and stay. The six of small pieces are unpacked and stay from
  //   second `from`, when the fountain has left the picture and its fittings
  //   their allowance, until `until`, when the court is behind the camera.
  //   `court` says which corners are the court: metres along and east of Main
  //   Mall as in M above, and metres above the sea. On a phone its triangles
  //   are drawn only when all eight files are there (props.js keep()); until
  //   then the ground shows its own painted paving.
  // - At take-off the ground within `rest.ground` metres of where the camera
  //   comes to rest, and of what it looks at up to `rest.far` metres before
  //   it, counts as near (1.3 MB in 24 files), and the packed files of the
  //   street up to `rest.before` metres before the resting camera are fetched.
  //   Nothing between take-off and there is asked for ahead. The last picture
  //   stays `hold` seconds, and up to `rest.linger` more while that ground is
  //   missing.
  ground:44,
  street:{
    tiles:['props/0_-1_-1','props/0_-1_0','props/cells/1_-2_-1_4','props/cells/1_-1_-1_4','props/cells/1_-1_0_0',
      'props/cells/1_-2_0_0','props/cells/1_-1_0_1','props/cells/1_-1_-1_3'],
    from:14,until:40,
    court(x,y,z) {
      const dx=x+87.5, dz=z+70, s=.46947156*dx+.88294759*dz, off=.88294759*dx-.46947156*dz
      return s>=58.6 && s<=93.9 && off>=-5.45 && off<=13.35 && y>=89.15 && y<=89.75
    },
  },
  rest:{ground:120,far:240,before:60,linger:5}}

// Heights of the keys become heights in the world. `level` gives the ground at a
// datum, or nothing while that ground is not loaded. The rail is laid out again
// when a level changes. Returns what pose() takes as base.
export function settle(shot,level=()=>null) {
  const levels=shot.datums.map(datum=>datum.fixed ? datum.y : level(datum) ?? datum.y)
  if (!shot.levels || levels.some((y,i)=>y!==shot.levels[i])) {
    const ground=w=>{
      const i=Math.min(levels.length-2,Math.floor(w))
      return levels[i]+(levels[i+1]-levels[i])*(w-i)
    }
    shot.levels=levels
    shot.path=shot.keys.map(([x,z,h,w])=>[x,ground(w)+h,z])
    shot.rail=undefined
  }
  return 0
}
settle(take)
{
  const made=cruise=>{
    const list=paces(cruise)
    return list.slice(1).reduce((sum,[t,v],i)=>sum+(t-list[i][0])*(v+list[i][1])/2,0)
  }
  take.speed=paces((railLength(take)-made(0))/(made(1)-made(0)))
  take.rail=undefined
}

// What the result says of each part: how long, how far and how fast at most.
export function measured(part) {
  const i=take.parts.indexOf(part), to=take.parts[i+1]?.from ?? take.seconds
  let top=0, metres=0
  for (let s=part.from;s<to-1e-9;s+=.05) {
    const v=speedAt(take,s+.025)
    top=Math.max(top,v)
    metres+=v*Math.min(.05,to-s)
  }
  return {seconds:to-part.from,metres,top}
}

// Seconds the last picture stays before the result.
export const hold=3
export const length=take.seconds
