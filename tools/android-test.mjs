// Android gets the light assets and shadows of a phone, in both of its guises,
// but as many pixels as a PC unless the visitor picks fewer.
// Desktop Chrome exercising the branch, not a physical device test. Build first.
// RENDERER=webgpu|original exercises one renderer.
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {chromium} from 'playwright-core'
import {preview} from 'vite'

const modes=process.env.RENDERER?[process.env.RENDERER]:['webgpu','original']
const chrome='AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const base=new URL(process.env.URL||server.resolvedUrls.local[0]), out='test-results/android'
await mkdir(out,{recursive:true})
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
const errors=[]
// A 1440 x 3120 screen: 412 x 892 at 3.5
async function phone(agent='Mozilla/5.0 (Linux; Android 16; Pixel 10 Pro) '+chrome+' Mobile Safari/537.36',platform='Linux armv81',options={}) {
  const context=await browser.newContext({viewport:{width:412,height:892},deviceScaleFactor:3.5,isMobile:true,hasTouch:true,userAgent:agent,...options})
  await context.addInitScript(({platform,mouse})=>{
    Object.defineProperty(navigator,'platform',{get:()=>platform})
    if (navigator.maxTouchPoints) Object.defineProperty(navigator,'maxTouchPoints',{get:()=>5})
    // Playwright gives every page with touch a finger as its first pointer.
    const media=matchMedia
    if (mouse) globalThis.matchMedia=query=>query==='(pointer:coarse)' ? {matches:false} : media(query)
  },{platform,mouse:options.isMobile===false})
  const page=await context.newPage()
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,400))})
  return page
}
const open=(page,query)=>page.goto(new URL('?'+new URLSearchParams(query),base).href,{waitUntil:'domcontentloaded'})
const sizes=page=>page.locator('#start-shadow-size option').allTextContents()
try {
  // Who is a phone? The menu of one offers no shadows of 4096 px.
  const linux='Mozilla/5.0 (X11; Linux x86_64) '+chrome+' Safari/537.36'
  for (const [name,expected,...how] of [
    ['Android',true],
    ['Android asking for desktop pages',true,linux,'Linux armv81'],
    ['Linux PC with a touchscreen',false,linux,'Linux x86_64',{isMobile:false,viewport:{width:1400,height:900},deviceScaleFactor:1}],
    ['Windows PC with a touchscreen',false,linux.replace('X11; Linux x86_64','Windows NT 10.0; Win64; x64'),'Win32',{isMobile:false}],
    ['Chromebook',false,linux.replace('Linux','CrOS'),'Linux x86_64',{isMobile:false}],
  ]) {
    const page=await phone(...how)
    await open(page,{menu:1,renderer:'webgpu'})
    const list=await sizes(page)
    console.log(name,'·',list.join(', '))
    assert.equal(!list.includes('4096 px'),expected,name)
    await page.context().close()
  }
  for (const renderer of modes) {
    const page=await phone()
    // Choices from the time when Android was a desktop. A shadow map of
    // 4096 px is no longer on the list and falls back to the automatic one.
    await page.addInitScript(()=>localStorage.getItem('ubc-walk.display.v1') || localStorage.setItem('ubc-walk.display.v1',
      JSON.stringify({quality:'low',range:'standard',aa:'smaa',scale:'auto',shadow:'4096',lod:'low'})))
    await open(page,{renderer,inspect:1,debug:1,place:2,light:'sun'})
    const ready=async()=>{
      await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
        ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
      assert(await page.locator('#retry').isHidden(),await page.textContent('#status'))
    }
    const state=async()=>{
      // The original renderer counts frames, WebGPURenderer the calls of all frames.
      const n=await page.evaluate(()=>{const {render}=campus.renderer.info;return render.frame ?? render.calls})
      await page.waitForFunction(n=>{const {render}=campus.renderer.info;return (render.frame ?? render.calls)>n+3},n,{timeout:60000})
      await page.waitForTimeout(1300)
      return page.evaluate(()=>{
        const {renderer,scene,light,state}=campus, sun=scene.children.find(o=>o.isSunLight), {width,height,aa,limited,shadow}=light.display()
        return {size:[width,height],aa,limited,shadow,map:sun.shadow.mapSize.x,target:sun.shadow.map && [sun.shadow.map.width,sun.shadow.map.height],
          canvas:[renderer.domElement.width,renderer.domElement.height],chosen:[state.scale,state.shadow],baked:state.reflection,
          stats:document.querySelector('#stats').textContent}
      })
    }
    await ready()
    const start=await state(), automatic=renderer==='original' ? 1024 : 768, rich=renderer!=='original'
    console.log(renderer,JSON.stringify(start))
    assert.deepEqual(start.chosen,['auto','auto'])
    assert.equal(start.baked,'baked')
    // The new renderers draw 2.5 pixels per CSS pixel, the old one in low quality one.
    assert.deepEqual(start.size,rich ? [1030,2230] : [412,892])
    assert.equal(start.map,automatic)
    assert.match(start.stats,new RegExp('Shadow map '+automatic+'\\b'))
    await page.screenshot({path:out+'/'+renderer+'-start.jpg',quality:92})
    await page.tap('#options')
    for (const [shadow,size] of [['512',512],['1536',1536],['auto',automatic]]) {
      await page.selectOption('#shadow-size',shadow)
      const now=await state()
      assert.deepEqual([now.map,now.shadow],[size,size],'Shadow size '+shadow)
      // Both cascades lie side by side in one map.
      assert.deepEqual([...now.target].sort((a,b)=>a-b),[size,2*size])
      if (shadow!=='auto') await page.screenshot({path:out+'/'+renderer+'-shadow-'+shadow+'.jpg',quality:92})
    }
    for (const [scale,ratio] of [['25',.875],['50',1.75],['75',2.625],['200',7]]) {
      await page.selectOption('#resolution',scale)
      const now=await state(), most=Math.sqrt(8294400/(412*892))
      assert.deepEqual(now.size,[412,892].map(v=>Math.floor(v*Math.min(ratio,most))),'Render scale '+scale)
      assert.deepEqual(now.size,now.canvas)
      assert.equal(now.limited,ratio>most)
    }
    // The choice outlives the page.
    await page.selectOption('#resolution','33')
    await page.selectOption('#shadow-size','512')
    await open(page,{renderer,menu:1})
    assert.equal(await page.inputValue('#start-shadow-size'),'512')
    assert.equal(await page.inputValue('#start-resolution'),'33')
    if (rich) for (const [preset,scale] of [['low','75'],['medium','100'],['high','125']]) {
      await page.tap('#launch [data-preset="'+preset+'"]')
      assert.equal(await page.inputValue('#start-resolution'),scale)
      assert.equal(await page.inputValue('#start-shadow-size'),'auto')
      assert.equal(await page.getAttribute('#launch [data-preset="'+preset+'"]','aria-pressed'),'true')
      assert.equal((await sizes(page))[0],'Auto · '+(preset==='high'?1536:768)+' px')
    }
    await page.context().close()
    assert.deepEqual(errors,[])
  }
} finally {
  await browser.close()
  await server?.close()
}
