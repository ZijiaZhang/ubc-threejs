// The automatic exposure goes by the picture alone: the same view is as bright
// before the door of a room as behind it. Use dist or URL.
// RENDERER=webgpu|original exercises one renderer.
import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {CLOSES,GREY,OPENS,eyes,frame,adaptEyes,average,held,inside,places,respond,unopened} from '../src/eyes.js'
import {lightingViews} from '../src/lighting-views.js'

// openEye of eyes.js, for the luminance alone
const shown=(y,gain)=>y*gain*held(y*gain)

// The meter: a flat picture reads as what it is. A few lamps, a black corner or a
// broken pixel do not move it, and it finds the mean of the middle four fifths.
const weights=places.map(p=>p[2]), read=light=>average(places.map(light),weights)
for (const y of [.0004,.013,.18,1.7]) assert(Math.abs(read(()=>y)-Math.log2(y))<.03)
assert(Math.abs(read(([x,y])=>x<.1 ? 60 : y<.1 ? 1e-5 : .05)-Math.log2(.05))<.03)
assert(Math.abs(read(([x])=>x<.05 ? NaN : .05)-Math.log2(.05))<.03)
{
  const lights=places.map(([x,y])=>2**(-6+5*Math.sin(9*x)*Math.cos(7*y))), order=lights.map((y,i)=>[Math.log2(y),weights[i]]).sort((a,b)=>a[0]-b[0])
  const all=weights.reduce((a,b)=>a+b)
  let below=0, sum=0
  for (const [stop,weight] of order) {
    sum+=stop*Math.max(0,Math.min(below+weight,.9*all)-Math.max(below,.1*all))
    below+=weight
  }
  assert(Math.abs(average(lights,weights)-sum/(.8*all))<.05,'The histogram loses the average')
}
// The gain follows the picture without a jump.
for (const key of ['sun','gold','night']) {
  let before=respond(3,key)
  for (let energy=3;energy>-13;energy-=.05) {
    const now=respond(energy,key)
    assert(now.gain>=before.gain,'A darker picture closed the eye')
    assert(Math.log2(now.gain/before.gain)<.06,'The gain jumps')
    assert(now.awake>=0 && now.awake<=1)
    before=now
  }
}
// The ratio of light and dark stays: only the sky and a window seen from inside,
// far above a sunlit wall, are held back. What is brighter stays brighter.
for (const gain of [1,3,35]) {
  for (let y=1e-4;y<.4;y*=1.5) assert(Math.abs(shown(y/gain,gain)/y-1)<.02,'The eye takes light away from a wall')
  for (let y=1e-4;y<4000;y*=1.05) assert(shown(1.05*y/gain,gain)>shown(y/gain,gain),'The eye turns bright and dim round')
}
// How bright a picture ends up, in stops from middle grey: the sunlit street, then
// shade, then the evening and a room by day, which still show what is in them.
const level=(dark,key)=>Math.log2(respond(GREY-dark,key).gain)-dark
assert(respond(GREY,'sun').gain>=1 && respond(GREY-.3,'sun').gain<1.25)
assert(level(.3,'sun')>level(2.4,'sun')+1 && level(2.4,'sun')>Math.max(level(3.2,'gold'),level(5,'sun'))+.2)
for (const dark of [5,6,6.8]) assert(level(dark,'sun')>-1.75 && level(dark,'sun')<-1.4)
// Shade in the evening stays shade, and its light keeps its colour.
const shade=respond(GREY-3.2,'gold')
assert(shade.gain>2.5 && shade.gain<3.5 && shade.awake===0 && respond(GREY-6,'sun').awake===1)
// The same reading is worth the same in a room and on the street.
frame.live=true
for (const within of [true,false]) {
  Object.assign(eyes,{gain:1,awake:0})
  Object.assign(frame,respond(-6,'gold'))
  for (let i=0;i<500;i++) adaptEyes(within,'gold',.05)
  assert(Math.abs(eyes.gain/respond(-6,'gold').gain-1)<1e-3)
  assert.equal(inside.value,Number(within))
}
// A turn of the head, one stop, hardly shows in a quarter of a second. Behind a door
// the eye goes at an even speed, to the dark at half that of the way to the light.
const after=(stops,seconds)=>{
  eyes.gain=1
  frame.gain=2**stops
  for (let t=0;t<seconds;t+=.05) adaptEyes(false,'gold',.05)
  return Math.log2(eyes.gain)
}
assert(after(1,.25)<.25 && after(-1,.25)>-.4)
assert(Math.abs(after(5,1)-OPENS)<.1 && Math.abs(after(-5,1)+CLOSES)<.1 && OPENS<CLOSES)
assert(after(4,5)>3.7,'The eye does not get used to the room')
// The first picture of a place may lack half of it. A second later that is forgotten.
adaptEyes(true,'gold')
assert(after(5,1)>4.8,'The place starts dark')
adaptEyes(true,'gold',99,undefined,true)
assert(Math.abs(eyes.gain-1)<1e-6,'The museum keeps its own exposure')
// The meter of the finished frame undoes what the eye did.
for (const [y,gain] of [[.02,1.3],[.004,30],[.18,2],[.7,3],[2,35]]) assert(Math.abs(unopened(shown(y,gain),gain)/y-1)<1e-3)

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
