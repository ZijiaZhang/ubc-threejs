// Build first. Run with Chrome, or ENGINE=webkit for the iPhone rendering path.
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'
import {openGraphics,closeGraphics} from './menu-controls.mjs'

const apple=process.env.ENGINE==='webkit'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const url=new URL(process.env.URL||server.resolvedUrls.local[0])
url.search='?renderer=original&menu=1&inspect=1'
let browser
try {
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  const page=await browser.newPage(apple?{
    viewport:{width:393,height:745},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 Version/18.4 Mobile/15E148 Safari/604.1',
  }:{viewport:{width:1280,height:800}})
  const errors=[],requests=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,300))})
  page.on('request',r=>requests.push(new URL(r.url()).pathname))
  const click=id=>apple?page.tap(id):page.click(id)
  async function shot(name){
    if(process.env.SHOTS!=='1')return
    await mkdir('test-results',{recursive:true})
    if(name==='last')await page.locator('#vista img').first().waitFor()
    await page.screenshot({path:'test-results/feature-'+(apple?'webkit':'chrome')+'-'+name+'.jpg',
      scale:'css',quality:93,animations:'disabled'})
  }
  const choices=()=>page.locator('#detail-settings input[type=checkbox]').evaluateAll(list=>
    Object.fromEntries(list.filter(input=>!input.closest('[hidden]')).map(input=>[input.id.slice(8),input.checked])))
  // The settings of the start menu are in its graphics sheet.
  async function openSettings(){
    await openGraphics(page)
    await click('#advanced')
    await page.locator('#detail-settings[open]').waitFor()
    assert(await page.locator('#detail-settings').evaluate(d=>d.scrollWidth<=d.clientWidth))
  }
  async function backToSettings(){
    await click('#options')
    await click('#home')
    await lastSample()
    await openSettings()
  }
  async function lastSample(){
    await openGraphics(page)
    await page.locator('#last-debug').waitFor({state:'visible'})
    assert.match(await page.textContent('#last-debug pre'),/WebGL.*MiB/s)
    assert(await page.isChecked('#start-debug'))
  }
  async function checkHud(){
    await page.locator('#stats').waitFor({state:'visible'})
    // The overlay is sampled periodically while uploads can change every frame.
    await page.waitForFunction(()=>{
      const text=document.querySelector('#stats').textContent
      // The timing section may also report a peak, measured in milliseconds.
      const usage=text.match(/WebGL estimate ([\d.]+) MiB · Peak ([\d.]+)/)
      const memory=campus.readMemory()
      return usage&&Math.abs(+usage[1]-memory.total/1048576)<1&&
        Math.abs(+usage[2]-memory.peak/1048576)<1
    },null,{timeout:15000})
    const memory=await page.evaluate(()=>campus.readMemory())
    assert(memory.buffers>0&&memory.textures>0&&memory.renderbuffers>=0)
    assert.equal(memory.total,memory.buffers+memory.textures+memory.renderbuffers)
    assert(memory.peak>=memory.total)
    assert.equal(await page.getAttribute('#debug','aria-pressed'),'true')
    console.log('Debug HUD',await page.textContent('#stats'))
  }
  async function check(expected){
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
      ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
    // Include the first wave of deferred terrain and light requests.
    await page.waitForTimeout(2300)
    const state=await page.evaluate(()=>{
      const {renderer,scene,state}=campus,gl=renderer.getContext()
      const sun=scene.children.find(o=>o.isSunLight)
      const unexpected=[]
      scene.traverse(o=>{
        if(o.name==='Lawn'||/^Red oak (leaves|branches) 1$/.test(o.name)||
            o.geometry?.attributes.paverEdge||o.geometry?.attributes.atlasUV)unexpected.push(o.name)
      })
      return {high:state.high,place:state.place,features:state.features,unexpected,
        shadows:[renderer.shadowMap.enabled,sun.castShadow,!!sun.shadow.map],
        triangles:renderer.info.render.triangles,lost:gl.isContextLost(),error:gl.getError()}
    })
    console.log(state)
    assert.equal(state.place,1)
    assert(state.high&&state.triangles>0&&!state.lost)
    assert.equal(state.error,0)
    for(const [key,value] of Object.entries(expected))assert.equal(state.features[key],value,key)
    assert.deepEqual(state.shadows,Array(3).fill(expected.shadows))
    assert.deepEqual(state.unexpected,[])
    assert.deepEqual(requests.filter(p=>/\/(v1\/index\.bin|finishes\/(ground-detail|ios-atlas|reflections)\/|ground\/Fescue\.glb|props\/(cells\/)?2_)/.test(p)),[])
    assert.deepEqual(errors,[])
  }
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await page.selectOption('#spawn','1')
  await openGraphics(page)
  await click('[data-quality="high"]')
  assert(await page.locator('#last-debug').isHidden())
  assert(!await page.isChecked('#start-debug'))
  await click('label:has(#start-debug)')
  assert(await page.isChecked('#start-debug'))
  await page.waitForFunction(()=>document.querySelector('#vista img:last-child')?.src.endsWith('/menu/sun-1.webp'))
  await shot('menu')
  await openSettings()
  await shot('detail')
  const defaults=await choices()
  for(const key of ['facades','fittings','paverEdges','textures','grass','plants','shadows','groundLight','atlas','glass','water'])
    assert.equal(defaults[key],true,key)
  assert.equal(defaults.post,apple?undefined:true)
  for(const key of ['fog','bloom','ao'])assert.equal(defaults[key],apple?false:undefined,key)
  assert.equal(defaults.exposure,!apple)
  await click('#disable-details')
  const off=await choices()
  assert(Object.values(off).every(v=>!v))
  await click('#apply-details')
  assert(!requests.some(p=>p.endsWith('.bin')||p.includes('/assets/main-')))
  // On an upright screen the sheet lies over Start walk.
  await closeGraphics(page)
  await click('#start-walk')
  await check(off)
  await checkHud()
  await shot('hud')
  await click('#options')
  await click('#debug')
  assert.equal(await page.getAttribute('#debug','aria-pressed'),'false')
  assert(await page.locator('#stats').isHidden())
  if(await page.locator('#preferences').isHidden())await click('#options')
  await click('#debug')
  await checkHud()
  if(await page.locator('#preferences').isVisible())await click('#options')

  await backToSettings()
  assert.deepEqual(await choices(),off)
  await click('#reset-details')
  assert.deepEqual(await choices(),defaults)
  await click('#apply-details')
  await closeGraphics(page)
  await click('#resume')
  await check(off)

  await backToSettings()
  assert.deepEqual(await choices(),off)
  await click('label[for="feature-shadows"]')
  const shadows={...off,shadows:true}
  if(apple){
    await click('label[for="feature-fog"]')
    shadows.fog=true
  }
  assert.deepEqual(await choices(),shadows)
  await click('#apply-details')
  await closeGraphics(page)
  await Promise.all([page.waitForEvent('domcontentloaded'),click('#start-walk')])
  await check(shadows)
  await checkHud()
  if(apple){
    assert.match(await page.textContent('#stats'),/Effects · Light shafts/)
    await click('#options')
    await click('#effect-fog')
    assert.equal(await page.evaluate(()=>campus.light.display().effects.fog),false)
    shadows.fog=false
  }
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await lastSample()
  await click('#last-debug summary')
  await page.locator('#last-debug pre').waitFor({state:'visible'})
  await shot('last')
  await openSettings()
  assert.deepEqual(await choices(),shadows)
  await click('#reset-details')
  assert.deepEqual(await choices(),defaults)
  assert.deepEqual(errors,[])
} finally {
  await browser?.close()
  await server?.close()
}
