// The film through the houses (?demo=inside), as data: one take of about a
// minute at sunset, near the ground. It starts under the whale in the Beaty
// museum, goes north on Main Mall under the oaks, past the windows of the
// bookstore, straight through the Alumni Centre and through the Barber Learning
// Centre, and rises over the fountain while it turns round, until it looks with
// the sun at the front of that house. The player is film.js, what it does for the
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
  level(236,180,86.95),       // 3 the bookstore, no key on it now
  level(286,108,86.641),      // 4 the Alumni Centre
  level(107,-88,85.05),       // 5 the learning centre at its east entrance
  level(71,-69,88.04),        // 6 and above the stair
]
const END=65.3

const keys=[
  // The lower floor of the museum: along under the whale from the back of the hall, up beneath its tail and out at the door.
  [209.3,411.2,2.09,0],[208.2,407.6,1.89,0],[206.7,403.6,1.79,0],[205.2,399.8,1.79,0],[203.5,396,2.04,0],[202.05,392,2.94,0],[201,387,4.74,0],
  [200.69,384.2,1.59,1],[200.83,381.29,1.77,1],[199.95,378.64,1.59,1],[197.51,376.83,1.6,1],
  // Between two oaks onto Main Mall and north under the crowns.
  [193.5,374.8,1.89,1],[186,373.4,7.16,2],[177,371.6,7.15,2],[167,369,7.21,2],[157,364.6,7.2,2],[148.5,357.5,7.03,2],[136.54,343.36,6.83,2],
  [128.58,330.6,6.77,2],[118.08,313.53,6.88,2],[106.08,293.86,7.21,2],[95.7,274.45,7.18,2],[89,258.75,6.85,2],
  // Round the circle into University Boulevard.
  [90,236,6.3,2],[100.7,219,6.01,2],[117.5,208,5.63,2],[138.6,200.4,5.21,2],[156.2,190.4,5.18,2],[172.6,180.8,4.35,2],[188,172.6,3.41,2],
  // Close by the windows of the bookstore and round over the plaza in one wide curve.
  [203,170,2.3,2],[213.5,171.4,1.54,2],[223.5,172.2,0.75,2],[233,171.4,0.64,2],[244,167.6,0.59,2],[256,161.6,0.22,2],[267,154,-0.05,2],
  [275.6,146.2,-0.17,2],[282,136,-0.3,2],[286,123.8,-0.37,2],[286.3,115.8,1.7,4],
  // Straight through the hall of the Alumni Centre, in from the plaza and out to the north.
  [285.64,111.43,1.66,4],[283.35,107.89,1.62,4],[280.95,103.51,1.6,4],[278.62,98.52,1.61,4],[277.04,94.82,1.64,4],[275.95,92.57,1.68,4],
  [273.97,89.09,1.81,4],
  // Along the west front of the Nest and between two rows of trees to the learning centre.
  [270,81.8,0.58,2],[258,71.8,0.63,2],[243.5,60,0.96,2],[230.5,42,0.37,2],[219,21,0.58,2],[209.5,5,0.5,2],[201,-9,0.63,2],[192,-25.5,0.56,2],
  [183,-41,0.37,2],[174,-55.5,0.18,2],[164.5,-67.5,-0.49,2],[153,-77.5,-0.87,2],[141,-84.8,-0.81,2],[128,-89.8,-1.65,2],[116.5,-91.1,1.7,5],
  [111.52,-89.74,1.8,5],
  // The east entrance, up over the stair in one slope, the long floor, the old hall and its stone portal.
  [106.63,-87.65,1.95,5],[103.34,-85.96,2.5,5],[99.46,-83.67,3.38,5],[94.65,-81,1.38,6],[90.77,-78.71,1.7,6],[88.03,-77.25,1.78,6],
  [84.68,-75.47,1.8,6],[80.92,-73.59,1.8,6],[76.99,-71.61,1.8,6],[71.64,-68.88,1.8,6],[65.28,-65.72,1.8,6],[59.28,-62.31,1.76,6],[52.7,-58.71,1.78,6],
  // Over the fountain and slowly up to the west, while the camera turns round to the sunlit front of the house it came from.
  [45.2,-54.71,2.1,2],[37,-50.2,3.2,2],[28,-45.8,5.6,2],[15,-40,10.8,2],[1,-34.4,17.6,2],[-15,-28.6,25.6,2],[-30,-23.6,32.6,2],[-42,-19.8,37.6,2],
  [-50.5,-17.2,40.7,2],[-54,-16.2,41.8,2],
]
// Metres a second, by the second.
const speed=[
  [0,3.2],[2.37,3.6],[4.63,3.7],[8.08,3.7],[10.06,5.2],[10.69,9],[11.94,18],[13.56,22],[14.99,25],[16.61,28],[22.48,28],[23.77,23],[24.84,15.5],
  [26.07,19],[28.27,16],[30.23,9.5],[31.78,6.6],[33.24,6],[35.03,7.5],[36.12,15],[37.76,27],[42.05,28],[43.99,21],[46.51,10.5],[47.65,8],[49.7,10],
  [51.76,10.8],[53.78,10.5],[56.09,14],[58.13,17],[60.46,14],[63.16,3],[65.3,0.5],
]
// Where the camera looks: [second, yaw, pitch, bank] in degrees, 0 is north, 90
// west. It leads the way by about a second, so that it is in a curve before the
// camera is, and leans a little into the curves outdoors.
const look=[
  [0,19.4,19.1,0],[0.5,19.9,20.3,0],[1,20.6,22,0],[1.5,21.3,24,0],[2,22,26,0],[2.5,22.2,27.7,0],[3,21.7,28.8,0],[3.5,20.7,29.5,0],[4,19.3,29.7,0],
  [4.5,17.5,29.2,0],[5,15.4,27.7,0],[5.5,13.4,24.9,0],[6,11.3,21,0],[6.5,9.1,16.2,0],[7,7.2,11.2,0],[7.5,7.5,6.6,0],[8,12.8,3.1,0],[8.5,24,1.1,0],
  [9,38.8,0.4,0],[9.5,53.5,0.5,0.1],[10,65,0.6,0.3],[10.5,71.9,0.6,0.7],[11,73.9,0.3,0.5],[11.5,71.5,0.1,-0.4],[12,65.5,0,-1.5],[12.5,57.3,-0.2,-2.8],
  [13,48.8,-0.2,-3.6],[13.5,41.6,-0.2,-3.4],[14,36.5,-0.1,-2.7],[14.5,33.5,0,-1.8],[15,31.8,0.1,-0.8],[15.5,30.5,0.2,-0.3],[16,28.4,0.1,-0.4],
  [16.5,24.2,-0.1,-0.9],[17,16.7,-0.3,-1.5],[17.5,5.2,-0.5,-2.6],[18,-9.7,-0.5,-3.9],[18.5,-26,-0.5,-4.7],[19,-41.3,-0.5,-4.9],[19.5,-53.2,-0.5,-4.7],
  [20,-60.3,-0.5,-3.8],[20.5,-62.7,-0.5,-1.6],[21,-62.7,-0.7,0.6],[21.5,-63.3,-1,1.1],[22,-66.6,-1.3,0],[22.5,-73.4,-1.7,-1.6],[23,-82.8,-1.9,-3.1],
  [23.5,-93.3,-2,-3.2],[24,-103.6,-1.9,-1.6],[24.5,-111.7,-1.7,0.7],[25,-113.3,-1.3,2.3],[25.5,-104.6,-1,2.8],[26,-87.2,-0.8,2.5],
  [26.5,-68.5,-0.6,2.1],[27,-54,-0.5,1.9],[27.5,-43.7,-0.4,2],[28,-35,-0.3,2.4],[28.5,-26.9,-0.1,2.6],[29,-19.2,0.3,2.2],[29.5,-11.6,0.8,1.7],
  [30,-3.6,1,1.4],[30.5,5.1,0.9,1.1],[31,13.9,0.5,0.6],[31.5,21.3,0.1,0.2],[32,25.6,0,0.1],[32.5,26.8,0,0],[33,26.2,0.1,0],[33.5,25.8,0.2,0],
  [34,26.4,0.3,0],[34.5,28.8,0.4,0.1],[35,33.1,0.4,0.4],[35.5,38.6,0.4,1.1],[36,43.4,0.3,1.9],[36.5,45.3,0.1,1.5],[37,43.4,0,-0.2],
  [37.5,39.2,-0.1,-2.1],[38,34.8,-0.1,-2.9],[38.5,31.8,-0.1,-2.2],[39,30.6,0,-0.9],[39.5,30.2,0,0],[40,30.1,0,0.1],[40.5,30.2,-0.1,-0.2],
  [41,31,-0.3,-0.1],[41.5,32.9,-0.4,0.4],[42,36.4,-0.6,1.2],[42.5,41.5,-0.7,2.1],[43,47.8,-0.7,2.8],[43.5,54.7,-0.6,3],[44,61.9,-0.6,2.9],
  [44.5,69.4,-0.5,2.7],[45,77.7,-0.2,2.4],[45.5,86.9,0.1,2.2],[46,96.5,0.3,2.2],[46.5,105.2,0.2,2],[47,111.8,0.1,1.2],[47.5,116.1,0,0.5],
  [48,118.2,0,0.1],[48.5,118.9,0,0],[49,118.8,0,0],[49.5,118.2,0,0],[50,117.6,0,0],[50.5,117.2,0,0],[51,117.2,0,0],[51.5,117.6,0,0],[52,118.1,0,0],
  [52.5,118.4,0,0],[53,118.5,0,0],[53.5,118.5,0,0],[54,118.5,0,0],[54.5,119,-0.1,0],[55,120.4,-0.2,0],[55.5,123.4,-0.4,0],[56,128.4,-0.8,0],
  [56.5,135.6,-1.4,0],[57,144.7,-2.1,0],[57.5,155.3,-2.9,0],[58,166.6,-3.8,0],[58.5,178.4,-4.7,0],[59,190.2,-5.6,0],[59.5,202.1,-6.5,0],
  [60,214,-7.4,0],[60.5,225.9,-8.3,0],[61,237.7,-9.2,0],[61.5,249.4,-10.1,0],[62,260.7,-10.9,0],[62.5,271,-11.6,0],[63,279.8,-12.2,0],
  [63.5,286.6,-12.6,0],[64,291.2,-12.8,0],[64.5,294,-12.9,0],[65,295.3,-13,0],[65.3,295.7,-13,0],
]

export const opening={place:12,light:'gold',pose:{x:206.75,z:403.6,yaw:.44,pitch:.3}}

export const take={id:'inside',seconds:END,datums,keys,look,
  fov:[[0,64],[10.1,60],[15,58],[19,63],[23.3,60],[26.1,58],[31.8,62],[35,60],[40,63],[45.7,60],[49.7,62],[53.8,60],[56.1,60],[END,56]],
  music:'./film/golden-hour.m4a',
  // On computers all of the way is made ready behind the title card and stays to the end.
  whole:true,
  parts:[{id:'pass',from:0,name:'Through the houses'}],
  captions:[
    {at:.6,seconds:3.6,name:'Beaty Biodiversity Museum',words:'The blue whale skeleton'},
    {at:14,seconds:3.6,name:'Main Mall',words:'Under the red oaks'},
    {at:23.2,seconds:3.4,name:'UBC Bookstore',words:'The windows on the plaza'},
    {at:31,seconds:3.8,name:'Robert H. Lee Alumni Centre',words:'Straight through the hall'},
    {at:46.5,seconds:4,name:'Irving K. Barber Learning Centre',words:'From the glass front to the old hall'},
    {at:60.7,seconds:4,name:'UBC Vancouver',words:'The learning centre and the Clock Tower in the last sun'},
  ],
  // Seconds by which the point the walk loads around runs ahead of the camera.
  lead:[[0,2],[15,2.5],[47.7,2],[55.4,1],[59.1,0],[END,0]],
  // Seconds of the rail along which the ground counts as near (within `ground` metres) and the street is asked for.
  window:20,ground:60,
  // The houses, see the head of film-stops.js.
  stops:[
    {name:'Beaty Biodiversity Museum',house:'BETY',fetch:-1,in:0,out:10.2,drop:END+1},
    {name:'Alumni Centre',house:'ALUM',fetch:-1,in:31.8,out:35,drop:END+1},
    {name:'Irving K. Barber Learning Centre',house:'IBLC',fetch:-1,in:47.7,out:53.8,drop:END+1},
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
  sub:'About a minute through three houses at sunset · rendered live on this device',
  live:{pass:'FILM'},
  result:{
    kicker:'film: golden hour, doors open',
    first:'The houses, the street and the first picture were made ready behind the title; the rest was fetched ahead of the camera.',
    pass:{title:'The take',curve:'The take',what:(ran,first)=>'Through three houses at sunset: '+ran+'. '+first+' Every frame is counted.'},
    doors:{title:'Doors',what:'When each house was there, and the camera at its door.'},
  },
}
