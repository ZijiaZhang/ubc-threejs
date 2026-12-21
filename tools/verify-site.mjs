// Check every indexed resource against the actual deploy folder. A tour only
// visits a small subset of these tiles, especially in the south of campus.
import { readFileSync, statSync } from 'node:fs'
import assert from 'node:assert/strict'
import { gunzipSync } from 'node:zlib'
import { scanParts } from '../src/scan-parts.js'
import { mobileMaps, mobileParts } from '../src/mobile-maps.js'
import { oakParts } from '../src/oak-codec.js'

const root=process.argv[2] || 'dist'
const files=new Set()
function check(path) {
  path=path.replace(/^\.\//,'')
  if (!files.has(path)) {
    assert(statSync(root+'/'+path).size>0,'Empty asset '+path)
    files.add(path)
  }
}
function read(path) {
  check(path)
  return JSON.parse(readFileSync(root+'/'+path))
}
function image(path) {
  const parts=scanParts['./'+path]
  if (parts) parts.forEach(check)
  else check(path)
}

for (const path of Object.values(mobileMaps)) (mobileParts[path] ?? [path]).forEach(check)
for (const path of ['index.html','credits.html','compare/index.html','places.json','ground/Fescue.glb',
  'trees/cells/trunks.bin','trees/mall.json','trees/red-oak/oak.json','trees/red-oak/anchors.bin',
  'ground/cells/base.bin','finishes/scans.json','finishes/walls.json']) check(path)
const starts=JSON.parse(readFileSync('src/starts.json'))
assert.deepEqual(starts,read('places.json').places.map(p=>[p.name,p.zh]))
for(const i of starts.keys()) for(const light of ['sun','gold','night']) check('menu/'+light+'-'+i+'.webp')
const buildings=read('buildings/horizon/index.json')
for (const {uid} of read('buildings/index.json')) {
  check('buildings/'+uid+'.bin')
  check('buildings/horizon/'+buildings[uid][0]+'.bin')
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
for (const [name,tiles] of read('ground/cells/index.json'))
  tiles.forEach((_,i)=>check('ground/cells/'+name+'.'+i+'.bin'))
const garden=read('beds/index.json')
assert.equal(garden.models.reduce((n,m)=>n+m.count,0),36388)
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
function packet(path,size) {
  check(path)
  assert.equal(gunzipSync(readFileSync(root+'/'+path)).length,size,path)
}
packet('finishes/baked-portal.bin',2277*97*4)
packet('finishes/baked-lamps.bin',4096*3968*4)
const solar=read('finishes/solar/index.json')
assert.deepEqual([solar.tile,solar.border],[512,2])
for(const key of ['sun','gold','night']) {
  const path='finishes/solar/'+key+'/'
  const {base,levels}=solar.lights[key]
  packet(path+'sky.bin',512*512*2)
  packet(path+'base.bin',base.width*base.height*2)
  assert.deepEqual(levels.map(l=>l.step),[.4,.1])
  for(const [i,{tiles}] of levels.entries()) {
    assert(tiles.length && new Set(tiles.map(t=>t.join('-'))).size===tiles.length)
    for(const [x,y] of tiles) check(path+i+'-'+x+'-'+y+'.bin')
  }
}
for(const key of ['sun','gold','night']) {
  const prefix='finishes/field/'+key+'-'
  check(prefix+'base.bin')
  for (let i=0;i<16;i++) check(prefix+'g'+i+'.bin')
  for (let i=0;i<16*field.ground.tiles;i++) check(prefix+'p'+i+'.bin')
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
for (const file of ['mulch.jpg','mulch-detail.jpg','Repairs.png','Condition.png']) check('ground/'+file)
for (const type of ['normal','base']) for(let i=0;i<4;i++) scan('finishes',type+i+'.webp')
for (const type of ['bark','relief']) scan('trees/red-oak',type+'.webp')
for (const type of ['leaf','leaf-detail']) image('trees/red-oak/'+type+'.webp')
console.log('Verified',files.size,'runtime files in',root)
