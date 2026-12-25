// Android gets the light assets and shadows of a phone, in both of its guises,
// but as many pixels as a PC unless the visitor picks fewer. Every choice of a
// PC is open to it, with a hint and a way back after a page that had to close.
// Desktop Chrome exercising the branch, not a physical device test. Build first.
// RENDERER=webgpu|original exercises one renderer.
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {lightingViews} from '../src/lighting-views.js'
import {openGraphics,closeGraphics} from './menu-controls.mjs'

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
  return tab(context)
}
async function tab(context) {
  const page=await context.newPage()
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,400))})
  return page
}
const open=(page,query)=>page.goto(new URL('?'+new URLSearchParams(query),base).href,{waitUntil:'domcontentloaded'})
const sizes=page=>page.locator('#start-shadow-size option').allTextContents()
// All that the start menu offers, without what Auto stands for
const offers=page=>page.evaluate(()=>[...document.querySelectorAll('#launch select:not(#spawn),#launch .row .pills')].map(o=>
  [...o.children].filter(c=>getComputedStyle(c).display!=='none').map(c=>c.textContent.trim().replace(/^Auto .*/,'Auto')).join(', ')))
const mark=page=>page.evaluate(()=>localStorage.getItem('ubc-walk.demanding.v1'))
// The hint of the start menu: the line that opens the graphics turns amber,
// and the sentence waits in the sheet.
const hinted=async page=>{
  const [line,sentence]=await page.evaluate(()=>[document.querySelector('#open-graphics').classList.contains('heavy'),
    !document.querySelector('#launch .demanding').hidden])
  assert.equal(line,sentence,'The line and the sentence of the hint differ')
  return line
}
try {
  // Who is a phone? Its automatic shadows are smaller. The choices are the same.
  let choices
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
    assert(list.includes('4096 px'),name)
    assert.equal(/ (768|1536) px/.test(list[0]),expected,name)
    choices??=await offers(page)
    assert(choices.length>9 && choices.some(o=>/^Auto, Off, FXAA, SMAA, TAA, TAA/.test(o)),choices.join('\n'))
    assert.deepEqual(await offers(page),choices,name)
    assert(!await hinted(page),name)
    await page.context().close()
  }
  for (const renderer of modes) {
    const page=await phone()
    // Choices from the time when Android was a desktop. A phone gave them up
    // when it had fewer to offer, and they do not come back by themselves.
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
    await openGraphics(page)
    if (rich) for (const [preset,scale] of [['low','75'],['medium','100'],['high','125']]) {
      await page.tap('#launch [data-preset="'+preset+'"]')
      assert.equal(await page.inputValue('#start-resolution'),scale)
      assert.equal(await page.inputValue('#start-shadow-size'),'auto')
      assert.equal(await page.getAttribute('#launch [data-preset="'+preset+'"]','aria-pressed'),'true')
      assert.equal((await sizes(page))[0],'Auto · '+(preset==='high'?1536:768)+' px')
    }
    if (rich) await page.tap('#launch [data-preset="low"]')
    assert(!await hinted(page))
    assert.equal(await page.locator('.demanding:visible').count(),0)

    // The settings of a computer
    const most={aa:'taa-smaa',scale:'100',pixels:'4',shadow:'4096',reach:'far',textures:'full',reflection:'live',quality:'high',range:'long'}
    const large=[412,892].map(v=>Math.floor(v*Math.sqrt(4147200/(412*892))))
    await open(page,{renderer,inspect:1,debug:1,place:2,light:'sun',lod:'high',...most})
    await ready()
    const full=await state()
    console.log(renderer,JSON.stringify(full))
    // The original renderer has no SMAA on a phone.
    assert.deepEqual([full.size,full.limited,full.aa,full.shadow,full.map,full.baked],
      [large,true,rich ? 'taa-smaa' : 'fxaa',4096,4096,'live'])
    assert.deepEqual(full.canvas,large)
    await page.screenshot({path:out+'/'+renderer+'-most.jpg',quality:92})
    // The polished floor of a room mirrors it, as on a computer.
    await page.evaluate(view=>campus.go(view),lightingViews.esb)
    await ready()
    await page.waitForFunction(()=>{
      const {list,mirror}=campus.rooms
      return list.find(room=>room.code==='ESB').plane?.value.y===1 && mirror.uniforms.floorMap.value
    },null,{timeout:60000})
    await page.screenshot({path:out+'/'+renderer+'-floor.jpg',quality:92})
    assert.equal(await mark(page),'1')
    await page.tap('#options')
    const hint=page.locator('#preferences .demanding')
    assert(await hint.isVisible())
    if (!rich) assert.match(await page.textContent('#preferences .fallback'),/^Active setting · FXAA$/)
    await page.screenshot({path:out+'/'+renderer+'-hint.jpg',quality:92})
    // Out of sight or in the menu the page may go without a complaint.
    const hide=hidden=>page.evaluate(hidden=>{
      if (hidden) Object.defineProperty(document,'hidden',{get:()=>true,configurable:true})
      else delete document.hidden
      document.dispatchEvent(new Event('visibilitychange'))
    },hidden)
    await hide(true)
    assert.equal(await mark(page),null)
    await hide(false)
    assert.equal(await mark(page),'1')
    await page.tap('#home')
    assert.equal(await mark(page),null)
    assert(await hinted(page))
    assert(await page.locator('#closed-note').isHidden())
    await openGraphics(page)
    assert(await page.locator('#launch .demanding').isVisible())
    await closeGraphics(page)
    await page.tap('#resume')
    assert.equal(await mark(page),'1')
    // Modest choices take the hint and the mark away. Full textures stay.
    await page.tap('#options')
    for (const [id,value] of [['pixels','auto'],['resolution','50'],['shadow-size','auto'],['antialias','fxaa']]) await page.selectOption('#'+id,value)
    assert(await hint.isVisible())
    assert.equal(await mark(page),'1')
    await open(page,{renderer,inspect:1,debug:1,place:2,light:'sun',lod:'high',...most,textures:'small',reflection:'baked',reach:'near'})
    await ready()
    await page.tap('#options')
    for (const [id,value] of [['pixels','auto'],['resolution','50'],['shadow-size','auto'],['antialias','fxaa']]) {
      // Without SMAA nothing is left for the last step of the original renderer.
      const above=rich || id!=='antialias'
      assert.equal(await hint.isVisible(),above,id)
      assert.equal(await mark(page),above ? '1' : null)
      await page.selectOption('#'+id,value)
    }
    assert(await hint.isHidden())
    assert.equal(await mark(page),null)
    if (rich) {
      await page.tap('#preferences [data-reach="far"]')
      assert(await hint.isVisible())
      assert.equal((await state()).chosen[0],'50')
      await page.tap('#preferences [data-reach="auto"]')
      assert(await hint.isHidden())
    }

    // A page that had to close leads to the menu, also from a direct link.
    await page.selectOption('#shadow-size','4096')
    assert.equal(await mark(page),'1')
    page.removeAllListeners('crash')
    const context=page.context(), closed=page.waitForEvent('crash')
    ;(await context.newCDPSession(page)).send('Page.crash').catch(()=>{})
    await closed
    await page.close()
    const next=await tab(context)
    await open(next,{renderer,inspect:1,place:2,light:'gold',...most})
    await next.locator('#closed-note').waitFor()
    assert(await next.evaluate(()=>!window.campus))
    assert.equal(await mark(next),null)
    assert(await hinted(next))
    await next.screenshot({path:out+'/'+renderer+'-closed.jpg',quality:92})
    await next.tap('#use-suggested')
    assert(await next.locator('#closed-note').isHidden())
    assert(!await hinted(next))
    for (const id of ['antialias','resolution','pixels','shadow-size']) assert.equal(await next.inputValue('#start-'+id),'auto',id)
    assert.equal(await next.getAttribute('#launch [data-textures="auto"]','aria-pressed'),'true')
    assert.equal(await next.getAttribute('#launch [data-reflection="baked"]','aria-pressed'),'true')
    assert.equal(await next.getAttribute('#launch [data-light="gold"]','aria-pressed'),'true')
    // Nothing brings the old settings back.
    await next.reload({waitUntil:'domcontentloaded'})
    if (await next.locator('#menu').isVisible()) {
      assert(await next.locator('#closed-note').isHidden())
      assert(!await hinted(next))
    }
    assert.deepEqual(await next.evaluate(()=>{
      const {aa,scale,pixels,shadow,reach,textures}=JSON.parse(localStorage.getItem('ubc-walk.display.v1'))
      return [aa,scale,pixels,shadow,reach,textures]
    }),Array(6).fill('auto'))

    // A lost device comes back with modest settings and full ones still saved.
    await open(next,{renderer,inspect:1,debug:1,place:2,light:'sun',lod:'high',...most})
    await next.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
    await next.evaluate(rich=>{
      const {renderer}=campus
      if (rich) renderer.onDeviceLost({api:'WebGPU',message:'Test',reason:null})
      else renderer.getContext().getExtension('WEBGL_lose_context').loseContext()
    },rich)
    await next.locator('#retry').waitFor()
    await Promise.all([next.waitForEvent('domcontentloaded'),next.tap('#retry')])
    await next.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
    assert.deepEqual(await next.evaluate(()=>{
      const {aa,scale,pixels,shadow,reach,textures,reflection,high}=campus.state
      return [aa,scale,pixels,shadow,reach,textures,reflection,high]
    }),['off','auto','auto','auto','auto','auto','baked',false])
    assert.equal(await mark(next),null)
    await context.close()
    assert.deepEqual(errors,[])
  }
} finally {
  await browser.close()
  await server?.close()
}
