// The automatic exposure goes by the picture alone: the same view is as bright
// before the door of a room as behind it. Use dist or URL.
// RENDERER=webgpu|original exercises one renderer.
import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {KNEE,LIFT,MEAN,TOE,eyes,frame,adaptEyes,inside,respond,unopened} from '../src/eyes.js'
import {lightingViews} from '../src/lighting-views.js'

for (const key of ['sun','gold','night']) {
  let before=respond(3,key)
  for (let energy=3;energy>-13;energy-=.05) {
    const now=respond(energy,key)
    assert(now.gain>=before.gain,'A darker picture closed the eye')
    assert(Math.log2(now.gain/before.gain)<.06,'The gain jumps')
    assert(now.awake>=0 && now.awake<=1)
    before=now
  }
  // Only shade shows the gain that the eye has in the sun, see openEye.
  const sunlit=respond(MEAN,key).gain
  assert(key==='night' ? sunlit===1 : sunlit>1 && sunlit<1.6)
}
// Shade in the evening stays darker than by day, and its light keeps its colour.
assert(respond(MEAN-2.5,'gold').gain<4 && respond(MEAN-3.2,'gold').awake===0)
// The same reading is worth the same in a room and on the street.
frame.live=true
for (const within of [true,false]) {
  Object.assign(eyes,{gain:1,awake:0})
  Object.assign(frame,respond(-6,'gold'))
  for (let i=0;i<500;i++) adaptEyes(within,'gold',.05)
  assert(Math.abs(eyes.gain/respond(-6,'gold').gain-1)<1e-3)
  assert.equal(inside.value,Number(within))
}
// A turn of the head, one stop, hardly shows in a quarter of a second. A door does.
const after=(stops,seconds)=>{
  eyes.gain=1
  frame.gain=2**stops
  for (let t=0;t<seconds;t+=.05) adaptEyes(false,'gold',.05)
  return Math.log2(eyes.gain)
}
assert(after(1,.25)<.25 && after(-1,.25)>-.4 && after(5,1)>3.5)
// The first picture of a place may lack half of it. A second later that is forgotten.
adaptEyes(true,'gold')
assert(after(5,1)>4.8,'The place starts dark')
adaptEyes(true,'gold',99,undefined,true)
assert(Math.abs(eyes.gain-1)<1e-6,'The museum keeps its own exposure')
// The meter of the finished frame undoes what the eye did.
for (const [y,gain,awake,open] of [[.02,1.3,0,1],[.004,30,1,1],[.3,8,.5,1],[.05,2.1,1,1.52]]) {
  const least=Math.min(gain,open), bend=KNEE*open, knee=bend+(1/gain-bend)*awake
  const seen=y*(least+(gain-least)*knee/(y+knee)), lifted=seen*(1+LIFT*awake*TOE/(seen+TOE))
  assert(Math.abs(unopened(lifted,gain,awake,open)/y-1)<1e-6)
}

const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const base=new URL(process.env.URL||server.resolvedUrls.local[0])
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
const errors=[]
async function check(renderer) {
  const page=await browser.newPage({viewport:{width:440,height:796},deviceScaleFactor:2,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1'})
  page.on('pageerror',e=>errors.push(e.stack||e.message))
  page.on('console',m=>{if (m.type()==='error') errors.push(m.text().slice(0,400))})
  // Out of the west door of the Barber centre, from the hall to the steps
  const {x,z,yaw,landing}=lightingViews['barber-hall'], away=yaw+Math.PI
  const place=ahead=>({x:x-Math.sin(away)*ahead,z:z-Math.cos(away)*ahead,yaw:away,pitch:0,landing,name:'Test'})
  const first=place(2), ready=()=>page.waitForFunction(()=>window.campus&&!campus.state.busy,null,{timeout:120000})
  // The debug panel would lie on the ground that is measured.
  const query={renderer,inspect:1,debug:0,light:'gold',lod:'low',pose:[first.x,0,first.z,away,0].join()}
  await page.goto(new URL('?'+new URLSearchParams(query),base).href,{waitUntil:'domcontentloaded'})
  await ready()
  const rows=[]
  for (const ahead of [-6,2,5]) {
    await page.evaluate(view=>campus.go(view),place(ahead))
    await ready()
    await page.waitForTimeout(4000)
    const shot=await page.screenshot({type:'png'})
    rows.push(await page.evaluate(async data=>{
      const image=await createImageBitmap(await (await fetch('data:image/png;base64,'+data)).blob())
      const canvas=new OffscreenCanvas(image.width,image.height), c=canvas.getContext('2d')
      c.drawImage(image,0,0)
      // The ground ahead, between the map and the controls
      const {data:d}=c.getImageData(image.width*.4,image.height*.66,image.width*.5,image.height*.12)
      let sum=0
      for (let i=0;i<d.length;i+=4) sum+=.2126*d[i]+.7152*d[i+1]+.0722*d[i+2]
      return {indoors:campus.view.indoors,ground:4*sum/d.length}
    },shot.toString('base64')))
  }
  console.log(renderer,JSON.stringify(rows))
  const [hall,door,steps]=rows
  assert.deepEqual(rows.map(row=>row.indoors),[true,true,false])
  assert(hall.ground>40,'The eye does not open for the hall')
  const step=door.ground/steps.ground
  assert(step>.75 && step<1.33,'The picture jumps at the door')
  await page.close()
}
try {
  await Promise.all((process.env.RENDERER?[process.env.RENDERER]:['webgpu','original']).map(check))
  assert.deepEqual(errors,[])
} finally {
  await browser.close()
  await server?.close()
}
