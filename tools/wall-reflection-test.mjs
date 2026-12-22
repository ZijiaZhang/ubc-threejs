// Run against a built preview or URL. ENGINE=webkit uses the mobile path.
import {preview} from 'vite'
import {chromium,webkit} from 'playwright-core'
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'

const apple=process.env.ENGINE==='webkit', phone=apple||process.env.PHONE==='1'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser
try {
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  const view=process.env.VIEW||'beaty-window'
  for(const [key,v] of Object.entries({renderer:'original',inspect:1,debug:1,quality:'high',range:'long',aa:'off',
    scale:100,light:'sun',reflection:'baked',place:view.startsWith('beaty')?12:3,view,
    off:phone?'':'post'}))url.searchParams.set(key,v)
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  const page=await browser.newPage(phone?{
    viewport:{width:393,height:711},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 Version/18.4 Mobile/15E148 Safari/604.1',
  }:{viewport:{width:1136,height:720}})
  const errors=[],requests=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Context crashed'))
  page.on('console',m=>{
    if (m.type()==='error'||/Using regional reflections|WebGL.*INVALID/.test(m.text())) errors.push(m.text().slice(0,600))
  })
  page.on('response',r=>{
    if(r.url().includes('/finishes/walls/')) {
      requests.push(r.url())
      if(!r.ok())errors.push(r.url()+' '+r.status())
    }
  })
  const out='test-results/walls/'+(apple?'webkit':phone?'iphone':'desktop')+'-'+view
  await mkdir('test-results/walls',{recursive:true})
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  for(const key of ['sun','gold','night']){
    if(key!=='sun')await page.click('#sky')
    await page.waitForFunction(k=>window.campus&&!campus.state.busy&&campus.state.light===k&&
      campus.light.reflection.walls?.stats().active>=2&&document.querySelector('#loading').hidden,key,{timeout:110000})
    await page.waitForTimeout(3100)
    const result=await page.evaluate(()=>{
      const {renderer,camera,scene,light}=campus
      const {uniforms,stats}=light.reflection.walls
      const gl=renderer.getContext()
      const size=gl.drawingBufferWidth*gl.drawingBufferHeight
      function capture(n) {
        uniforms.wallCount.value=n
        renderer.render(scene,camera)
        const data=new Uint8Array(4*size)
        gl.readPixels(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight,gl.RGBA,gl.UNSIGNED_BYTE,data)
        return data
      }
      // Same pose, streamed geometry, lighting, wind and camera. Only the
      // number of enabled local glass samples changes between draws.
      const n=uniforms.wallCount.value, a=capture(0), b=capture(n)
      let delta=0
      for(let i=0;i<a.length;i+=4)
        if(Math.abs(a[i]-b[i])+Math.abs(a[i+1]-b[i+1])+Math.abs(a[i+2]-b[i+2])>=10)delta++
      return {...stats(),delta,error:gl.getError(),lost:gl.isContextLost()}
    })
    console.log(key,result,requests.length,errors.slice(0,2))
    assert.deepEqual(errors,[])
    assert(!result.error&&!result.lost&&result.active<=24&&result.pages<=(phone?2:4))
    assert(result.delta>50,'Local wall probes had no measurable effect on visible glass')
    assert(requests.some(path=>path.includes('/walls/'+key+'/')))
    if(process.env.SHOTS!=='0')
      await page.screenshot({path:out+'-'+key+'.jpg',scale:'css',quality:96,style:'#hud,#stats{display:none!important}'})
  }
  await page.click('#options')
  await page.click('#low')
  await page.waitForFunction(()=>!campus.state.high&&!campus.state.busy)
  assert(await page.evaluate(()=>campus.light.reflection.walls.uniforms.wallAtlas.value===null))
  assert.deepEqual(errors,[])
}finally{
  await browser?.close()
  await server?.close()
}
