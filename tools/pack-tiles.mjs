// Optional importer for already exported Three.js campus data.
// node tools/pack-tiles.mjs ../path/to/original/public
import {readFileSync,writeFileSync,readdirSync,mkdirSync,statSync,cpSync} from 'node:fs'
import {Worker,isMainThread,workerData} from 'node:worker_threads'
import {join,resolve} from 'node:path'
import {gzipSync,gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {restoreTile} from '../src/tile-codec.js'

function encode(src) {
  const n=src.readUInt32LE(), count=src.readUInt32LE(4)
  const Index=n<65536?Uint16Array:Uint32Array
  const data=src.buffer.slice(src.byteOffset,src.byteOffset+src.length)
  const pos=new Float32Array(data,8,3*n)
  const off=8+19*n+n%4
  const idx=new Index(data,off,count)
  assert.equal(off+idx.byteLength,src.length)
  const out=Buffer.from(src)
  for(let a=0;a<3;a++){
    let prev=0
    for(let i=0,p=8+4*n*a;i<n;i++,p++){
      const f=pos[3*i+a]
      const v=f*8192-(f<0||Object.is(f,-0)?1:0)
      const d=v-prev, z=(d<<1)^(d>>31)
      prev=v
      out[p]=z
      out[p+n]=z>>>8
      out[p+2*n]=z>>>16
      out[p+3*n]=z>>>24
    }
  }
  let prev=0
  for(let i=0;i<count;i++){
    const diff=idx[i]-prev
    const d=n<65536 ? (diff<<16)>>16 : diff
    const z=(d<<1)^(d>>31)
    prev=idx[i]
    for(let k=0;k<idx.BYTES_PER_ELEMENT;k++)out[off+k*count+i]=z>>>(8*k)
  }
  const compressed=gzipSync(out,{level:7})
  const test=gunzipSync(compressed)
  assert(Buffer.from(restoreTile(test.buffer.slice(test.byteOffset,test.byteOffset+test.length))).equals(src))
  return compressed
}

if (isMainThread) {
  assert(process.argv[2], 'Provide the source public directory')
  const source=resolve(process.argv[2])
  assert.notEqual(source,resolve('public'))
  if (!process.env.SAMPLE && !process.argv.includes('--geometry-only')) {
    for (const name of ['places.json','finishes','ground','trees','compare']) {
      cpSync(join(source,name),join('public',name),{recursive:true})
    }
  }
  const dirs=process.argv.includes('--buildings') ? ['buildings'] :
    process.argv.includes('--props') ? ['props'] : ['props','buildings']
  const tiles=dirs.flatMap(dir=>{
    mkdirSync(join('public',dir),{recursive:true})
    return readdirSync(join(source,dir)).filter(f=>f.endsWith('.bin')).map(f=>join(dir,f))
  })
  const sizes=new Map(tiles.map(t=>[t,statSync(join(source,t)).size]))
  tiles.sort((a,b)=>sizes.get(b)-sizes.get(a))
  const files=process.env.SAMPLE?tiles.filter((_,i)=>i%25===0):tiles
  const workers=6
  await Promise.all(Array.from({length:workers},(_,id)=>new Promise((resolve,reject)=>{
    const w=new Worker(new URL(import.meta.url),{workerData:{source,files:files.filter((_,i)=>i%workers===id)}})
    w.on('error',reject)
    w.on('exit',code=>code===0?resolve():reject(new Error('Worker exited '+code)))
  })))
  for(const dir of dirs){
    const batch=files.filter(f=>f.startsWith(dir))
    const input=batch.reduce((s,f)=>s+sizes.get(f),0)
    const output=batch.reduce((s,f)=>s+statSync(join('public',f)).size,0)
    console.log(dir,batch.length,input,output,output/input)
    if (process.env.SAMPLE) continue
    const rows=JSON.parse(readFileSync(join(source,dir,'index.json'),'utf8'))
    const bytes=id=>statSync(join('public',dir,id+'.bin')).size
    for (const row of rows) {
      if (dir==='props') row[8]=bytes(row.slice(0,3).join('_'))
      else row.sizes=[bytes(row.uid),bytes(row.uid+'-far')]
    }
    writeFileSync(join('public',dir,'index.json'),JSON.stringify(rows))
  }
} else {
  for(const file of workerData.files) {
    const src=gunzipSync(readFileSync(join(workerData.source,file)))
    try { writeFileSync(join('public',file),encode(src)) }
    catch (e) {console.error(file);throw e}
  }
}
