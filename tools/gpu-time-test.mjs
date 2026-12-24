// The debug overlay shows how long the graphics card works on a frame, and an
// estimate where the browser has no timer. Use dist or URL.
// RENDERER=webgpu|webgl2|original exercises one renderer.
import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {busyTime,gpuTime} from '../src/gpu-time.js'

// Passes after each other, overlapping, one inside the other, and out of order
assert.equal(busyTime([[0,2],[3,4]]),3)
assert.equal(busyTime([[3,6],[0,4]]),6)
assert.equal(busyTime([[0,9],[2,3],[8,10]]),10)
assert.equal(busyTime([]),0)
// Only what comes after the frame before
assert.equal(busyTime([[0,9],[8,12]],6),6)
assert.equal(busyTime([[0,5]],6),0)

// A WebGL timer that answers late, is interrupted once, and belongs to a page
// whose debug overlay is closed in between.
{
  let ready=false, disjoint=false, ns=4e6, open=0, asked=0
  const timer={TIME_ELAPSED_EXT:1,GPU_DISJOINT_EXT:2}
  const gl={QUERY_RESULT_AVAILABLE:3,QUERY_RESULT:4,createQuery:()=>({}),getExtension:()=>timer,
    beginQuery(){assert.equal(open++,0,'Two timers at once');asked++},endQuery(){assert.equal(--open,0)},
    getParameter(){const was=disjoint;disjoint=false;return was},getQueryParameter:(query,name)=>name===3?ready:ns}
  let now=1000
  const real=performance.now
  performance.now=()=>now
  try {
    const gpu=gpuTime({getContext:()=>gl}), frame=(ms=16)=>{gpu.begin();gpu.end();now+=ms}
    frame()
    assert(gpu.supported)
    for (let i=0;i<20;i++) frame()
    assert.equal(asked,1,'A second timer started before the first answered')
    assert.equal(gpu.take(),null)
    ready=true
    frame()
    assert.deepEqual(gpu.take(),{mean:4,peak:4})
    assert.equal(gpu.take(),null,'A result was reported twice')
    ready=false
    frame(200)
    disjoint=ready=true
    frame()
    assert.equal(gpu.take(),null,'An interrupted timer was believed')
    gpu.reset()
    frame()
    assert.equal(gpu.take(),null,'A result from before the reset was kept')
    ns=0
    for (let i=0;i<60;i++) frame(100)
    assert(!gpu.supported,'A timer that never works should give way to the estimate')
    // A frame that breaks off, and an overlay that is closed in the middle of one
    const other=gpuTime({getContext:()=>gl})
    other.begin()
    now+=200
    other.begin()
    assert.equal(open,1)
    other.reset()
    assert.equal(open,0,'A timer went on after the reset')
    ready=false
    now+=200
    other.begin();other.end()
    now+=11000
    other.begin()
    assert(other.supported,'One long halt of the page ended the measurements')
    for (let i=0;i<120;i++) other.begin()
    assert(!other.supported,'A timer that never answers should give way to the estimate')
  } finally {performance.now=real}
  assert(!function(){const gpu=gpuTime({getContext:()=>({})});gpu.begin();gpu.end();return gpu.supported}())
}

// WebGPU: two frames in a row, of which the second begins while the first is still
// being shaded. Each pass takes 10 ms, and only 10 ms are the second frame's.
{
  Object.assign(globalThis,{GPUBufferUsage:{},GPUMapMode:{}})
  let times=[], mapped=false, timed=0
  const buffer={mapAsync:async()=>{assert(!mapped);mapped=true},getMappedRange:()=>BigUint64Array.from(times).buffer,unmap(){mapped=false}}
  const device={features:new Set(['timestamp-query']),createQuerySet:()=>({}),createBuffer:()=>buffer,queue:{submit(){assert(!mapped)}},
    createCommandEncoder:()=>({resolveQuerySet:(set,from,count)=>assert.equal(count,times.length),copyBufferToBuffer(){},finish(){}})}
  const pools={render:null}, backend={isWebGPUBackend:true,device,trackTimestamp:false,timestampQueryPool:pools}
  const gpu=gpuTime({backend}), pass=()=>backend.trackTimestamp && (timed++,backend.timestampQueryPool.render.allocateQueriesForContext('any'))
  const ms=list=>list.map(t=>BigInt(5e9+t*1e6))
  const frame=()=>{gpu.begin();pass();gpu.end();assert(!backend.trackTimestamp&&backend.timestampQueryPool===pools)}
  times=ms([0,10,3,20])
  frame();frame();frame()
  assert.equal(timed,2)
  await new Promise(setImmediate)
  assert.deepEqual(gpu.take(),{mean:10,peak:10})
  // Closed between the two frames, and after a frame that broke off
  await new Promise(resolve=>setTimeout(resolve,130))
  frame()
  gpu.reset()
  await new Promise(resolve=>setTimeout(resolve,130))
  gpu.begin();pass()
  gpu.reset()
  assert(!backend.trackTimestamp&&backend.timestampQueryPool===pools,'The timer stays connected after the reset')
  await new Promise(resolve=>setTimeout(resolve,130))
  times=ms([0,10,10,14])
  frame();frame()
  await new Promise(setImmediate)
  assert.deepEqual(gpu.take(),{mean:4,peak:4},'Passes of an earlier frame were counted')
}

const modes=process.env.RENDERER?[process.env.RENDERER]:['webgpu','webgl2','original']
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const base=new URL(process.env.URL||server.resolvedUrls.local[0])
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
const errors=[]
async function walk(renderer,timer) {
  const page=await browser.newPage({viewport:{width:1280,height:800}})
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,400))})
  await page.addInitScript(timer=>{
    // Each measurement ends with one of these two.
    globalThis.timers=0
    const {beginQuery}=WebGL2RenderingContext.prototype
    WebGL2RenderingContext.prototype.beginQuery=function(target,query) {
      if (target===0x88BF) timers++
      return beginQuery.call(this,target,query)
    }
    if (globalThis.GPUCommandEncoder) {
      const {resolveQuerySet}=GPUCommandEncoder.prototype
      GPUCommandEncoder.prototype.resolveQuerySet=function(...args) {
        timers++
        return resolveQuerySet.apply(this,args)
      }
    }
    if (globalThis.GPUAdapter) {
      const request=GPUAdapter.prototype.requestDevice
      GPUAdapter.prototype.requestDevice=async function(options={}) {
        if (!timer) options.requiredFeatures=[...options.requiredFeatures??[]].filter(name=>name!=='timestamp-query')
        const device=await request.call(this,options)
        device.addEventListener('uncapturederror',e=>console.error('GPU error',e.error.message))
        return device
      }
    }
    const extension=WebGL2RenderingContext.prototype.getExtension
    if (!timer) WebGL2RenderingContext.prototype.getExtension=function(name) {
      return name.startsWith('EXT_disjoint_timer') ? null : extension.call(this,name)
    }
  },timer)
  await page.goto(new URL('?'+new URLSearchParams({renderer,inspect:1,debug:1,place:2,light:'sun'}),base).href,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
  const line=await page.waitForFunction(()=>document.querySelector('#stats').textContent.match(/^GPU [≈≤\d].*/m)?.[0],null,{timeout:90000})
  return {page,text:await line.jsonValue()}
}
try {
  // One after another: pages that share the card also share its time.
  for (const renderer of modes) {
    const {page,text}=await walk(renderer,true)
    console.log(renderer,'·',text)
    const [,mean,peak]=text.match(renderer==='webgpu' ? /^GPU ([\d.]+) ms · Peak ([\d.]+) ms$/ : /^GPU ≤ ([\d.]+) ms · Peak ≤ ([\d.]+) ms$/)??[]
    assert(+mean>0&&+peak>=+mean,renderer+' has no measured time')
    // Most frames, and all of them once the overlay is closed, run without a timer.
    const share=()=>page.evaluate(async()=>{
      const start=performance.now(), before=timers
      for (let i=0;i<40 && performance.now()-start<15000;i++) await new Promise(requestAnimationFrame)
      return [timers-before,performance.now()-start]
    })
    const [on,time]=await share()
    await page.evaluate(()=>document.querySelector('#debug').click())
    const [off]=await share()
    console.log(renderer,'· measurements in',(time/1000).toFixed(1),'s:',on,'· overlay closed:',off)
    assert(on>0&&on<=time/120+2,'Too many frames carry a timer')
    assert.equal(off,0,'The timer goes on after the overlay is closed')
    await page.close()
  }
  for (const renderer of modes) {
    const {page,text}=await walk(renderer,false)
    console.log(renderer,'without a timer ·',text)
    assert.match(text,/^GPU ≈ [\d.]+ ms \(Frame − CPU, rough guess\)$/)
    await page.close()
  }
  assert.deepEqual(errors,[])
} finally {
  await browser.close()
  await server?.close()
}
