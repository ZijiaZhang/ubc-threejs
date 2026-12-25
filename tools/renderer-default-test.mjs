// Run against a production build. Exercise automatic selection without
// depending on which physical GPU the browser exposes to the test.
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { preview } from 'vite'
import { openGraphics, closeGraphics } from './menu-controls.mjs'

const server=process.env.URL ? null : await preview({preview:{host:'127.0.0.1',port:0}})
const home=new URL(process.env.URL||server.resolvedUrls.local[0])
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
try {
  for (const mode of ['missing','no-adapter']) {
    const page=await browser.newPage({viewport:{width:1176,height:960}})
    const errors=[]
    page.on('pageerror',e=>errors.push(e.message))
    await page.addInitScript(mode=>{
      const gpu=mode==='missing' ? undefined : {
        requestAdapter:async()=>null, getPreferredCanvasFormat:()=> 'bgra8unorm'
      }
      Object.defineProperty(navigator,'gpu',{value:gpu,configurable:true})
    },mode)
    const url=new URL(home)
    for (const [key,value] of Object.entries({menu:1,inspect:1,place:1,light:'night',
      quality:'high',scale:50,aa:'off',reflection:'baked',off:'grass,glass,water,prewarm'}))
      url.searchParams.set(key,value)
    await page.goto(url.href,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>document.querySelector('#spawn').options.length>0)
    assert.equal(await page.inputValue('#renderer'),mode==='missing'?'original':'webgpu')
    assert.equal(await page.isChecked('#start-debug'),false)
    // Details, renderer and debug are in the graphics sheet of the start menu.
    await openGraphics(page)
    await page.click('#advanced')
    assert(await page.isVisible('#feature-exposure'))
    if (mode==='missing') {
      await page.click('label[for="feature-exposure"]')
      await page.click('#apply-details')
      await page.click('#advanced')
      assert(!await page.isChecked('#feature-exposure'))
      await page.close()
      continue
    }
    await page.click('#apply-details')
    await closeGraphics(page)
    await page.click('#start-walk')
    await page.waitForURL(u=>u.searchParams.get('renderer')==='original',{timeout:30000})
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
    const status=()=>page.evaluate(()=>{
      const {light,renderer,state}=campus,gl=renderer.getContext()
      const program=renderer.info.programs.find(p=>gl.getUniformLocation(p.program,'meterEnabled')!==null)
      const reading=gl.getUniform(program.program,gl.getUniformLocation(program.program,'meterEnabled'))
      return [state.place,state.light,light.display().aa,light.display().effects.exposure,
        +renderer.toneMappingExposure,!!reading,gl.getError()]
    })
    await page.click('#options')
    for (const enabled of [true,false,true,false]) {
      const actual=await status()
      assert.deepEqual(actual,[1,'night','off',enabled,enabled?1.72:2.34,enabled,0])
      assert.equal(await page.getAttribute('#effect-exposure','aria-pressed'),String(enabled))
      await page.click('#effect-exposure')
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    }
    assert.deepEqual(errors,[])
    console.log('Automatic fallback, live exposure uniform and night exposure verified')
    await page.close()
  }
  // iPhone. Exposure has another default in each renderer. Both choices last,
  // and a reset follows the renderer chosen in the menu.
  const phone=await browser.newContext({viewport:{width:393,height:710},isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Mobile/15E148 Safari/604.1'})
  const page=await phone.newPage()
  const open=async query=>{
    await page.goto(new URL(query,home).href,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>document.querySelector('#spawn').options.length>0)
    await openGraphics(page)
  }
  const details=async change=>{
    await page.click('#advanced')
    await change?.()
    const on=await page.isChecked('#feature-exposure')
    await page.click('#apply-details')
    return on
  }
  const choose=async(renderer,expected)=>{
    await page.selectOption('#renderer',renderer)
    assert.equal(await details(),expected,'Exposure in '+renderer)
  }
  const flip=()=>details(()=>page.click('label[for="feature-exposure"]'))
  await open('?menu=1&renderer=webgpu')
  await choose('webgpu',true)
  await choose('original',false)
  await details(()=>page.click('#reset-details'))
  await choose('original',false)
  await choose('webgpu',true)
  assert.equal(await flip(),false)
  await choose('original',false)
  assert.equal(await flip(),true)
  await choose('webgl2',false)
  await choose('original',true)
  assert.equal(await page.textContent('#detail-count'),'1')
  // Starting saves both, whichever renderer runs.
  const started=page.waitForRequest(r=>r.isNavigationRequest() && r.url().includes('restart=1'))
  // On a phone the sheet lies over Start walk.
  await closeGraphics(page)
  await page.click('#start-walk')
  const query=new URL((await started).url()).searchParams
  assert.deepEqual([query.get('off'),query.get('on')],['exposure','exposure'])
  await open('?menu=1&renderer=webgpu')
  await choose('webgpu',false)
  await choose('original',true)
  await phone.close()
  console.log('Phone exposure settings of both renderers verified')
} finally {
  await browser.close()
  await server?.close()
}
