// Run after pack-tiles.mjs, optionally pointing at a complete packed props folder.
// The parent index remains authoritative for density, distance and shadow bands.
import assert from 'node:assert/strict';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { gunzipSync, gzipSync } from 'node:zlib';
import { restoreTile } from '../src/tile-codec.js';

const heightsOnly = process.argv.includes('--heights-only');
const source = heightsOnly ? 'public/props' : process.argv[2] || 'public/props';
const dest = 'public/props/cells';
const budget = 320 * 1024;
const rows = JSON.parse(readFileSync(join(source,'index.json')));
const cells = heightsOnly ? JSON.parse(readFileSync(join(dest,'index.json'))) : {};
let totalIn = 0, totalOut = 0, count = 0;
mkdirSync(dest,{recursive:true});

function decode(bytes) {
  const raw = gunzipSync(bytes);
  return restoreTile(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length));
}

// Same reversible fixed-point delta planes as pack-tiles.mjs. Check all
// positions (including signed zero), normals, material bytes and indices.
function encode(data) {
  const [n,len] = new Uint32Array(data,0,2);
  const pos = new Float32Array(data,8,n*3);
  const offset = 8+19*n+n%4;
  const Index = n<65536 ? Uint16Array : Uint32Array;
  const index = new Index(data,offset,len);
  const bytes = new Uint8Array(data.slice(0));
  function plane(start,stride,i,diff,width) {
    const z=(diff<<1)^(diff>>31);
    for (let k=0; k<width; k++) bytes[start+i+k*stride]=z>>>(8*k);
  }
  for (let a=0; a<3; a++) {
    let prev = 0;
    for (let i=0; i<n; i++) {
      const f=pos[i*3+a], v=f*8192-(f<0 || Object.is(f,-0) ? 1 : 0);
      plane(8+4*n*a,n,i,v-prev,4);
      prev=v;
    }
  }
  let prev = 0;
  for (let i=0; i<len; i++) {
    const diff=index[i]-prev;
    plane(offset,len,i,n<65536 ? (diff<<16)>>16 : diff,index.BYTES_PER_ELEMENT);
    prev=index[i];
  }
  const packed = gzipSync(bytes,{level:7});
  assert(Buffer.from(decode(packed)).equals(Buffer.from(data)));
  return packed;
}

function split(key,input,triangles) {
  const data = decode(input);
  const [n,len] = new Uint32Array(data,0,2);
  assert.equal(len,triangles*3);
  const Index = n<65536 ? Uint16Array : Uint32Array;
  const index = new Index(data,8+19*n+n%4,len);
  const pos = new Float32Array(data,8,n*3);
  const rgba = new Uint32Array(data,8+n*12,n);
  const normal = new Uint8Array(data,8+n*16,n*3);
  const remap = new Int32Array(n);
  const seen = new Uint8Array(triangles);
  const parts = [];
  function save(ids) {
    // Mark only referenced vertices. Preserve vertex order for delta coding.
    ids.sort();
    remap.fill(-1);
    for (const id of ids) {
      assert.equal(seen[id]++,0);
      for (let j=0; j<3; j++) remap[index[3*id+j]]=0;
    }
    let size=0;
    for (let i=0; i<n; i++) if (remap[i]>=0) remap[i]=size++;
    const offset = 8+19*size+size%4;
    const Local = size<65536 ? Uint16Array : Uint32Array;
    const out = new ArrayBuffer(offset+ids.length*3*Local.BYTES_PER_ELEMENT);
    new Uint32Array(out,0,2).set([size,ids.length*3]);
    const p = new Float32Array(out,8,size*3);
    const c = new Uint32Array(out,8+size*12,size);
    const norm = new Uint8Array(out,8+size*16,size*3);
    const idx = new Local(out,offset);
    let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity;
    for (let i=0; i<n; i++) {
      const j=remap[i];
      if (j<0) continue;
      for (let k=0; k<3; k++) {
        p[3*j+k]=pos[3*i+k];
        norm[3*j+k]=normal[3*i+k];
      }
      c[j]=rgba[i];
      left=Math.min(left,pos[3*i]); right=Math.max(right,pos[3*i]);
      top=Math.min(top,pos[3*i+2]); bottom=Math.max(bottom,pos[3*i+2]);
    }
    let cursor=0;
    for (const id of ids) for (let j=0; j<3; j++) idx[cursor++]=remap[index[3*id+j]];
    const packed=encode(out);
    writeFileSync(join(dest,key+'_'+parts.length+'.bin'),packed);
    parts.push([Math.floor(left),Math.floor(top),Math.ceil(right),Math.ceil(bottom),packed.length]);
    totalOut+=packed.length;
    count++;
  }

  // Divide at a spatial quantile, keeping each triangle whole even across
  // cell boundaries. Bounds above include all corners of straddling faces.
  const x = new Float32Array(triangles), z = new Float32Array(triangles);
  const ids = new Uint32Array(triangles);
  for (let t=0; t<triangles; t++) {
    ids[t]=t;
    const a=3*index[3*t], b=3*index[3*t+1], c=3*index[3*t+2];
    x[t]=pos[a]+pos[b]+pos[c];
    z[t]=pos[a+2]+pos[b+2]+pos[c+2];
  }
  function partition(batch,num) {
    if (num===1) return save(batch);
    let l=Infinity,r=-Infinity,t=Infinity,b=-Infinity;
    for (const i of batch) {
      l=Math.min(l,x[i]); r=Math.max(r,x[i]);
      t=Math.min(t,z[i]); b=Math.max(b,z[i]);
    }
    const axis=r-l>b-t ? x : z;
    batch.sort((i,j)=>axis[i]-axis[j]);
    const left=Math.floor(num/2), cut=Math.floor(batch.length*left/num);
    partition(batch.subarray(0,cut),left);
    partition(batch.subarray(cut),num-left);
  }
  partition(ids,Math.ceil(input.length/budget));
  assert(seen.every(v=>v===1));
  return parts;
}

if (!heightsOnly) {
  for (const row of rows) {
    if (row[8]<=budget) continue;
    const key=row.slice(0,3).join('_');
    const input=readFileSync(join(source,key+'.bin'));
    assert.equal(input.length,row[8]);
    totalIn+=input.length;
    cells[key]=split(key,input,row[7]);
  }
  writeFileSync(join(dest,'index.json'),JSON.stringify(cells));
  console.log({parents:Object.keys(cells).length,cells:count,totalIn,totalOut});
}

// Only the first two tiers cast shadows. Store their vertical span in
// index order so a cast shadow can be tested before downloading the mesh.
const heights=[];
for (const row of rows) {
  if (row[0]===2) continue;
  const key=row.slice(0,3).join('_');
  const paths=cells[key] ? cells[key].map((_,i)=>join(dest,key+'_'+i+'.bin')) : [join(source,key+'.bin')];
  for (const file of paths) {
    const data=decode(readFileSync(file));
    const p=new Float32Array(data,8,3*new Uint32Array(data,0,1)[0]);
    let low=Infinity, high=-Infinity;
    for (let i=1; i<p.length; i+=3) {
      low=Math.min(low,p[i]); high=Math.max(high,p[i]);
    }
    heights.push(Math.ceil(high-low));
  }
}
writeFileSync(join(dest,'heights.json'),JSON.stringify(heights));
