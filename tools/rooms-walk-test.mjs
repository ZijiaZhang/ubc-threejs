// node tools/rooms-walk-test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { PerspectiveCamera } from 'three';
import { decks } from '../src/room-walk.js';
import { walker,footprints } from '../src/walk.js';
import codes from '../src/rooms.json' with {type:'json'};

// The packages belong to the published shells and to one another.
for (const [code,uid] of Object.entries(codes)) {
  const dir='public/rooms/'+code.toLowerCase()+'/';
  const index=JSON.parse(readFileSync(dir+'index.json'));
  const row=JSON.parse(readFileSync('public/buildings/index.json')).find(r=>r.uid===uid);
  assert(index.uid===uid && index.triangles===row.triangles);
  const tags=gunzipSync(readFileSync(dir+'shell.bin'));
  assert.equal(tags.length,row.triangles);
  assert(tags.includes(1) && tags.includes(2) && Math.max(...new Set(tags))===2);
  for (const mesh of index.meshes) {
    const raw=gunzipSync(readFileSync(dir+mesh.file));
    assert.equal(raw.length,14*mesh.vertices+9*mesh.triangles,mesh.name);
    assert.equal(mesh.groups.reduce((n,g)=>n+g[1],0),3*mesh.triangles,mesh.name);
    if (!mesh.light) continue;
    const light=gunzipSync(readFileSync(dir+mesh.light));
    assert.equal(light.length,44+12*mesh.vertices,mesh.light);
    const sum=await crypto.subtle.digest('SHA-256',raw);
    assert(Buffer.from(sum).equals(light.subarray(12,44)),mesh.light+' was baked for another mesh');
  }
}

// Walk with the collision and step limits of the browser. The surroundings
// are level paving at the height of the surveyed ground.
globalThis.matchMedia=()=>({matches:true});
const index=JSON.parse(readFileSync('public/rooms/esb/index.json'));
const [ox,oy,oz]=index.origin, a=index.walk.turn*Math.PI/180;
const place=(u,v)=>({x:ox+Math.cos(a)*u-Math.sin(a)*v,z:oz-Math.sin(a)*u-Math.cos(a)*v});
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
const local=p=>{const x=p.x-ox,z=p.z-oz;return [Math.cos(a)*x-Math.sin(a)*z,-Math.sin(a)*x-Math.cos(a)*z];};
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
console.log('Verified the ground floor of ESB: doors, atrium, stair and glass');
