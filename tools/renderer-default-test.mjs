// Run against a production build. Exercise automatic selection without
// depending on which physical GPU the browser exposes to the test.
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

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
    await page.click('#start-walk')
    await page.waitForURL(u=>u.searchParams.get('renderer')==='original',{timeout:30000})
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
    const status=()=>page.evaluate(()=>{
      const {light,renderer,state}=campus,gl=renderer.getContext()
      const program=renderer.info.programs.find(p=>gl.getUniformLocation(p.program,'meterEnabled')!==null)
      const reading=gl.getUniform(program.program,gl.getUniformLocation(program.program,'meterEnabled'))
      return [state.place,state.light,light.display().aa,light.display().effects.exposure,
        renderer.toneMappingExposure,!!reading,gl.getError()]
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
} finally {
  await browser.close()
  await server?.close()
}
