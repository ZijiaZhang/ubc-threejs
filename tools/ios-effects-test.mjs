// Exercise the iPhone branch on desktop Chrome or ENGINE=webkit. Use dist or URL.
// CASE=off,fog,bloom,ao,exposure,taa,fxaa,live,all (fxaa alone is optional).
// PLACE=2 (Wyman Plaza) or 1 (Buck Fountain), LIGHT=gold|night|sun, SHOTS=0 to skip PNGs.
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'

const effects=['fog','bloom','ao','exposure']
const cases=process.env.CASE?.split(',')??['off',...effects,'taa','live','all']
const place=Number(process.env.PLACE??2),light=process.env.LIGHT??'gold'
const next={sun:'gold',gold:'night',night:'sun'}
const apple=process.env.ENGINE==='webkit',shots=process.env.SHOTS!=='0'
assert([1,2].includes(place),'PLACE must be 1 or 2')
assert(Object.hasOwn(next,light),'Unknown LIGHT '+light)
for(const name of cases)assert(['off',...effects,'taa','fxaa','live','all'].includes(name),'Unknown CASE '+name)
const out='test-results/ios-effects/'+(apple?'webkit':'chrome')+'-'+(place===2?'wyman':'buck')+'-'+light
if(shots)await mkdir(out,{recursive:true})
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser

// Track actual render target disposal separately from streamed world textures.
// A world tile arriving mid-switch can mask a decrease in the total MiB.
function monitor(){
  document.addEventListener('webglcontextlost',()=>{window.lost=true},true)
  const gl=WebGL2RenderingContext.prototype
  const create=gl.createFramebuffer,remove=gl.deleteFramebuffer
  const live=new WeakSet()
  const targets=window.targets={active:0,deleted:0}
  gl.createFramebuffer=function(){
    const fb=create.call(this)
    if(fb){live.add(fb);targets.active++}
    return fb
  }
  gl.deleteFramebuffer=function(fb){
    remove.call(this,fb)
    if(live.delete(fb)){targets.active--;targets.deleted++}
  }
}

async function run(name){
  const enabled=name==='all'?effects:effects.filter(k=>k===name)
  const requested=Object.fromEntries(effects.map(k=>[k,enabled.includes(k)]))
  const aa=name==='all'||name==='taa'?'taa':name==='fxaa'?'fxaa':'off'
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  for(const key of ['menu','view','on','yaw','pitch'])url.searchParams.delete(key)
  const params={renderer:'original',inspect:1,debug:0,place,light,aa,quality:'high',range:'long',scale:100,reflection:'baked',off:''}
  if(enabled.length)params.on=enabled.join(',')
  if(place===2)params.view='wyman'
  for(const [key,value] of Object.entries(params))url.searchParams.set(key,value)
  const page=await browser.newPage({
    viewport:{width:393,height:711},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const errors=[]
  let loads=0
  page.on('domcontentloaded',()=>{if(++loads>1)errors.push('Unexpected reload')})
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{
    if(m.type()==='error'||/WebGL.*(?:INVALID_|OUT_OF_MEMORY|context lost|incomplete framebuffer)/i.test(m.text()))
      errors.push(m.text().slice(0,500))
  })
  await page.addInitScript(monitor)

  async function ready(){
    await page.waitForFunction(()=>window.lost||document.querySelector('#retry')?.hidden===false||
      window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
    assert.deepEqual(errors,[])
  }
  async function sample(stage,period=light,high=true,actualAA=aa){
    const row=await page.evaluate(keys=>{
      const {state,view,light,renderer,readMemory,renderStats}=campus
      const gl=renderer.getContext(),display=light.display()
      const flags=obj=>Object.fromEntries(keys.map(k=>[k,obj?.[k]]))
      const memory=readMemory(),MiB=Object.fromEntries(Object.entries(memory).map(([k,v])=>[k,Math.round(v/104857.6)/10]))
      const {x,z}=view.position
      return {place:state.place,light:state.light,high:state.high,aa:display.aa,
        features:flags(state.features),effects:flags(display.effects),reflection:state.reflection,
        size:[gl.drawingBufferWidth,gl.drawingBufferHeight],position:[x,z],yaw:view.yaw,
        targets:window.targets,MiB,frame:renderer.info.render.frame,stats:renderStats(),
        seconds:Math.round(performance.now()/100)/10,lost:!!window.lost||gl.isContextLost(),error:gl.getError()}
    },effects)
    console.log(name,stage,JSON.stringify(row))
    assert.deepEqual(errors,[])
    assert(!row.lost&&row.error===0&&row.MiB.total>0&&row.MiB.peak>=row.MiB.total)
    assert.deepEqual([row.place,row.light,row.high,row.aa,row.reflection],[place,period,high,actualAA,'baked'])
    assert.deepEqual(row.features,requested,'Feature selections changed during '+stage)
    const active=Object.fromEntries(effects.map(k=>[k,high&&requested[k]&&!(k==='fog'&&period==='night')]))
    assert.deepEqual(row.effects,active,'Unexpected active effects at '+stage)
    assert.equal(row.stats.glass+row.stats.water+row.stats.overlap,0,'Unexpected live reflection')
    if(shots)await page.screenshot({path:out+'/'+name+'-'+stage+'.png',scale:'css',style:'#hud,#stats,#guide{visibility:hidden!important}'})
    return row
  }
  async function changeAA(value){
    await page.tap('#options')
    await page.selectOption('#antialias',value)
    await page.tap('#options')
    await page.waitForFunction(aa=>campus.light.display().aa===aa,value,{timeout:10000})
    await page.waitForTimeout(600)
  }
  async function quality(mode){
    await page.tap('#options')
    await page.tap('#'+mode)
    await ready()
    await page.waitForTimeout(900)
  }

  try{
    await page.goto(url.href,{waitUntil:'domcontentloaded'})
    await ready()
    // Let the new pose reach the camera, then give TAA and exposure time to settle.
    await page.waitForTimeout(2600)
    const still=await sample('still')
    if(place===2)assert(Math.hypot(still.position[0]+80,still.position[1]+79.5)<2,'Missed Wyman Plaza')
    if(name==='live'){
      // Same camera, no reload, and no retained targets after the last toggle.
      await page.tap('#options')
      async function toggle(key,mode){
        const id='#effect-'+key
        await page.tap(id)
        requested[key]=!requested[key]
        await page.waitForTimeout(450)
        assert.equal(await page.getAttribute(id,'aria-pressed'),String(requested[key]))
        const row=await sample((requested[key]?'on-':'off-')+key,light,true,mode)
        assert.deepEqual(row.position,still.position)
        assert.equal(row.yaw,still.yaw)
        const saved=await page.evaluate(()=>localStorage.getItem('ubc-walk.effects.v1'))
        assert.equal(saved,effects.filter(k=>requested[k]).join(','))
        return row
      }
      for(const key of effects)await toggle(key,'off')
      if(shots)await page.screenshot({path:out+'/controls.png',scale:'css'})
      await page.selectOption('#antialias','taa')
      await page.waitForTimeout(600)
      const full=await sample('taa',light,true,'taa')
      for(const key of effects)await toggle(key,'taa')
      await page.selectOption('#antialias','off')
      await page.tap('#options')
      await page.waitForTimeout(600)
      const after=await sample('reset')
      assert(full.targets.active>still.targets.active)
      assert.equal(after.targets.active,still.targets.active,'A postprocessing framebuffer leaked')
      return
    }
    if(name!=='all')return

    // Step only when the previous pose was drawn. WebKit lacks native touch drags.
    for(let i=1;i<=36;i++){
      const yaw=still.yaw+i*Math.PI/18
      await page.evaluate(yaw=>{campus.view.yaw=yaw},yaw)
      await page.waitForFunction(yaw=>window.lost||Math.abs(campus.camera.rotation.y-yaw)<.001,yaw,{timeout:5000})
    }
    const turn=await sample('turn')
    assert(turn.frame>still.frame&&turn.yaw-still.yaw>6)
    await page.keyboard.down('w')
    try{
      await page.waitForFunction(([x,z])=>{
        const p=campus.view.position
        return window.lost||Math.hypot(p.x-x,p.z-z)>.5
      },turn.position,{timeout:8000})
    } finally {await page.keyboard.up('w')}
    await page.waitForTimeout(500)
    await sample('walk')
    await changeAA('fxaa')
    await sample('fxaa',light,true,'fxaa')
    await changeAA('taa')
    await sample('taa')

    await page.tap('#sky')
    await ready()
    await page.waitForTimeout(1500)
    const before=await sample('sky',next[light])
    await quality('low')
    const low=await sample('low',next[light],false,'fxaa')
    assert(low.targets.deleted>before.targets.deleted&&low.targets.active<before.targets.active,
      'Low quality did not release high-quality render targets')
    await quality('high')
    const restored=await sample('restored',next[light])
    assert(restored.targets.active>low.targets.active,'High quality did not recreate render targets')
    assert.deepEqual(errors,[])
  } finally {
    if(errors.length)console.error(name,errors)
    await page.close()
  }
}

try{
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  for(const name of cases)await run(name)
  if(shots)console.log('Screenshots:',out)
} finally {
  await browser?.close()
  await server?.close()
}
