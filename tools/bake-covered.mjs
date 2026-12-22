// Find the ground a visitor can reach behind the survey outlines: arcades,
// porches, passages and lawns over basements. Find the railings and walls that
// stop a visitor in front of them too. Writes public/ground/covered.bin and
// barriers.bin for src/covered.js. Takes about six minutes, half of it with
// --reuse.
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
const skirt = 2;          // and around building parts further out, such as grandstands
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
const shells = JSON.parse(readFileSync('public/buildings/index.json')).map(({origin:o,bounds:b})=>
  ({left:b[0]+o[0],top:b[2]+o[2],right:b[3]+o[0],bottom:b[5]+o[2]}));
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
  for (const [list,m] of [[outlines,reach],[shells,skirt]]) for (const o of list)
    for (let i=Math.floor((o.left-m)/tile);i<=Math.floor((o.right+m)/tile);i++)
      for (let j=Math.floor((o.top-m)/tile);j<=Math.floor((o.bottom+m)/tile);j++) keys.add(i+'_'+j);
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
    const metre = (a,b) => (a-x0+skirt)*(tile+2*skirt)+b-z0+skirt;
    const beside = (a,b,r) => {
      for (let i=a-r;i<=a+r;i++) for (let j=b-r;j<=b+r;j++) if (solid.has(metre(i,j))) return true;
      return false;
    };
    for (const row of buildings.rows) {
      const { min, max } = row.world;
      if (max.x<x0-skirt || min.x>x1+skirt || max.z<z0-skirt || min.z>z1+skirt) continue;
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
        for (let a=Math.max(x0-skirt,Math.floor(left));a<=Math.min(x1+skirt-1,Math.floor(right));a++)
          for (let b=Math.max(z0-skirt,Math.floor(front));b<=Math.min(z1+skirt-1,Math.floor(back));b++) {
            const bin = metre(a,b);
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
    // zone 0: open campus, 1: beside an outline, 2: closed by an outline,
    // 3: beside a building part that stands clear of the outlines. Once
    // covered.bin is known, 4: behind an outline that stays closed
    const count = new Uint8Array(N*N), zone = new Uint8Array(N*N), heights = [], flags = [];
    for (let j=0;j<N;j++) for (let i=0;i<N;i++) {
      const x = x0+(i+.5)*pitch, z = z0+(j+.5)*pitch, k = j*N+i;
      let d = Infinity;
      for (const o of local) if (near(o,x,z,x,z,reach)) d = Math.min(d,edge(o.polygons,x,z));
      const a = Math.floor(x), b = Math.floor(z);
      if (d>=reach && !beside(a,b,skirt)) continue;
      zone[k] = d<margin ? 2 : d<6 ? 1 : beside(a,b,1) ? 3 : 0;
      // The museum has its own floor plan.
      if (beatyFloor(x,z,undefined,margin)!==undefined || beatyFloor(x,z,89,margin)!==undefined) continue;
      const terrain = ground.sample(x,z);
      if (terrain?.surface==='water') continue;
      // Where the terrain is cut out, even the lowest floor needs a visitor
      // already close to its height.
      const base = terrain && props.floor(x,z,terrain.y);
      const bin = metre(a,b), levels = terrain ? [base] : [];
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
        const wall = touches(x,z,y,bin);
        flags.push((wall || props.blocked(x,z,y) ? 1 : 0)|(y===base ? 2 : 0)|(site.has(y) ? 4 : 0)|(wall ? 8 : 0));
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

// Where a visitor at this height lands in a cell, or -1. A ghost passes
// through building parts, but not through outlines.
function landing(t,k,previous,ghost) {
  if (t.zone[k]===4) return -1;
  // The floor is the highest tread within a step, or else the ground.
  let best = -1;
  for (let m=t.first[k];m<t.first[k]+t.count[k];m++) {
    const y = t.heights[m];
    const within = t.flags[m]&2 || (t.flags[m]&4 ? y<=previous+.31 : y<previous+.36 && y>=previous-.55);
    if (within && (best<0 || y>t.heights[best])) best = m;
  }
  if (best<0 || t.flags[best]&1 && !(ghost && t.flags[best]&8)) return -1;
  const y = t.heights[best];
  return y-previous>.36 || previous-y>.54 ? -1 : best;
}

function neighbours(swept,t,k,visit) {
  const i = k%N, j = (k-i)/N;
  for (let n=0;n<4;n++) {
    const a = i+(n===0)-(n===1), b = j+(n===2)-(n===3);
    if (a>=0 && b>=0 && a<N && b<N) visit(t,b*N+a);
    else {
      const next = swept.get(1000*(t.i+Math.floor(a/N))+t.j+Math.floor(b/N));
      if (next) visit(next,(b+N)%N*N+(a+N)%N);
    }
  }
}

// Ground clear of every building part needs no search. Join it into fields,
// across the cells and tiles that were not swept because nothing stands there.
// Field 0 lies around the whole campus. A fenced yard has a field of its own.
function fields(swept) {
  const parent = [0], size = [0], void_ = new Map(), at = (i,j) => 1000*i+j;
  const root = a => { while (parent[a]!==a) a = parent[a] = parent[parent[a]]; return a; };
  const join = (a,b) => { a = root(a); b = root(b); if (a!==b) parent[Math.max(a,b)] = Math.min(a,b); };
  const all = [...swept.values()], I = all.map(t=>t.i), J = all.map(t=>t.j);
  const i0 = Math.min(...I)-1, i1 = Math.max(...I)+1, j0 = Math.min(...J)-1, j1 = Math.max(...J)+1;
  for (let i=i0;i<=i1;i++) for (let j=j0;j<=j1;j++) if (!swept.has(at(i,j))) {
    const n = i===i0 && j===j0 ? 0 : parent.push(parent.length)-1;
    void_.set(at(i,j),n);
    for (const k of [at(i-1,j),at(i,j-1)]) if (void_.has(k)) join(n,void_.get(k));
  }
  const clear = (t,k) => t.zone[k]===0 && (!t.count[k] || (t.flags[t.first[k]]&3)===2);
  const level = (t,k,s,c) => !t.count[k] || !s.count[c] || Math.abs(t.heights[t.first[k]]-s.heights[s.first[c]])<.36;
  for (const t of all) {
    t.field = new Int32Array(N*N).fill(-1);
    for (let k=0;k<N*N;k++) {
      if (!clear(t,k)) continue;
      const a = k%N && t.field[k-1]>=0 && level(t,k,t,k-1) ? t.field[k-1] : -1;
      const b = k>=N && t.field[k-N]>=0 && level(t,k,t,k-N) ? t.field[k-N] : -1;
      if (a>=0 && b>=0) join(a,b);
      t.field[k] = a>=0 ? a : b>=0 ? b : parent.push(parent.length)-1;
    }
  }
  for (const t of all) for (let n=0;n<N;n++)
    for (const [i,j,k,c] of [[t.i+1,t.j,n*N+N-1,n*N],[t.i,t.j+1,(N-1)*N+n,n],[t.i-1,t.j,n*N,n*N+N-1],[t.i,t.j-1,n,(N-1)*N+n]]) {
      if (t.field[k]<0) continue;
      const s = swept.get(at(i,j));
      if (!s) join(t.field[k],void_.get(at(i,j)));
      else if (s.field[c]>=0 && level(t,k,s,c)) join(t.field[k],s.field[c]);
    }
  const members = new Map();
  for (const t of all) for (let k=0;k<N*N;k++) if (t.field[k]>=0) {
    const g = t.field[k] = root(t.field[k]);
    size[g] = (size[g] ?? 0)+1;
    if (!t.count[k]) continue;
    if (!members.has(g)) members.set(g,[]);
    members.get(g).push(t,k);
  }
  return {members,size};
}

// Mark every level a visitor can walk to from the open campus, or from the
// ground of the given zones. Whoever reaches a field can cross it.
function flood(swept,yards,{zones,marks='seen',ghost=false}={}) {
  const queue = [], crossed = new Set();
  function visit(t,k,previous) {
    const m = landing(t,k,previous,ghost);
    if (m<0 || t[marks][m]) return;
    t[marks][m] = 1;
    queue.push(t,k,t.heights[m]);
    if (t.field[k]>=0 && m===t.first[k]) cross(t.field[k]);
  }
  function cross(field) {
    if (crossed.has(field)) return;
    crossed.add(field);
    const list = yards.members.get(field) ?? [];
    for (let n=0;n<list.length;n+=2) visit(list[n],list[n+1],list[n].heights[list[n].first[list[n+1]]]);
  }
  for (const t of swept.values()) t[marks] = new Uint8Array(t.heights.length);
  if (!zones) cross(0);
  else for (const t of swept.values()) for (let k=0;k<N*N;k++)
    if (zones.includes(t.zone[k]) && t.count[k] && t.flags[t.first[k]]&2) visit(t,k,t.heights[t.first[k]]);
  while (queue.length) {
    const y = queue.pop(), from = queue.pop();
    neighbours(swept,queue.pop(),from,(t,k)=>visit(t,k,y));
  }
  return crossed;
}

// Keep only the levels that also lead back there. Elsewhere a visitor could
// drop or climb in and find no way out.
function returning(swept,yards,zones) {
  const queue = [], crossed = new Set();
  let traps = 0;
  for (const t of swept.values()) t.back = new Uint8Array(t.heights.length);
  function mark(t,k,m) {
    if (!t.seen[m] || t.back[m]) return;
    t.back[m] = 1;
    queue.push(t,k,m);
    if (t.field[k]>=0 && m===t.first[k]) cross(t.field[k]);
  }
  function cross(field) {
    if (crossed.has(field)) return;
    crossed.add(field);
    const list = yards.members.get(field) ?? [];
    for (let n=0;n<list.length;n+=2) mark(list[n],list[n+1],list[n].first[list[n+1]]);
  }
  if (!zones) cross(0);
  else for (const t of swept.values()) for (let k=0;k<N*N;k++)
    if (zones.includes(t.zone[k]) && t.count[k] && t.flags[t.first[k]]&2) mark(t,k,t.first[k]);
  while (queue.length) {
    const m = queue.pop(), k = queue.pop(), t = queue.pop();
    neighbours(swept,t,k,(s,c)=>{
      for (let l=s.first[c];l<s.first[c]+s.count[c];l++)
        if (s.seen[l] && !s.back[l] && landing(t,k,s.heights[l])===m) mark(s,c,l);
    });
  }
  for (const t of swept.values()) {
    t.trap = new Uint8Array(t.heights.length);
    for (let m=0;m<t.seen.length;m++) if (t.seen[m] && !t.back[m]) { t.seen[m] = 0; t.trap[m] = 1; traps++; }
  }
  console.log(`${traps} cells lead in but not out`);
}

const row = 40000, id = (i,j) => (i+row/2)*row+j+row/2;
const place = (t,k) => id(t.i*N+k%N,t.j*N+Math.floor(k/N));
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

// The entrance of an area can lie in a strip that was left out. Add the
// shortest walk through it, five cells wide.
function join(swept,keep,closed,inside) {
  let cut = 0, joined = 0;
  const known = new Map(), fresh = (t,m) => {
    if (!known.has(t)) known.set(t,new Uint8Array(t.heights.length));
    return !known.get(t)[m] && (known.get(t)[m] = 1);
  };
  const beside = (t,k,m,visit) => neighbours(swept,t,k,(s,c)=>{
    if (inside.has(place(s,c))) return;
    for (let l=s.first[c];l<s.first[c+1];l++)
      if (s.walked[l] && Math.abs(s.heights[l]-t.heights[m])<=.36) visit(s,c,l);
  });
  for (const u of swept.values()) if (u.zone.includes(2)) for (let q=0;q<N*N;q++) {
    if (u.zone[q]!==2) continue;
    for (let o=u.first[q];o<u.first[q+1];o++) {
      if (!u.walked[o] || u.seen[o] || !fresh(u,o)) continue;
      const area = [{t:u,k:q,m:o}];
      for (let n=0;n<area.length;n++) {
        const {t,k,m} = area[n];
        beside(t,k,m,(s,c,l)=>{ if (s.zone[c]===2 && !s.seen[l] && fresh(s,l)) area.push({t:s,k:c,m:l}); });
      }
      if (area.length*pitch*pitch<2) continue;
      cut++;
      const queue = area.slice(), found = new Map();
      for (const {t,m} of area) found.set(t,(found.get(t) ?? new Set()).add(m));
      let way;
      for (let n=0;n<queue.length && !way && n<300000;n++) {
        const from = queue[n];
        if (from.t.seen[from.m]) { way = from; break; }
        beside(from.t,from.k,from.m,(s,c,l)=>{
          if (!found.has(s)) found.set(s,new Set());
          if (found.get(s).has(l)) return;
          found.get(s).add(l);
          queue.push({t:s,k:c,m:l,from});
        });
      }
      const [x,z] = point(place(u,q));
      console.log(`  ${(area.length*pitch*pitch).toFixed(0)} m2 at ${x.toFixed(1)}, ${z.toFixed(1)} ${way ? 'joined' : 'stays closed'}`);
      if (!way) continue;
      joined++;
      for (;way;way=way.from) for (let a=-2;a<=2;a++) for (let b=-2;b<=2;b++) {
        const g = place(way.t,way.k)+a*row+b;
        if (closed.has(g) && !inside.has(g)) keep.add(g);
      }
    }
  }
  for (const t of swept.values()) if (t.zone.includes(4))
    for (let k=0;k<N*N;k++) if (t.zone[k]===4 && keep.has(place(t,k))) t.zone[k] = 2;
  console.log(`${cut} areas behind closed ground, ${joined} joined to the way in`);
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

// A railing or wall that runs across a mapped path without a gap has one in
// reality. Open such a crossing, unless there is a way round it close by.
function gates(swept) {
  const cell = (x,z) => {
    const a = Math.floor(x/pitch), b = Math.floor(z/pitch), i = Math.floor(a/N), j = Math.floor(b/N);
    const t = swept.get(1000*i+j), k = (b-j*N)*N+a-i*N;
    return t?.count[k] ? {t,k} : undefined;
  };
  // Follow the path like a visitor who can pass through building parts.
  const stand = (x,z,y) => {
    const c = cell(x,z);
    if (!c) return;
    const m = landing(c.t,c.k,y ?? c.t.heights[c.t.first[c.k]],true);
    if (m>=0) return {...c,m,y:c.t.heights[m],shut:!!(c.t.flags[m]&1)};
  };
  function around(from,to) {
    const found = new Set([from.m+from.t.i*1e8+from.t.j*1e11]), queue = [from];
    for (let n=0;n<queue.length && n<2500;n++) {
      const {t,k,y} = queue[n];
      if (t===to.t && k===to.k) return true;
      neighbours(swept,t,k,(s,c)=>{
        const m = landing(s,c,y), id = m+s.i*1e8+s.j*1e11;
        if (m<0 || found.has(id)) return;
        found.add(id);
        queue.push({t:s,k:c,m,y:s.heights[m]});
      });
    }
    return false;
  }
  const opened = [];
  for (const line of places.paths) {
    let last, run = [], y;
    for (let n=1;n<line.length;n++) {
      const [x0,z0] = line[n-1], [x1,z1] = line[n], steps = Math.max(1,Math.ceil(Math.hypot(x1-x0,z1-z0)/.1));
      for (let s=0;s<steps;s++) {
        const x = x0+(x1-x0)*s/steps, z = z0+(z1-z0)*s/steps, here = stand(x,z,y);
        if (!here || run.length>100) { last = y = undefined; run = []; continue; }
        y = here.y;
        if (here.shut) { if (last) run.push([x,z,y]); continue; }
        if (run.length && !around(last,here)) opened.push(run);
        last = here; run = [];
      }
    }
  }
  for (const run of opened) for (const [x,z,y] of run)
    for (let a=-.3;a<.31;a+=.1) for (let b=-.3;b<.31;b+=.1) {
      const here = Math.hypot(a,b)<.31 && stand(x+a,z+b,y);
      if (here && here.t.flags[here.m]&8) here.t.flags[here.m] &= ~9;
    }
  console.log(opened.length,'gates on mapped paths');
  writeFileSync(work+'gates.json',JSON.stringify(opened));
}

// Building parts outside the outlines that stop a body: railings, stair and
// garden walls, columns and stands. Store the two cells next to walked ground,
// and all other ground where a visitor may land from the map or walk on from
// there. src/walk.js looks for a better spot, or else lets the visitor out.
// Where an open level lies close above or below a closed one, such as the
// coping of a low wall, store both. The page interpolates between cells, so
// continue the barrier into the first cells behind a closed outline.
function barriers(swept) {
  const blocks = new Map();
  let cells = 0;
  // On stairs a ghost also finds the faces just below the treads.
  const behind = (t,k,m) => {
    if (!t.ghost[m] || t.seen[m]) return false;
    for (let l=t.first[k];l<t.first[k+1];l++) if (t.seen[l] && Math.abs(t.heights[l]-t.heights[m])<.6) return false;
    return true;
  };
  const shuts = (t,k,m) => t.flags[m]&8 || t.trap[m] || behind(t,k,m);
  for (const t of swept.values()) for (let k=0;k<N*N;k++) {
    if (!t.count[k]) continue;
    const first = t.first[k], end = first+t.count[k], shut = [], fill = new Set();
    if (t.zone[k]===4) neighbours(swept,t,k,(s,c)=>{
      if (s.zone[c]===4) return;
      for (let l=s.first[c];l<s.first[c+1];l++) if (shuts(s,c,l))
        for (let m=first;m<end;m++) if (!shut.includes(m) && Math.abs(t.heights[m]-s.heights[l])<.36) shut.push(m);
    });
    else for (let m=first;m<end;m++) if (shuts(t,k,m)) shut.push(m);
    // Between closed ground and a site object the page could leave a sliver.
    if (t.zone[k]!==4) for (let m=first;m<end;m++) if ((t.flags[m]&9)===1 && !shut.includes(m)) {
      let fenced = false;
      neighbours(swept,t,k,(s,c)=>{
        for (let l=s.first[c];l<s.first[c+1];l++) if (Math.abs(s.heights[l]-t.heights[m])<.36) {
          if (s.seen[l]) fenced = null;
          else if (fenced===false && behind(s,c,l)) fenced = true;
        }
      });
      if (fenced) { shut.push(m); fill.add(m); }
    }
    // Whoever can step up to an open level never stands on a closed one below
    // it, such as the soffit of thin stairs. Beside a tread it would block.
    // Closed levels can lie a little lower than the ground that leads there.
    const open = [];
    for (let m=first;m<end;m++) if (t.seen[m] && !shut.includes(m)) open.push(t.heights[m]);
    const low = m => open.some(y=>y>t.heights[m] && y-t.heights[m]<.38);
    if (shut.every(low)) continue;
    const x = t.i*N+k%N, z = t.j*N+Math.floor(k/N), beside = [];
    for (let b=-2;b<=2;b++) for (let a=-2;a<=2;a++) {
      const i = Math.floor((x+a)/N), j = Math.floor((z+b)/N), s = swept.get(1000*i+j);
      if (!s) continue;
      const c = (z+b-j*N)*N+x+a-i*N;
      for (let l=s.first[c];l<s.first[c]+s.count[c];l++) if (s.seen[l]) beside.push(s.heights[l]);
    }
    const kept = shut.filter(m=>!low(m) &&
      (t.zone[k]===4 || fill.has(m) || behind(t,k,m) || beside.some(y=>Math.abs(y-t.heights[m])<.6)));
    if (!kept.length) continue;
    cells++;
    const levels = kept.map(m=>[t.heights[m],0]);
    for (const y of open) if (kept.some(m=>Math.abs(t.heights[m]-y)<1)) levels.push([y,1]);
    const key = (x>>3)+','+(z>>3);
    if (!blocks.has(key)) blocks.set(key,{i:x>>3,j:z>>3,all:[]});
    // The page takes the nearest height. Leave out what a like level beside it
    // already answers.
    const last = [];
    for (const [y,open] of levels.sort((a,b)=>a[0]-b[0])) {
      const gap = y-last[open];
      if (gap<=.4 && !levels.some(l=>l[1]!==open && Math.abs(l[0]-y)<=gap+.11)) continue;
      last[open] = y;
      blocks.get(key).all.push([8*(z&7)+(x&7),y,open]);
    }
  }
  // The heights of every block by cell, in 0.1 m steps above its lowest one.
  const list = [...blocks.values()].sort((a,b)=>a.i-b.i || a.j-b.j), n = list.length;
  const total = list.reduce((sum,b)=>sum+b.all.length,0);
  const data = new ArrayBuffer(8+8*n+2*total), head = new Int16Array(data,8,4*n), bytes = new Uint8Array(data,8+8*n);
  new Uint32Array(data,0,2).set([n,total]);
  let at = 0;
  list.forEach(({i,j,all},b)=>{
    const base = Math.round(10*Math.min(...all.map(a=>a[1])));
    head[b] = i; head[n+b] = j; head[2*n+b] = base; head[3*n+b] = all.length;
    for (const [k,y,open] of all.sort((a,b)=>a[0]-b[0] || a[1]-b[1])) {
      const v = Math.round(10*y)-base;
      if (v>511) throw new Error('Barrier block is too steep');
      bytes[at] = k|open<<6|v>>8<<7;
      bytes[total+at++] = v&255;
    }
  });
  const packed = gzipSync(new Uint8Array(data),{level:9});
  writeFileSync('public/ground/barriers.bin',packed);
  console.log(`public/ground/barriers.bin: ${cells} cells, ${total} heights in ${n} blocks, ${(packed.length/1024).toFixed(0)} KiB`);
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
  const yards = fields(swept);
  flood(swept,yards,{zones:[0,3]});
  returning(swept,yards,[0,3]);
  const {reached,closed} = collect(swept), inside = new Set();
  const found = areas(closed), groups = found.filter(cells=>cells.length*pitch*pitch>=2);
  for (const [x,z,note] of indoors) {
    const n = groups.findIndex(cells=>cells.some(g=>Math.hypot(point(g)[0]-x,point(g)[1]-z)<.3));
    if (n<0) throw new Error(`No area at ${x}, ${z} (${note}). Update the list of indoor areas`);
    for (const g of groups.splice(n,1)[0]) inside.add(g);
  }
  const keep = new Set(groups.flat()), rest = new Set(found.flat());
  let ring = [...keep];
  for (let n=0;n<5;n++) {
    const next = [];
    for (const g of ring) for (const d of sides)
      if (closed.has(g+d) && !rest.has(g+d) && !keep.has(g+d)) { keep.add(g+d); next.push(g+d); }
    ring = next;
  }
  // The page keeps the rest behind outlines closed. Walk in again with that.
  for (const t of swept.values()) {
    t.walked = t.seen;
    if (t.zone.includes(2)) for (let k=0;k<N*N;k++) if (t.zone[k]===2 && !keep.has(place(t,k))) t.zone[k] = 4;
  }
  flood(swept,yards);
  join(swept,keep,closed,inside);
  // Interpolation at the outline also reads the open cells beside it.
  const cells = new Set(keep);
  for (const g of keep) for (const d of around8) if (reached.has(g+d) && !closed.has(g+d)) cells.add(g+d);
  console.log(`${groups.length} areas, ${(keep.size*pitch*pitch).toFixed(0)} m2 behind outlines`);
  writeFileSync(work+'areas.json',JSON.stringify(groups.map(cells=>({area:cells.length*pitch*pitch,point:point(cells[cells.length>>1])}))));
  write(cells,reached);
  flood(swept,yards);
  returning(swept,yards);
  gates(swept);
  const crossed = flood(swept,yards);
  returning(swept,yards);
  flood(swept,yards,{zones:[0,1,2,3],marks:'ghost',ghost:true});
  const away = [...yards.members].filter(([g])=>!crossed.has(g)).map(([g,list])=>[yards.size[g]*pitch*pitch,...point(place(list[0],list[1]))]);
  away.sort((a,b)=>b[0]-a[0]);
  console.log(`${away.length} fenced fields: ${away.filter(a=>a[0]>=20).map(a=>`${a[0].toFixed(0)} m2 at ${a[1].toFixed(1)}, ${a[2].toFixed(1)}`).join('; ')}`);
  barriers(swept);
  // tools/campus/atlas_views.py looks at the campus from these floors.
  mkdirSync(work+'state',{recursive:true});
  // 1: walked, 2: closed, but a visitor may land there.
  for (const t of swept.values())
    writeFileSync(`${work}state/${t.i}_${t.j}.bin`,t.seen.map((v,m)=>v || (t.ghost[m] && !(t.flags[m]&1) ? 2 : 0)));
  // The museum's own floor plan, on its three levels, and the open ground
  // above its galleries. The sweep leaves out both.
  const { beatyFloor } = await import('../src/beaty-walk.js');
  const { walkWorld } = await import('./walk-world.mjs');
  const { ground, props, around } = await walkWorld();
  const museum = [], above = [], round = v => Number(v.toFixed(2));
  for (let left=186;left<278;left+=24) for (let top=342;top<435;top+=24) {
    await around(left+12,top+12);
    for (let x=left;x<left+24;x+=.8) for (let z=top;z<top+24;z+=.8) {
      const levels = [undefined,93.1,91,89].map(y=>beatyFloor(x,z,y,margin)).filter(Number.isFinite);
      for (const y of new Set(levels.map(round))) museum.push([round(x),y,round(z)]);
      const terrain = ground.sample(x,z), y = terrain && props.floor(x,z,terrain.y);
      if (levels.length && beatyFloor(x,z,y,margin)===undefined && terrain.surface!=='water' && !props.blocked(x,z,y))
        above.push([round(x),round(y),round(z)]);
    }
  }
  writeFileSync(work+'museum.json',JSON.stringify({museum,above}));
  console.log(`${museum.length} spots in the museum, ${above.length} above it`);
}
