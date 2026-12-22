// Walk into covered spaces with the page's own collision code and data.
//   node tools/covered-test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { places, walkWorld } from './walk-world.mjs';

const { walker, footprints } = await import('../src/walk.js');
const { decodeCovered } = await import('../src/covered.js');
const file = gunzipSync(readFileSync(new URL('../public/ground/covered.bin',import.meta.url)));
const covered = decodeCovered(file.buffer.slice(file.byteOffset,file.byteOffset+file.length));
const walls = footprints(places.buildings);
const world = await walkWorld();
const solid = walker(world.camera,world,walls), open = walker(world.camera,world,walls,covered);

function advance(view,x,z,yaw,seconds) {
  assert(view.enter({x,z,yaw,pitch:0}),`Cannot stand at ${x}, ${z}`);
  const from = view.position.clone();
  for (let i=0;i<60*seconds;i++) view.update(1/60,0,1,false);
  return Math.hypot(view.position.x-from.x,view.position.z-from.z);
}

// Outline alone, then the least distance with the space below it open.
for (const [name,x,z,yaw,least] of [
  ['Michael Smith Laboratories plaza',283.35,233.46,2.160,9],
  ['AMS Nest concourse',240.65,4.94,-1.082,6],
  ['Robert H. Lee Alumni Centre door',259.88,118.52,-.982,4.5],
  ['Acadia Commonsblock arcade',1192.52,446.74,-2.649,12],
  ['UBC Farm market barn',1138.45,1787.54,-1.963,6],
  ['Pacific breezeway',1347.72,1493.29,-2.749,12],
  ['Residential School History porch',17.30,-25.89,1.963,4],
  ['Lawn on University Boulevard Lot',321.83,-25.09,-2.651,12],
  ['Ponderosa Commons East passage',-33.03,368.02,-1.083,8],
]) {
  await world.around(x,z);
  const before = advance(solid,x,z,yaw,9), after = advance(open,x,z,yaw,9);
  console.log(`${name}: ${before.toFixed(1)} m before, ${after.toFixed(1)} m now`);
  assert(before<2 && after>least,`${name} is closed`);
}

// Hollow shells stay closed, at any height.
for (const [name,x,z] of [
  ['UBC Tennis Centre',765.9,817.7],
  ['Student Recreation Centre studio',318.7,-151.1],
  ['Museum of Anthropology, Great Hall',-455,-272],
]) assert(!covered(x,z),`${name} is open`);

// The map's starting places do not move.
for (const place of places.places) {
  await world.around(place.x,place.z);
  assert(open.enter(place),place.name);
  const {x,y,z} = open.position;
  assert(solid.enter(place) && solid.position.distanceTo({x,y,z})<1e-6,place.name);
}
console.log('Covered spaces are open, hollow shells closed and starting places unchanged.');
