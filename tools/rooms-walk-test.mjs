// node tools/rooms-walk-test.mjs [folder of the packages, public/rooms] [CODE ...]
// With codes only these buildings, and the ground below all of them.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { PerspectiveCamera } from 'three';
import { decks } from '../src/room-walk.js';
import { walker,footprints } from '../src/walk.js';
import { doorways,frame,tryDoors } from './room-doors.mjs';
import codes from '../src/rooms.json' with {type:'json'};

// A new building needs one entry here: the spaces of its plan that nobody can
// enter, because they lie behind glass, below a railing or high up. Every other
// space has to be reached on foot from one of the doors.
const closed={
  ESB:['test hall north','test hall south'],
  ALUM:[],
  KLIB:[],
  CIRS:['stairwell','policy lab','meeting room','glass house'],
  NEST:[],
  IBLC:[],
  CHAN:[],
  AQUA:['leisure pool','25 m pool','50 m pool south','50 m pool north','changing'],
  FSC:['lecture halls'],
  MOA:[],
  KAIS:['office'],
  HEBB:[],
  ALRD:[],
  ORCH:[],
  GWHB:[],
  BUCH:['Skylit corridor'],
  PCE:['studio','porch'],
  SHRM:['1001','1005'],
  ANGU:[],
  PHRM:['west atrium','east atrium'],
  LSC:[],
  SCRF:['cafe','south doors'],
  ICCS:[],
  BART:['behind the desk'],
  LIFE:['north stair','studio','food','offices'],
  LASR:[],
  MCLD:[],
  BRCK:['gallery','enrolment services'],
  SRC:['fitness centre','studio'],
  FRWO:['bar','box office'],
  BIOL:[],
  AERL:['arcade','laboratories','upper corridors'],
  ACEN:['stair','upper floor'],
  CHOI:[],
  LIU:[],
  UCEN:[],
  MSL:[],
  MCML:['kitchen'],
  CHBE:['design studio','class room'],
  WCOM:['store'],
};
const folder=(process.argv[2] ?? 'public/rooms')+'/';
const tested=Object.entries(codes).filter(([code])=>process.argv.length<4 || process.argv.slice(3).includes(code));

const pictures=(path,count)=>{
  const file=readFileSync(path);
  assert.equal(file.toString('latin1',0,4),'VGL1',path);
  assert.equal(file.readUInt32LE(4),count,path);
  let at=8+4*count;
  for (let i=0;i<count;i++) {
    assert.equal(file.toString('latin1',at+8,at+12),'WEBP',path+' '+i);
    at+=file.readUInt32LE(8+4*i);
  }
  assert.equal(at,file.length,path);
};
// The packages belong to the published shells and to one another.
for (const [code,uid] of tested) {
  const dir=folder+code.toLowerCase()+'/';
  const index=JSON.parse(readFileSync(dir+'index.json'));
  const row=JSON.parse(readFileSync('public/buildings/index.json')).find(r=>r.uid===uid);
  assert(index.uid===uid && index.triangles===row.triangles);
  const tags=gunzipSync(readFileSync(dir+'shell.bin'));
  assert.equal(tags.length,row.triangles);
  assert(tags.includes(1) && tags.includes(2) && Math.max(...new Set(tags))===2);
  // Five panoramas per space in one file, and two pictures per page of light.
  if (index.views==='webp') pictures(dir+'Views.bin',5*index.walk.spaces.length);
  if (index.pages) {
    const {count,files,small}=index.pages, plain=index.meshes.find(mesh=>mesh.paged);
    for (const name of [...Object.values(files),...Object.values(small.files)]) pictures(dir+name,2*count);
    const raw=gunzipSync(readFileSync(dir+plain.file)), at=13*plain.vertices;
    assert(raw.subarray(at,at+plain.vertices).every(page=>page<count),code+' uses a page that does not exist');
  }
  for (const mesh of index.meshes) {
    const raw=gunzipSync(readFileSync(dir+mesh.file));
    assert.equal(raw.length,(mesh.paged ? 24 : 14)*mesh.vertices+9*mesh.triangles,mesh.name);
    assert.equal(mesh.groups.reduce((n,g)=>n+g[1],0),3*mesh.triangles,mesh.name);
    if (!mesh.light) continue;
    // A file for each time of day, or all three in one in an older package
    const sum=Buffer.from(await crypto.subtle.digest('SHA-256',raw)), split=typeof mesh.light==='object';
    for (const name of split ? Object.values(mesh.light) : [mesh.light]) {
      const light=gunzipSync(readFileSync(dir+name));
      assert.equal(light.length,44+(split ? 4 : 12)*mesh.vertices,name);
      assert(sum.equals(light.subarray(12,44)),name+' was baked for another mesh');
    }
  }
}

// Walk with the collision and step limits of the browser. The surroundings
// are level paving at the height of the surveyed ground.
globalThis.matchMedia=()=>({matches:true});
const index=JSON.parse(readFileSync(folder+'esb/index.json'));
const oy=index.origin[1], {place,local}=frame(index);
const {buildings}=JSON.parse(readFileSync('public/places.json'));
const room=decks(index), rooms={floor:room}, world={
  ground:{sample:()=>({y:93.66,surface:'stone'})}, trees:{blocked:()=>false},
  props:{floor:()=>null,blocked:()=>false}, buildings:{step:()=>null}, rooms,
};
const view=walker(new PerspectiveCamera(),world,footprints(buildings));
function walk(u,v,height) {
  const p=place(u,v), dx=p.x-view.position.x, dz=p.z-view.position.z, d=Math.hypot(dx,dz);
  view.yaw=Math.atan2(-dx,-dz);
  for(let i=0,n=Math.ceil(d/.05);i<n;i++) view.update(d/(n*4.25),0,1,true);
  for(let i=0;i<100;i++) view.update(.016,0,0,false);
  const off=Math.hypot(view.position.x-p.x,view.position.z-p.z);
  assert(off<.05 && Math.abs(view.position.y-height)<.05,
    `Stopped ${off.toFixed(2)} m from ${u}, ${v} at ${view.position.y.toFixed(2)}`);
}
const at=(u,v)=>({...place(u,v),yaw:0,pitch:0});
const street=93.66, F=oy;
// In by either pair of doors on Main Mall, across the atrium and out to the court
assert(view.enter(at(3,-28.3)));
walk(.4,-28.1,F); walk(-1.6,-27.6,F); walk(-5,-27.6,F); walk(-12,-29.5,F); walk(-26,-29.3,F); walk(-31,-29.3,street);
assert(view.enter(at(3,-32.7)));
walk(.2,-32.7,F); walk(-1.6,-31.65,F); walk(-5,-31.65,F);
// The outer leaf of each pair is open as well
for (const v of [-26.75,-34.1]) { assert(view.enter(at(3,v))); walk(.2,v,F); }
// Up the folded stair to the first gallery and down again
walk(-8,-28.5,F); walk(-8.5,-25.65,F); walk(-15.5,-25.65,F+2.43); walk(-23.5,-25.65,F+4.86);
walk(-15.5,-25.65,F+2.43); walk(-8.5,-25.65,F);
// Nobody passes the glass between the doors, the café counter or the crane hall
const shut=(u,v,x,z,landing=F)=>{
  assert(view.enter({...at(u,v),landing}));
  const p=place(x,z); view.yaw=Math.atan2(view.position.x-p.x,view.position.z-p.z);
  for(let i=0;i<120;i++) view.update(.016,0,1,true);
  return view.position;
};
assert(local(shut(-1.8,-40.5,4,-40.5))[0]<.2,'Walked through the glass on Main Mall');
for (const v of [-31.3,-29.3,-27.4,-25.3]) assert(local(shut(-1.8,v,4,v))[0]<.5,'Walked out through the glass beside the open doors');
for (const v of [-35.4,-33.4,-31.3,-29.3,-27.4,-25.3]) assert(local(shut(3,v,-4,v,street))[0]>.8,'Walked in through the glass beside the open doors');
for (const [v,x,z] of [[-28.55,3,-22],[-27.7,3,-34],[-32.5,3,-26],[-33.1,3,-40]]) {
  const [u,w]=local(shut(-.9,v,x,z));
  assert(u<.5 || [-28.15,-26.6,-34.2,-32.65].some(q=>Math.abs(w-q)<.5) || u>1.9,`Slid through the glass to ${u.toFixed(2)}, ${w.toFixed(2)}`);
}
assert(local(shut(-8,-38.5,-8,-44))[1]>-40,'Walked into the crane hall from the atrium');
assert(local(shut(-1.8,-50,-8,-50))[0]>-3.2,'Walked into the crane hall from the gallery');
assert(local(shut(-15,-81,-15,-72))[1]<-75.5,'Walked through the café counter');
// Someone leaning on the closed facade when the room opens can walk on. The
// roof reaches past the facade, so the closed walls follow the rooms here.
const shell=(x,z)=>{
  const [u,v]=local({x,z});
  return index.walk.zones.some(([u0,v0,u1,v1])=>u>u0-.28 && u<u1+.28 && v>v0-.28 && v<v1+.28);
};
const guest=walker(new PerspectiveCamera(),world,shell);
let waiting=0;
for (const [u0,v0,u1,v1] of index.walk.doors) for (let k=-4;k<=12;k++) {
  const f=k/8, along=v0>-3 || v1<-83;
  const [u,v,x,z]=along ? [u0+(u1-u0)*f,v0>-3?v1+1.5:v0-1.5,u0+(u1-u0)*f,(v0+v1)/2]
    : [u0>-3?u1+1.5:u0-1.5,v0+(v1-v0)*f,(u0+u1)/2,v0+(v1-v0)*f];
  rooms.floor=()=>undefined;
  assert(guest.enter(at(u,v)));
  const p=place(x,z);
  for(let i=0;i<150;i++) {
    guest.yaw=Math.atan2(guest.position.x-p.x,guest.position.z-p.z);
    guest.update(.016,0,1,false);
  }
  guest.stop();
  const held=guest.position.clone();
  rooms.floor=room;
  if (room(held.x,held.z,held.y,.26)===null) waiting++;
  guest.settle();
  assert(guest.position.distanceTo(held)<1.2,'Moved a waiting visitor too far');
  let free=0;
  for(let h=0;h<16;h++) {
    const from=guest.position.clone(); guest.yaw=h*Math.PI/8;
    for(let i=0;i<15;i++) guest.update(.016,0,1,false);
    free=Math.max(free,guest.position.distanceTo(from));
  }
  assert(free>.1,`Shut in at the door ${u0}, ${v0} from ${u.toFixed(2)}, ${v.toFixed(2)}`);
}
assert(waiting>5,'No waiting visitor met the opening room');
console.log('Verified the atrium of ESB: doors, stair and glass');

// The shortest ways over a grid of 20 cm from the doors to everything that a
// visitor can reach
const CELL=.2;
function ways({origin:[,oy],walk},floor,{place}) {
  const queue=[], seen=new Map(), key=(i,j,y)=>`${i},${j},${Math.round(y/1.2)}`;
  const visit=(i,j,from,last,most=.36)=>{
    const p=place(i*CELL,j*CELL), h=floor(p.x,p.z,oy+from,.27), y=h==null ? h : h-oy;
    if (y==null || y-from>most || from-y>.5 || seen.has(key(i,j,y))) return;
    const spot={u:i*CELL,v:j*CELL,y,i,j,last};
    seen.set(key(i,j,y),spot);
    queue.push(spot);
  };
  for (const {inner:[u,v],z} of doorways(walk)) for (let k=0;k<9;k++) visit(Math.round(u/CELL)+k%3-1,Math.round(v/CELL)+Math.floor(k/3)-1,z);
  for (const spot of queue) for (const [i,j] of [[1,0],[-1,0],[0,1],[0,-1]]) visit(spot.i+i,spot.j+j,spot.y,spot);
  return queue;
}

// Every building, on the real ground with the barriers of the campus: every
// door lets a visitor in and out again, someone who leans on it while the room
// opens can walk on, and the visitor walks from the doors to every space.
for (const [code] of tested) {
  const index=JSON.parse(readFileSync(folder+code.toLowerCase()+'/index.json')), floor=decks(index), {place}=frame(index);
  assert(index.walk.doors.length && index.walk.zones.length && index.walk.spaces.length<=12,code);
  assert(closed[code],code+' needs an entry at the top');
  // The two bays of ESB on Main Mall have fixed glass in their middle, see above.
  for (const {name,inward,outward} of (await tryDoors(index,floor)).slice(code==='ESB' ? 2 : 0))
    assert(!inward && !outward,`${code} ${name} in: ${inward ?? 'open'}, out: ${outward ?? 'open'}`);
  // Between the leaves of a double door only a real post stands in the way.
  if (code==='IBLC') for (const {at:[p,q],turn,box:[x0,,x1,y1],z} of [8,10,12].map(i=>index.walk.doors[i])) {
    const c=Math.cos(turn*Math.PI/180), s=Math.sin(turn*Math.PI/180);
    for (let x=x0+.05;x<x1;x+=.1) {
      const {x:east,z:south}=place(p+c*x-s*y1,q+s*x+c*y1);
      assert(floor(east,south,index.origin[1]+z,.26)!=null,`${code}: something unseen in the middle of the door at ${p}, ${q}`);
    }
  }
  const spots=ways(index,floor,{place});
  const guide=walker(new PerspectiveCamera(),{...world,rooms:{floor}},()=>false);
  let metres=0;
  for (const {name,box:[u0,v0,z0,u1,v1,z1]} of index.walk.spaces) {
    const inside=spots.filter(({u,v,y})=>u>u0+.4 && u<u1-.4 && v>v0+.4 && v<v1-.4 && y>z0-.4 && y<z1-1.7);
    if (closed[code].includes(name)) {
      assert(inside.length*CELL**2<2,`${code}: one can walk into ${name}`);
      continue;
    }
    assert(inside.length,`${code}: nobody gets to ${name}`);
    // The place farthest from the doors comes last.
    const route=[];
    for (let spot=inside.at(-1);spot;spot=spot.last) route.unshift(spot);
    const [first]=route;
    assert(guide.enter({...place(first.u,first.v),yaw:0,pitch:0,landing:index.origin[1]+first.y}));
    for (const {u,v,y} of route) {
      const p=place(u,v);
      let left=60;
      for (;left && Math.hypot(guide.position.x-p.x,guide.position.z-p.z)>.13;left--) {
        guide.yaw=Math.atan2(guide.position.x-p.x,guide.position.z-p.z);
        guide.update(1/60,0,1,false);
      }
      assert(left,`${code}: the way to ${name} stops before u ${u.toFixed(1)} v ${v.toFixed(1)}, ${y.toFixed(2)} above the floor`);
      metres+=CELL;
    }
    for (let i=0;i<40;i++) guide.update(1/60,0,0,false);
    assert(Math.abs(guide.position.y-index.origin[1]-route.at(-1).y)<.4,`${code}: another level than that of ${name}`);
  }
  const rooms={floor:()=>undefined}, y=index.origin[1];
  const guest=walker(new PerspectiveCamera(),{...world,rooms,ground:{sample:()=>({y,surface:'stone'})}},()=>false);
  for (const {name,z,inner,outer} of doorways(index.walk)) for (let k=0;k<=10;k++) {
    const p=place(inner[0]+(outer[0]-inner[0])*k/10,inner[1]+(outer[1]-inner[1])*k/10);
    rooms.floor=()=>undefined;
    assert(guest.enter({...p,yaw:0,pitch:0}));
    // On another level the ground of this test would be the wrong one.
    if (Math.abs(z)>.3) continue;
    rooms.floor=floor;
    guest.settle();
    let free=0;
    for(let h=0;h<16;h++) {
      const from=guest.position.clone(); guest.yaw=h*Math.PI/8;
      for(let i=0;i<15;i++) guest.update(.016,0,1,false);
      free=Math.max(free,guest.position.distanceTo(from));
    }
    assert(free>.1,`${code} shuts somebody in at ${name}`);
  }
  console.log(`Verified the ground floor of ${code}: ${index.walk.doors.length} doors open both ways, ${metres.toFixed(0)} m walked to its spaces, ${Math.max(...spots.map(q=>q.y)).toFixed(1)} m up`);
}

// The terrain ends at the outlines of src/open-ground.json, and every source
// triangle keeps a run of its own, which the lightmap of the campus relies on.
{
  const { decodeTerrain } = await import('../src/terrain-codec.js');
  const { edgeIndex,shapeLawn } = await import('../src/lawn-edge.js');
  const { laidIndex,openGround } = await import('../src/open-ground.js');
  const {cells,tiles}=JSON.parse(readFileSync('src/open-ground.json'));
  const raw=name=>{const b=gunzipSync(readFileSync('public/'+name+'.bin')); return b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);};
  const margins=edgeIndex(raw('ground/cells/lawn-edge')), laid=laidIndex(raw('ground/cells/laid'));
  for (const [name,pieces] of Object.entries(cells)) {
    const data=decodeTerrain(raw('ground/cells/'+name)), faces=data.index.length/3;
    shapeLawn(data,margins.get(name));
    const before=data.sources?.slice();
    assert(openGround(data,name,undefined,laid.get(name)),name+' has nothing to open');
    const {xyz,index,sources}=data;
    assert.equal(sources.length,index.length/3);
    for (let i=1;i<sources.length;i++) assert(sources[i]>=sources[i-1]);
    assert.equal(new Set(sources).size,before ? new Set(before).size : faces,name);
    let most=0;
    for (let i=0;i<index.length;i+=3) {
      const [a,b,c]=[index[i],index[i+1],index[i+2]].map(v=>[xyz[3*v],-xyz[3*v+2]]);
      const size=Math.abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2;
      const x=(a[0]+b[0]+c[0])/3, y=(a[1]+b[1]+c[1])/3;
      for (const q of pieces) if (q.every(([u,v],k)=>{
        const [s,t]=q[(k+1)%q.length];
        return ((s-u)*(y-v)-(t-v)*(x-u))/Math.hypot(s-u,t-v)>.01;
      })) most=Math.max(most,size);
    }
    assert(most<.01,`${name} keeps ${most.toFixed(3)} m2 of ground in a room`);
  }
  for (const name of Object.keys(tiles)) assert(raw(name).byteLength>16);
  console.log('Verified the ground below the open floors:',Object.keys(cells).length,'cells cut,',Object.keys(tiles).length,'tiles changed');
}
