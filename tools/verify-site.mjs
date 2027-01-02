// Check every indexed resource against the actual deploy folder. A tour only
// visits a small subset of these tiles, especially in the south of campus.
import { existsSync, readFileSync, statSync } from 'node:fs'
import assert from 'node:assert/strict'
import { gunzipSync } from 'node:zlib'
import { scanParts } from '../src/scan-parts.js'
import { mobileMaps, mobileParts } from '../src/mobile-maps.js'
import { atlasCells, atlasVersion } from '../src/ios-atlas-cells.js'
import { edgeIndex } from '../src/lawn-edge.js'
import { oakParts } from '../src/oak-codec.js'
import { GROUND_BANDS,GROUND_WIDTH,GROUND_PAGES } from '../src/field-pages.js'
import { suggested } from '../src/destinations.js'
import { MADE, decodeLevels, decodePlaces } from '../src/small-codec.js'

const root=process.argv[2] || 'dist'
const files=new Set()
// The coarse light of this site lies in the other repository (src/light-files.js), and release/leave-out.txt names what nobody reads.
const light=process.argv[3], rows=readFileSync(process.argv[4],'utf8').split('\n'), edge=rows.findIndex(l=>l.startsWith('## ')&&l.includes('v5-backup'))
const listed=part=>{const all=part.filter(l=>l&&!l.startsWith('#')), folders=all.filter(l=>l.endsWith('/')), names=new Set(all);return p=>names.has(p)||folders.some(f=>p.startsWith(f))}
const unread=listed(rows.slice(0,edge)), moved=listed(rows.slice(edge)), skipped={}
let elsewhere=0
const where=(path_,path=path_.replace(/^\.\//,''))=>moved(path) ? light+'/v5-backup/'+path.replace(/^finishes\//,'') : root+'/'+path
function check(path) {
  path=path.replace(/^\.\//,'')
  if (unread(path)) {
    assert(!existsSync(root+'/'+path),path+' was to be left out')
    const folder=path.split('/').slice(0,-1).join('/')
    skipped[folder]=(skipped[folder]??0)+1
    return
  }
  if (moved(path)) {
    assert(!existsSync(root+'/'+path),path+' was to move')
    if (!files.has(path)) elsewhere++
  }
  if (!files.has(path)) {
    assert(statSync(where(path)).size>0,'Empty asset '+path)
    files.add(path)
  }
}
function read(path) {
  check(path)
  return JSON.parse(readFileSync(where(path)))
}
function image(path) {
  const parts=scanParts['./'+path]
  if (parts) parts.forEach(check)
  else check(path)
}

for (const path of Object.values(mobileMaps)) (mobileParts[path] ?? [path]).forEach(check)
for (const [area,path] of Object.entries(atlasCells)) {
  check(path)
  // The pages in sight of every 4 m square, from tools/campus/atlas_views.py.
  const views='finishes/atlas-views/v'+atlasVersion+'/'+area+'.bin'
  check(views)
  const pages=new Set(JSON.parse(gunzipSync(readFileSync(where(path)))).meshes.flatMap(([,base,,rows])=>rows.map(row=>base+row[0])))
  // Where the museum galleries lie below, a second table follows.
  const data=new Uint8Array(gunzipSync(readFileSync(where(views))))
  let at=0, known=0, listed=0
  while (at<data.length) {
    const [version,,,w,h,n]=new Int32Array(data.buffer,at,6)
    assert(version===1,views)
    for (const page of new Uint32Array(data.buffer,at+24,n)) known+=pages.has(page)
    listed+=n
    at+=24+4*n
    const entries=data.subarray(at,at+w*h).reduce((a,b)=>a+b,0)
    at=Math.ceil((at+2*w*h+3*entries)/4)*4
  }
  assert(Math.ceil(data.length/4)*4===at,views)
  // An index holds pages up to 48 m beyond its area, a view up to 52 m.
  assert(known>=.98*listed,views+' belongs to another bake')
}
for (const path of ['index.html','credits.html','compare/index.html','places.json','ground/covered.bin','ground/barriers.bin','ground/Fescue.glb','ground/PaverWear.png',
  'trees/cells/trunks.bin','trees/mall.json','trees/red-oak/oak.json','trees/red-oak/anchors.bin',
  'ground/cells/base.bin','ground/cells/laid.bin','ground/cells/lawn-edge.bin','finishes/scans.json','finishes/walls.json']) check(path)
const starts=JSON.parse(readFileSync('src/starts.json'))
assert.deepEqual(starts,read('places.json').places.map(p=>[p.name,p.zh]))
for(const i of starts.keys()) for(const light of ['sun','gold','night']) {
  // The row of places in the menu shows a small copy, see tools/menu-small.py.
  if (suggested(starts[i][0])) for (const folder of ['menu','menu-small']) check(folder+'/'+light+'-'+i+'.webp')
  // Later places have no baked reflections of their own, see main.js
  if (i>21) continue
  const path='finishes/reflections/'+i+'-'+light+'.bin'
  check(path)
  const width=i===1 ? 1024 : 512
  assert.equal(gunzipSync(readFileSync(where(path))).length,width*width*3/2,path)
}
const buildings=read('buildings/horizon/index.json')
check('mobile/trees/red-oak/crown.png')
check('finishes/walls/index.bin')
const walls=JSON.parse(gunzipSync(readFileSync(where('finishes/walls/index.bin'))))
const slots=new Set(), pages=new Map()
for (const [uid,entries] of Object.entries(walls)) {
  assert(buildings[uid] && entries.length,uid)
  for (const wall of entries) {
    const [,,,nx,ny,nz,width,height,area,page,tile,res,span,plane]=wall
    assert(wall.length===14 && wall.every(Number.isFinite),uid)
    assert(span>0 && Number.isInteger(plane) && plane>=0,uid)
    assert(Math.abs(Math.hypot(nx,ny,nz)-1)<.00001 && width<=26 && height>=0 && area>0,uid)
    assert(Number.isInteger(page) && page>=0 && [128,256].includes(res),uid)
    assert(Number.isInteger(tile) && tile>=0 && tile<(512/res)**2,uid)
    const id=page+'/'+tile
    assert(!slots.has(id) && (!pages.has(page) || pages.get(page)===res),id)
    slots.add(id)
    pages.set(page,res)
  }
}
assert(slots.size>0)
for (const page of pages.keys()) for (const time of ['sun','gold','night']) {
  check('finishes/walls/'+time+'/'+page+'.webp')
}
console.log('Verified',slots.size,'wall probes for',Object.keys(walls).length,'buildings')
const shells=read('buildings/index.json')
for (const {uid} of shells) {
  check('buildings/'+uid+'.bin')
  check('buildings/horizon/'+buildings[uid][0]+'.bin')
}
const {meshes:exhibit,lights:beatyLights}=read('beaty/index.json')
check('beaty/BonesLight.bin')
assert.equal(beatyLights.length,51)
assert.equal(exhibit.reduce((n,m)=>n+m.triangles,0),664124)
assert.equal(exhibit.find(part=>part.name==='Bones')?.triangles,96544)
assert.equal(new Set(exhibit.map(part=>part.file)).size,11)
for(const part of exhibit) {
  const name='beaty/'+part.file
  check(name)
  assert.equal(statSync(where(name)).size,part.bytes)
  assert(part.triangles>0 && part.vertices>0)
}
// Ground floors behind the glass of other buildings
for (const name of ['skins','skins-fine','skins-s','skins-fine-s']) check('rooms/'+name+'.webp')
for (const [code,uid] of Object.entries(JSON.parse(readFileSync('src/rooms.json')))) {
  const dir='rooms/'+code.toLowerCase()+'/', room=read(dir+'index.json')
  assert.equal(room.uid,uid)
  for (const name of ['shell','Views',...room.contact ? ['Floor'] : []]) check(dir+name+'.bin')
  if (room.pages) for (const {files} of [room.pages,room.pages.small]) for (const name of Object.values(files)) check(dir+name)
  assert.equal(gunzipSync(readFileSync(where(dir)+'shell.bin')).length,shells.find(row=>row.uid===uid)?.triangles,code+' was exported for another shell')
  for (const mesh of room.meshes) [mesh.file,mesh.light].flatMap(q=>q?.sun ? Object.values(q) : q ?? []).forEach(name=>check(dir+name))
  const {file,turns,tilts,spaces}=room.outlook
  check(dir+file)
  assert.equal(spaces.length,room.walk.spaces.length)
  assert.equal(gunzipSync(readFileSync(where(dir)+file)).length,turns*tilts*spaces.reduce((sum,[i,j,k])=>sum+i*j*k,0))
  check(dir+room.shade.file)
  assert.equal(gunzipSync(readFileSync(where(dir)+room.shade.file)).length,14*room.shade.vertices+9*room.shade.triangles)
}
const charts=JSON.parse(readFileSync('src/receivers.json'))
for(const key of ['sky','sun','gold','night']) {
  const path='finishes/receivers/'+key+'.bin'
  check(path)
  assert.equal(gunzipSync(readFileSync(where(path))).length,charts.width*charts.height*(key==='sky'?1:3))
}
for(const {rect:[x,y,w,h]} of charts.charts)
  assert(x>=1 && y>=1 && w>0 && h>0 && x+w<charts.width && y+h<charts.height)

check('props/paving.bin')
const paving=JSON.parse(gunzipSync(readFileSync(root+'/props/paving.bin')))
for(const [id,ranges] of Object.entries(paving)) {
  const path='props/'+(id.split('_').length===4?'cells/':'')+id+'.bin'
  check(path)
  const size=gunzipSync(readFileSync(where(path))).readUInt32LE()
  assert.equal(ranges[0],size,path)
  assert(ranges.length%2===1 && ranges.length>1)
  let end=0
  for(let j=1;j<ranges.length;j+=2) {
    end+=ranges[j]+ranges[j+1]
    assert(ranges[j]>=0 && ranges[j+1]>0 && end<=size,path)
  }
}
const cells=read('props/cells/index.json')
let casters=0
for (const [tier,x,y] of read('props/index.json')) {
  const key=[tier,x,y].join('_')
  if (!cells[key]) check('props/'+key+'.bin')
  else cells[key].forEach((_,n)=>check('props/cells/'+key+'_'+n+'.bin'))
  if (tier<2) casters+=cells[key]?.length??1
}
assert.equal(read('props/cells/heights.json').length,casters)
// The small things (tools/lod-small/pack.mjs): every level of every model, every place.
const small=read('props/small/index.json').kinds
if (small.length) {
  const packed=path=>{
    check(path)
    const b=gunzipSync(readFileSync(where(path)))
    return b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)
  }
  const far=decodeLevels(packed('props/small/far.bin')), {n,kind,at,made}=decodePlaces(packed('props/small/places.bin'))
  let first=0
  for (const {id,own,count,first:start,reach,box,close=0,sheet} of small) {
    assert.equal(start,first,id)
    first+=count
    assert(count>0 && reach.every(list=>list.length===own+count && list.every((d,i)=>!i || d>list[i-1])),id)
    const levels=[...close ? decodeLevels(packed('props/small/'+id+'.close.bin')) : [],...own ? decodeLevels(packed('props/small/'+id+'.bin')) : [],
      ...far.slice(start,start+count)]
    assert.equal(levels.length,own+count,id)
    assert.equal(levels.some(l=>l.uv),sheet===true,id)
    for (const {n,m,index,position,uv} of levels) {
      assert(m>0 && m%3===0 && index.every(v=>v<n) && (!uv || uv.length===2*n),id)
      for (let i=0;i<3*n;i++) assert(position[i]>=box[i%3]-.01 && position[i]<=box[3+i%3]+.01,id)
    }
  }
  assert.equal(far.length,first)
  // Their shared picture, for computers and for phones (tools/lod-small/pack-sheet.py).
  if (small.some(k=>k.sheet)) {
    for (const name of ['colour','last','across','along']) check('props/small/sheet-'+name+'.webp')
  }
  assert(n>0 && kind.every(k=>k<small.length) && at.every(v=>Math.abs(v)<5000*4096))
  // What a place makes its colours of, four bits each, needs to know what the model has.
  made.forEach((bits,i)=>{
    for (let k=0;bits>>4*k;k++) if (bits>>4*k&15) assert(MADE.includes((bits>>4*k&15)-1) && small[kind[i]].made?.[k]!=null,small[kind[i]].id)
  })
}
// Tiles that tools took corners out of after the light was baked: what is left must fit the list.
const thinned=existsSync(root+'/props/thinned.bin') ? JSON.parse(gunzipSync(readFileSync(root+'/props/thinned.bin'))) : {gaps:true,tiles:{}}
assert(thinned.gaps,'props/thinned.bin has an older form')
for (const [id,[all,...runs]] of Object.entries(thinned.tiles)) {
  const path='props/'+(id.split('_').length===4?'cells/':'')+id+'.bin'
  check(path)
  let gone=0, end=0
  for (let j=0;j<runs.length;j+=2) {
    assert(runs[j]>=0 && runs[j+1]>0,path)
    end+=runs[j]+runs[j+1]
    gone+=runs[j+1]
  }
  assert(end<=all,path)
  assert.equal(gunzipSync(readFileSync(where(path))).readUInt32LE(),all-gone,path)
}
const edgeBytes=gunzipSync(readFileSync(root+'/ground/cells/lawn-edge.bin'))
const edges=edgeIndex(edgeBytes.buffer.slice(edgeBytes.byteOffset,edgeBytes.byteOffset+edgeBytes.byteLength))
for (const [name,tiles] of read('ground/cells/index.json')) {
  for (const i of tiles.keys()) {
    const id=name+'.'+i, path='ground/cells/'+id+'.bin'
    check(path)
    const terrain=gunzipSync(readFileSync(where(path)))
    const vertices=terrain.readUInt32LE(0), faces=(terrain.readUInt32LE(4)-terrain.readUInt32LE(8))/3
    const records=edges.get(id)
    assert(records && records.length>=vertices && (records.length-vertices)%8===0,
      'Mismatched lawn metadata for '+id)
    const corners=new DataView(records.buffer,records.byteOffset+vertices,records.length-vertices)
    let previous=-1
    for (let j=0;j<corners.byteLength;j+=8) {
      const face=corners.getUint32(j,true)
      assert(face>previous && face<faces && corners.getUint8(j+7)>0,'Invalid lawn corner in '+id)
      previous=face
    }
    edges.delete(id)
  }
}
assert.equal(edges.size,0)
const garden=read('beds/index.json')
assert.equal(garden.models.reduce((n,m)=>n+m.count,0),38297)
for (const [file] of garden.cells) check('beds/'+file+'.bin')
for (const i of garden.models.keys()) {
  check('beds/m'+i+'.bin')
  check('beds/v'+i+'.bin')
}
const plants=read('trees/cells/index.json')
for (const {name} of plants.cells) check('trees/cells/'+name+'.bin')
for (const model of plants.models) {
  check('trees/cells/'+model.pack+'.bin')
  for (const file of [model.sheet,...model.meshes.map(m=>m.map)].filter(Boolean))
    check('trees/'+(plants.aliases[file]??file).replace(/\.png$/,'.webp'))
}
for (const part of oakParts) check('trees/red-oak/model/'+part+'.bin')

const field=read('finishes/field/index.json')
assert.deepEqual(Object.keys(field.gi.lights).sort(),['gold','night','sun'])
assert.deepEqual([field.ground.step,field.gi.step,field.gi.stepZ],[.16,1.7,1.9])
for (const key of ['sun','gold','night','sky']) {
  for (let y=0;y<32;y++) for(let x=0;x<8;x++) {
    const file='finishes/ground-detail/'+key+'-'+x+'-'+y+'.webp'
    check(file)
    const bytes=readFileSync(where(file))
    assert.equal(bytes.toString('ascii',8,16),'WEBPVP8 ',file)
    assert.equal(bytes.readUInt16LE(26)&16383,772,file)
    assert.equal(bytes.readUInt16LE(28)&16383,900,file)
  }
}
assert.deepEqual([field.ground.width,field.ground.tiles],[GROUND_WIDTH,GROUND_BANDS])
for(const key of ['sun','gold']) {
  check('finishes/'+key+'.json')
  check('finishes/'+key+'.bin')
}
// Night uses a generated sky and its own light field.
const lamps=read('finishes/street-lamps.json')
check('finishes/lamp-depth.bin')
assert(lamps.length>0 && lamps.length<=1024)
assert.equal(gunzipSync(readFileSync(root+'/finishes/lamp-depth.bin')).length,lamps.length*128*128)
assert.equal(field.gi.nightRange,16)
for(const key of ['sun','gold','night']) {
  const prefix='finishes/field/'+key+'-'
  check(prefix+'base.bin')
  for (let i=0;i<16;i++) check(prefix+'g'+i+'.bin')
  for (let i=0;i<GROUND_PAGES;i++) check(prefix+'p'+i+'.bin')
  for (const facade of field.facades) check(prefix+facade.name+'.bin')
}

function scan(folder,file) {
  image(folder+'/'+file)
  check('mips/'+file+'.png')
}
for (const type of ['paving','grit','grass','asphalt']) {
  scan('ground',type+'.jpg')
  scan('ground',type+'-detail.jpg')
}
for (const file of ['mulch.jpg','mulch-detail.jpg','Repairs.png','Condition.png','Crowns.webp']) check('ground/'+file)
for (const type of ['normal','base']) for(let i=0;i<4;i++) scan('finishes',type+i+'.webp')
for (const type of ['bark','relief']) scan('trees/red-oak',type+'.webp')
for (const type of ['leaf','leaf-detail']) image('trees/red-oak/'+type+'.webp')
// Every file that the page read in the tours of 1 January 2027 (66 rounds on computer and phone) is here or with the light.
let read_=0
const roots=['light5/','nest/try2/public/','garden/public/','ground-next/public/']
for (const line of readFileSync(process.argv[5],'utf8').split('\n')) {
  if (!line.startsWith('200 ')) continue
  const r=roots.find(r=>line.includes('/'+r)), path=r&&line.slice(line.indexOf('/'+r)+r.length+1).trim()
  if (!path || path.startsWith('light/') || path==='index.html' || path.startsWith('assets/')) continue
  if (/^nitobe\//.test(path) && unread(path)) continue      // since then it reads the small copies
  assert(!unread(path),path+' is read and left out')
  check(path)
  read_++
}
for (const file of readFileSync(process.argv[6],'utf8').trim().split(/\r?\n/)) check('nitobe/'+file)
console.log(read_,'files of the tours are there;',elsewhere,'checked in the light repository; named by a list and left out on purpose:',skipped)
process.argv[3]=undefined
process.argv[2]=root
await import('./shore/load/verify.mjs')
await import('./outer/load/verify.mjs')
console.log('Verified',files.size,'runtime files in',root)
process.exit(0)      // a timer of the page's modules would keep this alive for ever
