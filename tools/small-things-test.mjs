// Small things in the site: what a place says about colour and material reaches the corners, and the packer
// finds the triangles of the old things again in street tiles that others have changed since.
//   node tools/small-things-test.mjs
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { gunzipSync, gzipSync } from 'node:zlib';
import { decode, encode } from './prop-codec.mjs';
import { finder, named } from './lod-small/find.mjs';
import { classes, decodeLevels, decodePlaces, encodePlaces, frame, settle } from '../src/small-codec.js';

const root = fileURLToPath(new URL('..',import.meta.url));

// ---- one thing of metal whose model is painted
{
  // Colour 1 is painted and has a rubber foot, colour 2 is of metal, the last corner has no colour of its own.
  const level = {n:5,position:new Float32Array(15),normal:new Int8Array(15).fill(127),coat:Uint8Array.of(1,1,2,2,0),
    finish:Uint8Array.of(100,100,100,0, 50,50,50,3, 100,100,100,2, 100,100,100,64, 100,100,100,0)};
  const kind = {paint:[[100,100,100],[100,100,100]],made:[0,2]};
  const row = {kind:0,at:[0,0,0],turn:0,lean:[0,0],scale:[4096,4096,4096]};
  const things = [{made:[],paint:kind.paint},{made:[2,null],paint:kind.paint},{made:[null,5],paint:[[200,100,100],[100,100,100]]},{made:[4,0],paint:kind.paint}];
  const packed = encodePlaces({n:things.length,...Object.fromEntries(Object.entries(row).map(([k,v])=>[k,things.flatMap(()=>v)])),
    paint:things.flatMap(t=>[...t.paint.flat(),0,0,0]),made:things.map(t=>classes(t.made))});
  const rows = decodePlaces(packed.buffer);
  const made = i => {
    const finish = new Uint8Array(4*(5+1)), rest = [new Float32Array(18),new Int8Array(24)];
    settle(level,frame(rows,i),{paints:kind.paint,made:kind.made,rows,i},...rest,finish,1);
    return [...finish.subarray(4)];
  };
  assert.deepEqual(made(0),[...level.finish]);
  assert.deepEqual(made(1),[100,100,100,2, 50,50,50,3, 100,100,100,2, 100,100,100,64, 100,100,100,0]);
  assert.deepEqual(made(2),[200,100,100,0, 106,50,50,3, 100,100,100,5, 100,100,100,64, 100,100,100,0]);
  assert.deepEqual(made(3).filter((_,k)=>k%4===3),[4,3,0,64,0]);
  // Soil at the foot of a dark blue thing stays soil when a place has it in grey, and does not turn red.
  const foot = {n:1,position:new Float32Array(3),normal:new Int8Array(3),coat:Uint8Array.of(1),finish:Uint8Array.of(66,82,121,0)}, grey = new Uint8Array(4);
  settle(foot,frame(rows,0),{paints:[[30,77,136]],rows:{paint:Uint8Array.of(59,68,70),made:[0]},i:0},new Float32Array(3),new Int8Array(4),grey,0);
  assert.deepEqual([...grey],[82,73,62,0]);
  // For collisions only the shape counts.
  const plain = new Uint8Array(20);
  settle(level,frame(rows,1),null,new Float32Array(15),new Int8Array(20),plain,0);
  assert.deepEqual([...plain],[...level.finish]);
  // Water, pavers, glass and lenses are no material of a colour: they flow, glow or carry a walker.
  for (const wrong of [1,6,9,64,129]) assert.throws(()=>classes([wrong]));
}

// ---- triangles by their corners
// The tiles of the last commit: a work copy need not have them.
const read = path => execFileSync('git',['-C',root,'cat-file','blob','HEAD:public/'+path],{maxBuffer:1<<28});
function tile(bytes) {
  const raw = decode(bytes), [n,m] = new Uint32Array(raw,0,2), Index = n<65536 ? Uint16Array : Uint32Array, at = 8+19*n+n%4;
  return {n,m,position:new Float32Array(raw,8,3*n),finish:new Uint8Array(raw,8+12*n,4*n),normal:new Uint8Array(raw,8+16*n,3*n),
    index:new Index(raw,at,m),alone:raw.byteLength<at+m*Index.BYTES_PER_ELEMENT+4};
}
function pack({position,finish,normal,index}) {
  const n = position.length/3, m = index.length, Index = n<65536 ? Uint16Array : Uint32Array, head = 8+19*n+n%4;
  const out = new ArrayBuffer(Math.ceil((head+m*Index.BYTES_PER_ELEMENT)/4)*4);
  new Uint32Array(out,0,2).set([n,m]);
  new Float32Array(out,8,3*n).set(position);
  new Uint8Array(out,8+12*n,4*n).set(finish);
  new Uint8Array(out,8+16*n,3*n).set(normal);
  new Index(out,head,m).set(index);
  return encode(out);
}
// A tile without some triangles and the corners that only they had.
function without(t,gone) {
  const stays = new Uint8Array(t.n), index = [], number = [];
  for (let f=0;3*f<t.m;f++) if (!gone.has(f)) for (let c=0;c<3;c++) {
    index.push(t.index[3*f+c]);
    stays[t.index[3*f+c]] = 1;
  }
  const kept = [...stays.keys()].filter(v=>stays[v]);
  kept.forEach((v,w)=>{number[v]=w});
  const part = (a,k) => a.constructor.from(kept.flatMap(v=>[...a.subarray(k*v,k*v+k)]));
  return {position:part(t.position,3),finish:part(t.finish,4),normal:part(t.normal,3),index:Uint32Array.from(index,v=>number[v]),stays};
}
const cells = JSON.parse(read('props/cells/index.json')), whole = JSON.parse(read('props/index.json')).map(row=>row.slice(0,3).join('_')).filter(key=>!cells[key]);
let id, was;
for (id of whole) {
  if (read('props/'+id+'.bin').length>400000) continue;
  was = tile(read('props/'+id+'.bin'));
  if (was.alone && was.m>9000) break;
}
assert(was.m>9000);
const path = 'props/'+id+'.bin', range = (a,b) => Array.from({length:b-a},(_,k)=>a+k);
const size = f => {
  const p = range(0,3).map(k=>[...was.position.subarray(3*was.index[3*f+k],3*was.index[3*f+k]+3)]), u = p[1].map((v,k)=>v-p[0][k]), v = p[2].map((v,k)=>v-p[0][k]);
  return Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);
};
const names = (t,list) => list.map(f=>named(t,f)).sort();
// Two things and what stands around them. The other state: most of the second thing is gone, and some of the rest.
const first = range(400,900), second = range(1500,1800), taken = new Set([...range(100,250),...range(1500,1760),...range(2500,2600)]);
{
  const cut = without(was,taken), now = tile(pack(cut)), where = finder(was,now);
  assert.deepEqual(names(now,first.map(where.at)),names(was,first));
  assert.equal(new Set(first.map(where.at)).size,first.length);
  const missing = second.filter(f=>where.at(f)<0);
  // A twin of a missing one that stays would stand for it.
  assert(missing.length>250 && missing.every(f=>f<1760));
  assert(missing.every(f=>where.fate(f)==='gone'));
  // Nothing changed: the numbers are the same, and nothing is new.
  assert.equal(finder(was,was).at(77),77);
  assert.equal(where.fresh().size,0);
  assert.equal([...finder(null,now).fresh().values()].flat().length,now.m/3);

  // Shrunk to nothing as the ground cuts do it, all three corners in one place; and one that was cut in two.
  const other = tile(read(path)), big = first.toSorted((a,b)=>size(b)-size(a)).slice(0,2), number = v => other.index.indexOf(v);
  assert(number(was.index[3*big[0]])>=0);
  const position = new Float32Array(3*(was.n+4)), finish = new Uint8Array(4*(was.n+4)), normal = new Uint8Array(3*(was.n+4)), index = Uint32Array.from(was.index);
  position.set(was.position); finish.set(was.finish); normal.set(was.normal);
  const [a,b] = big, corner = k => was.position.subarray(3*was.index[k],3*was.index[k]+3);
  for (let c=0;c<3;c++) {
    position.set(corner(3*a),3*(was.n+c));
    index[3*a+c] = was.n+c;
  }
  // Half of it: its third corner moves to the middle of the side.
  position.set([0,1,2].map(k=>Math.round((corner(3*b+1)[k]+corner(3*b+2)[k])*4096)/8192),3*(was.n+3));
  index[3*b+2] = was.n+3;
  const later = finder(was,tile(pack({position,finish,normal,index})));
  assert.deepEqual([a,b].map(later.at),[-1,-1]);
  assert.equal(later.fate(a),'shrunk');
  assert.equal(later.fate(b),'changed');
  assert(first.every(f=>big.includes(f) || later.at(f)===f));
}
// Two in one place are told apart by their colour.
{
  const flat = {n:6,m:6,position:Float32Array.of(0,0,0,1,0,0,0,0,1,0,0,0,1,0,0,0,0,1),normal:new Uint8Array(18),index:Uint16Array.of(0,1,2,3,4,5),
    finish:Uint8Array.from(range(0,24),k=>k<12 ? 10 : 20)};
  const turned = {...flat,index:Uint16Array.of(3,4,5,0,1,2)}, one = {...flat,m:3,index:Uint16Array.of(5,3,4)};
  assert.deepEqual([0,1].map(finder(flat,turned).at),[1,0]);
  assert.deepEqual([0,1].map(finder(flat,one).at),[-1,0]);
}

// ---- the packer itself, on two states of the tiles that only this test has
const folder = mkdtempSync(tmpdir()+'/small-things-'), git = (...list) => execFileSync('git',['-C',root,...list],{env,encoding:'utf8',maxBuffer:1<<28}).trim();
let env = process.env;
try {
  const objects = git('rev-parse','--path-format=absolute','--git-path','objects');
  mkdirSync(folder+'/objects');
  mkdirSync(folder+'/in/models',{recursive:true});
  env = {...env,GIT_OBJECT_DIRECTORY:folder+'/objects',GIT_ALTERNATE_OBJECT_DIRECTORIES:objects,GIT_INDEX_FILE:folder+'/index',
    GIT_AUTHOR_NAME:'Test',GIT_AUTHOR_EMAIL:'test@localhost',GIT_COMMITTER_NAME:'Test',GIT_COMMITTER_EMAIL:'test@localhost'};
  git('read-tree','HEAD');
  const state = files => {
    for (const [name,bytes] of Object.entries(files)) {
      writeFileSync(folder+'/blob',bytes);
      git('update-index','--add','--cacheinfo','100644,'+git('hash-object','-w',folder+'/blob')+',public/props/'+name);
    }
    return git('commit-tree','-m','State',git('write-tree'));
  };
  const gaps = list => gzipSync(JSON.stringify({version:'',gaps:true,tiles:list}));
  const cut = without(was,taken), stays = [];
  // The same tile lost corners before, in the form the planting writes: how many stay, how many went.
  for (let v=0,now=1,k=0;v<=was.n;v++) {
    if (v<was.n && cut.stays[v]===now) {k++;continue}
    stays.push(k);
    now = 1-now;
    k = 1;
  }
  const same = {'small/index.json':'{"kinds":[]}','thinned.bin':gaps({}),[path.slice(6)]:read(path),'paving.bin':gzipSync('{}')};
  const listed = state(same), commit = state({[path.slice(6)]:pack(cut),'thinned.bin':gaps({[id]:[was.n,...stays]})});

  // A box of paint, the foot of it rubber.
  const model = Buffer.alloc(16+3*(12+4+4)+12);
  [0x314b4d53,1,3,3].forEach((v,k)=>model.writeUInt32LE(v,4*k));
  [0,0,0, 1,0,0, 0,1,0].forEach((v,k)=>model.writeFloatLE(v,16+4*k));
  [0,0,127,1, 0,0,127,1, 0,0,127,1, 90,90,90,0, 90,90,90,0, 90,90,90,0].forEach((v,k)=>model.writeUInt8(v,52+k));
  [0,1,2].forEach((v,k)=>model.writeUInt32LE(v,76+4*k));
  writeFileSync(folder+'/in/models/post.bin',model);
  writeFileSync(folder+'/in/models/post.json','{"id":"post","paint":[[90,90,90]]}');
  const [l,z] = JSON.parse(read('props/index.json')).find(row=>row.slice(0,3).join('_')===id).slice(3), place = {kind:'post',x:l+2,y:90,z:z+2,yaw:0};
  writeFileSync(folder+'/in/places.json',JSON.stringify({places:[{...place,finish:[2],take:[{tile:path,faces:[[400,900]]}]},
    {...place,take:[{tile:path,faces:[[1500,1800]]}]},{...place,of:1},{...place,of:0,paint:[[180,90,90]]}]}));
  const run = (...more) => execFileSync(process.execPath,[root+'tools/lod-small/pack.mjs',folder+'/in',folder+'/out','--commit',commit,'--listed',listed,...more],{env,encoding:'utf8',stdio:'pipe'});
  const said = run();
  assert.match(said,/not found 260 \(0 shrunk to nothing, 0 cut, 260 gone\)/);
  assert.match(said,/1 things are no longer in the tiles and are not written: 1 post/);
  const open = name => {const b = gunzipSync(readFileSync(folder+'/out/public/props/'+name)); return b.buffer.slice(b.byteOffset,b.byteOffset+b.length)};
  const rows = decodePlaces(open('small/places.bin')), [kind] = JSON.parse(readFileSync(folder+'/out/public/props/small/index.json')).kinds;
  // The second thing and what is put on it are not there; the other two are, one of them of metal.
  assert.equal(rows.n,2);
  assert.deepEqual([...rows.made],[classes([2]),0]);
  assert.deepEqual([...rows.paint.subarray(9,12)],[180,90,90]);
  assert.deepEqual(kind.made,[0]);
  assert.equal(decodeLevels(open('small/far.bin'))[0].coat[0],1);
  const report = JSON.parse(readFileSync(folder+'/out/missing.json'));
  assert.deepEqual(report.tiles[path],{listed:800,found:540,elsewhere:0,shrunk:[],changed:[],gone:[[1500,1760]]});
  assert.equal(report.things.length,1);
  assert(report.things[0].place===1 && !report.things[0].written);
  // The tile lost the first thing and nothing else, what is left of the second one stays.
  const result = tile(readFileSync(folder+'/out/public/'+path)), left = range(0,was.m/3).filter(f=>!taken.has(f) && (f<400 || f>=900));
  assert.deepEqual(names(result,range(0,result.m/3)),names(was,left));
  // Both rounds of gaps in one list, by the numbers of the light: each corner that is left is the one it was.
  const [all,...runs] = JSON.parse(gunzipSync(readFileSync(folder+'/out/public/props/thinned.bin'))).tiles[id], there = new Uint8Array(all).fill(1);
  assert.equal(all,was.n);
  for (let k=0;k<runs.length;k+=2) there.fill(0,runs[k],runs[k]+runs[k+1]);
  const old = [...there.keys()].filter(v=>there[v]);
  assert.equal(old.length,result.n);
  assert(old.every((v,w)=>[0,1,2].every(c=>was.position[3*v+c]===result.position[3*w+c])));

  // What is behind the triangles of a tile counts its corners, and a site is packed once only.
  const raw = gunzipSync(pack(cut)), wrong = files => assert.throws(()=>execFileSync(process.execPath,
    [root+'tools/lod-small/pack.mjs',folder+'/in',folder+'/out','--commit',state(files),'--listed',listed],{env,stdio:'pipe'}),error=>/the paving and the planting|lost their small things/.test(error.stderr));
  wrong({[path.slice(6)]:gzipSync(Buffer.concat([raw,Buffer.alloc(20)]))});
  wrong({[path.slice(6)]:pack(cut),'small/index.json':'{"kinds":[{"id":"post"}]}'});
} finally {
  rmSync(folder,{recursive:true,force:true});
}
console.log('Colour and material of small things reach their corners, and their old triangles are found in tiles that changed');
