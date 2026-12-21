// Build a complete, fresh set of replacements without touching public/.
// Stage retains both coarse parent files and split children for analysis.
// Only one of each pair is needed by the streaming client.
import assert from 'node:assert/strict'
import {copyFileSync,existsSync,mkdirSync,readFileSync,statSync} from 'node:fs'
import {dirname,join,resolve} from 'node:path'
import {GROUND_PAGES} from '../../src/field-pages.js'

const root=resolve('test-results/modular')
const stage=join(root,'stage/public')
const destination=join(root,'release')
const read=name=>JSON.parse(readFileSync(join(stage,name)))
const check=name=>assert(!name.includes('..')&&/^[a-zA-Z0-9_.\/-]+$/.test(name),name)
let files=0,bytes=0
function save(name,length,source=stage,sourceName=name) {
  check(name)
  check(sourceName)
  const target=join(destination,name),file=join(source,sourceName)
  const size=statSync(file).size
  assert(size>0, name)
  if(length!==undefined) assert.equal(size,length,name)
  mkdirSync(dirname(target),{recursive:true})
  copyFileSync(file,target)
  files++
  bytes+=size
}
assert(!existsSync(destination),'Move the previous release to a separate directory first')
const horizon=read('buildings/horizon/index.json'), blocks=new Set()
save('buildings/index.json')
save('buildings/horizon/index.json')
for(const {uid,sizes} of read('buildings/index.json')) {
  save('buildings/'+uid+'.bin',sizes[0])
  blocks.add(horizon[uid][0])
}
for(const key of blocks) save('buildings/horizon/'+key+'.bin')
save('beaty/index.json')
for(const part of read('beaty/index.json').meshes) save('beaty/'+part.file,part.bytes)
const split=read('props/cells/index.json')
save('props/index.json')
save('props/cells/index.json')
save('props/cells/heights.json')
for(const row of read('props/index.json')){
  const key=row.slice(0,3).join('_')
  if(split[key]) split[key].forEach((box,i)=>save('props/cells/'+key+'_'+i+'.bin',box[4]))
  else save('props/'+key+'.bin',row[8])
}
save('ground/cells/base.bin')
save('ground/cells/lawn-edge.bin')
save('ground/cells/index.json')
for(const [key,cells] of read('ground/cells/index.json'))
  cells.forEach((box,i)=>save('ground/cells/'+key+'.'+i+'.bin',box.at(-1)))
const plants=read('trees/cells/index.json')
save('trees/mall.json',undefined,join(root,'raw'))
save('trees/cells/index.json')
save('trees/cells/trunks.bin')
for(const pack of new Set(plants.models.map(m=>m.pack))) save('trees/cells/'+pack+'.bin')
for(const {name} of plants.cells) save('trees/cells/'+name+'.bin')
const garden=read('beds/index.json')
save('beds/index.json')
for(const [key] of garden.cells) save('beds/'+key+'.bin')
for(const i of garden.models.keys()) for(const kind of ['m','v']) save('beds/'+kind+i+'.bin')
const field=read('finishes/field/index.json')
save('finishes/field/index.json')
for (const key of ['sun','gold','night','sky']) {
  for (let y=0;y<32;y++) for(let x=0;x<8;x++) {
    const file=key+'-'+x+'-'+y+'.webp'
    save('finishes/ground-detail/'+file,undefined,resolve('test-results/ground-5/packed'),file)
  }
}
save('finishes/street-lamps.json',undefined,join(root,'raw'))
save('finishes/lamp-depth.bin',undefined,join(root,'raw'))
for(const meta of ['gi','surface','walls']) save('finishes/'+meta+'.json',undefined,join(root,'raw'))
for(const time of Object.keys(field.gi.lights)){
  const savePage=key=>save('finishes/field/'+time+'-'+key+'.bin')
  savePage('base')
  for(let i=0;i<16;i++) savePage('g'+i)
  for(let i=0;i<GROUND_PAGES;i++) savePage('p'+i)
  for(const {name} of field.facades) savePage(name)
}
// Only include pages in this release's index. Older bakes and debug
// products may remain in the offline working directory.
const atlas=resolve('test-results/sun-atlas/production')
const solar=JSON.parse(readFileSync(join(atlas,'index.json')))
const direct=name=>save('finishes/solar/'+name,undefined,atlas,name)
direct('index.json')
for(const key of Object.keys(field.gi.lights)) {
  direct(key+'/base.bin')
  save('finishes/solar/'+key+'/sky.bin',undefined,resolve('test-results/baked-sky'),key+'.bin')
  for(const [i,{tiles}] of solar.lights[key].levels.entries())
    for(const [x,y] of tiles) direct(key+'/'+i+'-'+x+'-'+y+'.bin')
}
for(const file of ['baked-portal.bin','baked-lamps.bin'])
  save('finishes/'+file,undefined,resolve('test-results/baked-lamps'),file)
console.log('Prepared',files,'indexed files,',bytes,'bytes')
