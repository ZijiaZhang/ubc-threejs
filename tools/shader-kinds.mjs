// Writes src/shader-kinds.json: every kind of content the campus can show, one
// row for each that needs shaders of its own, and how near the nearest piece of
// it comes to each starting place. With ?fast=1 the page prepares all of them
// behind the loading screen, see src/gpu-prepare.js.
//
//   node tools/shader-kinds.mjs [check] [folder with public/]
//
// Run it after a change of the campus data (street tiles, buildings, plants,
// beds, rooms, beaches, outer map, places). With `check` it writes nothing and
// ends with an error if a kind or a place is missing or gone, or if no module
// makes a kind; the publishing workflow asks that. Other distances only change
// the order in which the shaders are made. Takes about ten seconds.
//
// A row is [key, pieces, near]. The key is a family and what the module that
// makes the content needs to be told: src/kinds.js gives it to the function that
// was offered for the family. near: in tens of metres, rounded up, in the order
// of `places`. In which passes a kind is drawn, and with which light, is known to
// the page and not to this list.
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { Worker, isMainThread, workerData, parentPort } from 'node:worker_threads'
import { decodePlaces } from '../src/small-codec.js'

const PARTS=3, OUT=new URL('../src/shader-kinds.json',import.meta.url)
const read=file=>JSON.parse(readFileSync(file,'utf8'))
if (isMainThread) await main()
else await tiles(workerData)

// The street tiles. Only the unpacked file tells which attributes a tile has and
// whether a clear pane is left in it, so the page's own function unpacks it.
async function tiles({root,part}) {
  const nothing=()=>{}, store={getItem:()=>null,setItem:nothing,removeItem:nothing}
  Object.defineProperty(globalThis,'navigator',{value:{userAgent:'Node',maxTouchPoints:0,platform:'Win32'},configurable:true})
  Object.assign(globalThis,{location:{search:'',href:'http://localhost/'},matchMedia:()=>({matches:false}),window:globalThis,addEventListener:nothing,
    document:{hidden:false,head:{append:nothing},addEventListener:nothing,getElementById:()=>null,createElement:()=>({getContext:()=>null,style:{}})}})
  for (const name of ['localStorage','sessionStorage']) Object.defineProperty(globalThis,name,{value:store,configurable:true})
  const [T,{siteMesh}]=await Promise.all([import('three'),import('../src/props.js')])
  const folder=root+'/public/props/', cells=read(folder+'cells/index.json'), paving=JSON.parse(gunzipSync(readFileSync(folder+'paving.bin')))
  const material=new T.MeshStandardMaterial(), pane=material.clone(), found=[]
  let n=0
  for (const [tier,i,j,left,top,right,bottom] of read(folder+'index.json')) {
    const key=[tier,i,j].join('_'), parent={tier,left,top,right,bottom,metres:1e9,d:0}
    for (const [id,[l,t,r,b]] of (cells[key] ?? [[left,top,right,bottom]]).entries()) {
      if (n++%PARTS!==part) continue
      const name=cells[key] ? key+'_'+id : key, raw=gunzipSync(readFileSync(folder+(cells[key] ? 'cells/' : '')+name+'.bin'))
      const {geometry:g,material:made}=siteMesh(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length),
        {tier,left:l,top:t,right:r,bottom:b,parent,paving:paving[name],name,url:name,d:0},material,pane,null)
      const layout=Object.entries(g.attributes).map(([name,a])=>name+':'+a.array.constructor.name.replace('Array','')+'x'+a.itemSize+(a.normalized ? 'n' : ''))
      found.push([layout.sort().join(' '),Array.isArray(made) && g.groups.some(q=>q.materialIndex===1 && q.count>0),l,t,r,b])
      g.dispose()
    }
  }
  parentPort.postMessage(found)
}

// What decides the shaders of a plant in closeMaterial() and billboard() of
// src/trees.js. Height, width and tint are numbers of its material (`given` in
// src/gpu-uniform.js) and not in the text.
function plantLook(models) {
  const leaves=new Set(models.filter(m=>m.kind==='tree').flatMap(m=>m.meshes.filter(s=>s.cut).map(s=>s.map)))
  return ({name,kind,meshes,sheet,width,height})=>JSON.stringify([kind,width>0 && height>0,!!sheet,!!sheet && name.includes('jacaranda'),
    [...new Set(meshes.map(({map,cut})=>[!!cut || map.includes('leaves'),!!map,!!cut,leaves.has(map)].map(Number).join('')))].sort()])
}

async function main() {
  const args=process.argv.slice(2), check=args[0]==='check'
  if (check) args.shift()
  const root=args[0] ?? new URL('..',import.meta.url).pathname.replace(/^\/(\w:)/,'$1').replace(/\/$/,''), open=file=>read(root+'/public/'+file)
  const {places}=open('places.json'), all=places.map(()=>0), rows=[]
  const away=([x0,z0,x1,z1],p)=>Math.hypot(Math.max(0,x0-p.x,p.x-x1),Math.max(0,z0-p.z,p.z-z1))
  const add=(key,boxes)=>rows.push([key,boxes.length,boxes.length ? places.map(p=>Math.ceil(Math.min(...boxes.map(b=>away(b,p)))/10)) : all])
  // Several rows from one table of boxes by key.
  const sorted=(family,table)=>{for (const [key,boxes] of Object.entries(table)) add(family+'/'+key,boxes)}
  const around=(x,z,r)=>[x-r,z-r,x+r,z+r]

  // The names that props.js offers for the layouts of a tile.
  const known={
    'finish:Uint8x4n normal:Int8x3n position:Float32x3 siteRange:Uint8x1':'plain',
    'finish:Uint8x4n normal:Int8x3n paverEdge:Uint16x4 position:Float32x3 siteRange:Uint8x1':'paver',
    'finish:Uint8x4n normal:Int8x3n paverEdge:Uint16x4 position:Float32x3 receiverUV:Uint16x3n siteRange:Uint8x1':'receiver',
  }
  const found=(await Promise.all(Array.from({length:PARTS},(_,part)=>new Promise((done,failed)=>{
    const worker=new Worker(new URL(import.meta.url),{workerData:{root,part}})
    worker.once('message',done)
    worker.once('error',failed)
  })))).flat()
  const site={plain:[],paver:[],receiver:[]}, clear={plain:[],receiver:[]}
  for (const [layout,pane,...box] of found) {
    const name=known[layout]
    if (!name) throw Error('A street tile has a layout that src/props.js offers no kind for: '+layout)
    site[name].push(box)
    // The edges of the paving do not reach the shader of a pane.
    if (pane) clear[name==='receiver' ? name : 'plain'].push(box)
  }
  // The small things say in the numbers of a paver's edges where they lie on their shared picture, and some have a clear pane.
  const things=root+'/public/props/small/', small=existsSync(things+'index.json') ? open('props/small/index.json').kinds : []
  if (small.length) {
    const raw=gunzipSync(readFileSync(things+'places.bin')), {n,kind,at}=decodePlaces(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length))
    for (let i=0;i<n;i++) {
      const box=around(at[3*i]/4096,at[3*i+2]/4096,small[kind[i]].radius)
      site.paver.push(box)
      if (small[kind[i]].panes) clear.plain.push(box)
    }
  }
  sorted('site',site)
  sorted('site-pane',clear)

  const buildings=open('buildings/index.json'), glazed=read(new URL('../src/open-glazing.json',import.meta.url))
  const outline=({origin:[x,,z],bounds:[x0,,z0,x1,,z1]})=>[x+x0,z+z0,x+x1,z+z1]
  const paved=readFileSync(new URL('../src/buildings.js',import.meta.url),'utf8').match(/const pavingInk = \{([\s\S]*?)\n\};/)[1].match(/VBL\d+(?=:)/g)
  sorted('facade',{plain:buildings.map(outline),paver:buildings.filter(b=>paved.includes(b.uid)).map(outline)})
  // How clear a pane is, is a number of its material and not of the shader.
  add('pane',buildings.filter(b=>b.glazing?.length || glazed[b.code]).map(outline))

  const shore=open('shore/index.json'), outer=open('outer/index.json'), tile=t=>[t[2],t[4],t[5],t[7]]
  const beach=shore.ground.tiles.map(tile), homes=[]
  for (let k=0;k<outer.near.length;k+=9) homes.push(outer.near.slice(k+5,k+9))
  for (const key of ['terrain/plain','terrain/state','base','lawn']) add(key,[])
  // Buildings change everywhere, see src/crossing.js.
  add('shield',[])
  add('shore-ground',beach)
  // The far streets are there from everywhere.
  add('outer-street',[])
  add('outer-house',homes)
  add('things/shore',beach)
  add('things/outer',homes)
  add('forest',[...beach,...homes])
  add('hedge-leaves',homes)
  add('lantern',homes)

  // One model stands for all that look alike to a shader. Trees stand in lists
  // of their own, all over the campus.
  const plants=open('trees/cells/index.json'), looks=new Map(), look=plantLook(plants.models)
  plants.models.forEach((model,i)=>{
    const key=look(model)
    if (!looks.has(key)) looks.set(key,{name:model.name,types:new Set()})
    looks.get(key).types.add(i)
  })
  for (const {name,types} of looks.values()) add('plant/'+name,plants.cells.filter(c=>c.types.some(i=>types.has(i))).map(c=>[c.x0,c.z0,c.x1,c.z1]))
  const beds=open('beds/index.json'), plots=[], cards=[]
  for (const [name,x,z] of beds.cells) {
    const raw=gunzipSync(readFileSync(root+'/public/beds/'+name+'.bin')), words=new Uint16Array(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length))
    plots.push([x,z,x+beds.size,z+beds.size])
    for (let k=0;k<words.length;k+=8) cards.push(around(x+(words[k+1]+.5)/1024,z+(words[k+3]+.5)/1024,0))
  }
  add('bed',plots)
  add('bed-card',cards)

  // The rooms differ in the row that the gloss has among their kinds of face.
  const rooms={}
  for (const [code,uid] of Object.entries(read(new URL('../src/rooms.json',import.meta.url))))
    (rooms[open('rooms/'+code.toLowerCase()+'/index.json').walk.kinds?.indexOf('gloss') ?? -1]??=[]).push(outline(buildings.find(b=>b.uid===uid)))
  sorted('room',rooms)
  const {origin:[x,,z],lights}=open('beaty/index.json')
  add('museum/'+lights.length,[[x-30,z-30,x+60,z+60]])
  const mall=places.filter(p=>/^Main Mall/.test(p.name)).map(p=>around(p.x,p.z,40))
  for (const key of ['oak-litter','oak-roots','shoots']) add(key,mall)
  add('fountain',[[29.6,-45.4],[72.3,228.9],[1268.7,1335.7],[1163.7,1489.5],[221.9,-519.4]].map(([x,z])=>around(x,z,8)))
  add('flag',[around(-172.8,-230.3,4)])

  const text='{"places":'+JSON.stringify(places.map(p=>[Math.round(p.x),Math.round(p.z)]))+',"kinds":[\n'+rows.map(row=>JSON.stringify(row)).join(',\n')+'\n]}\n'
  const code=['src/','tools/'].flatMap(dir=>readdirSync(new URL('../'+dir,import.meta.url)).filter(file=>file.endsWith('.js'))
    .map(file=>readFileSync(new URL('../'+dir+file,import.meta.url),'utf8'))).join('\n')
  const strange=[...new Set(rows.map(([key])=>key.split('/')[0]))].filter(family=>!code.includes("offer('"+family+"'"))
  if (strange.length) fail('No module offers a stand-in, see src/kinds.js: '+strange.join(', '))
  if (!check) {
    writeFileSync(OUT,text)
    console.log(rows.length+' kinds from '+found.length+' street tiles, '+text.length+' bytes')
    return
  }
  const old=read(OUT), now=JSON.parse(text), keys=list=>list.kinds.map(([key])=>key), run=' Run: node tools/shader-kinds.mjs'
  const lost=keys(now).filter(key=>!keys(old).includes(key)), gone=keys(old).filter(key=>!keys(now).includes(key))
  if (lost.length || gone.length) fail('src/shader-kinds.json is out of step with the campus data. Missing: '+(lost.join(', ') || 'none')+'. Gone: '+(gone.join(', ') || 'none')+'.'+run)
  if (JSON.stringify(old.places)!==JSON.stringify(now.places)) fail('src/shader-kinds.json has other starting places than places.json.'+run)
  console.log('src/shader-kinds.json has all '+rows.length+' kinds of the campus data'+(JSON.stringify(old)===JSON.stringify(now) ? '' : ', some at other distances (only the order).'+run))
}
function fail(text) {
  console.error(text)
  process.exit(1)
}

if (isMainThread) process.exit(0)      // a timer of the page's modules would keep the workers alive
