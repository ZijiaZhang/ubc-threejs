// The steps built with the ground of 2025 carry a visitor on a phone, whatever
// is still on its way. The ground below them was dug out, so a flight that is
// drawn without its collision lets one walk through under the treads.
//   node tools/new-steps-test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
Object.defineProperty(globalThis,'navigator',{configurable:true,value:{platform:'iPhone',maxTouchPoints:5,
  userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X)'}});
const { places, walkWorld } = await import('./walk-world.mjs');
const { mobile } = await import('../src/device.js');
const { walker, footprints } = await import('../src/walk.js');
const { decodeCovered, decodeBarriers } = await import('../src/covered.js');
assert(mobile);
const table = name => new Uint8Array(gunzipSync(readFileSync(new URL(`../public/ground/${name}.bin`,import.meta.url)))).buffer;

// A file can be held back on its way.
const online = globalThis.fetch, held = new Map();
globalThis.fetch = async (url,...rest) => {
  for (const [name,free] of held) if (String(url).includes(name)) await free;
  return online(url,...rest);
};
const world = await walkWorld(), { props, ground } = world;
const view = walker(world.camera,world,footprints(places.buildings),
  {covered:decodeCovered(table('covered')),barrier:decodeBarriers(table('barriers'))});
function walk(to,seconds) {
  for (let i=0;i<60*seconds;i++) {
    const dx = to[0]-view.position.x, dz = to[1]-view.position.z;
    if (Math.hypot(dx,dz)<.3) return true;
    view.yaw = Math.atan2(-dx,-dz);
    view.update(1/60,0,1,false);
  }
  return false;
}
const moment = () => new Promise(done=>setTimeout(done,50));

// The files of a flight, its foot and its top, and a place from which the files
// come in at more than 17 m, where a phone keeps no collision of other tiles.
for (const {name,files,foot,top,from,rise} of [
  {name:'Library Garden, east of the clock tower',files:['0_900_12'],foot:[-46.31,-44.25],top:[-52.44,-55.54],from:[-46,-12],rise:3.8},
  {name:'Anthropology and Sociology',files:['0_900_3','0_900_7'],foot:[-264.7,-350.08],top:[-255.12,-331.65],from:[-230,-350],rise:4.05},
]) {
  // First with the file on its way: wait in front of the pit, then go up.
  let free;
  const later = new Promise(done=>{ free = done; });
  for (const file of files) held.set(file+'.bin',later);
  const area = world.around(...foot);
  for (let i=0;i<200 && ground.sample(...foot)===null;i++) await moment();
  assert(view.enter({x:foot[0],z:foot[1],yaw:0,pitch:0}),`${name}: cannot stand at the foot`);
  const start = view.position.y;
  assert(!walk(top,12),`${name}: walks on before the steps are there`);
  assert(view.position.y>start-.4,`${name}: walks down into the pit`);
  assert(props.awaited((foot[0]+top[0])/2,(foot[1]+top[1])/2),`${name}: nothing is awaited`);
  held.clear();
  free();
  await area;
  assert(walk(top,20),`${name}: stays in front of the steps when they are there`);
  for (let i=0;i<60;i++) view.update(1/60,0,0,false);
  assert(Math.abs(view.position.y-start-rise)<.15,`${name}: ends at ${(view.position.y-start).toFixed(2)} m`);

  // Then from far away: it carries from the moment it is there.
  await world.around(5000,5000);
  await world.around(...from);
  let on = 0;
  for (let i=1;i<20;i++) {
    const x = foot[0]+(top[0]-foot[0])*i/20, z = foot[1]+(top[1]-foot[1])*i/20;
    assert(!props.awaited(x,z),`${name}: still awaited`);
    if (props.floor(x,z,ground.sample(x,z)?.y ?? null,Infinity)>(ground.sample(x,z)?.y ?? -Infinity)+.3) on++;
  }
  assert(on>3,`${name}: drawn, but carries nobody (${on} of 19)`);
  console.log(`${name}: waits for the file, then up ${rise} m; carries from afar`);
}

// Spots on the map that lie close to a rail or on the seat rows: beside or on
// the steps, never in the hollow below them.
for (const [name,x,z] of [
  ['Ponderosa Commons North',-168.1,339.9],['Ponderosa Commons East',-28.15,305.45],
  ['Thunderbird Selkirk',342.15,793.95],['Thunderbird Hazelton',200.6,851.25],
  ['Earth and Ocean Sciences',136.1,497.25],
]) {
  await world.around(x,z);
  assert(view.enter({x,z,yaw:0,pitch:0}),`${name}: cannot arrive`);
  const p = view.position, away = Math.hypot(p.x-x,p.z-z);
  assert(!props.buried(p.x,p.z,p.y),`${name}: lands below the steps`);
  assert(away<3,`${name}: lands ${away.toFixed(1)} m away`);
}
console.log('Arrivals on five flights stand on or beside them.');
