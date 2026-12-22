// Walk into covered spaces, and against railings and garden walls, with the
// page's own collision code and data.
//   node tools/covered-test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { places, walkWorld } from './walk-world.mjs';

const { walker, footprints } = await import('../src/walk.js');
const { decodeCovered, decodeBarriers } = await import('../src/covered.js');
function table(name) {
  const file = gunzipSync(readFileSync(new URL(`../public/ground/${name}.bin`,import.meta.url)));
  return file.buffer.slice(file.byteOffset,file.byteOffset+file.length);
}
const covered = decodeCovered(table('covered')), barrier = decodeBarriers(table('barriers'));
const walls = footprints(places.buildings);
const world = await walkWorld();
// The page starts without the barriers and loads them on the way.
let late = false;
const solid = walker(world.camera,world,walls);
const open = walker(world.camera,world,walls,{covered,barrier:(x,z,y)=>!late && barrier(x,z,y)});
const ghost = walker(world.camera,world,walls,{covered});

function advance(view,x,z,yaw,seconds) {
  assert(view.enter({x,z,yaw,pitch:0}),`Cannot stand at ${x}, ${z}`);
  const from = view.position.clone();
  assert(Math.hypot(from.x-x,from.z-z)<.01,`No longer lands at ${x}, ${z}`);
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

// Railings, columns and garden walls outside the outlines stop a visitor, who
// used to walk through them.
for (const [name,x,z,yaw] of [
  ['Totem Park terrace railing',76.33,1017.47,1.571],
  ['Botanical Garden workshop railing',433.76,1335.73,0],
  ['Botanical Garden reception railing',189.7,1416.85,3.142],
  ['Vista Point corner',969.86,562.22,2.356],
  ['Farm Centre railing',987.09,1688.42,4.712],
  ['Botanical Garden pavilion post',479.4,1523.15,.785],
  ['Larkspur House porch',1423.96,1504.92,3.927],
  ['Earth and Ocean Sciences wing',116.89,476.43,3.927],
  ['Greenwood Commons low wall',980.9,699.21,4.712],
  ['Orchard Commons garden wall',184.41,650.52,3.142],
]) {
  await world.around(x,z);
  const before = advance(ghost,x,z,yaw,3), after = advance(open,x,z,yaw,3);
  console.log(`${name}: ${before.toFixed(1)} m before, ${after.toFixed(1)} m now`);
  assert(before>4 && after<1.3,`${name} does not stop anyone`);
}

// Whoever lands from the map in a fenced yard or beside a closed wall must be
// able to get away, also if the barriers arrive after that, as far as without
// any barriers.
for (const [name,x,z,closed] of [
  ['Yard at TRIUMF',1679.5,2132.3,true],
  ['Yard at FPInnovations',679.3,1084.3,true],
  ['Yard at Yu',1279.9,1483.1,true],
  ['Chemical and Biological Engineering yard',492.5,481.1],
  ['Ground below the Henry Angus terrace',9.1,234.1],
  ['Planters at Legacy',436.1,1027.1],
  ['Strip beside the National Soccer Development Centre',1034.1,1045.9],
  ['Corner of the Old Barn Community Centre',418.3,884.3],
  ['Pathways East',1497.9,1376.9],
  ['Shed at Fraternity Village',1132.1,789.9],
]) for (const arriving of [false,true]) {
  await world.around(x,z);
  let far = 0, free = 0;
  for (let k=0;k<24 && (k<12 || far<12);k++) {
    const view = k<12 ? open : ghost;
    late = arriving;
    assert(view.enter({x,z,yaw:0,pitch:0}),name);
    late = false;
    const from = view.position.clone(), away = () => Math.hypot(view.position.x-from.x,view.position.z-from.z);
    const walk = (yaw,seconds) => {
      const {x,z} = view.position;
      view.yaw = yaw;
      for (let i=0;i<60*seconds;i++) view.update(1/60,0,1,true);
      return Math.hypot(view.position.x-x,view.position.z-z);
    };
    if (closed && !arriving && k<12) assert(barrier(from.x,from.z,from.y),`${name}: starts on open ground`);
    for (let n=0;n<8 && away()<20;n++) {
      const turn = k*Math.PI/6+(n%2 ? .8 : -.8);
      if (walk(turn,2)>.1) continue;
      // Stopped at once. Some other way must be open.
      assert(Array.from({length:16},(_,i)=>walk(turn+i*Math.PI/8,.4)).some(d=>d>.3),
        `${name}: stuck at ${view.position.x.toFixed(2)}, ${view.position.z.toFixed(2)}`);
    }
    if (k<12) far = Math.max(far,away()); else free = Math.max(free,away());
  }
  console.log(`${name}${arriving ? ', barriers late' : ''}: gets ${far.toFixed(0)} m away`);
  assert(far>Math.min(12,.8*free),`${name}: a visitor gets only ${far.toFixed(1)} m away`);
}

// Mapped paths over the edge of a deck and a slab, and the stairs to a terrace
// that begin in the strip behind an outline.
for (const [name,...points] of [
  ['Vancouver School of Theology deck',[186.6,-392.3],[185.6,-394.3],[187.7,-395.3],[191.5,-388.2]],
  ['St. John Hospice slab',[487,1283.6],[481.9,1286.4],[480.9,1284.9],[479.7,1285.4]],
  ['Engineering Student Centre terrace',[338.3,534.1],[340.7,532.9],[343.9,531.1],[344.2,530.2],[343.9,529.4],
    [342.3,529.1],[340.9,526.5],[339.1,523.3],[338.1,522.3],[334.3,522.1],[332.1,517.3],[332.1,514.5]],
]) {
  await world.around(...points[0]);
  assert(open.enter({x:points[0][0],z:points[0][1],yaw:0,pitch:0}),name);
  let next = 1;
  for (let i=0;i<1800 && next<points.length;i++) {
    const dx = points[next][0]-open.position.x, dz = points[next][1]-open.position.z;
    if (Math.hypot(dx,dz)<.3) { next++; continue; }
    open.yaw = Math.atan2(-dx,-dz);
    open.update(1/60,0,1,false);
  }
  assert.equal(next,points.length,`${name}: stopped at ${open.position.x.toFixed(2)}, ${open.position.z.toFixed(2)}`);
  console.log(`${name}: open`);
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
console.log('Covered spaces are open, railings and hollow shells closed and starting places unchanged.');
