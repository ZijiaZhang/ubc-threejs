// The debug overlay keeps the frame rates of one stay: average, slowest hundredth
// and thousandth, and a curve. Use dist or URL. Without BROWSER=0 a walk checks
// that the overlay shows them.
import assert from 'node:assert/strict'
import {frameHistory} from '../src/frame-history.js'

const near=(value,wanted,tolerance,what)=>assert(Math.abs(value-wanted)<=tolerance,what+': '+value+' instead of '+wanted)
{
  const history=frameHistory()
  assert.equal(history.line,'')
  assert.equal(history.average,null)
  // 990 frames of 10 ms and 10 of 100 ms
  for (let i=0;i<1000;i++) history.add(i%100===99 ? 100 : 10)
  near(history.average,1000*1000/10900,1e-9,'Average')
  near(history.low(.01),10,1e-9,'Slowest hundredth')
  near(history.low(.001),10,1e-9,'Slowest thousandth')
  assert.equal(history.line,'Avg 92 fps · 1% low 10 · 0.1% low 10 · 0:10')
  const points=history.points()
  assert.equal(points.length,10)
  near(points[0].worst,10,1e-9,'Slowest frame of a second')
  assert(points.every((point,i)=>!i || point.age<points[i-1].age),'The newest second comes last')
  near(points.at(-1).age,545,1e-9,'Middle of the newest second')
  // Too few frames for a thousandth
  const short=frameHistory()
  for (let i=0;i<150;i++) short.add(16)
  assert.equal(short.low(.001),null)
  assert.match(short.line,/^Avg 63 fps · 1% low 63 · 0\.1% low – · 0:02$/)
  // Half of a step of frames is taken at that step's average
  const mixed=frameHistory()
  for (let i=0;i<200;i++) mixed.add(i<4 ? 50.1 : 10)
  near(mixed.low(.01),1000/50.1,1e-9,'Part of a step')
  // One frame of several seconds is one point, and nothing fails
  const halt=frameHistory()
  halt.add(7000)
  halt.add(16)
  assert.equal(halt.points().length,1)
  near(halt.low(1),1000*2/7016,1e-9,'Frames beyond the last step')
  // Only the last five minutes count: a slow start is forgotten
  const long=frameHistory()
  for (let i=0;i<600;i++) long.add(100)
  for (let i=0;i<30000;i++) long.add(10)
  near(long.average,100,1e-6,'Average after five minutes')
  near(long.low(.001),100,1e-6,'Slowest thousandth after five minutes')
  assert(long.elapsed<=301000 && long.elapsed>=299000,'Time kept: '+long.elapsed)
  assert.equal(long.points().length,300)
  long.reset()
  assert.equal(long.line,'')
  assert.equal(long.points().length,0)
  long.add(0)
  long.add(NaN)
  assert.equal(long.line,'')
  // The average of the slowest hundredth, not the frame at the 99th hundredth
  const tail=frameHistory()
  for (let i=0;i<1000;i++) tail.add(i===0 ? 200 : i<10 ? 20 : 10)
  near(tail.low(.01),1000*10/380,1e-9,'Slowest hundredth of an uneven tail')
  // Part of a step is taken at that step's average
  const step=frameHistory()
  for (const ms of [50.0,50.1,50.2,50.24]) step.add(ms)
  for (let i=0;i<396;i++) step.add(10)
  near(step.low(.005),1000/50.135,1e-9,'Half of a step')
  // Never more than five minutes, with frames that do not fill whole seconds
  const steady=frameHistory()
  for (let i=0;i<54000;i++) steady.add(1000/60)
  assert.match(steady.line,/ · (4:59|5:00)$/)
  // One frame of several minutes is gone with the next full second
  const asleep=frameHistory()
  for (let i=0;i<600;i++) asleep.add(1000/60)
  asleep.add(400000)
  for (let i=0;i<120;i++) asleep.add(1000/60)
  near(asleep.average,60,1e-6,'Average after a frame of minutes')
  // After a loading screen the first two seconds of frames are left out, however few they are
  const settled=frameHistory()
  settled.reset(2000)
  settled.add(1900)
  settled.add(3900)
  assert.equal(settled.line,'')
  for (let i=0;i<100;i++) settled.add(20)
  near(settled.average,50,1e-9,'Average after settling')
  near(settled.low(.01),50,1e-9,'Slowest hundredth after settling')
  settled.reset()
  settled.add(500)
  near(settled.average,2,1e-9,'A plain reset leaves nothing out')
}
console.log('Frame history: sums pass')
if (process.env.BROWSER==='0') process.exit(0)

const {chromium}=await import('playwright-core')
const {preview}=await import('vite')
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const base=new URL(process.env.URL||server.resolvedUrls.local[0])
// On this computer itself no proxy is needed, and looking for one can hold up the first request for a long time.
const local=['127.0.0.1','localhost','[::1]'].includes(base.hostname)
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu',...(local?['--no-proxy-server']:[])]})
const errors=[]
try {
  for (const [renderer,phone] of [['webgpu',true],['original',false]]) {
    const page=await browser.newPage(phone?{viewport:{width:393,height:760},deviceScaleFactor:3,isMobile:true,hasTouch:true}:{viewport:{width:1280,height:800}})
    page.on('pageerror',e=>errors.push(e.message))
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,400))})
    // The page's own frames, noted apart from the overlay
    await page.addInitScript(()=>{
      globalThis.stamps=[]
      const note=now=>{stamps.push(now);if(stamps.length>40000)stamps.splice(0,20000);requestAnimationFrame(note)}
      requestAnimationFrame(note)
    })
    const url=new URL(base)
    url.search=new URLSearchParams({renderer,inspect:1,debug:1,place:2,light:'day'})
    // A freshly started browser can take long for its first request on a busy computer
    await page.goto(url.href,{waitUntil:'domcontentloaded',timeout:120000})
    const ready=async()=>{
      await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
        ||document.querySelector('#retry')?.hidden===false,null,{timeout:150000})
      assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
    }
    await ready()
    const read=()=>page.evaluate(()=>{
      const stats=document.querySelector('#stats'), canvas=stats.querySelector('canvas'), box=canvas.getBoundingClientRect()
      const {history}=campus.debug.timing, {elapsed,average}=history, frames=Math.round(average*elapsed/1000)
      // The same stretch of time in the page's own notes
      const end=stamps.at(-1), own=stamps.filter(time=>time>=end-elapsed-.5), gaps=own.slice(1).map((time,i)=>time-own[i]).sort((a,b)=>b-a)
      const slowest=gaps.slice(0,Math.floor(gaps.length/100))
      const line=stats.textContent.match(/^Avg (\d+) fps · 1% low (\d+|–) · 0\.1% low (\d+|–) · (\d+):(\d\d)$/m)
      // The curve is the only thing drawn in this green
      const data=canvas.width && canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data
      let green=0
      for (let i=0;data && i<data.length;i+=4) if (data[i+3]>200 && data[i+1]>200 && data[i]<140) green++
      return {line:line&&[...line],now:history.line,elapsed,average,frames,own:gaps.length,points:history.points().length,
        low:history.low(.01),ownLow:slowest.length?1000*slowest.length/slowest.reduce((a,b)=>a+b,0):null,
        shown:!canvas.hidden,green,box:[box.width,box.height],inside:box.width<=stats.clientWidth,
        stats:stats.getBoundingClientRect().right<=innerWidth,size:[canvas.width,canvas.height]}
    })
    await page.waitForFunction(()=>campus.debug.timing.history.elapsed>7000 && campus.debug.timing.history.low(.01),null,{timeout:90000})
    await page.waitForTimeout(900)
    const first=await read()
    assert(first.line,'No line of averages')
    // The overlay is refreshed every 0.75 s
    assert(Math.abs(+first.line[1]-first.average)<=Math.max(2,first.average*.15),'The line says '+first.line[0]+', the history '+first.now)
    assert(Math.abs(first.frames-first.own)<=Math.max(2,first.own*.01),first.frames+' frames counted, the page drew '+first.own)
    assert(first.low/first.ownLow<1.5 && first.ownLow/first.low<1.5,'Slowest hundredth '+first.low+' against '+first.ownLow)
    assert(Math.abs(first.points-first.elapsed/1000)<=2,first.points+' points for '+first.elapsed+' ms')
    assert(first.shown && first.green>20,'No curve drawn: '+JSON.stringify(first))
    assert(first.inside && first.stats,'The curve widens the overlay: '+JSON.stringify(first))
    assert(first.box[1]>=40,'The curve is too low: '+first.box)
    assert.equal(first.size[0],Math.round(first.box[0]*(phone?3:1)),'The curve is not drawn in the screen\'s pixels')
    if (process.env.SHOTS) await page.screenshot({path:process.env.SHOTS+'/curve-'+renderer+'.png'})
    // Another place begins a new stay
    await page.evaluate(()=>{campus.go(campus.places[1])})
    await page.waitForFunction(()=>campus.state.busy,null,{timeout:10000}).catch(()=>{})
    await ready()
    await page.waitForFunction(()=>campus.debug.timing.history.elapsed>300,null,{timeout:60000})
    const fresh=await read()
    assert(fresh.frames<first.frames,'The stay before was kept: '+fresh.now)
    // The menu's time is no frame
    await page.keyboard.press('Escape')
    const paused=await page.evaluate(()=>campus.state.busy && campus.debug.timing.history.elapsed)
    if (paused) {
      await page.waitForTimeout(2500)
      assert.equal(await page.evaluate(()=>campus.debug.timing.history.elapsed),paused,'Frames were counted while the menu was open')
    }
    console.log(renderer,phone?'phone':'desktop',first.line[0],'· curve',first.box.join('×'),'·',first.green,'px ·',first.frames,'frames, page',first.own,paused?'· pause held':'· no pause tried')
    await page.close()
  }
  assert.deepEqual(errors,[])
  console.log('Frame history: overlay passes')
} finally {
  await browser.close()
  await server?.close()
}
