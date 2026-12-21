import assert from 'node:assert/strict';
import { PerspectiveCamera } from 'three';
import { readFileSync } from 'node:fs';
import { beatyPoint,beatyFloor } from '../src/beaty-walk.js';
import { walker,footprints } from '../src/walk.js';

// Exercise the same substep collision and height limits used by the browser.
// The only simulated surface is the level apron immediately outside the door.
globalThis.matchMedia=()=>({matches:true});
const {buildings}=JSON.parse(readFileSync('public/places.json'));
const world={
  ground:{sample:()=>({y:93.106,surface:'stone'})},
  trees:{blocked:()=>false}, props:{floor:()=>null,blocked:()=>false},
  buildings:{step:()=>null},
};
const view=walker(new PerspectiveCamera(),world,footprints(buildings));

function walk(x,y,z=0) {
  const p=beatyPoint(x,y,z);
  const dx=p.x-view.position.x,dz=p.z-view.position.z;
  view.yaw=Math.atan2(-dx,-dz);
  const distance=Math.hypot(dx,dz);
  const steps=Math.ceil(distance/.05);
  for(let i=0;i<steps;i++) view.update(distance/(steps*4.25),0,1,true);
  for(let i=0;i<100;i++) view.update(.016,0,0,false);
  const error=Math.hypot(view.position.x-p.x,view.position.z-p.z,view.position.y-p.landing);
  assert(error<.03,`Stopped short of museum position ${x}, ${y}, ${z} by ${error.toFixed(2)} m`);
}

const B=-4.10;
const trip=[
  [4.45,1.49],[4.45,-1.4],[5.62,-1.4],[5.62,-3.8],[5,-4.5],[5,-36.24],
  [-3.71,-36.451],[-5.32,-36.24],[-5.32,-33],[-5.32,-3.6,-2.10],
  [-3.38,-3.6,-2.10],[-3.38,-32.55,B],
];
// A visitor can hold forward from outside and pass both offset doors.
assert(view.enter(beatyPoint(3.51,5.8,0,.245)));
assert(!view.museum);
for(let i=0;i<160;i++) view.update(.016,0,1,true);
assert(view.museum && view.position.z>beatyPoint(5.85,-4).z);

assert(view.enter(beatyPoint(...trip[0])));
for(const p of trip) walk(...p);
assert(view.museum);
for(const p of [
  [-2.62,-36,B],[-2.62,-39.2,B],[4.82,-39.2,B],[4.82,-36,B],
  [1.28,-36.34,B],[.45,-32.55,B],[.45,-19.29,B],[-.524,-19.29,B],
  [.45,-19.29,B],[.45,-4.32,B],[72,-4.32,B],[72,-32.55,B],[-3.38,-32.55,B],
]) walk(...p);
for(const p of trip.reverse()) walk(...p);
assert(!view.museum);

// The underground collections below the courtyard have the same X/Z as a
// walkable exterior. A fresh surface jump must forget the basement height.
const below=beatyPoint(10,-4.32,B);
assert(view.enter(below));
assert(view.museum && view.position.y===below.landing);
assert(view.enter({...below,landing:undefined}));
assert(!view.museum && view.position.y>below.landing+4);

function floor(x,y,z) {
  const p=beatyPoint(x,y,z);
  return beatyFloor(p.x,p.z,z===undefined ? undefined : p.landing,.26);
}
for(const p of [[0,0,0],[3,-2.53,0],[3.7,-12,0],[6.3,-40,0],[0,-37.4,0],
  [4,-10,B],[69,-7,B],[27.8,-3.1,B],[0,-41,B]]) assert.equal(floor(...p),null);
assert.equal(floor(10,-4.32,B),89.006);
assert.equal(floor(10,-4.32),undefined);
assert.equal(floor(10,-4.32,0),undefined);
console.log('Beaty entrance, balcony, ramps, theatre, galleries and return verified');
