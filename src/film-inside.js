// The film through the houses (?demo=inside), as data: one take at sunset that
// starts beside the whale in the Beaty museum and goes on through the bookstore,
// the Alumni Centre and the Barber Learning Centre, and ends over Main Mall with
// the sun ahead. The player is film.js, what it does for the houses is
// film-stops.js, and how a rail is written is told at the head of film-rail.js.
//
// A key is [x, z, metres above the level, which level]. The levels (datums) are
// the floors, and one for the way outdoors. Inside a house a key is on the level
// of its floor: the walk takes its visitor to stand there (standing() of
// film-rail.js), and the floor mirrors by it. The keys indoors were measured
// against the triangles of the rooms; at the entrance of the learning centre
// there is half a metre to either side, so do not shift them there. After any
// change: tools/film-rail-test.mjs --film inside, tools/film-clearance.py.
import {settle,setPace,measured as measuredPart} from './film-take.js'

const level=(x,z,y)=>({x,z,y,fixed:true})
const datums=[
  level(208,411,89.01),       // 0 the museum's lower floor
  level(200,379,93.106),      // 1 its upper floor and the door
  level(150,150,88),          // 2 outdoors
  level(236,180,86.95),       // 3 the bookstore
  level(286,108,86.641),      // 4 the Alumni Centre
  level(107,-88,85.05),       // 5 the learning centre at its east entrance
  level(71,-69,88.04),        // 6 and above the stair
]
const END=157.7

const keys=[
  // The lower floor of the museum: beside the skull, under the ribs, up beneath the tail and out at the door.
  [208.39,411.48,6.15,0],[208.13,410.14,5.6,0],[207.6,408.5,3.2,0],[207.39,405.78,1.75,0],[206.22,401.87,1.6,0],[204.05,397.36,1.7,0],
  [202.15,392.71,2.3,0],[201,386.5,4.94,0],[200.69,384.65,1.8,1],[200.83,381.29,1.85,1],[199.95,378.64,1.55,1],[197.51,376.83,1.6,1],
  // The flight over Main Mall and the roofs of the laboratories, down East Mall to the bookstore.
  [195.51,374.27,6.91,2],[191.91,373.24,7.11,2],[186.12,374.5,7.31,2],[180.67,374.91,8.31,2],[174.73,373.31,13.51,2],[167.41,368.71,19.11,2],
  [158.77,361.41,24.11,2],[155.11,344.34,25.76,2],[164.68,315.47,31.76,2],[189.53,289.8,34.26,2],[223.44,268.37,33.76,2],[252.52,250.64,30.26,2],
  [268.14,231.01,26.26,2],[268.19,215.13,22.26,2],[263.9,204.95,17.6,2],[259.12,196.17,12.25,3],[254.96,188.75,5.65,3],[250.33,182.61,2.51,3],
  // In through the east window of the bookstore, along the glass, out through the north window.
  [246.6,181.99,2.01,3],[243.88,182.3,1.81,3],[240.56,182.14,1.96,3],[237.08,180.7,1.86,3],[233.97,181.68,1.61,3],[232.07,182.57,1.66,3],
  [230.17,181.44,1.91,3],[228.96,179.7,2.41,3],[227.56,175.57,1.86,2],
  // The hop over the plaza.
  [228.6,167.5,3.2,2],[232.5,156.5,4,2],[241,145,3.4,2],[249,133,2.2,2],[254.5,125,1.3,2],[259.81,120.69,2.2,4],
  // The west door of the Alumni Centre: the cafe, the stair, the east door.
  [263.15,118.46,1.8,4],[265.85,116.93,1.65,4],[268.33,114.35,1.6,4],[272.34,111.25,1.6,4],[276.18,110.17,1.6,4],[279.24,109.73,1.65,4],
  [281.68,109,1.7,4],[284.53,107.54,1.75,4],[287.22,106.22,1.8,4],[289.77,105.04,1.75,4],[293.48,103.07,1.7,4],[298.77,100.25,1.7,4],
  [302.13,99.32,1.65,4],[304.54,98.33,1.65,4],[306.77,97.19,1.9,4],[312,93.6,1.6,2],
  // Up beside the Nest and over the roofs to the learning centre.
  [324,93.6,4.8,2],[338,91.5,9.5,2],[350,78,16.5,2],[352,50,23.5,2],[340,20,29,2],[312,-5,32.5,2],[280,-31,34,2],[245,-59,34,2],[210,-84,33.5,2],
  [186,-99,32.5,2],[165,-109,32,2],[147,-113,30.5,2],[134,-112,27.8,2],[125,-109.5,19.5,2],[118.2,-106.5,12.95,5],[114.6,-100,6.45,5],
  [112.9,-94.7,3.15,5],[111.52,-89.74,1.8,5],[106.63,-87.65,1.6,5],
  // The east entrance, the stair, the long floor, the old hall and its stone portal.
  [103.33,-85.96,2,5],[99.45,-83.67,2.9,5],[94.65,-81,2.06,6],[90.77,-78.71,2.21,6],[88.03,-77.25,2.36,6],[84.67,-75.47,3.71,6],[80.92,-73.59,2.31,6],
  [76.99,-71.61,1.96,6],[71.64,-68.88,1.81,6],[65.28,-65.72,1.66,6],[59.28,-62.31,1.91,6],[52.7,-58.71,1.66,6],[49.62,-57.05,1.85,2],
  [45.2,-54.71,1.95,2],[38,-50.9,2.3,2],
  // Over the garden, up past the Clock Tower toward the sun.
  [30.5,-47,3.8,2],[20,-44,7.5,2],[6,-45,13.5,2],[-9,-53,20,2],[-32,-71,26,2],[-50,-83.6,28.5,2],
]
// Metres a second, by the second.
const speed=[
  [0,0.5],[4.05,1.7],[5.65,2.2],[16.17,2.2],[19,2.2],[20.27,2.6],[27.51,16],[36.1,17],[44.46,3.4],[46.71,2.5],[52.88,2.3],[55.16,3.5],[58.49,8.5],
  [60.18,8.5],[65.45,3.3],[73.94,2.7],[80.68,3],[82.65,3.2],[89.18,14],[97.75,19],[104.2,17],[108.15,11],[114.79,3],[116.72,2.6],[121.62,3.2],
  [129.44,3.6],[135.77,3.2],[143.67,10],[157.7,0],
]
// Where the camera looks: [second, yaw, pitch] in degrees, 0 is north, 90 west.
const look=[
  [0,17.4,-9.8],[1,17.6,-10],[2,18.2,-8.3],[3,19.3,-3.3],[4,21.1,3.5],[5,23.2,9.2],[6,25.3,13],[7,26.6,15.2],[8,26.3,16.9],[9,24.4,18.7],
  [10,21.9,20.2],[11,19.4,21.2],[12,17.3,21.1],[13,15.5,19.4],[14,14.1,15.9],[15,13.5,10.3],[16,15.8,3.8],[17,23.7,-0.1],[18,36.7,-0.4],[19,50.3,1.3],
  [20,60.5,3.5],[21,65.9,5.8],[22,63.9,7.6],[23,54.3,8],[24,42.4,5.8],[25,32.7,1.4],[26,26,-2.4],[27,21,-4.1],[28,16.6,-4.8],[29,12.8,-5.3],
  [30,9.5,-6],[31,6.3,-6.9],[32,2.8,-8],[33,-0.8,-9.1],[34,-3.4,-10.4],[35,-3.3,-11.9],[36,0.4,-13.7],[37,7.7,-16.3],[38,18.3,-19.3],[39,30,-21.6],
  [40,41.2,-21.4],[41,52.2,-18],[42,62.5,-12.7],[43,71,-8.1],[44,77.1,-5],[45,79.6,-2.9],[46,77.8,-1.5],[47,73.2,-0.9],[48,68.1,-0.5],[49,62.7,0.4],
  [50,55.3,1.6],[51,44.3,2.6],[52,32,3.1],[53,21.4,2.7],[54,11.5,1.7],[55,1.3,0.5],[56,-8.4,-0.6],[57,-17.4,-1.6],[58,-25.5,-2.3],[59,-31.7,-2.6],
  [60,-35.9,-2.8],[61,-40.1,-2.9],[62,-45,-3],[63,-49.8,-2.9],[64,-53.2,-2.6],[65,-54.6,-2.3],[66,-54.7,-1.8],[67,-54.7,-1.2],[68,-56.8,-0.6],
  [69,-61.8,-0.2],[70,-67.8,0.3],[71,-72,1],[72,-73.7,2.2],[73,-74,3.6],[74,-73.6,5.1],[75,-72.4,6.3],[76,-70.5,6.6],[77,-68,5.7],[78,-66.6,4.2],
  [79,-66.7,2.8],[80,-67,2.2],[81,-65.7,2.4],[82,-61.5,3.9],[83,-55.7,6.3],[84,-50.1,9],[85,-43.3,10.6],[86,-32.9,10.7],[87,-19.5,9.1],[88,-5.7,6.5],
  [89,6.3,3.6],[90,15.9,1],[91,23.3,-1.1],[92,29,-2.9],[93,34,-4.4],[94,39.1,-5.6],[95,44.2,-6.5],[96,49.3,-7.2],[97,54.8,-7.8],[98,60.7,-8.5],
  [99,67.2,-9.1],[100,73.9,-9.8],[101,80.8,-10.6],[102,88,-11.6],[103,95.7,-12.6],[104,103.5,-13.9],[105,111.1,-15.6],[106,117.9,-17.8],
  [107,123.8,-20.5],[108,129.1,-22.9],[109,134.1,-23.2],[110,137.9,-20.3],[111,138.7,-15.1],[112,135.6,-9.1],[113,129.6,-3.8],[114,123.2,0.5],
  [115,118.9,3.9],[116,118.1,7.1],[117,119,10.1],[118,119.5,12.7],[119,119.7,13.8],[120,120.4,12.3],[121,122.2,8.3],[122,124.7,3.4],[123,126.5,-0.6],
  [124,125.9,-3.2],[125,122.9,-4.7],[126,119.7,-4.1],[127,117.7,-2.3],[128,116.9,-0.9],[129,116.9,0],[130,117.3,0.8],[131,117.9,1.6],[132,118.2,2.1],
  [133,118.3,2.7],[134,118.4,3.5],[135,118.4,4.6],[136,117.7,5.7],[137,115.8,6.9],[138,112,8.7],[139,105.8,10.5],[140,97,11.2],[141,86.4,10],
  [142,76.3,7.5],[143,68.4,4.8],[144,63.3,2.5],[145,60.4,0.9],[146,58.8,-0.3],[147,58,-1.1],[148,57.6,-1.7],[149,57.3,-2.1],[150,57.2,-2.4],
  [151,57.1,-2.7],[152,57.1,-2.8],[153,57,-2.9],[154,57,-3],[155,57,-3],[156,57,-3],[157,57,-3],[157.7,57,-3],
]

export const opening={place:12,light:'gold',pose:{x:208.39,z:411.48,yaw:.3,pitch:-.05}}

export const take={id:'inside',seconds:END,datums,keys,look,
  fov:[[0,58],[18,60],[24.1,54],[40.7,52],[46.7,60],[53.8,60],[58.5,54],[63.6,54],[68.8,60],[81.8,60],[87.8,54],[111.8,52],[119.8,60],[136.9,60],[142.1,54],[END,50]],
  parts:[{id:'pass',from:0,name:'Through the houses'}],
  captions:[
    {at:1.5,seconds:6,name:'Beaty Biodiversity Museum',words:'The blue whale skeleton'},
    {at:41.3,seconds:6,name:'UBC Bookstore',words:'Along the shelves by the windows'},
    {at:64.5,seconds:6,name:'Robert H. Lee Alumni Centre',words:'The hall and the cafe'},
    {at:113.8,seconds:6,name:'Irving K. Barber Learning Centre',words:'From the glass front to the old hall'},
  ],
  // Seconds by which the point the walk loads around runs ahead of the camera.
  lead:[[0,0],[4,1.5],[22.5,2.5],[44.5,1.5],[85,1.5],[95.6,2.5],[118.2,1.5],[140.9,2.5],[END,0]],
  // Seconds of the rail along which the ground counts as near (within `ground` metres) and the street is asked for.
  window:12,ground:44,
  // The houses, see the head of film-stops.js.
  stops:[
    {name:'Beaty Biodiversity Museum',house:'BETY',fetch:-1,in:0,out:20.3,drop:26.3},
    // The bookstore is not a ground floor of its own: the shop is in the files of
    // the street. Its doors stand shut, the camera goes through two window bays.
    {name:'Bookstore',outline:'BOOK',tiles:['props/0_2_1'],fetch:16.3,in:46.7,out:52.9,drop:57.9},
    {name:'Alumni Centre',house:'ALUM',fetch:36.1,in:67.3,out:82.7,drop:88.7},
    {name:'Irving K. Barber Learning Centre',house:'IBLC',fetch:71.9,in:116.6,out:136.3,drop:END+1},
  ],
}
settle(take)
setPace(take,share=>speed.map(([t,v])=>[t,v*share]))

export const measured=part=>measuredPart(take,part)
// Seconds the last picture stays before the result.
export const hold=3
export const length=take.seconds

// What is said on the page: the title card, the corner while it plays, the result (film-result.js).
export const words={
  title:'Golden Hour, Doors Open',
  card:'Golden Hour, Doors Open',
  sub:'One take through four houses at sunset · rendered live on this device',
  live:{pass:'FILM'},
  result:{
    kicker:'film: golden hour, doors open',
    first:'The first picture and the first house were ready; everything after that was fetched ahead of the camera.',
    pass:{title:'The take',curve:'The take',what:(ran,first)=>'Through four houses at sunset: '+ran+'. '+first+' Every frame is counted.'},
    doors:{title:'Doors',what:'When each house was there, and the camera at its door.'},
  },
}
