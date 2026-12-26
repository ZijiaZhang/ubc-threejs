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
const { binary, walkingStream } = await import('../src/assets.js');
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

// Two large files hold both places that a phone has during a walk: the steps
// come all the same. A file that fails does not end the request for the area.
{
  const foot = [-46.31,-44.25], middle = [-49.4,-49.9], file = '0_900_12.bin';
  await world.around(5000,5000);
  walkingStream(true);
  let free;
  const later = new Promise(done=>{ free = done; });
  for (const name of ['places.json','index.json']) held.set(name,later);
  const large = [binary('./places.json'),binary('./props/index.json')], area = world.around(...foot);
  assert(props.awaited(...middle),'Nothing is awaited');
  for (let i=0;i<100 && props.awaited(...middle);i++) await moment();
  assert(!props.awaited(...middle),'The steps wait behind large files');
  held.clear();
  free();
  await Promise.all([...large,area]);
  walkingStream(false);
  await world.around(5000,5000);
  const broken = Promise.reject(new Error('no line')), {warn} = console;
  broken.catch(()=>{});
  held.set(file,broken);
  console.warn = ()=>{};
  await world.around(...foot);
  console.warn = warn;
  assert(props.awaited(...middle),'A file that failed is not awaited');
  held.clear();
  console.log('The steps pass large files in the line; one that fails does not end the walk.');
}

// What is on its way for the view when the request for the area begins is not
// loaded a second time: the first mesh would stay in the scene for good.
{
  const far = [-32,-41], near = [4,-40], {camera} = world;
  await world.around(5000,5000);
  await world.around(...far);
  let seen, rest;
  held.set('props/',new Promise(done=>{ seen = done; }));
  camera.position.set(far[0],85,far[1]);
  camera.lookAt(near[0],82,near[1]);
  camera.updateMatrixWorld();
  props.stream(camera,false,false);
  await moment();
  held.set('props/',new Promise(done=>{ rest = done; }));
  const area = world.around(...near);
  await moment();
  seen();
  for (let i=0;i<20;i++) await moment();
  held.clear();
  rest();
  await area;
  for (let i=0;i<4;i++) await moment();
  const names = world.scene.children.map(mesh=>mesh.name).filter(name=>name.includes('props/'));
  assert(names.length>10,'No tiles');
  assert.equal(new Set(names).size,names.length,'Tiles are in the scene twice');
  console.log(`${names.length} tiles east of the clock tower, none loaded twice.`);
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
