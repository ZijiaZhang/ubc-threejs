// Measure edge stability using actual resolved frames. Hold wind, reflection
// updates and the camera still, but keep the temporal sample sequence running.
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {preview} from 'vite'

const server=await preview({preview:{host:'127.0.0.1',port:0}})
const url=new URL(server.resolvedUrls.local[0])
url.search='?inspect=1&view=scarfe&quality=high&scale=100&aa=taa'
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
const errors=[]
try {
  const page=await browser.newPage({viewport:{width:880,height:530}})
  const tiles=new Set()
  page.on('response',res=>{
    if(res.ok() && res.url().includes('/ground-detail/'))tiles.add(res.url().split('/').pop())
  })
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,500))})
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  const ready=()=>page.waitForFunction(()=>window.campus && !campus.state.busy &&
    document.getElementById('loading').hidden,null,{timeout:90000})
  await ready()
  for(const aa of ['taa','taa-smaa']) {
    if(aa==='taa-smaa') {
      await page.keyboard.press('l')
      await ready()
    }
    await page.waitForTimeout(1400)
    const stats=await page.evaluate(aa=>{
      const {state,renderer,light,camera}=campus
      state.busy=true
      const gl=renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
      const current=new Uint8Array(w*h*4),previous=new Uint8Array(current.length)
      const at=performance.now()
      let changes=0,brightness=0,detail=0,error=0
      const samples=new Set()
      const original=renderer.render
      try {
        performance.now=()=>at
        light.graphics(aa,'100')
        // Reject a "fix" that just disables jitter or temporal AA.
        renderer.render=function(scene,view,...args){
          if(view===camera) samples.add(camera.projectionMatrix.elements[8])
          return original.call(this,scene,view,...args)
        }
        for(let i=-16;i<16;i++){
          if(i===7)light.invalidate(true,false)
          light.draw()
          if(i<0)continue
          gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,current)
          const luma=(pixels,j)=>(pixels[j]+2*pixels[j+1]+pixels[j+2])*.25
          for(let j=0;j<current.length;j+=4){
            const y=luma(current,j)
            brightness+=y
            if(j)detail+=Math.abs(y-luma(current,j-4))
            if(i && Math.abs(y-luma(previous,j))>12)changes++
          }
          previous.set(current)
        }
        error=gl.getError()
      } finally {
        renderer.render=original
        delete performance.now
        state.busy=false
      }
      return {aa:light.display().aa,full:state.fullBake,samples:samples.size,
        fraction:changes/(15*w*h),brightness:brightness/(16*w*h),detail:detail/(16*w*h),error}
    },aa)
    console.log(stats)
    assert.equal(stats.aa,aa)
    assert.equal(stats.full,aa==='taa-smaa')
    assert.equal(stats.error,0)
    assert.equal(stats.samples,8)
    assert(stats.brightness>25 && stats.brightness<215 && stats.detail>4,'Blank or excessively blurred frame')
    assert(stats.fraction<.005,'Too many unstable pixels at rest')
    assert([...tiles].some(t=>t.startsWith('sun-') && tiles.has(t.replace('sun-','sky-'))))
    assert.deepEqual(errors,[])
  }
} finally {
  await browser.close()
  await server.close()
}
