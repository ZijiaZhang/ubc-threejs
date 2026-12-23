// The doors of the open ground floors, and visitors who try them on the real
// campus. For room-check.mjs and rooms-walk-test.mjs.
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { places, walkWorld } from './walk-world.mjs';

const { walker, footprints } = await import('../src/walk.js');
const { decodeCovered, decodeBarriers } = await import('../src/covered.js');

// Between the axes of a building, u and v, and the campus
export function frame({origin:[ox,,oz],walk:{turn}}) {
  const a = turn*Math.PI/180, c = Math.cos(a), s = Math.sin(a);
  return {
    place:(u,v)=>({x:ox+c*u-s*v,z:oz-s*u-c*v}),
    local:p=>{const x = p.x-ox, z = p.z-oz; return [c*x-s*z,-s*x-c*z];},
  };
}

// The inside and outside ends of the middle line of each passage
export function doorways({doors,zones}) {
  return doors.map((d,i)=>{
    if (Array.isArray(d)) {
      const mid = [(d[0]+d[2])/2,(d[1]+d[3])/2], z = zones.find(q=>!Array.isArray(q[0])) ?? [0,0,0,0];
      const ends = d[2]-d[0]>d[3]-d[1] ? [[d[0],mid[1]],[d[2],mid[1]]] : [[mid[0],d[1]],[mid[0],d[3]]];
      const off = ([u,v])=>Math.max(z[0]-u,u-z[2],z[1]-v,v-z[3]);
      ends.sort((p,q)=>off(p)-off(q));
      return {name:`door ${i} at u ${mid[0].toFixed(1)} v ${mid[1].toFixed(1)}`,z:0,inner:ends[0],outer:ends[1]};
    }
    const {at=[0,0],turn=0,box:[x0,y0,x1,y1],z=0} = d, c = Math.cos(turn*Math.PI/180), s = Math.sin(turn*Math.PI/180), y = (y0+y1)/2;
    const to = x=>[at[0]+c*x-s*y,at[1]+s*x+c*y];
    return {name:`door ${i} at u ${to((x0+x1)/2).map(q=>q.toFixed(1)).join(' v ')}`,z,inner:to(x0),outer:to(x1)};
  });
}

const table = name=>new Uint8Array(gunzipSync(readFileSync(new URL(`../public/ground/${name}.bin`,import.meta.url)))).buffer;
const covered = decodeCovered(table('covered')), barrier = decodeBarriers(table('barriers'));

// The page's own walker, in and out of every door
export async function tryDoors(index,floor) {
  const {place,local} = frame(index), oy = index.origin[1];
  const world = {...await walkWorld(),rooms:{floor}};
  const view = walker(world.camera,world,footprints(places.buildings),{covered,barrier});
  async function go(from,to,landing) {
    const p = place(...from), q = place(...to);
    await world.around(p.x,p.z);
    if (!view.enter({...p,yaw:0,pitch:0,landing:landing+oy})) return 'cannot stand at the start';
    const off = Math.hypot(view.position.x-p.x,view.position.z-p.z);
    if (off>1.3) return `the start is blocked, the nearest free place is ${off.toFixed(1)} m away`;
    for (let i=0;i<500;i++) {
      const dx = q.x-view.position.x, dz = q.z-view.position.z;
      if (Math.hypot(dx,dz)<.35) return;
      view.yaw = Math.atan2(-dx,-dz);
      view.update(1/60,0,1,false);
    }
    const [u,v] = local(view.position);
    return `stopped at u ${u.toFixed(2)} v ${v.toFixed(2)}, ${(view.position.y-oy).toFixed(2)} above the floor`;
  }
  const results = [];
  for (const {name,z,inner,outer} of doorways(index.walk)) {
    const d = [outer[0]-inner[0],outer[1]-inner[1]], size = Math.hypot(...d), out = [outer[0]+d[0]/size*1.6,outer[1]+d[1]/size*1.6];
    const p = place(...out);
    await world.around(p.x,p.z);
    const ground = world.ground.sample(p.x,p.z)?.y;
    results.push({name,z,ground:ground==null ? null : ground-oy,
      inward:await go(out,inner,ground!=null && Math.abs(ground-oy-z)<1.2 ? ground-oy : z),outward:await go(inner,out,z)});
  }
  return results;
}
