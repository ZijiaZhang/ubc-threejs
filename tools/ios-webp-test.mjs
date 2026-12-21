// Build first, or set URL. Optional ENGINE=webkit and CASE=pair,pairWater,webp,glass,water,both,off.
import assert from 'node:assert/strict'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'

// First reproduce the stripped-down iPhone settings. Then isolate the
// same captures with the rest of the detail switches enabled.
const reduced='facades,fittings,paverEdges,textures,plants,grass,groundLight,shadows,'
const variants={pair:reduced+'water',pairWater:reduced+'glass',
  webp:'glass,water',glass:'water',water:'glass',both:'',off:'atlas'}
const cases=process.env.CASE?.split(',')??Object.keys(variants)
for (const name of cases) assert(Object.hasOwn(variants,name),'Unknown CASE '+name)
const apple=process.env.ENGINE==='webkit'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser

async function test(name) {
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  for (const [k,v] of new URLSearchParams('place=1&inspect=1&debug=1&quality=high&range=long&scale=100&aa=off&off='+variants[name]))
    url.searchParams.set(k,v)
  const page=await browser.newPage({
    viewport:{width:393,height:711},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{if(m.type()==='error') errors.push(m.text().slice(0,300))})
  let loads=0
  page.on('domcontentloaded',()=>{if (++loads>1) errors.push('Unexpected reload')})
  await page.addInitScript(()=>document.addEventListener('webglcontextlost',()=>{window.lost=true},true))
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
    ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
  assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
  const config=await page.evaluate(()=>{
    const {state,renderer,view}=campus, gl=renderer.getContext()
    // Same spot one metre from spawn, independent of frame rate or keyboard timing.
    view.position.x=22.8
    view.position.z=-36
    return {size:[gl.drawingBufferWidth,gl.drawingBufferHeight],aa:campus.light.display().aa,
      place:state.place,high:state.high,distant:state.distant,features:state.features,
      floating:renderer.extensions.has('EXT_color_buffer_float')}
  })
  assert.deepEqual(config.size,[601,1088])
  assert(config.place===1&&config.high&&config.distant&&config.aa==='off')
  const {atlas,glass,water}=config.features
  assert.deepEqual(Object.keys(config.features).filter(k=>!config.features[k]&&k!=='post').sort(),
    variants[name].split(',').filter(Boolean).sort(),name+' feature selection')
  if (water&&!config.floating) console.warn(name,'No EXT_color_buffer_float, checking water fallback')
  const expected={pages:atlas?4:0,glass:glass?6:0,water:water&&config.floating?1:0}
  async function sample(stage,settled=false) {
    const result=await page.evaluate(()=>{
      const {renderer,traffic,readMemory,renderStats}=campus,gl=renderer.getContext()
      const mib=n=>Math.round(n/104857.6)/10
      return {stats:renderStats(),MiB:Object.fromEntries(Object.entries(readMemory()).map(([k,n])=>[k,mib(n)])),
        decodedMiB:mib(traffic().decoded),...renderer.info.memory,calls:renderer.info.render.calls,
        triangles:renderer.info.render.triangles,lost:!!window.lost||gl.isContextLost(),error:gl.getError()}
    })
    console.log(name,stage,JSON.stringify(result))
    assert.deepEqual(errors,[])
    assert(!result.lost&&result.error===0&&result.MiB.total>0&&result.MiB.peak>=result.MiB.total)
    assert.equal(result.stats.overlap,0,name+' overlapping captures')
    for (const [key,on] of Object.entries(expected)) {
      if (!on) assert.equal(result.stats[key],0,name+' unexpected '+key)
      else if (settled) assert(result.stats[key]>=on,name+' missing '+key)
    }
  }
  await sample('spawn')
  await page.waitForTimeout(4000)
  await page.waitForFunction(wanted=>{
    const stats=campus.renderStats()
    return window.lost||stats.overlap||Object.keys(wanted).every(k=>stats[k]>=wanted[k])
  },expected,{timeout:70000,polling:200}).catch(async error=>{await sample('timeout',true);throw error})
  await sample('idle',true)
  await page.evaluate(async()=>{
    const {view}=campus,yaw=view.yaw
    for(let i=1;i<=48;i++){
      await new Promise(requestAnimationFrame)
      view.yaw=yaw+i*Math.PI/24
    }
  })
  await page.waitForTimeout(2500)
  await sample('turn',true)
  await page.close()
}

try {
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  for(const name of cases) await test(name)
} finally {
  await browser?.close()
  await server?.close()
}
