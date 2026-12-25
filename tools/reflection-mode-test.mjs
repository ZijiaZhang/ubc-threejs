// Build first, or set URL. Desktop Chrome by default. PHONE=1 uses the
// iPhone profile in Chrome, ENGINE=webkit uses it in Playwright WebKit.
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'
import {openGraphics,closeGraphics} from './menu-controls.mjs'

const apple=process.env.ENGINE==='webkit'
const phone=apple||process.env.PHONE==='1'
const profile=apple?'webkit':phone?'iphone':'desktop'
const first=phone?'baked':'live', second=phone?'live':'baked'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser
try {
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  for (const key of ['reflection','debug','off','quality','restart']) url.searchParams.delete(key)
  for (const [key,value] of Object.entries({renderer:'original',menu:1,inspect:1,place:1,light:'sun',aa:'off'}))
    url.searchParams.set(key,value)
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  const page=await browser.newPage(phone?{
    viewport:{width:393,height:711},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  }:{viewport:{width:1366,height:864}})
  const errors=[],maps=[]
  let loads=0
  page.on('domcontentloaded',()=>loads++)
  page.on('pageerror',error=>errors.push(error.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',msg=>{if(msg.type()==='error') errors.push(msg.text().slice(0,300))})
  page.on('request',request=>{
    const path=new URL(request.url()).pathname
    if (path.includes('/finishes/reflections/')) maps.push(path)
  })
  await page.addInitScript(()=>document.addEventListener('webglcontextlost',()=>{window.lost=true},true))
  const click=selector=>phone?page.tap(selector):page.click(selector)
  const button=mode=>'#menu [data-reflection="'+mode+'"]'
  // The choice is in the graphics sheet of the start menu.
  async function selected(mode) {
    await openGraphics(page)
    for (const choice of ['live','baked']) {
      await page.locator(button(choice)).waitFor()
      assert.equal(await page.getAttribute(button(choice),'aria-pressed'),String(choice===mode))
    }
  }
  async function layout(mode) {
    await page.locator(button(mode)).evaluate(b=>b.scrollIntoView({block:'center',behavior:'instant'}))
    const boxes=await page.locator('#menu [data-reflection]').evaluateAll(nodes=>nodes.map(b=>{
      const {x,y,width,height}=b.getBoundingClientRect()
      return {x,y,width,height,clipped:b.scrollWidth>b.clientWidth+1||b.scrollHeight>b.clientHeight+1}
    }))
    const [a,b]=boxes
    assert.equal(boxes.length,2)
    assert(Math.abs(a.y-b.y)<1&&a.x+a.width<=b.x+1,'Overlapping or wrapped buttons')
    assert(boxes.every(r=>!r.clipped&&r.width>0&&r.height>0&&r.x>=0&&r.x+r.width<=page.viewportSize().width+1))
    await mkdir('test-results',{recursive:true})
    const path='test-results/reflection-settings-'+profile+'-'+mode+'.png'
    await page.screenshot({path,scale:'css',animations:'disabled'})
    console.log(path,boxes)
  }
  async function check(mode) {
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
      ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
    const state=await page.evaluate(()=>{
      const {reflection,features,high,place,debug}=campus.state
      return {reflection,high,place,debug,features:Object.keys(features).filter(k=>k!=='post'&&features[k]).sort()}
    })
    assert.deepEqual(state,{reflection:mode,high:true,place:1,debug:true,features:['glass','water']})
    assert.equal(await page.getAttribute('#debug','aria-pressed'),'true')
    await page.locator('#stats').waitFor({state:'visible'})
    const baked=mode==='baked'
    await page.waitForFunction(baked=>{
      const s=campus.renderStats()
      return window.lost||(baked?s.glassMap&&s.waterMap:s.glass>=6&&s.water>=1)
    },baked,{timeout:45000,polling:200})
    // Allow delayed capture work and any unexpected background downloads.
    await page.waitForTimeout(1200)
    const result=await page.evaluate(()=>{
      const gl=campus.renderer.getContext()
      return {...campus.renderStats(),lost:!!window.lost||gl.isContextLost(),error:gl.getError()}
    })
    console.log(profile,mode,result,maps)
    assert(!result.lost&&result.error===0)
    assert.equal(result.glassMap,baked)
    assert.equal(result.waterMap,baked)
    if (baked) {
      assert.equal(result.glass,0)
      assert.equal(result.water,0)
      assert(maps.some(path=>path.endsWith('/1-sun.bin')),'Missing Buck Fountain panorama')
    } else {
      assert(result.glass>=6&&result.water>=1)
      assert.deepEqual(maps,[],'Live mode requested a precomputed reflection')
    }
    assert.deepEqual(errors,[])
  }

  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await selected(first)
  await page.selectOption('#spawn','1')
  await click('[data-quality="high"]')
  assert(!await page.isChecked('#start-debug'))
  await click('label:has(#start-debug)')
  await click('#advanced')
  await click('#disable-details')
  for(const key of ['glass','water']) await click('label[for="feature-'+key+'"]')
  await click('#apply-details')
  await layout(first)
  // On a phone the sheet lies over Start walk.
  await closeGraphics(page)
  await click('#start-walk')
  await check(first)
  assert.equal(loads,1)

  // Change only the reflection source. This must start a fresh renderer.
  await click('#options')
  await click('#home')
  await selected(first)
  maps.length=0
  await click(button(second))
  await selected(second)
  await layout(second)
  await closeGraphics(page)
  await Promise.all([page.waitForEvent('domcontentloaded'),click('#start-walk')])
  await check(second)
  assert.equal(loads,2)

  // A plain menu visit must use the saved mode, while explicit links win.
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await selected(second)
  assert(await page.isChecked('#start-debug'))
  for (const mode of [first,second]) {
    url.searchParams.set('reflection',mode)
    await page.goto(url.href,{waitUntil:'domcontentloaded'})
    await selected(mode)
  }
  assert.deepEqual(errors,[])
} finally {
  await browser?.close()
  await server?.close()
}
