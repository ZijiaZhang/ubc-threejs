// The demo film in a real browser. Build first, or set URL.
// RENDERER=webgpu, webgl2 or original (default). Pictures go to test-results/.
//
// Written on 2026-12-24, brought in line with the film of one take on
// 2026-12-25, and NOT YET RUN: on neither day was a browser to be started.
// Expect to correct this tool itself the first time it is used.
// tools/film-rail-test.mjs and tools/film-run-test.mjs need no browser and
// were run.
//
// What the film promises:
// - The menu has a Play film button at every size, and it never moves Start
//   walk or lies over it. Nothing of the film is fetched before it is asked for.
// - One click plays it to the end without a loading screen and shows a result
//   with both parts, which can be read as text. It is one take: the title card
//   does not come back, and the four places of the centre and the Rose Garden
//   are named in their order.
// - Walk from here gives the walk back at the Rose Garden, with the walk's lens.
// - ?demo=1 plays it without the menu. A key ends it; the result says so.
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'

const server=process.env.URL?null:await preview({build:{outDir:process.env.DIST||'dist'},preview:{port:0,host:'127.0.0.1'}})
const base=new URL(process.env.URL||server.resolvedUrls.local[0])
base.searchParams.set('renderer',process.env.RENDERER||'original')
base.searchParams.set('inspect','1')
await mkdir('test-results',{recursive:true})
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
const page=await browser.newPage({viewport:{width:1440,height:860}})
const resources=[], errors=[]
page.on('request',r=>resources.push(new URL(r.url()).pathname))
page.on('pageerror',e=>{console.log(e.message);errors.push(e.message)})
page.on('console',m=>{if(m.type()==='error'&&!m.text().includes('Failed to load resource'))errors.push(m.text().slice(0,160))})
const shot=name=>page.screenshot({path:'test-results/film-'+name+'.jpg',quality:91})
const box=selector=>page.locator(selector).evaluate(item=>{
  const {left,top,right,bottom,width}=item.getBoundingClientRect()
  return {left,top,right,bottom,width,scrolled:document.querySelector('#menu').scrollTop}
})
const phase=name=>page.waitForFunction(wanted=>document.querySelector('#film')?.className.split(' ').includes(wanted)
  || document.querySelector('#retry')?.hidden===false,name,{timeout:240000})
const resultText=()=>page.locator('.film-result').innerText()
try {
  // 1. The button in the menu.
  const menu=new URL(base)
  menu.searchParams.set('menu','1')
  await page.goto(menu.href,{waitUntil:'networkidle'})
  for (const [width,height] of [[1280,600],[1280,720],[1280,1000],[1920,1080],[1100,700],[1099,700],[360,640],[412,892],[892,412],[740,360],[820,1180],[1440,860]]) {
    await page.setViewportSize({width,height})
    await page.waitForTimeout(250)
    const size=width+' × '+height, start=await box('#start-walk'), film=await box('#play-film')
    assert(start.scrolled===0 && start.top>=0 && start.left>=0 && start.bottom<=height && start.right<=width,'Start walk at '+size)
    assert(film.width>0 && film.top>=0 && film.left>=0 && film.bottom<=height && film.right<=width,'Play film at '+size)
    assert(film.left>=start.right || film.right<=start.left || film.top>=start.bottom || film.bottom<=start.top,'Play film lies over Start walk at '+size)
    if (width>=1100 && height>=521) assert(Math.abs(film.top-start.top)<2 && film.left>start.right,'Play film stands beside Start walk at '+size)
    if (width===360 || width===892 || width===820) await shot('menu-'+width)
  }
  await page.setViewportSize({width:1440,height:860})
  assert(!resources.some(path=>/\/film-[^/]*\.(js|css)$/.test(path)),'The film was fetched before anyone asked for it')

  // 2. One click, to the end.
  // The menu's button plays the film through the houses, the demo film has its link.
  menu.searchParams.delete('menu')
  menu.searchParams.set('demo','1')
  await page.goto(menu.href)
  await phase('playing')
  assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
  assert(resources.some(path=>/\/film-[^/]*\.js$/.test(path)),'The film has its own file')
  assert(await page.locator('#hud').isHidden(),'The walk’s controls show during the film')
  // By the clock of this tool, not of the film: the pictures are for a look.
  const began=Date.now()
  const named=[]
  for (const seconds of [3,12,16,22,29,37,45,54,61,66]) {
    await page.waitForTimeout(Math.max(0,seconds*1000-(Date.now()-began)))
    if (!await page.evaluate(()=>document.querySelector('#film')?.className.includes('playing'))) break
    const name=await page.locator('.film-caption.show b').textContent({timeout:200}).catch(()=>'')
    if (name && named.at(-1)!==name) named.push(name)
    await shot('at-'+String(seconds).padStart(2,'0'))
  }
  // A slow machine shows fewer pictures of the same film: the names are due at the same seconds.
  assert.deepEqual(named,['Buck Fountain','Ladner Clock Tower','Koerner Library','Main Mall','To the Rose Garden','Rose Garden'],'The places are named in their order')
  await phase('result')
  assert(await page.locator('#loading').isHidden(),'A loading screen lies over the result')
  await page.waitForTimeout(1500)
  await shot('result')
  const words=await resultText()
  console.log(words)
  for (const part of ['Result','Slow pass','Fast flight','Arrived on the way','first picture','fps on average','Slowest 1 %','Longest frame','Freezes','Quiet frames','Unpacked on the way','Queue empty','Graphics card','Play again','Walk from here','Back to the menu'])
    assert(words.includes(part),'The result lacks “'+part+'”')
  assert(!/NaN|undefined|incomplete|was shown after/.test(words),'The result of a whole film')

  // 3. Back to the walk, at the Rose Garden.
  await page.click('.film-actions button:nth-child(2)')
  await page.waitForFunction(()=>!document.querySelector('#film') && window.campus && !campus.state.busy && document.getElementById('loading').hidden,null,{timeout:90000})
  assert(await page.locator('#hud').isVisible(),'The walk has its controls again')
  const [place,fov,x,z]=await page.evaluate(()=>[campus.state.place,campus.camera.fov,campus.view.position.x,campus.view.position.z])
  assert.equal(place,5,'The walk goes on at the Rose Garden')
  assert(fov>=48 && fov<=72,'The walk has its own lens again: '+fov)
  // On the lawn under the camera, or at the Rose Garden place 58 m behind it.
  assert(Math.hypot(x+224.6,z+339.1)<62,'The visitor stands where the camera was: '+x+', '+z)
  await shot('walk')

  // 4. The link, a key, and back to the menu.
  const link=new URL(base)
  link.searchParams.set('demo','1')
  await page.goto(link.href)
  await phase('playing')
  await page.waitForTimeout(5000)
  await page.keyboard.press('KeyM')
  await phase('result')
  assert(!await page.locator('#atlas').evaluate(dialog=>dialog.open).catch(()=>false),'The key that ended the film opened the map as well')
  const partly=await resultText()
  assert(/incomplete/.test(partly) && /Ended by a key at 0:0\d of 1:08/.test(partly),partly)
  await page.waitForTimeout(600)
  await page.click('.film-actions button:nth-child(3)')
  await page.waitForFunction(()=>!document.querySelector('#menu').hidden && !document.querySelector('#film'))
  assert(await page.locator('#resume').isHidden(),'Nothing to resume after the film')
  assert.deepEqual(errors,[])
  console.log('The film played in '+(process.env.RENDERER||'original'))
} finally {
  await browser.close()
  await server?.close()
}
