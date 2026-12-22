// Use dist or URL. Default: WebGPU, then in-place WebGL 2. RENDERER=webgpu|webgl2
// exercises one backend without requiring the other. PLAYWRIGHT_BROWSERS_PATH
// may point at a Playwright Chromium installation instead of installed Chrome.
import assert from 'node:assert/strict'
import {existsSync} from 'node:fs'
import {chromium} from 'playwright-core'
import {preview} from 'vite'

const modes=process.env.RENDERER?[process.env.RENDERER]:['webgpu','webgl2']
const names={webgpu:'WebGPU',webgl2:'WebGL 2'}
assert(modes.every(mode=>Object.hasOwn(names,mode)),'Unknown RENDERER')
const effects=['fog','bloom','ao','exposure']
const details=['facades','fittings','paverEdges','textures','plants','grass','groundLight','atlas','shadows','glass','water']
const nativeOnly=['volume','prewarm']
const selected=Object.fromEntries([...details,...effects,'farShadows',...nativeOnly].map(key=>[key,key!=='grass']))
const wanted={place:2,light:'gold',high:true,range:'long',aa:'taa',scale:'100',triangleTarget:6.5,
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
async function slider(id,expected,next){
  const input=page.locator('#'+id)
  assert(await input.isVisible()&&await input.isEnabled(),id+' unavailable')
  assert.deepEqual(await input.evaluate(i=>[i.type,+i.min,+i.max,+i.step,i.valueAsNumber]),
    ['range',2,10,.5,expected])
  if(next!=null)await input.fill(String(next))
  assert.equal(await input.inputValue(),String(next??expected))
  assert.equal((await page.textContent('#'+id+'-value')).trim(),(next??expected)+' M')
}
async function previewSize(id,scale){
  const text=await page.textContent('#'+id)
  assert(text.includes(sizes[scale].join(' × ')),id+' unexpected size '+text)
}
async function ready(){
  await page.waitForFunction(()=>window.campus?.renderer&&!campus.state.busy&&document.querySelector('#loading').hidden
    ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
  assert(await page.locator('#retry').isHidden(),'Scene initialization failed')
  assert.deepEqual(errors,[])
}

async function sample(mode,stage){
  // Require a new rendered frame after each change, not just updated controls.
  const prior=await page.evaluate(()=>campus.renderer.info.render.calls)
  await page.waitForFunction(n=>{
    const {render}=campus.renderer.info,stats=document.querySelector('#stats')
    const {aa,width,height}=campus.light.display()
    return render.calls>n&&render.drawCalls>0&&render.triangles>0&&!stats.hidden&&/\d+ fps/.test(stats.textContent)
      &&stats.textContent.includes(width+'×'+height+' '+aa.toUpperCase())
  },prior,{timeout:20000})
  const row=await page.evaluate(async({keys,flags,effects})=>{
    const {renderer,state,light,view}=campus,{backend,info:{render}}=renderer
    await backend.device?.queue.onSubmittedWorkDone()
    const d=light.display(),pick=(obj,names)=>Object.fromEntries(names.map(k=>[k,obj?.[k]]))
    return {api:backend.isWebGPUBackend?'webgpu':backend.isWebGLBackend?'webgl2':null,
      settings:pick(state,keys),features:pick(state.features,flags),aa:d.aa,effects:pick(d.effects,effects),
      target:d.triangleTarget,main:d.triangles?.main,farShadows:d.farShadows,volume:d.volume,
      prewarmed:d.prewarmed,farMask:campus.scene.children.find(o=>o.isSunLight).shadow.getCamera(1).layers.mask,
      saved:JSON.parse(localStorage.getItem('ubc-walk.display.v1'))?.triangleTarget,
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
  assert.equal(row.saved,wanted.triangleTarget)
  assert.equal(row.target,wanted.triangleTarget)
  assert(row.main>0,'No main-camera triangles submitted')
  assert.equal(row.aa,!wanted.high&&wanted.aa==='taa'?'fxaa':wanted.aa)
  assert.deepEqual(row.effects,Object.fromEntries(effects.map(k=>[k,wanted.high&&selected[k]])))
  assert.equal(row.farShadows,selected.shadows&&selected.farShadows)
  assert.equal(row.farMask!==0,row.farShadows)
  assert.equal(row.prewarmed>0,mode==='webgpu'&&selected.prewarm)
  assert.equal(row.volume,mode==='webgpu'&&selected.volume&&row.effects.fog)
  return row.pose
}

async function menu(mode,initial){
  if(initial){
    assert.equal(await page.inputValue('#renderer'),'original')
    assert(await page.isHidden('#start-triangles'))
    await select('renderer',mode)
    await slider('start-triangles',6,wanted.triangleTarget)
    await select('spawn',String(wanted.place))
    for(const key of ['light','quality','distance','reflection']){
      const value=({quality:'high',distance:wanted.range})[key]??wanted[key]
      await page.tap('[data-'+key+'="'+value+'"]')
    }
    await select('start-antialias',wanted.aa)
    await select('start-resolution','150')
    await previewSize('start-render-size','150')
    await select('renderer','original')
    assert(await page.isHidden('#start-triangles'))
    await previewSize('start-render-size','100')
    await select('renderer',mode)
    await select('start-resolution',wanted.scale)
    await page.check('#start-debug')
  }
  await slider('start-triangles',wanted.triangleTarget)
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
  await tap(initial?'start-walk':'resume')
  await ready()
}

async function toggle(key){
  await tap('effect-'+key)
  selected[key]=!selected[key]
  assert.equal(await page.getAttribute('#effect-'+key,'aria-pressed'),String(selected[key]))
}

async function edit(mode,restore=false){
  await tap('options')
  const target=restore?7.5:3.5
  await slider('triangles',wanted.triangleTarget,target)
  wanted.triangleTarget=target
  await sample(mode,'triangle-slider')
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
  await tap('options')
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
  for(const key of ['renderer','view','pose','restart','triangles','scale'])url.searchParams.delete(key)
  for(const [k,v] of Object.entries({menu:1,inspect:1,bake:'on',off:'',on:''}))url.searchParams.set(k,v)
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await menu(modes[0],true)
  await sample(modes[0],'launch')
  for(const id of ['low','high']){
    await tap('options')
    await tap(id)
    wanted.high=id==='high'
    await ready()
    await sample(modes[0],id)
  }
  // Change the camera so a reset to the spawn cannot pass the swap check.
  await page.evaluate(()=>{campus.view.yaw+=.31;campus.view.pitch-=.08})
  const pose=await edit(modes[0])
  if(modes[1]){
    await tap('options')
    await Promise.all([page.waitForURL(u=>u.searchParams.get('renderer')===modes[1]),tap('swap-renderer')])
    // Persisted preferences must not conceal missing direct-link parameters.
    const query=new URL(page.url()).searchParams
    const expected={inspect:1,place:wanted.place,debug:1,quality:'high',range:wanted.range,
      aa:wanted.aa,scale:wanted.scale,light:wanted.light,reflection:wanted.reflection,bake:'off',
      triangles:wanted.triangleTarget,off:'grass',on:effects.filter(k=>selected[k]).join(',')}
    for(const [key,value] of Object.entries(expected))assert.equal(query.get(key),String(value),key)
    await ready()
    const next=await sample(modes[1],'swapped')
    assert(next.every((v,i)=>Math.abs(v-pose[i])<.01),'Camera pose changed on backend switch')
    await tap('options')
    await tap('home')
    await menu(modes[1],false)
    await edit(modes[1],true)
  }
  // A clean menu URL must restore the last live adjustment from preferences.
  url.searchParams.set('renderer',modes.at(-1))
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await slider('start-triangles',wanted.triangleTarget)
  assert.deepEqual(errors,[])
} catch(error){
  console.error('#status',await page?.locator('#status').textContent({timeout:1000}).catch(()=>null))
  throw error
} finally {
  await browser?.close()
  await server?.close()
}
