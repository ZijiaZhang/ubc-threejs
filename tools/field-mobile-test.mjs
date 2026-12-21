// node tools/field-mobile-test.mjs
// Exercise the upload path without a GPU or a network connection.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import * as T from 'three'
import {PAGE,W,H,DEPTH,BASE,WALL,wallCache,install,decode} from '../src/field-pages.js'

const read=file=>readFileSync(new URL('../public/finishes/field/'+file,import.meta.url))
const {facades,ground}=JSON.parse(read('index.json'))
const scratch=new Uint8Array(2*PAGE)
const skies=['sun','gold','night']
let uploads=0
const reference=new Uint8Array((BASE-WALL)*PAGE)
const reset=()=>{reference.fill(0);reference.fill(255,(DEPTH-WALL)*PAGE)}
const slot=id=>id-WALL
for(const key of skies) {
  reset()
  const walls=wallCache(scratch,(id,pixels)=>{
    assert.deepEqual(pixels,reference.subarray(slot(id)*PAGE,(slot(id)+1)*PAGE),key+' wall layer '+id)
    uploads++
  })
  for(const e of facades) {
    const bytes=decode(gunzipSync(read(key+'-'+e.name+'.bin')))
    install(reference,e,bytes,undefined,slot)
    walls.add(e,bytes)
    scratch.fill(107)
  }
  // Reconstruct shared pages after all other owners have been evicted.
  for(const e of facades) walls.evict(e)
  reset()
  for(const e of [facades[7],facades[13]]) {
    const bytes=decode(gunzipSync(read(key+'-'+e.name+'.bin')))
    install(reference,e,bytes,undefined,slot)
    walls.add(e,bytes)
  }
  walls.clear()
}

Object.defineProperty(globalThis,'navigator',{value:{userAgent:'iPhone'},configurable:true})
const {detailLayers,groundDetail}=await import('../src/ground-detail.js')
const {traffic}=await import('../src/assets.js')
assert.equal(detailLayers,9)
// Synthetic packet pixels identify their time of day, absolute packet, and
// exact source coordinate. They catch off-by-one errors at the shared halos.
const imgW=2*W+4,imgH=2*H+4
let release
T.TextureLoader.prototype.loadAsync=async function(url) {
  const [,sky,x,y]=url.match(/(sun|gold|night|sky)-(\d+)-(\d+)\.webp$/)
  if(release) await release.promise
  const seed=+x+8*y+37*(skies.indexOf(sky)+1)
  return {image:{width:imgW,height:imgH,seed},dispose(){}}
}
globalThis.document={createElement(){
  return {getContext(){
    let source
    return {
      drawImage(image,x,y,w,h,dx,dy,dw,dh) {
        assert.deepEqual([dx,dy,dw,dh],[0,0,w,h])
        source={image,x,y}
      },
      getImageData(x,y,w,h) {
        const data=new Uint8ClampedArray(w*h*4)
        for(let j=0;j<h;j++)for(let i=0;i<w;i++) {
          const k=(j*w+i)*4
          data[k]=(source.image.seed+source.x+i+3*(source.y+j))&255
          data[k+1]=(source.x+i)&255
          data[k+2]=(source.y+j)&255
          data[k+3]=255
        }
        return {data}
      }
    }
  }}
}}

const layers=new Map(),tex={image:{depth:32+detailLayers}}
const copy=(_,slot,pixels)=>layers.set(slot,pixels.slice())
const make=key=>groundDetail(key,tex,ground.origin,copy,scratch)
function point(u,v) {
  const a=.88294759,b=.46947156,scale=a*a+b*b
  const px=u*W*.05-79.63+ground.origin[0],py=v*H*.05+ground.origin[1]
  return {x:10.44009164+(a*px-b*py)/scale,z:-55.54872128-(b*px+a*py)/scale}
}
async function settle(field,p) {
  for(let i=0;i<15;i++) {
    field.stream(p)
    await new Promise(resolve=>setImmediate(resolve))
  }
  assert(!traffic().active.some(Boolean))
}
function check(field,key,u,v,required=Infinity) {
  const cx=Math.floor(u),cy=Math.floor(v)
  for(let x=cx-1;x<=cx+1;x++)for(let y=cy-1;y<=cy+1;y++) {
    if(x<0||x>=16||y<0||y>=64)continue
    const d=Math.hypot(Math.max(0,Math.abs(x+.5-u)-.5)*W,Math.max(0,Math.abs(y+.5-v)-.5)*H)*.05
    if(d>=required)continue
    const slot=(x%3)+(y%3)*3
    assert.deepEqual([...field.table.subarray(slot*4,slot*4+4)],[x,y,1,32+slot])
    const data=layers.get(32+slot)
    assert.equal(data.length,PAGE)
    for(const i of [0,1,W,W+1])for(const j of [0,1,H,H+1]) {
      const sx=i+(x%2)*W+1,sy=j+(y%2)*H+1,k=(j*(W+2)+i)*4
      const sky=((x>>1)+(y>>1)*8+sx+3*sy)&255
      assert.deepEqual([...data.subarray(k,k+4)],[(sky+37*(skies.indexOf(key)+1))&255,sx&255,sy&255,sky])
    }
  }
}
const path=[[11.99,43.99],[12.01,44.01],[12.99,44.99],[13.01,45.01],[12.99,45.01],[12.99,44.99]]
for(const key of skies) {
  const field=make(key)
  await field.near(point(...path[0]))
  for(const [i,[x,y]] of path.entries()) {
    const p=point(x,y)
    field.stream(p)
    // Crossing a corner cannot evict anything in the 15 m disk, even
    // before the first incoming image has arrived.
    if(i && i!==2)check(field,key,x,y,15)
    await settle(field,p)
    check(field,key,x,y)
  }
  for(const [x,y] of [[.01,.01],[15.99,63.99]]) {
    const p=point(x,y)
    await field.near(p)
    await settle(field,p)
    check(field,key,x,y)
  }
  field.retire()
}
// A still-loading sky must not write to the reused texture after retirement.
layers.clear()
release=Promise.withResolvers()
const old=make('sun')
const pending=old.near(point(...path[0]))
old.retire()
release.resolve()
await pending
assert.equal(layers.size,0)
console.log('Verified',uploads,'wall uploads and all 9 mobile ground slots across three skies.')
