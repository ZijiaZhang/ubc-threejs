// Walk through a ground floor built by GroundRooms.py in ubc-blender, before
// it is exported, and list what a visitor would notice:
//   node tools/room-check.mjs ALUM [--quiet]
// Run GroundRooms.py and "SliceShell.py ALUM cuts" first. It exits with 1 when
// a door does not open both ways or somebody passes a wall or fixed glass.
import { readFileSync, writeFileSync } from 'node:fs';
import { doorways, tryDoors } from './room-doors.mjs';

const { decks } = await import('../src/room-walk.js');
const code = process.argv[2], dir = `../ubc-blender/UBC_Campus/Build/Post/GroundShell/${code}/`;
const walk = JSON.parse(readFileSync(dir+'walk.json')), cuts = JSON.parse(readFileSync(dir+'cuts.json'));
const [ox,oy,oz] = [walk.origin[0],walk.floor,-walk.origin[1]], a = walk.turn*Math.PI/180;
const floor = decks({origin:[ox,oy,oz],walk}), radius = .26, cell = .1;
const place = (u,v)=>({x:ox+Math.cos(a)*u-Math.sin(a)*v,z:oz-Math.sin(a)*u-Math.cos(a)*v});
let bad = 0;
const say = (...text)=>console.log(...text), fail = (...text)=>{bad++; console.log('PROBLEM',...text);};

const doors = doorways(walk);

// Segments in the way, by square metre and level
const levels = cuts.map(({level,up,rows})=>{
  const grid = new Map();
  for (const row of rows) {
    const [,u0,v0,u1,v1] = row;
    for (let i=Math.floor(Math.min(u0,u1)-.1);i<=Math.max(u0,u1)+.1;i++) for (let j=Math.floor(Math.min(v0,v1)-.1);j<=Math.max(v0,v1)+.1;j++) {
      const k = i*4096+j;
      if (!grid.has(k)) grid.set(k,[]);
      grid.get(k).push(row);
    }
  }
  return {level,up,grid};
});
const side = (a,b,c,d,p,q)=>(c-a)*(q-b)-(d-b)*(p-a);
function crossed(p,q,y) {
  for (const {level,grid} of levels) if (Math.abs(level-y)<.2)
    for (const row of grid.get(Math.floor(p[0])*4096+Math.floor(p[1])) ?? []) {
      const [,a,b,c,d] = row;
      if (side(a,b,c,d,...p)*side(a,b,c,d,...q)<0 && side(...p,...q,a,b)*side(...p,...q,c,d)<0) return row;
    }
}

// Everything a visitor can reach from the first door
const stand = (u,v,y)=>{const p=place(u,v), h=floor(p.x,p.z,oy+y,radius); return h==null ? h : h-oy;};
const seen = new Map(), key = (i,j,y)=>`${i},${j},${Math.round(y/1.2)}`;
const leaks = new Map();
function flood(from) {
  const queue = [], start = [Math.round(from.inner[0]/cell),Math.round(from.inner[1]/cell)];
  // The nearest free spot just inside
  find: for (let r=0;r<15;r++) for (let i=-r;i<=r;i++) for (let j=-r;j<=r;j++) if (Math.max(Math.abs(i),Math.abs(j))===r) {
    const y = stand((start[0]+i)*cell,(start[1]+j)*cell,from.z);
    if (y!=null && Math.abs(y-from.z)<.4) {queue.push([start[0]+i,start[1]+j,y]); break find;}
  }
  if (!queue.length) return -1;
  if (seen.has(key(...queue[0]))) return 0;
  seen.set(key(...queue[0]),queue[0]);
  for (let n=0;n<queue.length;n++) {
    const [i,j,y] = queue[n];
    for (const [di,dj] of [[1,0],[-1,0],[0,1],[0,-1]]) {
      const p = [(i+di)*cell,(j+dj)*cell], h = stand(...p,y);
      if (h==null || h-y>.36 || y-h>.54) continue;
      const row = crossed([i*cell,j*cell],p,h);
      if (row) {
        const k = `${row[0]},${Math.round(p[0])},${Math.round(p[1])},${Math.round(h)}`;
        leaks.set(k,(leaks.get(k) ?? 0)+1);
      }
      const id = key(i+di,j+dj,h);
      if (!seen.has(id)) {const next=[i+di,j+dj,h]; seen.set(id,next); queue.push(next);}
    }
  }
  return queue.length*cell*cell;
}
say(code,doors.length,'doors,',walk.zones.length,'zones,',walk.solids.length,'solids,',walk.decks.length,'decks,',walk.spaces.length,'spaces');
if (walk.spaces.length>12) fail('More than 12 spaces');
let parts = 0;
for (const door of doors) {
  const area = flood(door);
  if (area<0) fail(door.name,'has no free place just inside');
  else if (area) say(`From ${door.name}: ${area.toFixed(0)} m2 to walk in${parts++ ? ', not connected inside with the part before' : ''}`);
}
// For export_rooms.py, which side of a sheet people see
writeFileSync(dir+'stand.json',JSON.stringify([...seen.values()].filter(([i,j])=>!(i%8 || j%8)).map(([i,j,y])=>[+(i*cell).toFixed(2),+(j*cell).toFixed(2),+y.toFixed(2)]))+'\n');
const by = [0,1].map(kind=>[...leaks].filter(([k])=>+k[0]===kind).map(([k,n])=>{const [,u,v,y]=k.split(',');return {u:+u,v:+v,y:+y,n};}).sort((p,q)=>q.n-p.n));
const list = rows=>rows.slice(0,40).map(q=>`u ${q.u} v ${q.v}${q.y ? ' level '+q.y : ''} (${q.n})`).join('; ');
if (by[0].length) fail(`One walks through walls, closed doors or glass of the shell, by square metre: ${list(by[0])}`);
if (by[1].length) say(`NOTE One walks through things of the room that have no solid: ${list(by[1])}`);

// Free floor that nobody reaches: a gap in the solids or a blocked way
const pockets = new Map();
for (const zone of walk.zones) {
  const pts = Array.isArray(zone[0]) ? zone : [[zone[0],zone[1]],[zone[2],zone[3]]];
  const us = pts.map(p=>p[0]), vs = pts.map(p=>p[1]);
  for (const level of new Set(cuts.map(c=>c.level))) for (let i=Math.ceil(Math.min(...us)/.2);i*.2<Math.max(...us);i++) for (let j=Math.ceil(Math.min(...vs)/.2);j*.2<Math.max(...vs);j++) {
    const y = stand(i*.2,j*.2,level);
    if (y==null || Math.abs(y-level)>.3 || seen.has(key(2*i,2*j,y))) continue;
    const k = `u ${Math.round(i*.2/4)*4} v ${Math.round(j*.2/4)*4} level ${level}`;
    pockets.set(k,(pockets.get(k) ?? 0)+.04);
  }
}
const closed = [...pockets].filter(([,m])=>m>1).sort((p,q)=>q[1]-p[1]);
if (closed.length) say('Free floor out of reach, m2 around:',closed.slice(0,24).map(([k,m])=>`${k}: ${m.toFixed(1)}`).join('; '));

// The page's own walker on the real campus, in and out of every door
for (const {name,z,ground,inward,outward} of await tryDoors({origin:[ox,oy,oz],walk},floor))
  if (inward || outward) fail(name,'in:',inward ?? 'open','| out:',outward ?? 'open',`| ground outside ${ground==null ? 'none' : ground.toFixed(2)}, passage at ${z}`);
  else say(name,'open both ways');
say(bad ? `${bad} problems` : 'No problems');
process.exit(bad ? 1 : 0);
