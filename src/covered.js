import { unpack } from './assets.js';

// Survey outlines follow roofs and upper floors, so they also close off
// arcades, porches and passages below. tools/bake-covered.mjs walks the real
// building meshes and lists the ground a visitor can reach behind an outline:
// 0.2 m cells in blocks of 32, each storing its floor height in 0.1 m steps.
// Blocks repeat where two walkable levels lie above one another.
const pitch = .2;
const key = (i,j) => (i+4096)*8192+j+4096;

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
  // Interpolating the cells rounds off their corners. The threshold keeps
  // the shoulders and the near plane clear of the wall behind the last cell.
  return (x,z,y) => {
    const u = x/pitch-.5, v = z/pitch-.5;
    const i = Math.floor(u), j = Math.floor(v), s = u-i, t = v-j;
    return (open(i,j,y)*(1-s)+open(i+1,j,y)*s)*(1-t)
      +(open(i,j+1,y)*(1-s)+open(i+1,j+1,y)*s)*t > .7;
  };
}

export async function coveredGround() {
  try {
    return decodeCovered(await unpack('./ground/covered.bin'));
  } catch (error) {
    console.warn('Could not load the covered walkways. Outlines stay solid.',error);
    return () => false;
  }
}
