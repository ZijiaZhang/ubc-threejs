// The far versions of the buildings.
//
//   node tools/lod/buildings.mjs --out <folder>                all of them, in some minutes
//   node tools/lod/buildings.mjs --out <folder> FRAS IONA      these alone, a few seconds each
//        --from <folder>   the published site data, public/ unless told otherwise
//        --table <file>    settings per building, tools/lod/buildings.json
//        --pictures <folder>   near and far side by side with numbers, see compare.mjs
//        --workers <n>     4 unless told otherwise
//        --set name=value  try a setting without writing it into the table
//        --free            leave the wanted numbers of triangles aside and take what the
//                          size of each building and the setting "least" give
//        --keep            write the numbers of triangles that came out into the table, with
//                          "least" where a wanted number led to another, so that the next
//                          run finds it at once
//
// A version made by hand, "hand" in the table, is a file beside this one: FRAS.glb as it
// comes from Blender, or FRAS.bin, the same small enough for the repository, which
// glb.mjs writes. The .glb counts if both are there.
//
// The folder receives index.json, horizon/index.json and horizon/<block>.bin as
// they lie in public/buildings. What is not built again comes from the folder
// itself where it is already there, or else from the published data.
import {existsSync,mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {gunzipSync,gzipSync} from 'node:zlib'
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads'
import {encode,open} from './mesh.mjs'
import {build,defaults,given} from './shell.mjs'
import {readHand} from './glb.mjs'
import {pictures} from './compare.mjs'
import {fixed,furnish,marked,order} from './glass.mjs'
import {flicker} from './flicker.mjs'

const json=file=>JSON.parse(readFileSync(file,'utf8'))

function settingsOf(table,row,free) {
  const {[row.code]:own,[row.uid]:other}=table.buildings, all={...table.all,...own,...other}
  if (free) {
    delete all.triangles
    delete all.least
  }
  return all
}

// One line for each building.
function writeTable(file,{all,buildings}) {
  const lines=Object.entries(buildings).sort(([a],[b])=>a<b ? -1 : 1).map(([code,entry])=>'    '+JSON.stringify(code)+': '+JSON.stringify(entry))
  writeFileSync(file,'{\n  "all": '+JSON.stringify(all)+',\n  "buildings": {\n'+lines.join(',\n')+'\n  }\n}\n')
}

function one(from,row,settings,talk) {
  const near=open(join(from,row.uid+'.bin')), t=performance.now()
  const glass=marked(row,near)
  const keys=fixed(row), say=(...a)=>{if (talk) console.log('  '+a.join(' '))}
  const hand=settings.hand && resolve(import.meta.dirname,settings.hand)
  const built=hand ? given(near,row.bounds,glass,readHand(hand)) : build(near,row.bounds,settings,glass,keys,say)
  // As few digits as go without a change to the picture and without flicker.
  let mesh, dark, first
  for (const way of hand ? ['still','firm','loose'] : ['firm','loose']) {
    const [m,d]=furnish(row,near,glass,keys,built,way), now=[built.measure(m).off,flicker(m,row.bounds,m.clear)]
    say(`${way}: off ${(100*now[0]).toFixed(2)} %, flickers ${(100*now[1]).toFixed(2)} %`)
    if (first && (now[0]>first[0]+.001 || now[1]>first[1]+.0005)) break
    first??=now
    mesh=m
    dark=d
  }
  const {index,glazing,ranges}=order(row,mesh)
  const data=encode({...mesh,index:mesh.position.length/3<65536 ? Uint16Array.from(index) : index})
  const next={...row,proxy:index.length/3,sizes:[row.sizes[0],gzipSync(data,{level:9}).length]}
  if (glazing) next.glazing=glazing
  if (ranges) next.farPanes=ranges
  if (settings.reach && settings.reach!==1) next.reach=settings.reach
  else delete next.reach
  return {row:next,data,note:{least:built.least,count:built.count,off:built.off,gone:built.gone,above:built.above,size:built.size,dark,seconds:(performance.now()-t)/1000}}
}

if (isMainThread) {
  const args=process.argv.slice(2), options={from:'public',table:join(import.meta.dirname,'buildings.json'),workers:'4'}, codes=[], set={}
  while (args.length) {
    const a=args.shift()
    if (a==='--set') {
      const [k,v]=args.shift().split('=')
      set[k]=isNaN(+v) ? JSON.parse(v) : +v
    } else if (a==='--free' || a==='--keep') options[a.slice(2)]=true
    else if (a.startsWith('--')) options[a.slice(2)]=args.shift()
    else codes.push(a.toUpperCase())
  }
  if (!options.out) throw Error('Where to? --out <folder>')
  const out=resolve(options.out), from=resolve(options.from,'buildings')
  if (out===from || out===resolve(options.from)) throw Error('Build into a folder of your own')
  mkdirSync(join(out,'horizon'),{recursive:true})
  const table=json(options.table), rows=json(join(from,'index.json')), blocks=json(join(from,'horizon/index.json'))
  const wanted=codes.length ? rows.filter(r=>codes.includes(r.code) || codes.includes(r.uid)) : rows
  for (const c of codes) if (!wanted.some(r=>r.code===c || r.uid===c)) throw Error('No building '+c)
  const started=Date.now(), made=new Map(), queue=[...wanted].sort((a,b)=>b.triangles-a.triangles)
  const receive=({row,data,note})=>{
    made.set(row.uid,{row,data:Buffer.from(data),note})
    const old=rows.find(r=>r.uid===row.uid)
    console.log(row.code.padEnd(6),row.uid,`near ${row.triangles}, far ${old.proxy} -> ${row.proxy}, bytes ${old.sizes[1]} -> ${row.sizes[1]}, off ${(100*note.off).toFixed(1)} %, gone ${(100*note.gone).toFixed(2)} %, ${note.size.toFixed(0)} m2, ${note.dark ? note.dark+' panes in another room, ' : ''}${note.seconds.toFixed(1)} s`)
  }
  const count=Math.min(+options.workers,queue.length)
  if (count===1) for (const row of queue) receive(one(from,row,{...settingsOf(table,row,options.free),...set},true))
  else await Promise.all(Array.from({length:count},()=>new Promise((done,fail)=>{
    const w=new Worker(new URL(import.meta.url),{workerData:{from}})
    const next=()=>{
      const row=queue.shift()
      if (row) w.postMessage([row,{...settingsOf(table,row,options.free),...set}])
      else w.terminate().then(done)
    }
    w.on('message',m=>{receive(m); next()})
    w.on('error',fail)
    next()
  })))
  // Packets of a neighbourhood hold the buildings one after another.
  const mine=existsSync(join(out,'index.json')) && existsSync(join(out,'horizon/index.json'))
  const base=mine ? out : from, baseRows=json(join(base,'index.json')), baseBlocks=json(join(base,'horizon/index.json')), places={}
  const members=new Map()
  for (const {uid} of rows) {
    const [key,start]=blocks[uid]
    if (!members.has(key)) members.set(key,[])
    members.get(key).push([start,uid])
  }
  let total=0
  for (const [key,list] of members) {
    list.sort((a,b)=>a[0]-b[0])
    const file=join(out,'horizon',key+'.bin'), change=list.some(([,uid])=>made.has(uid))
    if (!change) {
      const packed=readFileSync(join(base,'horizon',key+'.bin'))
      if (!mine) writeFileSync(file,packed)
      for (const [,uid] of list) places[uid]=baseBlocks[uid]
      total+=packed.length
      continue
    }
    const before=gunzipSync(readFileSync(join(base,'horizon',key+'.bin'))), parts=[]
    let cursor=0
    for (const [,uid] of list) {
      const data=made.get(uid)?.data ?? before.subarray(baseBlocks[uid][1],baseBlocks[uid][2])
      places[uid]=[key,cursor,cursor+data.length]
      cursor+=data.length
      parts.push(data)
    }
    const packed=gzipSync(Buffer.concat(parts),{level:9})
    total+=packed.length
    writeFileSync(file,packed)
  }
  if (options.keep) {
    for (const {row,note} of made.values()) {
      if (table.buildings[row.code]?.hand) continue
      const entry=table.buildings[row.code]={...table.buildings[row.code],triangles:Math.round(note.count/10)*10}
      const least=+(note.least ?? defaults.least).toPrecision(3)
      if (least===defaults.least) delete entry.least
      else entry.least=least
    }
    writeTable(options.table,table)
  }
  const result=baseRows.map(row=>made.get(row.uid)?.row ?? row)
  writeFileSync(join(out,'index.json'),JSON.stringify(result))
  writeFileSync(join(out,'horizon/index.json'),JSON.stringify(Object.fromEntries(rows.map(r=>[r.uid,places[r.uid]]))))
  if (options.pictures) for (const r of await pictures(from,out,resolve(options.pictures),[...made.keys()],+options.workers)) console.log(r.text)
  console.log(made.size,'built in',((Date.now()-started)/1000).toFixed(0)+' s. All',result.length,'far versions:',result.reduce((t,r)=>t+r.proxy,0),'triangles,',total,'bytes')
} else {
  parentPort.on('message',([row,settings])=>{
    try {
      const {data,...rest}=one(workerData.from,row,settings,false)
      parentPort.postMessage({...rest,data})
    } catch (error) {
      error.message=row.code+': '+error.message
      throw error
    }
  })
}
