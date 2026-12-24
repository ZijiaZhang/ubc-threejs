// Another anti-aliasing during a walk comes behind the loading screen, at the
// same place, and is complete when the walk goes on. An effect changes without
// a halt. Use dist or URL, and RENDERER=webgl2 for the other backend, which
// loads the page again.
import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
import {preview} from 'vite'

const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const base=new URL(process.env.URL||server.resolvedUrls.local[0]), renderer=process.env.RENDERER||'webgpu'
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
const errors=[]
try {
  const page=await browser.newPage({viewport:{width:900,height:560}})
  page.on('pageerror',e=>errors.push(e.stack||e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,400))})
  // Live reflections are drawn in the first seconds, with shaders of their own.
  const query={renderer,inspect:1,debug:1,reflection:'baked',place:2,light:'sun',quality:'high',lod:'low',range:'standard',aa:'taa-smaa',scale:'75',shadow:'2048'}
  await page.goto(new URL('?'+new URLSearchParams(query),base).href,{waitUntil:'domcontentloaded'})
  const ready=()=>page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
  await ready()
  await page.waitForTimeout(1500)
  await page.evaluate(()=>{
    const {light,renderer,state}=campus, draw=light.draw, w=window.watch={walked:0,atOnce:0}
    let filter=light.display().aa
    light.draw=(...args)=>{
      const lost=!!(renderer.getRenderTarget()||renderer.getMRT())
      if (lost) w.lost=true
      draw(...args)
      const {aa}=light.display()
      if (aa!==filter && !state.busy) w.walked++      // the first picture of a filter
      filter=aa
    }
    const device=renderer.backend.device, make=device?.createRenderPipeline
    if (make) device.createRenderPipeline=function(...args) {
      if (!state.busy && light.display().changing) w.atOnce++
      return make.apply(this,args)
    }
  })
  const look=()=>page.evaluate(()=>({aa:campus.light.display().aa,pose:[...campus.view.position.toArray(),campus.view.yaw],
    text:document.getElementById('render-size').textContent,textures:campus.renderer.info.memory.textures,
    hint:!document.querySelector('#preferences .fallback').hidden,...window.watch}))
  async function choose(aa) {
    const before=await look(), started=Date.now()
    const during=await page.evaluate(aa=>{
      const input=document.getElementById('antialias')
      input.value=aa
      input.dispatchEvent(new Event('change'))
      return {busy:campus.state.busy,screen:!document.getElementById('loading').hidden,saved:JSON.parse(localStorage.getItem('ubc-walk.display.v1')).aa}
    },aa)
    assert.deepEqual(during,{busy:before.aa!==aa,screen:before.aa!==aa,saved:aa})
    await ready()
    const time=Date.now()-started
    await page.waitForTimeout(400)
    const after=await look()
    assert.equal(after.aa,aa)
    assert.deepEqual(after.pose,before.pose)
    assert(!after.hint && !after.lost && !after.walked,JSON.stringify(after))
    assert.deepEqual(errors,[])
    return {...after,time}
  }
  const times={}
  for (const aa of ['off','smaa','taa','taa']) times[aa]??=(await choose(aa)).time
  // An effect stays a change within the walk.
  let textures
  for (const on of [false,true]) {
    await page.evaluate(()=>document.getElementById('effect-bloom').click())
    assert.equal(await page.evaluate(()=>campus.state.busy),false)
    await page.waitForFunction(on=>!campus.light.display().changing&&campus.light.display().effects.bloom===on,on,{timeout:60000})
    ;({textures}=await look())
  }
  // Nothing is left behind by going there and back.
  for (const aa of ['off','taa']) await choose(aa)
  const last=await look()
  assert(last.textures<=textures+1,`${textures} textures became ${last.textures}`)
  console.log(renderer,'milliseconds per change',JSON.stringify(times),'pipelines at once',last.atOnce??'not counted','textures',textures)
  assert(!(last.atOnce>=4),'Pipelines held up the walk')
} finally {
  await browser.close()
  if (server) await server.close()
}
