// The film through the houses (?demo=inside), as data: one take of about a
// minute at sunset, near the ground. It starts under the whale in the Beaty
// museum and goes north on Main Mall under the oaks, through the bookstore, the
// Alumni Centre and the Barber Learning Centre, and rises from the fountain
// until the campus lies below it. The player is film.js, what it does for the
// houses is film-stops.js, and how a rail is written is told at the head of
// film-rail.js.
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
const END=65

const keys=[
  // The lower floor of the museum: under the ribs of the whale, up beneath its tail and out at the door.
  [206.75,403.6,1.74,0],[205.3,399.8,1.64,0],[203.5,396,1.89,0],[202.05,392,2.89,0],[201,386.5,4.94,0],[200.69,384.65,1.8,1],[200.83,381.29,1.85,1],
  [199.95,378.64,1.55,1],[197.51,376.83,1.6,1],
  // Between two oaks onto Main Mall and north under the crowns.
  [193.5,374.8,1.89,1],[186,373.8,7.16,2],[177,372.6,7.17,2],[167,369.8,7.23,2],[157,366.6,7.21,2],[148.5,359.8,7.06,2],[140.26,348.18,6.84,2],
  [131.86,335.66,6.82,2],[120.62,317.84,6.89,2],[107.06,296.74,7.38,2],[95.26,274.69,7.29,2],[88.53,257.87,6.82,2],
  // Round the circle into University Boulevard.
  [89,236,6.3,2],[100,219,6.02,2],[117,208,5.54,2],[137,198,5.31,2],[155,188.5,5.39,2],[172,179.5,4.52,2],[188,171.6,3.41,2],[202,167.4,2.47,2],
  [214,168.4,1.75,2],[223.2,172.6,0.95,2],[228.3,177.2,1.07,2],
  // In through a north window of the bookstore, along the glass, out through the east window.
  [230.17,181.44,1.91,3],[232.07,182.57,1.66,3],[233.98,181.68,1.61,3],[237.08,180.7,1.86,3],[240.56,182.14,1.96,3],[243.88,182.3,1.81,3],
  [246.6,181.99,2.01,3],
  // Over the plaza to the south door of the Alumni Centre.
  [251,180.6,0.89,2],[257.5,175,0.61,2],[262,166,0.38,2],[266,154,0.3,2],[270.2,143.5,0.32,2],[276.3,132.5,0,2],[282,123.8,-0.26,2],
  [285.6,116.3,1.7,4],
  // The hall of the Alumni Centre, the front of the cafe and its own door.
  [286.15,111.4,1.6,4],[285,108.6,1.6,4],[282.6,108.2,1.6,4],[279.6,109.3,1.6,4],[275.6,109.9,1.6,4],[272.2,111.1,1.6,4],[268.33,114.35,1.6,4],
  [265.85,116.93,1.65,4],[264,117.9,1.7,4],
  // Past the Nest and down East Mall to the learning centre.
  [259.5,120,0.32,2],[252.5,121.5,0.18,2],[245,119,0.21,2],[237.5,111.5,0.24,2],[230.5,98.5,0.38,2],[222.5,80,0.48,2],[212.5,57,0.56,2],
  [202.5,32,0.66,2],[191.5,6,0.67,2],[181.2,-15,0.51,2],[170.5,-35,0.34,2],[159.8,-55,0.02,2],[150.3,-73.5,-0.73,2],[142.5,-84.3,-0.54,2],
  [134,-88.9,-1.28,2],[125,-91.2,-1.57,2],[118,-91.6,-1.51,2],[111.52,-89.74,1.8,5],
  // The east entrance, the stair, the long floor, the old hall and its stone portal.
  [106.63,-87.65,1.6,5],[103.34,-85.96,2,5],[99.46,-83.67,2.9,5],[94.65,-81,2.06,6],[90.77,-78.71,2.21,6],[88.03,-77.25,2.36,6],[84.68,-75.47,2.86,6],
  [80.92,-73.59,2.31,6],[76.99,-71.61,1.96,6],[71.64,-68.88,1.81,6],[65.28,-65.72,1.66,6],[59.28,-62.31,1.91,6],[52.7,-58.71,1.66,6],
  // Low over the fountain, past the Clock Tower, and in one turning climb backwards over Main Mall.
  [45.2,-54.71,1,2],[37,-49.8,0.2,2],[29.6,-45.4,0,2],[20,-40.8,0.7,2],[8,-37,3.5,2],[-5,-31.5,11,2],[-18,-21,25,2],[-27,-5,45,2],[-28,17,65,2],
  [-20,42,83,2],[-8,64,96,2],[0,77,102,2],[3.5,83.5,104,2],[4,84.4,104.2,2],
]
// Metres a second, by the second.
const speed=[
  [0,6.1],[1.23,7.41],[2.86,7.85],[3.98,8.72],[5.83,14.17],[9.21,13.08],[10.39,12.54],[12.71,27.25],[14.15,32.7],[15.52,29.43],[16.97,29.43],
  [19.27,20.71],[22.32,8.07],[23.58,6.32],[25.01,8.28],[26.95,18.53],[28.14,21.8],[30.17,9.16],[31.24,5.89],[33.22,7.63],[34.25,9.16],[35.86,18.53],
  [38.56,33.79],[42.23,33.79],[44.74,14.17],[45.79,8.94],[47.79,9.81],[49.9,10.68],[51.91,10.68],[54.16,13.08],[55.43,23.98],[56.77,32.7],
  [58.46,34.88],[60.63,20.71],[62.85,0.98],[65,0],
]
// Where the camera looks: [second, yaw, pitch, bank] in degrees, 0 is north, 90
// west. It leads the way by about a second, so that it is in a curve before the
// camera is, and leans a little into the curves outdoors.
const look=[
  [0,23.9,32,0],[0.5,22,31.5,0],[1,19.1,29.4,0],[1.5,16.6,25,0],[2,17,18.1,0],[2.5,23.4,10.6,0],[3,36.2,4.9,0],[3.5,52.3,1.9,0.1],[4,66.2,0.8,0.5],
  [4.5,74.5,0.5,0.6],[5,77,0.3,0.2],[5.5,75.4,0.1,-0.5],[6,70.9,0,-1],[6.5,64.2,-0.1,-1.3],[7,55.8,-0.3,-2.1],[7.5,47.4,-0.3,-2.7],[8,40.7,-0.3,-2.4],
  [8.5,36.5,-0.3,-1.5],[9,34.5,-0.2,-0.6],[9.5,33.5,0,-0.2],[10,32.9,0.1,-0.1],[10.5,32.6,0.2,-0.1],[11,32.2,0.3,0],[11.5,31.5,0.3,0],
  [12,29.6,0.2,-0.3],[12.5,25.7,-0.1,-1],[13,18.6,-0.3,-1.7],[13.5,7.3,-0.5,-2.7],[14,-7.9,-0.6,-3.8],[14.5,-24.9,-0.5,-4.6],[15,-40.4,-0.5,-4.7],
  [15.5,-51.8,-0.4,-4.2],[16,-58.5,-0.4,-2.9],[16.5,-61.4,-0.4,-1.3],[17,-62.4,-0.7,-0.2],[17.5,-63.4,-1,0.1],[18,-65.5,-1.4,-0.2],
  [18.5,-70.1,-1.6,-0.8],[19,-77.6,-1.8,-1.9],[19.5,-87.9,-1.8,-3.1],[20,-99.9,-1.7,-3.9],[20.5,-111.8,-1.4,-3.9],[21,-121.8,-1.1,-3],
  [21.5,-127.5,-0.9,-2.1],[22,-126.6,-0.9,-1.3],[22.5,-119,-0.9,-0.5],[23,-108.3,-0.5,-0.2],[23.5,-98.6,-0.1,0],[24,-90.2,0.1,0],[24.5,-79.9,0,0.1],
  [25,-66.2,-0.2,0.4],[25.5,-51,-0.4,1.6],[26,-37.8,-0.5,2.8],[26.5,-29,-0.4,3.1],[27,-25.4,-0.3,1.8],[27.5,-25.6,-0.3,-0.1],[28,-26.7,-0.2,-1.4],
  [28.5,-25.4,0.1,-1.3],[29,-18.5,0.6,-0.4],[29.5,-4,0.9,0.5],[30,17.9,0.9,0.6],[30.5,44.4,0.7,0.2],[31,70.1,0.4,0.1],[31.5,90.3,0.2,0],
  [32,104.2,0.1,0],[32.5,113.7,0.1,0],[33,118.9,0.1,0],[33.5,117.9,0.1,0],[34,109.3,0,-0.1],[34.5,94.1,0,-0.5],[35,75.1,0,-1.6],[35.5,56.3,0.1,-3.1],
  [36,41.2,0.1,-4.1],[36.5,31.3,0.2,-3.6],[37,26.2,0.1,-2.3],[37.5,23.9,0.1,-1.1],[38,23,0.1,-0.5],[38.5,22.9,0.1,-0.3],[39,23.4,0,0],
  [39.5,24.5,-0.1,0.5],[40,25.8,-0.2,1],[40.5,27,-0.3,1],[41,28.2,-0.4,0.7],[41.5,30.6,-0.5,0.3],[42,35.9,-0.6,0.5],[42.5,45.5,-0.7,1.8],
  [43,58.9,-0.6,3.4],[43.5,73.9,-0.4,4.2],[44,88.2,0.1,4],[44.5,100.2,0.9,3.3],[45,109,2,2.1],[45.5,114.7,3.5,0.9],[46,117.6,4.6,0.2],
  [46.5,118.8,4.7,0],[47,118.8,3.5,0],[47.5,118.3,1.8,0],[48,117.7,0.2,0],[48.5,117.2,-0.7,0],[49,117.1,-0.8,0],[49.5,117.4,-0.6,0],[50,117.9,-0.4,0],
  [50.5,118.4,-0.5,0],[51,118.7,-0.9,0],[51.5,119,-1.5,0],[52,119.3,-1.8,0],[52.5,119.5,-1.5,0.1],[53,118.9,-0.6,0],[53.5,117.1,1,-0.3],
  [54,114.5,3,-0.7],[54.5,111.2,4.7,-1],[55,105.6,5.3,-0.3],[55.5,95.3,4.1,0.9],[56,81,1.4,1.5],[56.5,67.4,-1.9,0.9],[57,57.7,-5.1,0.2],
  [57.5,51.5,-8,0],[58,47.1,-10.5,0],[58.5,43.4,-12.6,0],[59,40.1,-14.4,0],[59.5,37.5,-15.8,0],[60,35.4,-16.8,0],[60.5,33.9,-17.5,0],[61,32.8,-18,0],
  [61.5,32,-18.3,0],[62,31.5,-18.4,0],[62.5,31.2,-18.5,0],[63,31.1,-18.5,0],[63.5,31,-18.5,0],[64,31,-18.5,0],[64.5,31,-18.5,0],[65,31,-18.5,0],
]

export const opening={place:12,light:'gold',pose:{x:206.75,z:403.6,yaw:.44,pitch:.3}}

export const take={id:'inside',seconds:END,datums,keys,look,
  fov:[[0,62],[4,60],[10.4,58],[14.4,64],[20.9,60],[25,62],[30.7,62],[34.5,60],[39.5,64],[43.8,60],[47.8,62],[51.9,60],[56.1,60],[60.7,56],[END,55]],
  music:'./film/golden-hour.m4a',
  // On computers all of the way is made ready behind the title card and stays to the end.
  whole:true,
  parts:[{id:'pass',from:0,name:'Through the houses'}],
  captions:[
    {at:.6,seconds:3.6,name:'Beaty Biodiversity Museum',words:'The blue whale skeleton'},
    {at:9.4,seconds:3.6,name:'Main Mall',words:'Under the red oaks'},
    {at:22.3,seconds:3.6,name:'UBC Bookstore',words:'Along the shelves by the windows'},
    {at:29.7,seconds:3.8,name:'Robert H. Lee Alumni Centre',words:'The hall and the cafe'},
    {at:44.6,seconds:4,name:'Irving K. Barber Learning Centre',words:'From the glass front to the old hall'},
    {at:60.2,seconds:4,name:'UBC Vancouver',words:'Main Mall, the sea and the mountains'},
  ],
  // Seconds by which the point the walk loads around runs ahead of the camera.
  lead:[[0,2],[10.4,2.5],[45.8,2],[54.2,1],[59.1,0],[END,0]],
  // Seconds of the rail along which the ground counts as near (within `ground` metres) and the street is asked for.
  window:20,ground:60,
  // The houses, see the head of film-stops.js.
  stops:[
    {name:'Beaty Biodiversity Museum',house:'BETY',fetch:-1,in:0,out:4.1,drop:END+1},
    // The bookstore is not a ground floor of its own: the shop is in the files of
    // the street. Its doors stand shut, the camera goes through two window bays.
    {name:'Bookstore',outline:'BOOK',tiles:['props/0_2_1'],fetch:-1,in:22.9,out:25,drop:END+1},
    {name:'Alumni Centre',house:'ALUM',fetch:-1,in:30.7,out:34.5,drop:END+1},
    {name:'Irving K. Barber Learning Centre',house:'IBLC',fetch:-1,in:45.8,out:51.9,drop:END+1},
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
  sub:'About a minute through four houses at sunset · rendered live on this device',
  live:{pass:'FILM'},
  result:{
    kicker:'film: golden hour, doors open',
    first:'The houses, the street and the first picture were made ready behind the title; the rest was fetched ahead of the camera.',
    pass:{title:'The take',curve:'The take',what:(ran,first)=>'Through four houses at sunset: '+ran+'. '+first+' Every frame is counted.'},
    doors:{title:'Doors',what:'When each house was there, and the camera at its door.'},
  },
}
