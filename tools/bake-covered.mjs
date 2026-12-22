// Find the ground a visitor can reach behind the survey outlines: arcades,
// porches, passages and lawns over basements. Writes public/ground/covered.bin
// for src/covered.js. Takes about four minutes.
//
//   node tools/bake-covered.mjs [--reuse]
//
// Every 0.2 m cell near an outline lists the heights where the page's own
// floor rules let someone stand, and whether the building mesh and site
// objects leave room for a body there. A flood then walks in from open
// ground with the step limits of src/walk.js. Run it again after changing
// building meshes, site objects, terrain or outlines. Review large new areas:
// a gap in a hollow shell also lets the flood indoors. --reuse skips the sweep
// and is only valid while those inputs are unchanged.
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { availableParallelism } from 'node:os';
import { gzipSync } from 'node:zlib';
import { fileURLToPath } from 'node:url';

process.chdir(fileURLToPath(new URL('../',import.meta.url)));
const pitch = .2, N = 200, tile = pitch*N;
const reach = 7;          // metres swept outside an outline
const margin = .26;       // walk.js keeps this far from an outline
const shoulder = .24, spheres = [.56,.9,1.23,1.55]; // clear body, above a .32 m step
const work = 'test-results/covered/', output = 'public/ground/covered.bin';

// Areas that are really indoors. The flood entered these hollow shells
// through a gap or an open door. Any point of the area identifies it.
const indoors = [
  [765.9,817.7,'UBC Tennis Centre: hall behind an open end of the cladding'],
  [435.7,437.3,'Health Sciences Parkade: gap between the core and the facade panels'],
];
// Close a doorway between a porch and such a shell: x, z, radius.
const plugs = [
  [319.95,-159.15,.9],  // Student Recreation Centre, north porch to the room behind the curved glass
  [323.4,-137.7,.6],    // the same room, south-east end of the glazing
];

const { places } = await import('./walk-world.mjs');
const outlines = places.buildings.map(({code,polygons}) => {
  const points = polygons.flat(), xs = points.map(p=>p[0]), zs = points.map(p=>p[1]);
  return {code,polygons,left:Math.min(...xs),right:Math.max(...xs),top:Math.min(...zs),bottom:Math.max(...zs)};
});
const near = (o,left,top,right,bottom,m) => o.left-m<=right && o.right+m>=left && o.top-m<=bottom && o.bottom+m>=top;

// Distance to the nearest edge, negative inside.
function edge(rings,x,z) {
  let best = Infinity, hit = false;
  for (const ring of rings) {
    let [a,b] = ring.at(-1);
    for (const [c,d] of ring) {
      if ((b>z)!==(d>z) && x<a+(z-b)*(c-a)/(d-b)) hit = !hit;
      const u = c-a, v = d-b, t = Math.max(0,Math.min(1,((x-a)*u+(z-b)*v)/((u*u+v*v)||1)));
      best = Math.min(best,Math.hypot(x-a-u*t,z-b-v*t));
      a = c; b = d;
    }
  }
  return hit ? -best : best;
}

function tiles() {
  const keys = new Set();
  for (const o of outlines)
    for (let i=Math.floor((o.left-reach)/tile);i<=Math.floor((o.right+reach)/tile);i++)
      for (let j=Math.floor((o.top-reach)/tile);j<=Math.floor((o.bottom+reach)/tile);j++) keys.add(i+'_'+j);
  // Strips of three tiles keep most neighbouring meshes resident.
  return [...keys].map(k=>k.split('_').map(Number))
    .sort((a,b)=>Math.floor(a[0]/3)-Math.floor(b[0]/3) || a[1]-b[1] || a[0]-b[0]);
}

async function sweep(part,parts) {
  const { Triangle, Vector3 } = await import('three');
  const { beatyFloor } = await import('../src/beaty-walk.js');
  const { walkWorld } = await import('./walk-world.mjs');
  const { ground, props, buildings, around } = await walkWorld();
  const face = new Triangle(), centre = new Vector3(), closest = new Vector3();
  const all = tiles();
  for (const [ti,tj] of all.slice(Math.floor(all.length*part/parts),Math.floor(all.length*(part+1)/parts))) {
    const x0 = ti*tile, z0 = tj*tile, x1 = x0+tile, z1 = z0+tile;
    const local = outlines.filter(o=>near(o,x0,z0,x1,z1,reach));
    await around(x0+tile/2,z0+tile/2);
    let low = Infinity, high = -Infinity;
    for (let a=0;a<=10;a++) for (let b=0;b<=10;b++) {
      const y = ground.sample(x0+4*a,z0+4*b)?.y;
      if (y!==undefined) { low = Math.min(low,y); high = Math.max(high,y); }
    }
    // Bin building faces by metre: all of them for the body, and the ones
    // buildings.step accepts for the feet.
    const faces = [], solid = new Map(), treads = new Map();
    const add = (bins,k,i) => { if (!bins.has(k)) bins.set(k,[]); bins.get(k).push(i); };
    for (const row of buildings.rows) {
      const { min, max } = row.world;
      if (max.x<x0 || min.x>x1 || max.z<z0 || min.z>z1) continue;
      if (!row.mesh || !row.full) throw new Error('Building is not resident: '+row.code);
      const { index, attributes:{position:{array:p},normal} } = row.mesh.geometry, o = row.mesh.position;
      for (let i=0;i<index.count;i+=3) {
        const v = [];
        for (let k=0;k<3;k++) {
          const a = 3*index.array[i+k];
          v.push(p[a]+o.x,p[a+1]+o.y,p[a+2]+o.z);
        }
        const bottom = Math.min(v[1],v[4],v[7]), top = Math.max(v[1],v[4],v[7]);
        if (top<low-6 || bottom>high+11) continue;
        const left = Math.min(v[0],v[3],v[6])-.25, right = Math.max(v[0],v[3],v[6])+.25;
        const front = Math.min(v[2],v[5],v[8])-.25, back = Math.max(v[2],v[5],v[8])+.25;
        const det = (v[3]-v[0])*(v[8]-v[2])-(v[5]-v[2])*(v[6]-v[0]);
        const tread = normal.getY(index.array[i])>=.65 && Math.abs(det)>=.008;
        const n = faces.push({v,bottom,top})-1;
        for (let a=Math.max(x0,Math.floor(left));a<=Math.min(x1-1,Math.floor(right));a++)
          for (let b=Math.max(z0,Math.floor(front));b<=Math.min(z1-1,Math.floor(back));b++) {
            const bin = (a-x0)*tile+b-z0;
            add(solid,bin,n);
            if (tread) add(treads,bin,n);
          }
      }
    }
    function touches(x,z,y,bin) {
      for (const n of solid.get(bin) ?? []) {
        const { v, bottom, top } = faces[n];
        if (top<y+.32 || bottom>y+1.79) continue;
        face.a.fromArray(v,0); face.b.fromArray(v,3); face.c.fromArray(v,6);
        for (const h of spheres) {
          centre.set(x,y+h,z);
          if (face.closestPointToPoint(centre,closest).distanceToSquared(centre)<shoulder**2) return true;
        }
      }
      return false;
    }
    // zone 0: open campus, 1: beside an outline, 2: closed by an outline
    const count = new Uint8Array(N*N), zone = new Uint8Array(N*N), heights = [], flags = [];
    for (let j=0;j<N;j++) for (let i=0;i<N;i++) {
      const x = x0+(i+.5)*pitch, z = z0+(j+.5)*pitch, k = j*N+i;
      let d = Infinity;
      for (const o of local) if (near(o,x,z,x,z,reach)) d = Math.min(d,edge(o.polygons,x,z));
      if (d>=reach) continue;
      zone[k] = d<margin ? 2 : d<6 ? 1 : 0;
      // The museum has its own floor plan.
      if (beatyFloor(x,z,undefined,margin)!==undefined || beatyFloor(x,z,89,margin)!==undefined) continue;
      const terrain = ground.sample(x,z);
      if (terrain?.surface==='water') continue;
      // Where the terrain is cut out, even the lowest floor needs a visitor
      // already close to its height.
      const base = terrain && props.floor(x,z,terrain.y);
      const bin = (Math.floor(x)-x0)*tile+Math.floor(z)-z0, levels = terrain ? [base] : [];
      const level = y => { if (y<high+9 && !levels.some(l=>Math.abs(l-y)<.004)) levels.push(y); };
      for (const y of props.column(x,z)) if (y>(base ?? low-6)) level(y);
      const site = new Set(levels);
      for (const n of treads.get(bin) ?? []) {
        const { v } = faces[n], u = v[3]-v[0], w = v[5]-v[2], s = v[6]-v[0], t = v[8]-v[2], det = u*t-w*s;
        const p = ((x-v[0])*t-(z-v[2])*s)/det, q = ((z-v[2])*u-(x-v[0])*w)/det;
        if (p<0 || q<0 || p+q>1) continue;
        const y = v[1]+p*(v[4]-v[1])+q*(v[7]-v[1]);
        if (base===undefined || y>base) level(y);
      }
      levels.sort((a,b)=>a-b);
      count[k] = levels.length;
      for (const y of levels) {
        heights.push(y);
        flags.push((props.blocked(x,z,y) || touches(x,z,y,bin) ? 1 : 0)|(y===base ? 2 : 0)|(site.has(y) ? 4 : 0));
      }
    }
    writeFileSync(`${work}tiles/${ti}_${tj}.bin`,Buffer.concat([Buffer.from(new Uint32Array([heights.length]).buffer),
      count,zone,Buffer.from(flags),Buffer.from(new Float32Array(heights).buffer)]));
  }
}

function load() {
  const swept = new Map();
  for (const [i,j] of tiles()) {
    const file = readFileSync(`${work}tiles/${i}_${j}.bin`);
    const data = file.buffer.slice(file.byteOffset,file.byteOffset+file.length), n = new Uint32Array(data,0,1)[0];
    const count = new Uint8Array(data,4,N*N), zone = new Uint8Array(data,4+N*N,N*N), first = new Uint32Array(N*N+1);
    for (let k=0;k<N*N;k++) first[k+1] = first[k]+count[k];
    swept.set(1000*i+j,{i,j,count,zone,first,flags:new Uint8Array(data,4+2*N*N,n),
      heights:new Float32Array(data.slice(4+2*N*N+n)),seen:new Uint8Array(n)});
  }
  for (const [x,z,r] of plugs)
    for (let a=Math.floor((x-r)/pitch);a<=Math.floor((x+r)/pitch);a++) for (let b=Math.floor((z-r)/pitch);b<=Math.floor((z+r)/pitch);b++) {
      if (Math.hypot((a+.5)*pitch-x,(b+.5)*pitch-z)>r) continue;
      const i = Math.floor(a/N), j = Math.floor(b/N);
      swept.get(1000*i+j).count[(b-j*N)*N+a-i*N] = 0;
    }
  return swept;
}

function flood(swept) {
  const queue = [];
  function visit(t,k,previous) {
    if (!t.count[k]) return;
    // The floor is the highest tread within a step, or else the ground.
    let best = -1;
    for (let m=t.first[k];m<t.first[k+1];m++) {
      const y = t.heights[m];
      const within = t.flags[m]&2 || (t.flags[m]&4 ? y<=previous+.31 : y<previous+.36 && y>=previous-.55);
      if (within && (best<0 || y>t.heights[best])) best = m;
    }
    if (best<0 || t.flags[best]&1 || t.seen[best]) return;
    const y = t.heights[best];
    if (y-previous>.36 || previous-y>.54) return;
    t.seen[best] = 1;
    queue.push(t,k,y);
  }
  for (const t of swept.values()) for (let k=0;k<N*N;k++)
    if (!t.zone[k] && t.count[k] && t.flags[t.first[k]]&2) visit(t,k,t.heights[t.first[k]]);
  for (let n=0;n<queue.length;n+=3) {
    const t = queue[n], k = queue[n+1], y = queue[n+2], i = k%N, j = (k-i)/N;
    for (const [a,b] of [[i+1,j],[i-1,j],[i,j+1],[i,j-1]]) {
      if (a>=0 && b>=0 && a<N && b<N) visit(t,b*N+a,y);
      else {
        const next = swept.get(1000*(t.i+Math.floor(a/N))+t.j+Math.floor(b/N));
        if (next) visit(next,(b+N)%N*N+(a+N)%N,y);
      }
    }
  }
}

const row = 40000, id = (i,j) => (i+row/2)*row+j+row/2;
const point = g => [(Math.floor(g/row)-row/2+.5)*pitch,(g%row-row/2+.5)*pitch];
const sides = [1,-1,row,-row], around8 = [...sides,row+1,row-1,1-row,-1-row];

function collect(swept) {
  // Cells reached behind outlines, and the ring just outside them.
  const reached = new Map(), closed = new Set();
  for (const t of swept.values()) {
    if (!t.zone.includes(2)) continue;
    for (let k=0;k<N*N;k++) {
      if (t.zone[k]!==2) continue;
      for (let b=-2;b<=2;b++) for (let a=-2;a<=2;a++) {
        const x = t.i*N+k%N+a, z = t.j*N+Math.floor(k/N)+b, g = id(x,z);
        if (reached.has(g)) continue;
        const i = Math.floor(x/N), j = Math.floor(z/N), s = swept.get(1000*i+j);
        if (!s) continue;
        const c = (z-j*N)*N+x-i*N, levels = [];
        for (let m=s.first[c];m<s.first[c+1];m++) if (s.seen[m]) levels.push(s.heights[m]);
        if (!levels.length) continue;
        reached.set(g,levels);
        if (s.zone[c]===2) closed.add(g);
      }
    }
  }
  return {reached,closed};
}

function areas(closed) {
  // The flood also finds the narrow strip between most walls and their
  // outline. Start from cells well behind the outline, where walking in is
  // worthwhile, and keep only the metre of strip that joins them to it.
  const depth = g => {
    const [x,z] = point(g);
    let d = Infinity;
    for (const o of outlines) if (near(o,x,z,x,z,margin)) d = Math.min(d,edge(o.polygons,x,z));
    return -d;
  };
  const deep = new Set([...closed].filter(g=>depth(g)>=.44)), groups = [];
  for (const start of deep) {
    const cells = [start];
    deep.delete(start);
    for (let n=0;n<cells.length;n++) for (const d of around8) {
      const g = cells[n]+d;
      if (deep.delete(g)) cells.push(g);
    }
    groups.push(cells);
  }
  return groups.sort((a,b)=>b.length-a.length);
}

function write(cells,reached) {
  // Lowest level first, so a second one only adds blocks where it exists.
  const blocks = new Map();
  for (const g of cells) {
    const i = Math.floor(g/row)-row/2, j = g%row-row/2;
    reached.get(g).sort((a,b)=>a-b).filter((y,n,l)=>!n || y-l[n-1]>.5).forEach((y,level)=>{
      const k = [level,i>>5,j>>5].join();
      if (!blocks.has(k)) blocks.set(k,{i:i>>5,j:j>>5,level,base:Infinity,cells:[]});
      const b = blocks.get(k);
      b.base = Math.min(b.base,y);
      b.cells.push([32*(j&31)+(i&31),y]);
    });
  }
  const list = [...blocks.values()].sort((a,b)=>a.level-b.level || a.i-b.i || a.j-b.j);
  const data = new ArrayBuffer(4+12*list.length+1024*list.length);
  new Uint32Array(data,0,1)[0] = list.length;
  const head = new Float32Array(data,4,3*list.length), values = new Uint8Array(data,4+12*list.length);
  list.forEach((b,n)=>{
    head.set([b.i,b.j,b.base],3*n);
    for (const [k,y] of b.cells) {
      const v = 1+Math.round((y-Math.fround(b.base))/.1);
      if (v>255) throw new Error('Block is too steep');
      values[1024*n+k] = v;
    }
  });
  const packed = gzipSync(new Uint8Array(data),{level:9});
  writeFileSync(output,packed);
  console.log(`${output}: ${cells.size} cells in ${list.length} blocks, ${(packed.length/1024).toFixed(0)} KiB`);
}

if (process.argv[2]==='--sweep') await sweep(Number(process.argv[3]),Number(process.argv[4]));
else {
  if (!process.argv.includes('--reuse')) {
    if (existsSync(work+'tiles')) rmSync(work+'tiles',{recursive:true});
    mkdirSync(work+'tiles',{recursive:true});
    const parts = Math.max(1,Math.min(5,availableParallelism()-2));
    await Promise.all(Array.from({length:parts},(_,part)=>new Promise((resolve,reject)=>{
      spawn(process.execPath,['--max-old-space-size=8000',fileURLToPath(import.meta.url),'--sweep',part,parts],{stdio:'inherit'})
        .on('exit',code=>code ? reject(new Error('Sweep failed')) : resolve());
    })));
  }
  console.log(readdirSync(work+'tiles').length,'tiles swept');
  const swept = load();
  flood(swept);
  const {reached,closed} = collect(swept);
  const found = areas(closed), groups = found.filter(cells=>cells.length*pitch*pitch>=2);
  for (const [x,z,note] of indoors) {
    const n = groups.findIndex(cells=>cells.some(g=>Math.hypot(point(g)[0]-x,point(g)[1]-z)<.3));
    if (n<0) throw new Error(`No area at ${x}, ${z} (${note}). Update the list of indoor areas`);
    groups.splice(n,1);
  }
  const keep = new Set(groups.flat()), rest = new Set(found.flat());
  let ring = [...keep];
  for (let n=0;n<5;n++) {
    const next = [];
    for (const g of ring) for (const d of sides)
      if (closed.has(g+d) && !rest.has(g+d) && !keep.has(g+d)) { keep.add(g+d); next.push(g+d); }
    ring = next;
  }
  // Interpolation at the outline also reads the open cells beside it.
  const cells = new Set(keep);
  for (const g of keep) for (const d of around8) if (reached.has(g+d) && !closed.has(g+d)) cells.add(g+d);
  console.log(`${groups.length} areas, ${(keep.size*pitch*pitch).toFixed(0)} m2 behind outlines`);
  writeFileSync(work+'areas.json',JSON.stringify(groups.map(cells=>({area:cells.length*pitch*pitch,point:point(cells[cells.length>>1])}))));
  write(cells,reached);
}
