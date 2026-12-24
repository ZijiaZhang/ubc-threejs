// Another anti-aliasing during a walk: the old picture stays until the new one
// is ready, the last choice wins, and no frame draws into a forgotten target.
// Use dist or URL. RENDERER=webgl2 exercises the other backend, which loses the
// graphics device on Windows when the whole scene needs new shaders.
import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
import {preview} from 'vite'

const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const base=new URL(process.env.URL||server.resolvedUrls.local[0])
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
const errors=[]
try {
  for (const renderer of [process.env.RENDERER||'webgpu']) {
    const page=await browser.newPage({viewport:{width:900,height:560}})
    page.on('pageerror',e=>errors.push(e.stack||e.message))
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,400))})
    // Live reflections are drawn in the first seconds, with shaders of their own.
    const query={renderer,inspect:1,debug:1,reflection:'baked',place:2,light:'sun',quality:'high',lod:'low',range:'standard',aa:'taa-smaa',scale:'75',shadow:'2048'}
    await page.goto(new URL('?'+new URLSearchParams(query),base).href,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
    await page.waitForTimeout(1500)
    await page.evaluate(()=>{
      const {light,renderer}=campus, draw=light.draw, w=window.watch={frames:[],atOnce:0}
      light.draw=(...args)=>{
        const lost=!!(renderer.getRenderTarget()||renderer.getMRT())
        draw(...args)
        w.frames.push({aa:light.display().aa,changing:light.display().changing,lost})
      }
      const device=renderer.backend.device, make=device?.createRenderPipeline
      if (make) device.createRenderPipeline=function(...args) {
        if (light.display().changing) w.atOnce++
        return make.apply(this,args)
      }
    })
    const choose=(...list)=>page.evaluate(list=>{
      watch.frames.length=0
      const input=document.getElementById('antialias')
      for (const aa of list) {
        input.value=aa
        input.dispatchEvent(new Event('change'))
      }
      const {aa,changing}=campus.light.display()
      return {aa,changing,text:document.getElementById('render-size').textContent,
        hint:[...document.querySelectorAll('#preferences .fallback')].some(node=>!node.hidden)}
    },list)
    const settled=async aa=>{
      await page.waitForFunction(()=>!campus.light.display().changing&&watch.frames.length>2,null,{timeout:120000})
      const row=await page.evaluate(()=>({aa:campus.light.display().aa,frames:watch.frames,text:document.getElementById('render-size').textContent,
        textures:campus.renderer.info.memory.textures}))
      assert.equal(row.aa,aa)
      assert(!/Changing/.test(row.text),row.text)
      assert(row.frames.every(f=>!f.lost),'A frame began with the target of another pass')
      assert.deepEqual(errors,[])
      return row
    }
    // The first change needs the scene without motion vectors.
    const first=await choose('off')
    assert.deepEqual([first.aa,first.changing,first.hint],['taa-smaa','off',false])
    assert.match(first.text,/Changing to AA off…/)
    const walk=await settled('off')
    const waiting=walk.frames.filter(f=>f.aa==='taa-smaa').length
    assert(waiting>3,'The walk stood still during the change')
    // The last of several choices wins, and the one in use needs no change.
    await choose('taa','smaa')
    const last=await settled('smaa')
    assert(last.frames.every(f=>f.aa!=='taa'),'A choice that was taken back appeared')
    assert.equal((await choose('taa','smaa')).changing,undefined)
    await settled('smaa')
    // An effect during a change, and one after it
    await choose('taa')
    await page.evaluate(()=>document.getElementById('effect-bloom').click())
    await settled('taa')
    assert.equal(await page.evaluate(()=>campus.light.display().effects.bloom),false)
    await page.evaluate(()=>{watch.frames.length=0;document.getElementById('effect-bloom').click()})
    const {textures}=await settled('taa')
    assert.equal(await page.evaluate(()=>campus.light.display().effects.bloom),true)
    // Nothing is left behind by going there and back.
    for (const aa of ['off','taa']) {await choose(aa);await settled(aa)}
    const again=await settled('taa')
    assert(again.textures<=textures+1,`${textures} textures became ${again.textures}`)
    // Behind the loading screen the change is complete when the walk goes on.
    await choose('off')
    await page.click('#sky')
    await page.waitForFunction(()=>!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
    await settled('off')
    const made=await page.evaluate(()=>watch.atOnce)
    console.log(renderer,'frames during the first change',waiting,'pipelines at once',made,'textures',textures)
    assert(made<4,'Pipelines held up the walk')
    await page.close()
  }
  assert.deepEqual(errors,[])
} finally {
  await browser.close()
  if (server) await server.close()
}
