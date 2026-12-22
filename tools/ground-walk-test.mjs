// Walk stairs, decks, bridges and obstacles with the page's own collision
// code and data.
//   node tools/ground-walk-test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { places, walkWorld } from './walk-world.mjs';

const { walker, footprints } = await import('../src/walk.js');
const { decodeCovered, decodeBarriers } = await import('../src/covered.js');
const table = name => new Uint8Array(gunzipSync(readFileSync(new URL(`../public/ground/${name}.bin`,import.meta.url)))).buffer;
const world = await walkWorld();
const view = walker(world.camera,world,footprints(places.buildings),
  {covered:decodeCovered(table('covered')),barrier:decodeBarriers(table('barriers'))});

// Steer through the points and return how many were reached.
async function follow(points,landing) {
  const [[x,z],...rest] = points;
  await world.around(x,z);
  assert(view.enter({x,z,yaw:0,pitch:0,landing}),`Cannot stand at ${x}, ${z}`);
  let reached = 0;
  for (let i=0;i<1800 && reached<rest.length;i++) {
    if (i%60===0) await world.around(view.position.x,view.position.z);
    const dx = rest[reached][0]-view.position.x, dz = rest[reached][1]-view.position.z;
    if (Math.hypot(dx,dz)<.5) { reached++; continue; }
    view.yaw = Math.atan2(-dx,-dz);
    view.update(1/60,0,1,false);
  }
  return reached===rest.length;
}

// Treads and decks far above the terrain, and decks over water, both ways.
for (const [name,...points] of [
  ['Library Garden Stair C',[-16.47,11.62],[-8.4,26.8]],
  ['Rose Garden east plaza steps',[-166.97,-278.58],[-159.4,-264.4]],
  ['Barber service steps',[124.4,-29.2],[129.6,-30.7]],
  ['Nitobe bridge',[-444,66.1],[-438,67.9],[-433.5,70.2],[-429.6,71.4]],
  ['Wordsworth boardwalk',[1287.8,1614.35],[1299.5,1618.9]],
]) {
  assert(await follow(points),`${name}: cannot cross`);
  assert(await follow(points.toReversed()),`${name}: cannot return`);
  console.log(`${name}: open both ways`);
}

// Terrain is cut out below these canopies. The canopy is not the floor.
for (const [name,...points] of [
  ['Continuing Studies passage',[-80.6,415.5],[-80.79,422]],
  ['Building Operations passage',[-42.6,487.6],[-42.8,494.4]],
]) {
  assert(await follow(points),`${name}: cannot enter`);
  console.log(`${name}: open`);
}

// Obstacles met at an angle turn the visitor instead of holding them.
for (const [name,x,z,landing,yaw] of [
  ['Irving K. Barber plaza',35.205,-43.537,86.44,3.11],
  ['Main Mall South',-29.427,35.819,89.62,5.831],
  ['Bookstore wall',251.999,188.706,87.11,2.95],
]) {
  await world.around(x,z);
  assert(view.enter({x,z,yaw,pitch:0,landing}),`Cannot stand at ${name}`);
  const from = view.position.clone();
  for (let i=0;i<90;i++) view.update(1/60,0,1,false);
  const moved = Math.hypot(view.position.x-from.x,view.position.z-from.z);
  console.log(`${name}: ${moved.toFixed(1)} m along the obstacle`);
  assert(moved>1,`${name} holds the visitor`);
}

// Pools stay closed and planting is not a staircase.
await world.around(29.68,-45.45);
assert(!view.enter({x:29.68,z:-45.45,yaw:0,pitch:0}) || Math.hypot(view.position.x-29.68,view.position.z+45.45)>1,'Buck Fountain is open');
const { props, ground } = world;
await world.around(-190.6,-251.2);
// The laurels here stand .8 m above their soil.
const soil = ground.sample(-190.6,-251.2).y+3.73;
assert(Math.abs(props.floor(-190.6,-251.2,soil-3.73,soil+.7)-soil)<.05,'The laurels can be climbed');
console.log('Stairs, decks and bridges are open; pools and planting are not.');
