import { unpack } from './assets.js';

// Where the building meshes let a visitor stand, baked by
// tools/bake-covered.mjs in 0.2 m cells with floor heights in 0.1 m steps.
//
// Survey outlines follow roofs and upper floors, so they also close off
// arcades, porches and passages below. covered.bin lists the ground a visitor
// can reach behind an outline. Railings, stair walls and garden walls mostly
// stand outside. barriers.bin lists the cells where they stop a body.
// Phones drop the building vertices after upload, so neither needs the mesh.
const pitch = .2;
const key = (i,j) => (i+4096)*8192+j+4096;

// Interpolating the cells rounds off their corners.
function blend(cell,x,z,y) {
  const u = x/pitch-.5, v = z/pitch-.5;
  const i = Math.floor(u), j = Math.floor(v), s = u-i, t = v-j;
  return (cell(i,j,y)*(1-s)+cell(i+1,j,y)*s)*(1-t)
    +(cell(i,j+1,y)*(1-s)+cell(i+1,j+1,y)*s)*t;
}

// Blocks of 32 repeat where two walkable levels lie above one another.
export function decodeCovered(data) {
  const n = new Uint32Array(data,0,1)[0];
  const head = new Float32Array(data,4,3*n), cells = new Uint8Array(data,4+12*n);
  const blocks = new Map();
  for (let b=0;b<n;b++) {
    const k = key(head[3*b],head[3*b+1]);
    if (!blocks.has(k)) blocks.set(k,[]);
    blocks.get(k).push({base:head[3*b+2],start:1024*b});
  }
  // A floor between two levels, such as the face of a steep bank, matches
  // neither. Standing there would leave no step up or down.
  function open(i,j,y) {
    const layers = blocks.get(key(i>>5,j>>5));
    if (!layers) return 0;
    for (const {base,start} of layers) {
      const v = cells[start+32*(j&31)+(i&31)];
      if (v && (y==null || Math.abs(base+.1*(v-1)-y)<.6)) return 1;
    }
    return 0;
  }
  // The threshold keeps the shoulders and the near plane clear of the wall
  // behind the last cell.
  return (x,z,y) => blend(open,x,z,y) > .7;
}

// Sorted blocks of 8 by 8 cells, found by bisection. A cell lists its closed
// levels, and the open ones close to them, such as the coping of a low wall.
export function decodeBarriers(data) {
  const [n,total] = new Uint32Array(data,0,2);
  const head = new Int16Array(data,8,4*n), bytes = new Uint8Array(data,8+8*n);
  const keys = new Uint32Array(n), start = new Uint32Array(n+1);
  for (let b=0;b<n;b++) {
    keys[b] = key(head[b],head[n+b]);
    start[b+1] = start[b]+head[3*n+b];
  }
  function shut(i,j,y) {
    const k = key(i>>3,j>>3), cell = 8*(j&7)+(i&7);
    let low = 0, high = n;
    while (low<high) {
      const middle = (low+high)>>1;
      if (keys[middle]<k) low = middle+1; else high = middle;
    }
    let gap = .5, result = 0;
    if (keys[low]===k) for (let e=start[low];e<start[low+1];e++) {
      const tag = bytes[e];
      if ((tag&63)!==cell) continue;
      const open = tag>>6&1, d = Math.abs(.1*(head[2*n+low]+(tag>>7<<8)+bytes[total+e])-y);
      // Two levels can round to the same height. Then the open one counts.
      if (d<gap+(open ? .001 : -.001)) { gap = d; result = open^1; }
    }
    return result;
  }
  return (x,z,y) => blend(shut,x,z,y) > .5;
}

async function load(name,decode,note) {
  try {
    return decode(await unpack(`./ground/${name}.bin?v=level5`));
  } catch (error) {
    console.warn(note,error);
    return () => false;
  }
}

export async function coveredGround() {
  // The barriers are nine times as large. Let the walk begin without them.
  let barrier = () => false;
  load('barriers',decodeBarriers,'Could not load the building barriers. Railings do not stop anyone.')
    .then(ready=>{ barrier = ready; });
  const covered = await load('covered',decodeCovered,'Could not load the covered walkways. Outlines stay solid.');
  return {covered,barrier:(x,z,y)=>barrier(x,z,y)};
}
