// The film through the houses (?demo=inside), as data: one take at sunset that
// goes in at one door and out at another. The player is film.js, what it does
// for the houses is film-stops.js, and how a rail is written is told at the head
// of film-rail.js and film-shots.js.
//
// PROVISIONAL: this rail was made to build the player on, through the Alumni
// Centre and into the bookstore. The places and the camera moves of the film
// are still to be chosen.
//
// A key is [x, z, metres above the level, which level]. The levels (datums) are
// the floors and the paving; a number between two of them is the slope between.
// Inside a house a key has to be on the level of its floor: the walk takes its
// visitor to stand there (standing() of film-rail.js), and the floor mirrors by it.
import {settle,setPace,measured as measuredPart} from './film-take.js'

const alumni={x:286,z:108,y:86.641,fixed:true}        // the floor of the Alumni Centre, and the paving at its doors
const plaza={x:251,z:132,y:86.3,fixed:true}           // the paving on the way
const shop={x:236,z:180,y:86.95,fixed:true}           // the bookstore's floor
const END=49
const NORTH=[236.3,86.7,176.6,239.15,90.25,178.16]    // the bay of the bookstore's north door

const keys=[
  // The south door of the Alumni Centre, the second of the two pairs.
  [290.5,133.5,2.1,.35],[288.6,124,1.9,.2],[287,116,1.7,0],[286.15,111.4,1.6,0],
  // Into the hall, round to the west and along the front of the cafe to its own door.
  [285.2,108.2,1.6,0],[282.6,108.3,1.6,0],[279.6,109.5,1.6,0],[275.6,109.9,1.6,0],[272.2,111,1.6,0],[270.1,113,1.6,0],[268.2,115,1.6,0],[266.6,116.4,1.6,0],
  [265.2,117.05,1.6,0],[263,118.4,1.7,.1],
  // Over the plaza to the north door of the bookstore.
  [256.5,125,2.1,1],[246,140,2.4,1],[237,155,2.2,1.2],[233.6,166,1.9,1.8],[236.1,174.3,1.62,2],[237.55,177.1,1.55,2],
  // Along the glass, between it and the counter.
  [237.2,179.3,1.55,2],[234.6,181.2,1.55,2],[230.5,183.3,1.55,2],[226.8,185.3,1.55,2],
]

// By the second. The pace over the plaza is the one free number.
const paces=cruise=>[[0,.7],[3,2.6],[7,2.4],[10,1.9],[22,2.1],[25,2.6],[28,cruise],[33,cruise],[37,2.4],[40,1.7],[46,1.3],[END,0]]

export const opening={place:10,light:'gold',pose:{x:290.5,z:133.5,yaw:.19,pitch:.02}}

export const take={id:'inside',seconds:END,datums:[alumni,plaza,shop],keys,
  gaze:[[0,[285,90,105]],[7,[284.5,88.6,100]],[11,[285.5,88.8,98]],[14,[279,88.4,101]],[17,[269,88.1,106]],[21,[262,88,112]],[25,[251,88,128]],
    [30,[237,88.5,172]],[37,[237.8,88.4,181]],[41,[230,88.2,184.6]],[END,[222,88.2,186.5]]],
  gazeShare:[[0,1],[END,1]],
  ahead:6,
  fov:[[0,50],[8,56],[23,58],[28,50],[36,54],[END,58]],
  parts:[{id:'pass',from:0,name:'Through the houses'}],
  captions:[
    {at:.8,seconds:5.5,name:'Robert H. Lee Alumni Centre',words:'The hall and the cafe'},
    {at:31,seconds:5.5,name:'UBC Bookstore',words:'University Boulevard'},
  ],
  // Seconds by which the point the walk loads around runs ahead of the camera.
  lead:[[0,0],[2,1.5],[24,1.5],[28,2.5],[36,1.5],[END,0]],
  // Seconds of the rail along which the ground counts as near (within `ground` metres) and the street is asked for.
  window:12,ground:44,
  // The houses, see the head of film-stops.js.
  stops:[
    {name:'Alumni Centre',house:'ALUM',fetch:0,in:10.2,out:24,drop:30},
    // Not a ground floor of its own: the shop is in the files of the street. The
    // door stands shut there, half in the shell and half in the file with the shop.
    {name:'Bookstore',outline:'BOOK',tiles:['props/0_2_1'],fetch:12,in:38.2,out:END+1,drop:END+1,
      open:[{tile:'props/0_2_1',box:NORTH},{shell:'VBL10065',box:NORTH}]},
  ],
}
settle(take)
setPace(take,paces)

export const measured=part=>measuredPart(take,part)
// Seconds the last picture stays before the result.
export const hold=3
export const length=take.seconds

// What is said on the page: the title card, the corner while it plays, the result (film-result.js).
export const words={
  title:'Film: inside at sunset',
  card:'Campus Walk · inside at sunset',
  sub:'One take through the ground floors · rendered live on this device',
  live:{pass:'FILM'},
  result:{
    kicker:'film: inside at sunset',
    first:'The first picture and the first house were ready; everything after that was fetched ahead of the camera.',
    pass:{title:'The take',curve:'The take',what:(ran,first)=>'Through the ground floors at sunset: '+ran+'. '+first+' Every frame is counted.'},
    doors:{title:'Doors',what:'When each house was there, and the camera at its door.'},
  },
}
