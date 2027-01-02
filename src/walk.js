import {MathUtils, Vector2, Vector3} from 'three';
import { beatyFloor } from './beaty-walk.js';

const eye = 1.66;
const radius = .26;
// Ways tried from a raised spot down to open ground, in steps of .1 m: the
// near part of all of them first, where buildings.js keeps one patch of
// steps. One arrival may spend the steps of them all once: on a wide roof
// every way ends only at its edge.
const spokes = 16, near = 28, far = 150, patience = spokes*far;
const key = (x,z) => Math.floor(x/32)*1024 + Math.floor(z/32);
const squared = (x,z) => x*x+z*z;

// The survey includes courtyards and disconnected wings. Test all rings
// with even-odd winding, keeping the viewer's shoulder clear of each edge.
export function inside(rings,x,z,margin) {
  let hit = false;
  for (const ring of rings) {
    let [a,b] = ring.at(-1);
    for (const [c,d] of ring) {
      if ((b>z)!==(d>z) && x < a+(z-b)*(c-a)/(d-b)) hit = !hit;
      const vx=c-a, vz=d-b;
      const t=MathUtils.clamp(((x-a)*vx+(z-b)*vz)/(squared(vx,vz)||1),0,1);
      if (squared(x-a-vx*t,z-b-vz*t)<margin*margin) return true;
      a=c; b=d;
    }
  }
  return hit;
}

export function footprints(buildings) {
  const cells = new Map();
  function add(buildings) {
  for (const {polygons} of buildings) {
    const points = polygons.flat();
    const xs = points.map(p=>p[0]), zs = points.map(p=>p[1]);
    const x0 = Math.min(...xs)-1, z0 = Math.min(...zs)-1;
    const x1 = Math.max(...xs)+1, z1 = Math.max(...zs)+1;
    for (let x=x0;x<x1+32;x+=32) for (let z=z0;z<z1+32;z+=32) {
      const cell = key(x,z);
      if (!cells.has(cell)) cells.set(cell, []);
      cells.get(cell).push(polygons);
    }
  }
  }
  add(buildings);
  // Houses of the outer map may arrive later than places.json.
  return Object.assign((x,z,m=radius) => cells.get(key(x,z))?.some(p=>inside(p,x,z,m)) ?? false,{add});
}

export function walker(camera, world, walls, {covered = () => false, barrier = () => false} = {}) {
  const {trees,ground,props,buildings,rooms,shore,outer} = world;
  const position = new Vector3();
  const velocity = new Vector2(), wish = new Vector2();
  let phase = 0, swing = 0, floorY = 0, surface = 'stone';
  const turns = [.35,.7,1.05,1.4];
  let side = 1;
  // The barriers cover what they fence in as well. They let a visitor who
  // landed there walk out.
  let loose = false, held = false, drop = .54, climb = .36;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const view = {position, yaw:0, pitch:0, speed:0, surface, museum:false, indoors:false, free:false, left:null, pace:8};
  // free: the camera flies, through walls as well (fly below). left: where the visitor last stood on the ground.
  const drift = new Vector3(), aim = new Vector3();
  let glide = null, storey = 0, soil = 0;
  // New steps that are still on their way: wait in front of the ground dug out
  // for them. Whoever stands in it already may leave.
  const early = (x,z) => props.awaited?.(x,z) && !props.awaited(position.x,position.z);
  function floor(x,z,previous) {
    const museum = beatyFloor(x,z,previous,radius);
    if (museum!==undefined) return museum===null ? undefined : {y:museum,surface:'stone',museum:true,indoors:true};
    // The ground floors behind the glass of other buildings.
    const room = rooms?.floor(x,z,previous,radius);
    if (room!==undefined) return room===null ? undefined : {y:room,surface:'stone',indoors:true};
    // An outline can follow a roof with open ground below it.
    const outlined = walls(x,z);
    if (outlined && !covered(x,z) || trees.blocked(x,z) || early(x,z)) return;
    const hit = ground.sample(x,z);
    const paving = props.floor(x,z,hit?.y ?? null,previous);
    const base = paving ?? hit?.y;
    const y = shore?.floor(x,z,base,previous) ?? outer?.floor(x,z,base,previous) ?? buildings.step(x,z,base,previous) ?? base;
    if (!Number.isFinite(y) || props.blocked(x,z,y) || shore?.blocked(x,z,y,position) || outer?.blocked(x,z,y)) return;
    // A bridge clears its pond. Pool shells in the building bank lie lower.
    if (hit?.surface==='water' && y-hit.y<(y===paving ? .04 : .7)) return;
    if (outlined && !covered(x,z,y) || !loose && barrier(x,z,y)) return;
    return {y,surface:hit && y-hit.y<.04 ? hit.surface : shore?.surface(x,z,y) ?? outer?.surface(x,z,y) ?? 'stone'};
  }
  // Nowhere to go but through a barrier: a spot that the table left open in
  // the middle of closed ground.
  function shutIn() {
    for (let i=0;i<8;i++) {
      const dx = .1*Math.cos(i*Math.PI/4), dz = .1*Math.sin(i*Math.PI/4);
      let y = floorY, n = 1;
      for (;n<5;n++) {
        const next = step(position.x+n*dx,position.z+n*dz,y);
        if (!next) break;
        y = next.y;
      }
      if (n===5) return false;
    }
    return true;
  }
  let tries = 0;
  function step(x,z,previous) {
    tries++;
    const underfoot = floor(x,z,previous);
    if (!underfoot || previous!=null && (underfoot.y-previous>climb || previous-underfoot.y>drop)) return;
    return underfoot;
  }
  // Could one have walked up here? Straight out from the spot, every step
  // one that can be taken back, as far as a floor within a step of the
  // terrain, which an arrival finds by itself. A roof, a table or the top of
  // a wall has no such way down.
  let searching = 0;
  function walkedTo(x,z,y0) {
    const level = Array(spokes).fill(y0);
    for (const [first,last] of [[1,near],[near+1,far]]) for (let i=0;i<spokes;i++) {
      const dx = .1*Math.cos(i*2*Math.PI/spokes), dz = .1*Math.sin(i*2*Math.PI/spokes);
      let y = level[i];
      for (let n=first;y!==undefined && n<=last;n++) {
        if (--searching<0) return false;
        const px = x+n*dx, pz = z+n*dz, next = floor(px,pz,y);
        y = next && next.y-y<=.36 && y-next.y<=.31 ? next.y : undefined;
        if (y!==undefined && ground.sample(px,pz)?.y>=y-.31) return true;
      }
      level[i] = y;
    }
    return false;
  }
  // A spot picked on the map has no height. Paving, decks and steps can lie
  // far above the surveyed terrain, with a hollow below them. Take the
  // highest of them that carries a visitor, and else the terrain as before,
  // but not the hollow below new steps: land() looks beside them.
  function arrive(x,z) {
    const base = ground.sample(x,z)?.y;
    // Without terrain the highest surface counts already.
    if (base!==undefined) for (let reach=Infinity; searching>0;) {
      const top = props.floor(x,z,base,reach);
      if (!(top>base+.31)) break;
      const underfoot = step(x,z,top);
      if (underfoot && walkedTo(x,z,underfoot.y)) return underfoot;
      // The next one that a visitor at this height would not step up from.
      reach = top-.63;
    }
    const underfoot = step(x,z);
    return underfoot && props.buried?.(x,z,underfoot.y) ? undefined : underfoot;
  }
  function move(x,z,spawn,landing) {
    // Elevated entrances have paving above the surveyed terrain. Use
    // the landing height as a search hint, still requiring a walkable hit.
    const previous=spawn ? landing : floorY;
    const underfoot = spawn && landing==null ? arrive(x,z) : step(x,z,previous);
    if (!underfoot) return false;
    floorY = underfoot.y;
    view.museum = !!underfoot.museum;
    view.indoors = !!underfoot.indoors;
    surface = underfoot.surface;
    position.set(x,spawn ? floorY : position.y,z);
    return true;
  }
  function land(place) {
    // Not on a ledge or a handrail that leads nowhere.
    const free = () => loose || !shutIn();
    searching = patience;
    let found = move(place.x,place.z,true,place.landing) && free();
    // A mapped destination may be occupied by a seat, planter or pole.
    for (let r=.6; !found && r<16; r+=.6) {
      for (let i=0;i<16 && !found;i++) {
        found = move(place.x+r*Math.cos(i*Math.PI/8),place.z+r*Math.sin(i*Math.PI/8),true) && free();
      }
    }
    return found;
  }
  function enter(place) {
    loose = false;
    drop = .54;
    climb = .36;
    if (!land(place)) {
      // The middle of a large fenced yard.
      loose = true;
      if (!land(place)) return false;
    }
    view.yaw = place.yaw;
    view.pitch = place.pitch;
    velocity.set(0,0);
    phase = swing = 0;
    drift.set(0,0,0);
    view.left = {x:position.x,y:position.y,z:position.z,yaw:view.yaw,pitch:view.pitch};
    update(0,0,0,false);
    return true;
  }
  // A room that opens around someone waiting at its closed door brings its own
  // frames and walls. Step clear of them.
  function settle() {
    if (view.free || step(position.x,position.z,floorY)) return;
    const {x,z} = position;
    for (let r=.05;r<1.2;r+=.05) for (let i=0;i<16;i++) {
      if (move(x+r*Math.cos(i*Math.PI/8),z+r*Math.sin(i*Math.PI/8),false) && !shutIn()) return;
    }
  }
  // Follow an obstacle met at an angle. The smallest open turn wins, and two
  // halvings bring the path close to the surface so it does not shake.
  function slide(dx,dz) {
    const {x,z} = position;
    const turned = a => {
      const c=Math.cos(a), s=Math.sin(a);
      return [x+(dx*c-dz*s)*c, z+(dx*s+dz*c)*c];
    };
    for (let i=0;i<turns.length;i++) for (const sign of [side,-side]) {
      if (tries>24) return false;
      let open=turns[i], shut=turns[i-1] ?? 0;
      let target=turned(sign*open);
      if (!step(...target,floorY)) continue;
      for (let k=0;k<2;k++) {
        const middle=(open+shut)/2, next=turned(sign*middle);
        if (step(...next,floorY)) {open=middle; target=next;}
        else shut=middle;
      }
      side=sign;
      return move(...target,false);
    }
    return false;
  }
  // The free camera: forward is where it looks, nothing stops it but the terrain and the end of the map. Exposure and
  // lamps still have to know when it is in a room.
  function roomAt(x,z,y) {
    let solid = false;
    for (const below of [1.66,.7,2.8]) for (const museum of [true,false]) {
      const f = museum ? beatyFloor(x,z,y-below,0) : rooms?.floor(x,z,y-below,0);
      if (f===null) solid = true;
      else if (f!==undefined && y>f && y-f<4.4) return {y:f,museum};
    }
    return solid && y-storey<4.4 ? null : undefined;
  }
  // Under a house there is no terrain: that of the way there counts.
  const terrain = (x,z,y) => [ground.sample(x,z)?.y,shore?.floor(x,z,undefined,y),outer?.floor(x,z,undefined,y)].find(Number.isFinite) ?? (walls(x,z,1) ? soil : 0);
  function fly(dt,right,forward,fast,up) {
    const {yaw,pitch} = view, level = Math.cos(pitch);
    aim.set(right*Math.cos(yaw)-forward*Math.sin(yaw)*level, up+forward*Math.sin(pitch), -right*Math.sin(yaw)-forward*Math.cos(yaw)*level);
    const over = position.y-terrain(position.x,position.z,position.y);
    aim.clampLength(0,1).multiplyScalar(view.pace*(fast ? 4 : 1)*MathUtils.clamp(over/15,1,4));
    drift.lerp(aim,1-Math.exp(-dt*7));
    let x = position.x+drift.x*dt, y = position.y+eye+drift.y*dt, z = position.z+drift.z*dt;
    const off = Math.hypot(x-300,z-500);
    if (off>3500) { x = 300+(x-300)*3500/off; z = 500+(z-500)*3500/off; }
    const room = over>16 && !view.indoors ? undefined : roomAt(x,z,y);      // no floor is that high above the ground
    // In a wall or over a table it stays as it was.
    if (room) { Object.assign(view,{indoors:true,museum:room.museum}); storey = room.y; }
    else if (room===undefined) view.indoors = view.museum = false;
    const low = room ? room.y : view.indoors ? -Infinity : terrain(x,z,position.y);
    if (low>-Infinity && !room) soil = low;
    y = MathUtils.clamp(y,low+.25,650);
    position.set(x,y-eye,z);
    view.speed = 0;
    camera.position.set(x,y,z);
    camera.rotation.set(pitch,yaw,0,'YXZ');
  }
  // Up from the ground, and back to it: below the camera, or beside the house that is there.
  function rise() {
    drift.set(0,0,0);
    soil = position.y;
    view.left = {x:position.x,y:position.y,z:position.z,yaw:view.yaw,pitch:view.pitch};
    view.free = true;
  }
  function alight() {
    const {x,y,z} = position, {yaw,pitch,left} = view, from = camera.position.clone(), room = roomAt(x,z,y+eye);
    view.free = false;
    for (const r of [0,22,42,66]) for (let i=0;i<(r ? 8 : 1);i++) {
      const spot = {x:x+r*Math.cos(i*Math.PI/4),z:z+r*Math.sin(i*Math.PI/4),yaw,pitch};
      if (!r && room) spot.landing = room.y;
      // From above a house to the street, neither into the hall below nor on to a roof without a way down.
      if (!enter(spot) || !room && (view.indoors || position.y-terrain(position.x,position.z,position.y)>6)) continue;
      glide = {from,t:0,long:Math.min(1.1,.25+from.distanceTo(camera.position)*.03)};
      return true;
    }
    position.set(x,y,z);
    view.left = left;
    view.free = true;
    return false;
  }
  function update(dt,right,forward,fast,up=0) {
    if (view.free) return fly(dt,right,forward,fast,up);
    const {yaw,pitch} = view;
    wish.set(right*Math.cos(yaw)-forward*Math.sin(yaw),-right*Math.sin(yaw)-forward*Math.cos(yaw));
    wish.clampLength(0,1).multiplyScalar(fast ? 4.25 : 1.68);
    velocity.lerp(wish,1-Math.exp(-dt*13));
    const x0 = position.x, z0 = position.z;
    const n = Math.max(1,Math.ceil(dt*velocity.length()/.095));
    loose = false;
    drop = .54;
    climb = .36;
    loose = barrier(position.x,position.z,floorY) || held && shutIn();
    // Still no way out: a ledge, climbed in two steps and too high for one down,
    // or a gap no wider than a finger between two pieces of ground, which took
    // the visitor in by a drop and lets nobody up by a step.
    if (held && loose && shutIn()) { drop = 1.2; climb = .54; }
    // Down from a driftwood log. Its far end can be higher than a step.
    else if (shore?.perch(position.x,position.z,floorY)) drop = 1.1;
    held = false;
    tries = 0;
    if (velocity.lengthSq()>.0001) for (let i=0;i<n;i++) {
      const x = position.x+velocity.x*dt/n, z = position.z+velocity.y*dt/n;
      if (!move(x,z,false) && !slide(x-position.x,z-position.z)) { held = !i; break; }
    }
    const travel = Math.hypot(x0-position.x,z0-position.z);
    view.speed = travel/(dt || 1);
    view.surface = surface;
    phase += travel*Math.PI/(fast ? 1.18 : .78);
    swing = MathUtils.damp(swing,motion.matches ? 0 : Math.min(1,view.speed*.65),12,dt);
    position.y = MathUtils.damp(position.y,floorY,18,dt);
    const sway = swing*Math.sin(phase)*.018;
    camera.position.set(position.x+sway*Math.cos(yaw),position.y+eye+swing*.022*Math.sin(phase*2),
      position.z-sway*Math.sin(yaw));
    camera.rotation.set(pitch,yaw,0,'YXZ');
    if (glide) {
      glide.t += dt/glide.long;
      if (glide.t>=1) glide = null;
      else camera.position.lerpVectors(glide.from,camera.position,MathUtils.smoothstep(glide.t,0,1));
    }
  }
  return Object.assign(view,{enter,update,settle,rise,alight,stop:()=>{velocity.set(0,0);drift.set(0,0,0);}});
}
