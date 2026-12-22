// Use a built dist or URL. Optional ENGINE=webkit, PLACE=1|2, LIGHT=gold|sun|night.
import assert from 'node:assert/strict'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'

const apple=process.env.ENGINE==='webkit'
const places=process.env.PLACE?[Number(process.env.PLACE)]:[2,1]
const period=process.env.LIGHT||'gold'
assert(places.every(p=>p===1||p===2)&&['gold','sun','night'].includes(period))
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const failures=[]
let browser

async function test(place){
  const label=place===2?'Wyman Plaza':'Buck Fountain'
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  for(const key of ['menu','yaw','pitch','view'])url.searchParams.delete(key)
  const params={renderer:'original',inspect:1,place,light:period,quality:'high',scale:100,range:'long',aa:'off',
    reflection:'baked',off:'',on:'',debug:0}
  if(place===2)params.view='wyman'
  for(const [k,v] of Object.entries(params))url.searchParams.set(k,v)
  const page=await browser.newPage({
    viewport:{width:393,height:711},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,300))})
  await page.addInitScript(()=>document.addEventListener('webglcontextlost',()=>{window.lost=true},true))
  try{
    await page.goto(url.href,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
      ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
    // Allow nearby geometry and baked reflection maps to stream in.
    await page.waitForTimeout(4000)
    const config=await page.evaluate(()=>{
      const {state,view,renderer,light}=campus,gl=renderer.getContext()
      return [state.place,state.light,state.high,state.distant,state.reflection,light.display().aa,
        gl.drawingBufferWidth,gl.drawingBufferHeight,view.position.x,view.position.z]
    })
    assert.deepEqual(config.slice(0,8),[place,period,true,true,'baked','off',601,1088])
    const [x,z]=place===2?[-80,-79.5]:[22.45,-35.09]
    assert(Math.hypot(config[8]-x,config[9]-z)<2,'Missed '+label)
    const rows=await page.evaluate(async()=>{
      const {renderer,light,view,camera}=campus,gl=renderer.getContext()
      const base=view.yaw,draw=light.draw,rows=[]
      for(let i=0;i<12;i++){
        const yaw=base+i*Math.PI/6
        // Inspect inside the actual animation tick. A subsequent cached frame
        // would have no shadow submissions and overwrite the shared counters.
        const row=await new Promise((resolve,reject)=>{
          const timeout=setTimeout(()=>{light.draw=draw;reject(Error('No frame at angle '+i*30))},10000)
          view.yaw=yaw
          light.draw=function(...args){
            light.draw=draw
            clearTimeout(timeout)
            try{
              light.invalidate()
              draw.apply(this,args)
              const {main,shadow,reflection}=light.display().triangles
              resolve({angle:i*30,main,shadow,reflection,actual:renderer.info.render.triangles,
                aligned:Math.abs(camera.rotation.y-yaw)<.001,error:gl.getError(),lost:!!window.lost||gl.isContextLost()})
            }catch(error){reject(error)}
          }
        })
        rows.push(row)
      }
      return rows
    })
    console.table(rows)
    console.log(label,period,'peak',Math.max(...rows.map(row=>row.actual)))
    assert.deepEqual(errors,[])
    assert.equal(rows.length,12)
    for(const row of rows){
      const {angle,main,shadow,reflection,actual,error,lost,aligned}=row
      const id=label+' +'+angle+' degrees'
      assert(!lost&&!error&&aligned,id+' GL error, lost context or incorrect orientation')
      assert(main>0&&shadow>0&&reflection===0,id+' missing scene/shadow or unexpected live reflection')
      assert.equal(main+shadow+reflection,actual,id+' inconsistent triangle counters')
      if(actual>4_000_000)failures.push(id+' submitted '+actual+' triangles')
    }
  }finally{await page.close()}
}

try{
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  for(const place of places)await test(place)
  assert.deepEqual(failures,[],'Exceeded 4M triangles: '+failures.join(', '))
}finally{
  await browser?.close()
  await server?.close()
}
