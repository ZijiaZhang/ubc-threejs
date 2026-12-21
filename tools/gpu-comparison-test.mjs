// Use dist or URL. Optional RENDERER=webgpu|webgl2, SKIP_WALK=1.
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {chromium} from 'playwright-core'
import {preview} from 'vite'

const choices=['webgpu','webgl2']
const modes=process.env.RENDERER?[process.env.RENDERER]:choices
assert(modes.every(mode=>choices.includes(mode)),'Expected RENDERER=webgpu or webgl2')
const out='test-results/gpu-check'
await mkdir(out,{recursive:true})
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser

// Install before the first pipeline is compiled. Three sets its own
// onuncapturederror handler, so use a separate event listener.
function monitor(){
  document.addEventListener('webglcontextlost',()=>console.error('WebGL context lost'),true)
  if(typeof GPUAdapter==='undefined')return
  const request=GPUAdapter.prototype.requestDevice
  GPUAdapter.prototype.requestDevice=async function(...args){
    const device=await request.apply(this,args)
    device.addEventListener('uncapturederror',event=>console.error('GPU uncapturederror',event.error.message))
    device.lost.then(info=>console.error('GPU device lost',info.reason,info.message))
    return device
  }
}

async function test(mode){
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  url.searchParams.delete('menu')
  const params={place:2,view:'mall-crossing',light:'sun',quality:'high',range:'long',aa:'off',
    scale:100,debug:1,inspect:1,reflection:'baked',bake:'on',off:'',on:'',renderer:mode}
  for(const [key,value] of Object.entries(params))url.searchParams.set(key,value)
  const page=await browser.newPage({
    viewport:{width:440,height:796},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const errors=[]
  function report(text){
    console.error(mode,text)
    errors.push(text.slice(0,400))
  }
  page.on('pageerror',e=>report(e.stack||e.message))
  page.on('crash',()=>report('Page crashed'))
  page.on('console',m=>{
    if(m.type()==='error'||/shader error|shader compilation failed|WebGL.*(?:INVALID_|OUT_OF_MEMORY)/i.test(m.text()))
      report(m.text())
  })
  await page.addInitScript(monitor)
  async function sample(stage){
    if(stage==='still')await page.waitForFunction(
      ()=>campus.renderStats().pages>0 && campus.light.display().glassWalls>0,null,{timeout:60000})
    // Give the same visible set a chance to reach its final LOD on both
    // backends. An uploaded preview during network activity skews the result.
    await page.evaluate(async()=>{
      const start=performance.now()
      let quiet=start
      while(performance.now()-quiet<1200){
        await new Promise(resolve=>setTimeout(resolve,80))
        const {active,waiting}=campus.traffic()
        if([...active,...waiting].some(Boolean))quiet=performance.now()
        if(performance.now()-start>60000)throw Error('Streaming did not settle')
      }
    })
    const row=await page.evaluate(async()=>{
      const {renderer,view,camera}=campus
      const {backend,info:{render}}=renderer
      // Three r187 counts render.calls cumulatively. Count each presented
      // interval containing a render once, even with multiple passes.
      const frame=()=>new Promise(requestAnimationFrame)
      const start=await frame()
      let now,frames=0,previous=render.calls,triangles=0,calls=0
      do{
        now=await frame()
        if(render.calls!==previous){
          previous=render.calls
          frames++
          triangles=render.triangles
          calls=render.drawCalls
        }
      }while(now-start<1800)
      await backend.device?.queue.onSubmittedWorkDone()
      const {x,z}=view?.position??camera.position
      return {backend:backend.isWebGPUBackend?'webgpu':backend.isWebGLBackend?'webgl2':'unknown',
        triangles,calls,fps:Math.round(frames*10000/(now-start))/10,x,z,yaw:view?.yaw??camera.rotation.y,
        pages:campus.renderStats().pages,walls:campus.light.display().glassWalls,
        contextLost:backend.gl?.isContextLost(),error:backend.gl?.getError()}
    })
    console.log(mode,stage,JSON.stringify(row))
    await page.screenshot({path:out+'/'+mode+'-'+stage+'.png'})
    assert.deepEqual(errors,[])
    assert.equal(row.backend,mode,'Unexpected renderer fallback')
    if(stage==='still')assert(row.pages>0&&row.walls>0,'Missing surface lighting or wall probes at Main Mall')
    assert(!row.contextLost&&!row.error&&row.triangles>0&&row.calls>0&&row.fps>0,'No valid rendered frames')
    return row
  }
  try{
    await page.goto(url.href,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>window.campus?.renderer&&!campus.state?.busy&&document.querySelector('#loading').hidden
      ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),'Scene initialization failed')
    const start=await sample('still')
    if(process.env.SKIP_WALK==='1')return start
    await page.keyboard.down('w')
    try{await page.waitForTimeout(3000)}finally{await page.keyboard.up('w')}
    const touch=await page.context().newCDPSession(page)
    const drag=(type,x)=>touch.send('Input.dispatchTouchEvent',{type,touchPoints:x==null?[]:[{x,y:400}]})
    await drag('touchStart',405)
    for(let i=1;i<=12;i++)await drag('touchMove',405-i*22)
    await drag('touchEnd')
    const end=await sample('walk')
    assert(Math.hypot(end.x-start.x,end.z-start.z)>.1,'W did not move the camera')
    assert(Math.abs(end.yaw-start.yaw)>.1,'Touch drag did not turn the camera')
    return start
  }catch(error){
    const status=await page.locator('#status').textContent({timeout:1500}).catch(()=>null)
    console.error(mode,'#status',status,error.message)
    throw error
  }finally{await page.close()}
}

try{
  browser=await chromium.launch({channel:'chrome'})
  const failures=[],starts=[]
  for(const mode of modes){
    try{starts.push(await test(mode))}catch(error){failures.push(error)}
  }
  if(failures.length)throw new AggregateError(failures,'GPU comparison failed')
  if(starts.length===2){
    const workload=({x,z,yaw,calls,triangles})=>({x,z,yaw,calls,triangles})
    assert.deepEqual(workload(starts[0]),workload(starts[1]),'Different workloads at the fixed camera')
  }
}finally{
  await browser?.close()
  await server?.close()
}
