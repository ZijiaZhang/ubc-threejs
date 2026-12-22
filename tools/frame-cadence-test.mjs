// Use dist or URL. ENGINE=webkit selects WebKit, PHONE=0 uses desktop settings.
import assert from 'node:assert/strict'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'

const apple=process.env.ENGINE==='webkit',phone=process.env.PHONE!=='0'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser
try{
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  const version=url.searchParams.get('v')
  const effects=['fog','bloom','ao','exposure']
  url.search=new URLSearchParams({renderer:'original',inspect:1,place:1,light:'gold',quality:'high',range:'long',
    aa:'off',scale:100,reflection:'baked',off:'',on:effects.join(',')})
  if(version)url.searchParams.set('v',version)
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  const page=await browser.newPage(phone?{
    viewport:{width:393,height:711},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  }:{viewport:{width:1280,height:720}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,300))})
  await page.addInitScript(()=>document.addEventListener('webglcontextlost',()=>{window.lost=true},true))
  const ready=async()=>{
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
      ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
  }
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await ready()
  await page.evaluate(()=>campus.go({...campus.places[1],x:35.9,z:2.1,yaw:3.181,pitch:.139}))
  await ready()
  await page.waitForTimeout(4300)

  const result=await page.evaluate(async keys=>{
    const {light,view,camera,state,renderer}=campus,gl=renderer.getContext()
    const {x,z}=view.position,{yaw,pitch}=view,display=light.display()
    const original=light.draw,frame=()=>new Promise(requestAnimationFrame)
    let draws=0
    light.draw=function(...args){draws++;return original.apply(this,args)}
    // Observe complete browser frame intervals independently of Three's loop.
    async function measure(turn){
      let raf=0,misses=0
      const start=draws
      while(raf<30){
        const before=draws
        if(turn)view.yaw+=Math.PI/15
        await frame()
        raf++
        if(draws-before!==1)misses++
      }
      return {raf,draws:draws-start,misses}
    }
    try{
      await frame()
      const idle=await measure(false),turn=await measure(true)
      return {idle,turn,x,z,yaw,pitch,rotated:camera.rotation.y-yaw,
        config:[state.place,state.light,state.high,state.distant,state.reflection,display.aa],
        effects:keys.map(k=>display.effects?.[k]),lost:!!window.lost||gl.isContextLost(),error:gl.getError()}
    }finally{light.draw=original}
  },effects)
  console.log(apple?'WebKit':'Chrome',phone?'iPhone':'desktop',result)
  assert.deepEqual(errors,[])
  assert.deepEqual(result.config,[1,'gold',true,true,'baked','off'])
  if(phone)assert.deepEqual(result.effects,effects.map(()=>true))
  assert(Math.hypot(result.x-35.9,result.z-2.1)<2&&result.yaw===3.181&&result.pitch===.139)
  assert(!result.lost&&!result.error&&result.rotated>6)
  for(const phase of ['idle','turn']){
    const {raf,draws,misses}=result[phase]
    assert.equal(draws,raf,phase+' draw count differs from rAF count')
    assert.equal(misses,0,phase+' expected exactly one draw per rAF interval')
  }
}finally{
  await browser?.close()
  await server?.close()
}
