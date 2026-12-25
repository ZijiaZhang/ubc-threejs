// Use dist or URL. Default: WebGPU, then in-place WebGL 2. RENDERER=webgpu|webgl2
// exercises one backend without requiring the other. PLAYWRIGHT_BROWSERS_PATH
// may point at a Playwright Chromium installation instead of installed Chrome.
import assert from 'node:assert/strict'
import {existsSync} from 'node:fs'
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {openGraphics,closeGraphics} from './menu-controls.mjs'

const modes=process.env.RENDERER?[process.env.RENDERER]:['webgpu','webgl2']
const names={webgpu:'WebGPU',webgl2:'WebGL 2'}
assert(modes.every(mode=>Object.hasOwn(names,mode)),'Unknown RENDERER')
const effects=['fog','bloom','ao','exposure']
const details=['facades','fittings','paverEdges','textures','plants','grass','groundLight','atlas','shadows','glass','water']
const nativeOnly=['volume','prewarm']
const selected=Object.fromEntries([...details,...effects,'farShadows',...nativeOnly].map(key=>[key,key!=='grass']))
const tiers=['low','balanced','high','ultra']
const wanted={place:2,light:'gold',high:true,range:'long',aa:'taa',scale:'100',shadow:'auto',lod:'high',
  debug:true,reflection:'live',baked:true}
const sizes={100:[601,1088],150:[851,1539]}
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser,page
const errors=[]

function monitor(){
  document.addEventListener('webglcontextlost',()=>console.error('WebGL context lost'),true)
  if(typeof GPUAdapter==='undefined')return
  const request=GPUAdapter.prototype.requestDevice
  GPUAdapter.prototype.requestDevice=async function(...args){
    const device=await request.apply(this,args)
    device.addEventListener('uncapturederror',e=>console.error('GPU uncapturederror',e.error.message))
    device.lost.then(info=>{if(info.reason!=='destroyed')console.error('GPU device lost',info.message)})
    return device
  }
}
const tap=id=>page.tap('#'+id)
const select=(id,value)=>page.selectOption('#'+id,value)
async function preferences(){
  if(await page.isHidden('#preferences'))await tap('options')
}
async function checkTier(panel,active){
  for(const tier of tiers){
    const button=page.locator('#'+panel+' [data-lod="'+tier+'"]')
    assert(await button.isVisible()&&await button.isEnabled(),tier+' LOD unavailable')
    assert.equal(await button.getAttribute('aria-pressed'),String(tier===active),tier+' LOD selection')
  }
}
async function distances(id,desktop=false){
  await page.click('#'+id)
  const dialog=page.locator('#lod-settings')
  await dialog.waitFor()
  assert.doesNotMatch(await dialog.innerText(),/\p{Script=Han}/u,'Expected English distance table')
  assert.equal(await dialog.locator('input,#reset-lod,#apply-lod').count(),0,'Distance table must be read-only')
  for(const [key,high,ultra] of [['oak',desktop?142:25,200],['facade',desktop?300:68,desktop?600:300]]){
    const row=dialog.locator('tr[data-key="'+key+'"]')
    for(const tier of tiers){
      const text=(await row.locator('td[data-tier="'+tier+'"]').textContent()).trim()
      const metres=Number(text)
      assert(text&&Number.isFinite(metres)&&metres>=0,key+' '+tier+' distance')
      if(tier==='high')assert.equal(metres,high)
      if(tier==='ultra')assert.equal(metres,ultra)
    }
  }
  await page.click('#cancel-lod')
  await dialog.waitFor({state:'hidden'})
}
async function previewSize(id,scale){
  const text=await page.textContent('#'+id)
  assert(text.replace(/\s*×\s*/g,'×').includes(sizes[scale].join('×')),id+' unexpected size '+text)
}
async function ready(){
  await page.waitForFunction(()=>window.campus?.renderer&&!campus.state.busy&&document.querySelector('#loading').hidden
    ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
  assert(await page.locator('#retry').isHidden(),'Scene initialization failed')
  assert.deepEqual(errors,[])
}

async function sample(mode,stage){
  // Require a new rendered frame after each change, not just updated controls.
  await page.waitForFunction(()=>!campus.state.busy&&!campus.light.display().changing,null,{timeout:120000})
  const prior=await page.evaluate(()=>campus.renderer.info.render.calls)
  await page.waitForFunction(n=>{
    const {render}=campus.renderer.info,stats=document.querySelector('#stats')
    const {aa,width,height,shadow}=campus.light.display()
    const hud=stats.textContent.replace(/\s*×\s*/g,'×').toUpperCase()
    return render.calls>n&&render.drawCalls>0&&render.triangles>0&&!stats.hidden&&/\d+ FPS\b/.test(hud)
      &&hud.includes(width+'×'+height+' '+aa.toUpperCase())&&(!campus.state.features.shadows||hud.includes('SHADOW MAP '+shadow))
  },prior,{timeout:20000})
  const row=await page.evaluate(async({keys,flags,effects})=>{
    const {renderer,state,light,view,scene}=campus,{backend,info:{render}}=renderer
    const shadow=scene.children.find(o=>o.isSunLight).shadow
    await backend.device?.queue.onSubmittedWorkDone()
    const d=light.display(),pick=(obj,names)=>Object.fromEntries(names.map(k=>[k,obj?.[k]]))
    return {api:backend.isWebGPUBackend?'webgpu':backend.isWebGLBackend?'webgl2':null,
      settings:pick(state,keys),features:pick(state.features,flags),aa:d.aa,effects:pick(d.effects,effects),
      lod:d.lod,main:d.triangles?.main,farShadows:d.farShadows,volume:d.volume,
      prewarmed:d.prewarmed,farMask:shadow.getCamera(1).layers.mask,shadowSize:shadow.mapSize.x,far:scene.fog.far,
      saved:JSON.parse(localStorage.getItem('ubc-walk.display.v1'))?.lod,
      pose:[...view.position.toArray(),view.yaw,view.pitch],size:[d.width,d.height],
      canvas:[renderer.domElement.width,renderer.domElement.height],stats:document.querySelector('#stats').textContent,
      calls:render.drawCalls,triangles:render.triangles,error:backend.gl?.getError(),lost:backend.gl?.isContextLost()}
  },{keys:Object.keys(wanted),flags:Object.keys(selected),effects})
  console.log(mode,stage,JSON.stringify(row))
  assert.deepEqual(errors,[])
  assert.equal(row.api,mode)
  assert(row.calls>0&&row.triangles>0&&!row.error&&!row.lost)
  assert(row.stats.includes(names[mode]))
  assert.deepEqual(row.settings,wanted)
  assert.deepEqual(row.features,selected)
  assert.deepEqual(row.size,row.canvas)
  assert.deepEqual(row.size,sizes[wanted.scale])
  assert.equal(row.saved,wanted.lod)
  assert.equal(row.lod,wanted.lod)
  assert(row.main>0,'No main-camera triangles submitted')
  // Shadow quality is independent of AA, post-processing and model detail.
  assert.equal(row.aa,wanted.aa)
  assert.deepEqual(row.effects,Object.fromEntries(effects.map(k=>[k,selected[k]])))
  assert.equal(row.farShadows,selected.shadows&&selected.farShadows)
  assert.equal(row.farMask!==0,row.farShadows)
  assert.equal(row.prewarmed>0,mode==='webgpu'&&selected.prewarm)
  assert.equal(row.volume,mode==='webgpu'&&selected.volume&&row.effects.fog)
  return row
}

function sameView(before,after){
  assert.equal(after.far,before.far,'View distance changed')
  assert(after.pose.every((v,i)=>Math.abs(v-before.pose[i])<.01),'Camera pose changed')
}

async function menu(mode,initial){
  // Place and time are on the menu itself, the rest in its graphics sheet. On
  // an upright screen the sheet lies over the menu.
  if(initial){
    await select('spawn',String(wanted.place))
    await page.tap('[data-light="'+wanted.light+'"]')
  }
  await openGraphics(page)
  if(initial){
    assert.equal(await page.inputValue('#renderer'),'original')
    assert.equal(await page.locator('#launch [data-lod]:visible').count(),0)
    assert(await page.isHidden('#start-lod'))
    // The quality modes belong to the original renderer. A choice made there stays.
    await page.tap('[data-quality="high"]')
    await select('renderer',mode)
    assert(await page.isHidden('[data-quality="high"]'))
    await checkTier('launch','low')
    for(const key of ['distance','reflection']){
      const value=key==='distance'?wanted.range:wanted[key]
      await page.tap('[data-'+key+'="'+value+'"]')
    }
    await checkTier('launch','low')
    await select('start-antialias',wanted.aa)
    // Inspect ultra without loading an ultra scene.
    for(const tier of ['low','balanced','ultra','high']){
      await page.tap('#launch [data-lod="'+tier+'"]')
      await checkTier('launch',tier)
      assert.equal(await page.getAttribute('[data-quality="high"]','aria-pressed'),'true')
    }
    await select('start-resolution','150')
    await previewSize('start-render-size','150')
    await select('renderer','original')
    assert(await page.isHidden('#start-lod'))
    await previewSize('start-render-size','100')
    await select('renderer',mode)
    await select('start-resolution',wanted.scale)
    await page.check('#start-debug')
  }
  await distances('start-lod')
  await checkTier('launch',wanted.lod)
  await previewSize('start-render-size',wanted.scale)
  assert.equal(await page.inputValue('#renderer'),mode)
  assert.equal(await page.inputValue('#start-antialias'),wanted.aa)
  assert.equal(await page.inputValue('#start-resolution'),wanted.scale)
  assert.equal(await page.getAttribute('[data-reflection="live"]','aria-pressed'),'true')
  await tap('advanced')
  if(initial){
    if(mode==='webgpu')assert(await page.isChecked('#feature-prewarm'),'WebGPU prewarming should default to on')
    await tap('reset-details')
    await page.uncheck('#feature-grass')
    for(const key of effects)await page.check('#feature-'+key)
  }
  for(const [key,on] of Object.entries(selected)){
    const input=page.locator('#feature-'+key)
    if(mode==='webgl2'&&nativeOnly.includes(key)){
      assert(await input.isHidden(),key+' should only be offered on WebGPU')
      continue
    }
    assert(await input.isVisible()&&await input.isEnabled(),key+' unavailable')
    assert.equal(await input.isChecked(),on,key)
  }
  await tap(initial?'apply-details':'cancel-details')
  await closeGraphics(page)
  await tap(initial?'start-walk':'resume')
  await ready()
}

async function toggle(key){
  await tap('effect-'+key)
  selected[key]=!selected[key]
  assert.equal(await page.getAttribute('#effect-'+key,'aria-pressed'),String(selected[key]))
}

async function edit(mode,restore=false){
  await preferences()
  await distances('lod')
  await preferences()
  await checkTier('preferences',wanted.lod)
  const before=await sample(mode,'before-lod')
  for(const tier of restore?['high']:['low','balanced']){
    await page.tap('#preferences [data-lod="'+tier+'"]')
    wanted.lod=tier
    await ready()
    await preferences()
    await checkTier('preferences',tier)
    assert.equal(await page.getAttribute('#high','aria-pressed'),'true')
    const after=await sample(mode,'lod-'+tier)
    sameView(before,after)
    assert.equal(after.shadowSize,before.shadowSize,'LOD changed shadow quality')
  }
  // Isolate the switches while real-time shadows and daytime fog are active.
  if(mode==='webgl2')assert(await page.isHidden('#effect-volume'))
  for(const key of mode==='webgpu'?['farShadows','volume']:['farShadows']){
    await toggle(key)
    await sample(mode,key+'-off')
    await toggle(key)
    await sample(mode,key+'-on')
  }
  await select('antialias','off')
  wanted.aa='off'
  for(const key of effects)await toggle(key)
  await sample(mode,'toggle')
  for(const key of effects)if(!selected[key]&&(restore||key!=='ao'))await toggle(key)
  await tap('bake')
  wanted.baked=!wanted.baked
  wanted.scale=restore?'100':'150'
  wanted.aa=restore?'taa':'fxaa'
  await select('resolution',wanted.scale)
  await previewSize('render-size',wanted.scale)
  await select('antialias',wanted.aa)
  // On a cold ANGLE cache the first motion-vector pass compiles the scene
  // again. Allow that transition the same window as an initial load.
  await page.tap('#options',{timeout:120000})
  return sample(mode,'edited')
}

try{
  const binary=chromium.executablePath()
  browser=await chromium.launch(process.env.PLAYWRIGHT_BROWSERS_PATH&&existsSync(binary)?{executablePath:binary}:{channel:'chrome'})
  page=await browser.newPage({
    viewport:{width:440,height:796},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const report=text=>{console.error(text);errors.push(text.slice(0,400))}
  page.on('crash',()=>report('Page crashed'))
  page.on('pageerror',e=>report(e.stack||e.message))
  page.on('console',m=>{
    if(m.type()==='error'||/shader error|compilation failed|WebGL.*(?:INVALID_|OUT_OF_MEMORY)/i.test(m.text()))report(m.text())
  })
  await page.addInitScript(monitor)
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  for(const key of ['renderer','view','pose','restart','lod','triangles','quality','scale'])url.searchParams.delete(key)
  for(const [k,v] of Object.entries({renderer:'original',menu:1,inspect:1,bake:'on',off:'',on:''}))url.searchParams.set(k,v)
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await menu(modes[0],true)
  const launch=await sample(modes[0],'launch')
  assert.equal(launch.shadowSize,1536)
  for(const [value,size] of [['512',512],['2048',2048],['auto',1536]]){
    await preferences()
    await select('shadow-size',value)
    wanted.shadow=value
    await ready()
    const changed=await sample(modes[0],'shadows-'+value)
    sameView(launch,changed)
    assert.equal(changed.shadowSize,size,'Shadow maps did not follow the shadow control')
    assert.match(changed.stats,new RegExp('Shadow map '+size+'\\b'))
  }
  // Change the camera so a reset to the spawn cannot pass the swap check.
  await page.evaluate(()=>{campus.view.yaw+=.31;campus.view.pitch-=.08})
  const before=await edit(modes[0])
  if(modes[1]){
    await tap('options')
    await Promise.all([page.waitForURL(u=>u.searchParams.get('renderer')===modes[1]),tap('swap-renderer')])
    // Persisted preferences must not conceal missing direct-link parameters.
    const query=new URL(page.url()).searchParams
    // Exposure is a default of the GPU renderers, so the link leaves it out.
    const expected={inspect:1,place:wanted.place,debug:1,quality:'high',range:wanted.range,
      aa:wanted.aa,scale:wanted.scale,shadow:wanted.shadow,light:wanted.light,reflection:wanted.reflection,bake:'off',
      lod:wanted.lod,off:'grass',on:effects.filter(k=>selected[k]&&k!=='exposure').join(',')}
    for(const [key,value] of Object.entries(expected))assert.equal(query.get(key),String(value),key)
    await ready()
    const next=await sample(modes[1],'swapped')
    sameView(before,next)
    await tap('options')
    await tap('home')
    await menu(modes[1],false)
    await edit(modes[1],true)
  }
  // A clean menu URL must restore the last live adjustment from preferences.
  url.searchParams.set('renderer',modes.at(-1))
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await openGraphics(page)
  await distances('start-lod')
  await checkTier('launch',wanted.lod)
  assert.deepEqual(errors,[])
  // A fresh desktop menu has its own default. No third 3D session is needed.
  await page.close()
  page=await browser.newPage({viewport:{width:1280,height:800}})
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await openGraphics(page)
  await checkTier('launch','high')
  await page.click('[data-distance="long"]')
  await page.click('#launch [data-lod="ultra"]')
  await checkTier('launch','ultra')
  await distances('start-lod',true)
} catch(error){
  console.error('#status',await page?.locator('#status').textContent({timeout:1000}).catch(()=>null))
  throw error
} finally {
  await browser?.close()
  await server?.close()
}
