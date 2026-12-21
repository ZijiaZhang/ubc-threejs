import {MathUtils, Vector2, Vector3} from 'three';
import { beatyFloor } from './beaty-walk.js';

const eye = 1.66;
const radius = .26;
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
  return (x,z,m=radius) => cells.get(key(x,z))?.some(p=>inside(p,x,z,m)) ?? false;
}

export function walker(camera, world, walls) {
  const {trees,ground,props,buildings} = world;
  const position = new Vector3();
  const velocity = new Vector2(), wish = new Vector2();
  let phase = 0, swing = 0, floorY = 0, surface = 'stone';
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const view = {position, yaw:0, pitch:0, speed:0, surface, museum:false};
  function floor(x,z,previous) {
    const museum = beatyFloor(x,z,previous,radius);
    if (museum!==undefined) return museum===null ? undefined : {y:museum,surface:'stone',museum:true};
    if (walls(x,z) || trees.blocked(x,z)) return;
    const hit = ground.sample(x,z);
    if (hit?.surface === 'water') return;
    const paving = props.floor(x,z,hit?.y ?? null);
    const base = paving ?? hit?.y;
    const y = buildings.step(x,z,base,previous) ?? base;
    if (!Number.isFinite(y) || props.blocked(x,z,y)) return;
    return {y,surface:hit && y-hit.y<.04 ? hit.surface : 'stone'};
  }
  function move(x,z,spawn,landing) {
    // Elevated entrances have paving above the surveyed terrain. Use
    // the landing height as a search hint, still requiring a walkable hit.
    const previous=spawn ? landing : floorY;
    const underfoot = floor(x,z,previous);
    if (!underfoot || previous!=null && (underfoot.y-previous>.36 || previous-underfoot.y>.54)) return false;
    floorY = underfoot.y;
    view.museum = !!underfoot.museum;
    surface = underfoot.surface;
    position.set(x,spawn ? floorY : position.y,z);
    return true;
  }
  function enter(place) {
    let found = move(place.x,place.z,true,place.landing);
    // A mapped destination may be occupied by a seat, planter or pole.
    for (let r=.6; !found && r<16; r+=.6) {
      for (let i=0;i<16 && !found;i++) {
        found = move(place.x+r*Math.cos(i*Math.PI/8),place.z+r*Math.sin(i*Math.PI/8),true);
      }
    }
    if (!found) return false;
    view.yaw = place.yaw;
    view.pitch = place.pitch;
    velocity.set(0,0);
    phase = swing = 0;
    update(0,0,0,false);
    return true;
  }
  function update(dt,right,forward,fast) {
    const {yaw,pitch} = view;
    wish.set(right*Math.cos(yaw)-forward*Math.sin(yaw),-right*Math.sin(yaw)-forward*Math.cos(yaw));
    wish.clampLength(0,1).multiplyScalar(fast ? 4.25 : 1.68);
    velocity.lerp(wish,1-Math.exp(-dt*13));
    const x0 = position.x, z0 = position.z;
    const n = Math.max(1,Math.ceil(dt*velocity.length()/.095));
    if (velocity.lengthSq()>.0001) for (let i=0;i<n;i++) {
      const x = position.x+velocity.x*dt/n, z = position.z+velocity.y*dt/n;
      if (!move(x,z,false) && !move(x,position.z,false)) move(position.x,z,false);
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
  }
  return Object.assign(view,{enter,update,stop:()=>velocity.set(0,0)});
}
