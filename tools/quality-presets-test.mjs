// Use an existing dist or URL. Both comparison menus, then one iPhone WebGPU walk.
import assert from 'node:assert/strict'
import {existsSync} from 'node:fs'
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {openGraphics,closeGraphics} from './menu-controls.mjs'

const presets={
  low:   {lod:'low',      high:false,range:'standard',aa:'off', scale:'75', pixels:'auto',shadow:'auto',reach:'auto'},
  medium:{lod:'balanced', high:false,range:'long',    aa:'fxaa',scale:'100',pixels:'auto',shadow:'auto',reach:'auto'},
  high:  {lod:'high',     high:true, range:'long',    aa:'taa', scale:'125',pixels:'auto',shadow:'auto',reach:'auto'},
}
function effects(tier){
  const mid=tier!=='low',high=tier==='high'
  return {fog:mid,bloom:mid,ao:high,exposure:mid,farShadows:mid,volume:high}
}
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const errors=[]
let browser,page
const tap=id=>page.tap('#'+id)
const press=(panel,tier)=>page.tap('#'+panel+' [data-preset="'+tier+'"]')
async function checkButtons(panel,active){
  for(const tier of Object.keys(presets)){
    const button=page.locator('#'+panel+' [data-preset="'+tier+'"]')
    assert(await button.isVisible()&&await button.isEnabled(),panel+' '+tier+' unavailable')
    assert.equal(await button.getAttribute('aria-pressed'),String(tier===active),panel+' '+tier)
  }
  if(!active)assert.match(await page.innerText('#'+panel),/\bCustom\b/)
}
async function menu(mode){
  const debug=mode==='webgpu'
  await page.selectOption('#renderer',mode)
  await page.setChecked('#start-debug',debug)
  for(const [tier,p] of Object.entries(presets)){
    await press('launch',tier)
    await checkButtons('launch',tier)
    for(const [key,value] of Object.entries({lod:p.lod,quality:p.high?'high':'low',distance:p.range,reflection:'baked',light:'gold'}))
      assert.equal(await page.getAttribute('#launch [data-'+key+'="'+value+'"]','aria-pressed'),'true',key)
    assert.equal(await page.inputValue('#start-antialias'),p.aa)
    assert.equal(await page.inputValue('#start-resolution'),p.scale)
    assert.equal(await page.inputValue('#start-pixels'),'auto')
    assert.equal(await page.getAttribute('#launch [data-reach="auto"]','aria-pressed'),'true')
    assert.equal(await page.inputValue('#spawn'),'1')
    assert.equal(await page.isChecked('#start-debug'),debug)
    await tap('advanced')
    for(const [key,on] of Object.entries(effects(tier))){
      if(key==='volume'&&mode==='webgl2')continue
      assert.equal(await page.isChecked('#feature-'+key),on,mode+' '+tier+' '+key)
    }
    await tap('cancel-details')
  }
  // Changing a single independent LOD choice must not overwrite the preset.
  await page.tap('#launch [data-lod="balanced"]')
  await checkButtons('launch',null)
  await page.tap('#launch [data-lod="high"]')
  await checkButtons('launch','high')
  // Pixel limit and model distance belong to a preset, textures do not.
  await page.tap('#launch [data-textures="small"]')
  await checkButtons('launch','high')
  await page.selectOption('#start-pixels','1')
  await page.tap('#launch [data-reach="near"]')
  await checkButtons('launch',null)
  await press('launch','high')
  await checkButtons('launch','high')
  assert.equal(await page.inputValue('#start-pixels'),'auto')
  assert.equal(await page.getAttribute('#launch [data-reach="auto"]','aria-pressed'),'true')
  assert.equal(await page.getAttribute('#launch [data-textures="small"]','aria-pressed'),'true')
  await page.tap('#launch [data-textures="auto"]')
}

async function scene(tier,pose){
  // A preset may either apply in place or reload into a new document.
  const p=presets[tier],flags=effects(tier)
  await page.waitForFunction(lod=>document.querySelector('#retry')?.hidden===false||
    (window.campus?.renderer&&!campus.state.busy&&document.querySelector('#loading').hidden&&
      campus.state.lod===lod&&campus.renderer.info.render.drawCalls>0),p.lod,{timeout:120000})
  assert(await page.locator('#retry').isHidden(),await page.textContent('#status'))
  const row=await page.evaluate(async({fields,keys})=>{
    const {renderer,state,light,view}=campus
    await renderer.backend.device?.queue.onSubmittedWorkDone()
    const d=light.display(),pick=(o,keys)=>Object.fromEntries(keys.map(k=>[k,o[k]]))
    const saved=name=>localStorage.getItem('ubc-walk.'+name+'.v1')
    const on=new Set(saved('effects')?.split(',')),off=new Set(saved('details')?.split(','))
    return {gpu:renderer.backend.isWebGPUBackend,settings:pick(state,fields),features:pick(state.features,keys),
      actual:pick({...d.effects,farShadows:d.farShadows,volume:d.volume},keys),aa:d.aa,lod:d.lod,
      pose:[...view.position.toArray(),view.yaw,view.pitch],triangles:renderer.info.render.triangles,
      display:JSON.parse(saved('display')),reflection:saved('reflection'),debug:saved('debug'),
      savedEffects:Object.fromEntries(keys.map(k=>[k,['volume','farShadows','exposure'].includes(k)?!off.has(k):on.has(k)]))}
  },{fields:[...Object.keys(p),'reflection','place','light','debug'],keys:Object.keys(flags)})
  console.log(tier,JSON.stringify(row))
  assert.deepEqual(errors,[])
  assert(row.gpu&&row.triangles>0,'No WebGPU draw')
  assert.deepEqual(row.settings,{...p,reflection:'baked',place:1,light:'gold',debug:true})
  assert.deepEqual([row.aa,row.lod],[p.aa,p.lod])
  for(const group of ['features','actual','savedEffects'])assert.deepEqual(row[group],flags,group)
  const {lod,high,range,aa,scale,pixels,shadow,reach}=p
  assert.deepEqual(row.display,{lod,quality:high?'high':'low',range,aa,scale,pixels,shadow,reach,textures:'auto'})
  assert.deepEqual([row.reflection,row.debug],['baked','1'])
  if(pose)assert(row.pose.every((v,i)=>Math.abs(v-pose[i])<.01),'Preset moved the walker')
  if(await page.isHidden('#preferences'))await tap('options')
  await checkButtons('preferences',tier)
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
  page.on('pageerror',e=>report(e.message))
  page.on('console',m=>{if(m.type()==='error'||/shader error|compilation failed|GPUValidationError/i.test(m.text()))report(m.text())})
  await page.addInitScript(()=>{
    if(!globalThis.GPUAdapter)return
    const request=GPUAdapter.prototype.requestDevice
    GPUAdapter.prototype.requestDevice=async function(...args){
      const device=await request.apply(this,args)
      device.addEventListener('uncapturederror',e=>console.error(e.error.message))
      device.lost.then(info=>{if(info.reason!=='destroyed')console.error('GPU lost',info.message)})
      return device
    }
  })
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  const version=url.searchParams.get('v')
  url.search='?menu=1&inspect=1&place=1&light=gold'
  if(version)url.searchParams.set('v',version)
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  assert.equal(await page.inputValue('#renderer'),'webgpu')
  // The presets and all they set are in the graphics sheet.
  await openGraphics(page)
  assert.equal(await page.locator('#launch [data-preset]:visible').count(),3)
  assert.equal(await page.isChecked('#start-debug'),false)
  await menu('webgl2')
  await menu('webgpu')
  await closeGraphics(page)
  await tap('start-walk')
  await scene('high')
  await page.selectOption('#resolution','100')
  await checkButtons('preferences',null)
  await page.selectOption('#resolution','125')
  await checkButtons('preferences','high')
  await page.selectOption('#shadow-size','512')
  await checkButtons('preferences',null)
  await page.selectOption('#shadow-size','auto')
  await checkButtons('preferences','high')
  await tap('options')
  const pose=await page.evaluate(()=>{
    const {view}=campus
    view.yaw+=.41
    view.pitch-=.07
    return [...view.position.toArray(),view.yaw,view.pitch]
  })
  await page.waitForFunction(()=>Math.abs(campus.camera.rotation.y-campus.view.yaw)<.001,null,{timeout:10000})
  await tap('options')
  for(const tier of ['medium','low','high']){
    await press('preferences',tier)
    await scene(tier,pose)
  }
  assert.deepEqual(errors,[])
} catch(error){
  console.error('#status',await page?.locator('#status').textContent({timeout:1000}).catch(()=>null))
  throw error
} finally {
  await browser?.close()
  await server?.close()
}
