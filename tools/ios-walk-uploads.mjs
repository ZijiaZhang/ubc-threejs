// Use dist or URL. Set ENGINE=webkit for Playwright WebKit.
import assert from 'node:assert/strict'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'

function monitor(){
  document.addEventListener('webglcontextlost',()=>{window.lost=true},true)
  const totals=window.uploads={calls:0,bytes:0,repeats:0,repeatBytes:0,frames:0,repeatFrames:0}
  const last=new WeakMap()
  const proto=WebGL2RenderingContext.prototype,upload=proto.bufferSubData
  proto.bufferSubData=function(target,dst,data,offset=0,length=0){
    upload.apply(this,arguments)
    const stride=data.BYTES_PER_ELEMENT||1
    const bytes=length?length*stride:data.byteLength-offset*stride
    totals.calls++
    totals.bytes+=bytes
    if(!(data instanceof Float32Array)||!bytes)return
    // Compare the uploaded subrange bit-for-bit, including signed zero and NaNs.
    const words=new Uint32Array(data.buffer,data.byteOffset+offset*4,bytes/4)
    let prev=last.get(data)
    if(!prev||prev.copy.length!==words.length){
      last.set(data,{target,dst,offset,copy:words.slice()})
      return
    }
    let same=prev.target===target&&prev.dst===dst&&prev.offset===offset
    for(let i=0;same&&i<words.length;i++)same=words[i]===prev.copy[i]
    if(same){
      totals.repeats++
      totals.repeatBytes+=bytes
    }else{
      prev.copy.set(words)
      Object.assign(prev,{target,dst,offset})
    }
  }
}

const apple=process.env.ENGINE==='webkit'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser
try{
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  for(const key of ['menu','view','pitch','yaw'])url.searchParams.delete(key)
  const params={renderer:'original',inspect:1,debug:1,place:1,light:'gold',quality:'high',range:'long',
    aa:'off',scale:100,reflection:'baked',off:'',on:'fog,bloom,ao,exposure'}
  for(const [key,value] of Object.entries(params))url.searchParams.set(key,value)
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  const page=await browser.newPage({
    viewport:{width:393,height:711},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,300))})
  await page.addInitScript(monitor)
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
    ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
  assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())

  const start=await page.evaluate(()=>{
    const {light,view}=campus,draw=light.draw,c=window.uploads
    // A streamed wall can checkpoint the HUD between two render passes.
    // It must never mix zero counters with a completed scene.
    const stats=document.querySelector('#stats')
    c.emptySamples=0
    new MutationObserver(()=>{
      const text=stats.textContent
      if(text.includes('· 0 calls') && Number(text.match(/^Main ([\d.]+)/m)?.[1])>0) c.emptySamples++
    }).observe(stats,{childList:true,subtree:true})
    view.yaw=-2.795
    view.pitch=.139
    // Count affected frames, since a single frame can update many attributes.
    let previous=c.repeats
    light.draw=function(...args){
      draw.apply(this,args)
      c.frames++
      if(c.repeats>previous)c.repeatFrames++
      previous=c.repeats
    }
    return view.position.toArray()
  })
  await page.keyboard.down('w')
  try{
    await page.waitForFunction(()=>window.lost||campus.view.position.z>-1,null,{timeout:60000})
  }catch(error){
    if(error.name!=='TimeoutError')throw error
    // A streamed obstacle can stop the walker. Still require a tile update below.
    console.warn('Walk stopped short of z=-1')
  }finally{await page.keyboard.up('w')}
  await page.waitForTimeout(3000)
  const before=await page.evaluate(()=>({...window.uploads}))
  await page.waitForTimeout(2000)
  const result=await page.evaluate(before=>{
    const {view,renderer}=campus,gl=renderer.getContext(),total=window.uploads
    const idle=Object.fromEntries(Object.keys(total).map(k=>[k,total[k]-before[k]]))
    return {position:view.position.toArray(),speed:view.speed,stats:document.querySelector('#stats').textContent,
      total,idle,lost:!!window.lost||gl.isContextLost(),error:gl.getError()}
  },before)
  console.log({start,...result})
  assert.deepEqual(errors,[])
  assert(!result.lost&&result.error===0)
  assert.match(result.stats,/^Frame [\d.]+ · Update [\d.]+ · Submit [\d.]+ ms/m)
  assert.match(result.stats,/^GPU pending /m)
  assert.match(result.stats,/^Pending at next frame /m)
  assert.match(result.stats,/^Main [\d.]+ · Shadows /m)
  assert.equal(result.total.emptySamples,0)
  assert(result.position[2]-start[2]>8&&result.speed<.01,'Expected a real walk and stop')
  assert(result.total.calls>0&&result.total.repeats<result.total.calls*.1,'Too many unchanged instance uploads')
  assert(result.idle.frames>1&&result.idle.repeatFrames<result.idle.frames,'Repeated buffer uploads on every idle frame')
}finally{
  await browser?.close()
  await server?.close()
}
