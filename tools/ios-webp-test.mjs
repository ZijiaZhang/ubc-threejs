// Build first, or set URL. Optional ENGINE=webkit and CASE=waterOnly,nightPairWater,glassOnly.
import assert from 'node:assert/strict'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'

// First isolate the precomputed maps. Then check them with all the
// other details enabled, with and without the WebP lighting atlas.
const reduced='facades,fittings,paverEdges,textures,plants,grass,groundLight,shadows,'
const variants={waterOnly:reduced+'atlas,glass',nightPairWater:reduced+'glass',glassOnly:reduced+'atlas,water',
  pair:reduced+'water',pairWater:reduced+'glass',
  webp:'glass,water',glass:'water',water:'glass',both:'',off:'atlas'}
const cases=process.env.CASE?.split(',')??Object.keys(variants)
for (const name of cases) assert(Object.hasOwn(variants,name),'Unknown CASE '+name)
const apple=process.env.ENGINE==='webkit'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser

// One drag from the right side rotates 60 degrees. Keep the same pointer
// down on the return leg so crossing into the joystick region is harmless.
async function turn(page,touch,back) {
  const start=await page.evaluate(()=>campus.view.yaw)
  const arc=Math.PI/3
  if (touch) {
    const dispatch=(type,f)=>touch.send('Input.dispatchTouchEvent',{type,
      touchPoints:f==null?[]:[{x:365-f*arc*711/2.7,y:355}]})
    for (let i=0;i<(back?1:6);i++) {
      await dispatch('touchStart',0)
      for(let j=1;j<=8;j++) await dispatch('touchMove',j/8)
      if (back) {
        await page.waitForFunction(yaw=>Math.abs(campus.view.yaw-yaw)<.1,start+arc,{timeout:3000})
        for(let j=7;j>=0;j--) await dispatch('touchMove',j/8)
      }
      await dispatch('touchEnd')
    }
  } else {
    // Playwright WebKit lacks a low-level touch sequence API.
    await page.evaluate(async({start,arc,back})=>{
      for(let i=1;i<=(back?16:48);i++){
        await new Promise(requestAnimationFrame)
        campus.view.yaw=start+(back&&i>8?16-i:i)*arc/8
      }
    },{start,arc,back})
  }
  await page.waitForFunction(yaw=>Math.abs(campus.view.yaw-yaw)<.1,start+(back?0:2*Math.PI),{timeout:3000})
}

async function test(name) {
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  for (const [k,v] of new URLSearchParams('renderer=original&place=1&inspect=1&debug=1&quality=high&range=long&scale=100&aa=off&off='+variants[name]))
    url.searchParams.set(k,v)
  const light=name==='nightPairWater'?'night':'sun'
  url.searchParams.set('light',light)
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
  const touch=apple?null:await page.context().newCDPSession(page)
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  // Start as soon as a drag can reach the canvas. Don't wait for the
  // streamed geometry, UV seams, light pages or reflection maps.
  await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.elementFromPoint(365,355)===campus.renderer.domElement
    ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
  const config=await page.evaluate(()=>{
    if (!document.querySelector('#retry').hidden) throw Error(document.querySelector('#status').textContent)
    const {state,renderer,view}=campus, gl=renderer.getContext()
    // Same spot one metre from spawn, independent of frame rate or keyboard timing.
    view.position.x=22.8
    view.position.z=-36
    return {size:[gl.drawingBufferWidth,gl.drawingBufferHeight],aa:campus.light.display().aa,
      place:state.place,high:state.high,distant:state.distant,features:state.features,light:state.light}
  })
  assert.deepEqual(config.size,[601,1088])
  assert(config.place===1&&config.high&&config.distant&&config.aa==='off')
  assert.equal(config.light,light)
  const {atlas,glass,water}=config.features
  const optional=['fog','ao','bloom','exposure']
  assert(optional.every(k=>!config.features[k]),'Optional effects should start disabled')
  assert.deepEqual(Object.keys(config.features).filter(k=>!config.features[k]&&k!=='post'&&!optional.includes(k)).sort(),
    variants[name].split(',').filter(Boolean).sort(),name+' feature selection')
  const expected={pages:atlas?4:0,glassMap:glass,waterMap:water}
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
    for (const key of ['glass','water','overlap'])
      assert.equal(result.stats[key],0,name+' unexpected capture '+key)
    for (const [key,on] of Object.entries(expected)) {
      if (!on||settled) assert.equal(result.stats[key],on,name+' '+stage+' '+key)
    }
  }
  await sample('spawn')
  await turn(page,touch,true)
  await sample('swipe')
  async function settle(stage) {
    await page.waitForTimeout(2500)
    await page.waitForFunction(wanted=>{
      const stats=campus.renderStats()
      return window.lost||stats.overlap||stats.glass||stats.water||
        Object.keys(wanted).every(k=>stats[k]===wanted[k])
    },expected,{timeout:70000,polling:200}).catch(async error=>{await sample('timeout',true);throw error})
    await sample(stage,true)
  }
  await settle('idle')
  await turn(page,touch,false)
  await settle('turn')
  await page.close()
}

try {
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  for(const name of cases) await test(name)
} finally {
  await browser?.close()
  await server?.close()
}
