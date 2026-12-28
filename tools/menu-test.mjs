// The start menu, then the way into the walk and back. Build first, or set URL.
// What the menu promises:
// - Start walk is on screen without scrolling, in a low or a large window, on a
//   phone held upright or sideways and on a tablet.
// - The photo of the chosen place and time is asked for first. Small previews
//   for the row of places and the photos of the two places beside the chosen
//   one follow. Nothing of the walk is loaded before Start walk.
// - Every graphics setting is in the sheet that the Graphics line opens: at the
//   side of a wide window, where the menu stays in use, and from below on an
//   upright screen.
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'
import {openGraphics,closeGraphics} from './menu-controls.mjs'

const server=process.env.URL?null:await preview({build:{outDir:process.env.DIST||'dist'},preview:{port:0,host:'127.0.0.1'}})
const url=new URL(process.env.URL||server.resolvedUrls.local[0])
url.searchParams.set('renderer','original')
url.searchParams.set('inspect','1')
url.searchParams.set('menu','1')
await mkdir('test-results',{recursive:true})
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
const page=await browser.newPage({viewport:{width:1440,height:860}})
const resources=[], errors=[]
page.on('request',r=>resources.push(new URL(r.url()).pathname))
page.on('pageerror',e=>{console.log(e.message);errors.push(e.message)})
page.on('console',m=>{if(m.type()==='error'&&!m.text().includes('Failed to load resource'))errors.push(m.text().slice(0,160))})
const shot=async name=>page.screenshot({path:'test-results/menu-'+name+'.jpg',quality:91})
const ready=async()=>{
  await page.waitForFunction(()=>window.campus && !campus.state.busy && document.getElementById('loading').hidden
    || document.querySelector('#retry')?.hidden===false,null,{timeout:90000})
  assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
}
const checkLighting=async(baked=true)=>{
  await ready()
  assert.deepEqual(await page.evaluate(()=>{
    const {state,scene,renderer}=campus
    const sun=scene.children.find(light=>light.isSunLight)
    return [state.baked,renderer.shadowMap.enabled,sun.castShadow,!!sun.shadow.map,renderer.getContext().getError()]
  }),[baked,true,true,true,0])
  assert.equal(await page.getAttribute('#bake','aria-pressed'),String(baked))
}
const checkLists=async start=>{
  for (const [id,values] of Object.entries({antialias:'auto,off,fxaa,smaa,taa,taa-smaa',resolution:'auto,25,33,40,50,60,75,100,125,150,175,200',
    pixels:'auto,0.7,1,1.3,2.5,4,8.3','shadow-size':'auto,512,768,1024,1536,2048,4096'}))
    assert.equal(await page.locator(start+id+' option').evaluateAll(list=>list.map(o=>o.value).join()),values,start+id)
}
const info=()=>page.evaluate(()=>[campus.state.place,campus.state.high,campus.state.light,campus.scene.fog.far,campus.light.display().aa])
// The photo behind the menu, once it has come and lies on top
const photo=key=>page.waitForFunction(file=>document.querySelector('#vista img:last-child')?.src.endsWith(file),'/menu/'+key+'.webp')
// Wholly inside the window, with the menu where it opened
const onScreen=selector=>page.locator(selector).evaluate(item=>{
  const box=item.getBoundingClientRect()
  return document.querySelector('#menu').scrollTop===0 && box.width>0 && box.top>=0 && box.left>=0 && box.bottom<=innerHeight && box.right<=innerWidth
})
const sheet=()=>page.locator('#graphics').evaluate(async dialog=>{
  await Promise.all(dialog.getAnimations().map(animation=>animation.finished))
  return {open:dialog.open,modal:dialog.matches(':modal'),left:dialog.getBoundingClientRect().left,
    beside:document.querySelector('#menu').classList.contains('beside'),expanded:document.querySelector('#open-graphics').getAttribute('aria-expanded')}
})
const line=()=>page.textContent('#graphics-now')
try {
  await page.goto(url.href,{waitUntil:'networkidle'})
  await photo('sun-2')
  await page.waitForTimeout(800)
  await shot('desktop')
  // Start walk stays on screen and nothing needs a scroll bar: low and large
  // windows, a phone held upright and sideways, a tablet.
  for (const [width,height] of [[1280,600],[1280,720],[1280,1000],[1920,1080],[360,640],[412,892],[892,412],[820,1180],[1440,860]]) {
    await page.setViewportSize({width,height})
    const size=width+' x '+height
    assert(await onScreen('#start-walk'),'Start walk at '+size)
    for (const item of ['#open-graphics','#all-places','[data-light="night"]']) assert(await onScreen(item),item+' at '+size)
    assert(await page.locator('#menu').evaluate(menu=>menu.scrollHeight<=menu.clientHeight+1 && menu.scrollWidth<=menu.clientWidth),'The menu scrolls at '+size)
  }
  // The line that opens the graphics says what is set.
  assert.match(await line(),/^Quality · \d+ × \d+$/)
  assert((await page.textContent('#start-render-size')).startsWith((await line()).split(' · ')[1]))
  // A wide window has the sheet at its side. Start walk stays free beside it.
  await openGraphics(page)
  const aside=await sheet()
  assert(aside.open && !aside.modal && aside.beside && aside.expanded==='true',JSON.stringify(aside))
  assert(await onScreen('#start-walk'))
  assert(await page.locator('#start-walk').evaluate(b=>b.getBoundingClientRect().right)<=aside.left,'Start walk lies below the sheet')
  await page.keyboard.press('Escape')
  assert.deepEqual(await sheet().then(({open,beside,expanded})=>[open,beside,expanded]),[false,false,'false'])
  // An upright screen has it from below, over the menu. Every choice is in the
  // sheet, and each row keeps to one line of a small phone.
  await page.setViewportSize({width:360,height:640})
  await openGraphics(page)
  assert((await sheet()).modal)
  await page.selectOption('#renderer','webgpu')
  assert.match(await line(),/^Suggested · \d+ × \d+$/)
  assert.equal(await page.textContent('#graphics .preset-row small'),'Suggested')
  for (const [name,values] of Object.entries({preset:'low,medium,high',reach:'auto,near,far',textures:'auto,small,full',reflection:'baked,live',lod:'low,balanced,high,ultra'})) {
    assert.equal(await page.locator('#launch [data-'+name+']').evaluateAll((list,name)=>list.map(b=>b.dataset[name]).join(),name),values)
    assert.equal(await page.locator('#graphics [data-'+name+']:visible').count(),values.split(',').length,name)
  }
  assert.equal(await page.locator('#graphics [data-distance]:visible').evaluateAll(list=>list.map(b=>b.dataset.distance).join()),'standard,long')
  await checkLists('#start-')
  for (const id of ['renderer','start-resolution','start-pixels','start-antialias','start-shadow-size','start-lod','advanced','start-debug'])
    assert(await page.locator('#graphics #'+id).isVisible(),id)
  assert.deepEqual(await page.locator('#graphics h3').allTextContents(),['Sharpness','Distance','Light','System'])
  assert.deepEqual(await page.evaluate(()=>[...document.querySelectorAll('#launch .row')].filter(row=>row.offsetHeight &&
    (row.offsetHeight>50 || row.scrollWidth>row.clientWidth+1 || row.getBoundingClientRect().right>innerWidth)).map(row=>row.textContent.trim().slice(0,30))),[])
  assert(await page.evaluate(()=>document.querySelector('#menu').scrollWidth<=innerWidth))
  assert(await page.locator('#graphics .sheet-list').evaluate(list=>list.scrollWidth<=list.clientWidth))
  await shot('small')
  // The table of distances follows the choice of near or far.
  const buildings=async reach=>{
    await page.click('#launch [data-reach="'+reach+'"]')
    await page.click('#start-lod')
    const row=await page.locator('#lod-list tr[data-key="facade"] td').allTextContents()
    assert.match(await page.textContent('#lod-note'),reach==='near' ? /Near model distance/ : /Far model distance/)
    await page.click('#cancel-lod')
    return row.join()
  }
  const far=await buildings('far')
  assert.match(await line(),/^Custom · /)
  assert.equal(await buildings('auto'),far)
  assert.notEqual(await buildings('near'),far)
  await page.click('#launch [data-reach="auto"]')
  assert.match(await line(),/^Suggested · /)
  await page.selectOption('#renderer','original')
  // Textures are read with the page.
  await page.click('[data-textures="small"]')
  assert.equal(await page.textContent('#start-walk span'),'Reload & walk')
  await page.click('[data-textures="auto"]')
  assert.equal(await page.textContent('#start-walk span'),'Start walk')
  assert(await page.locator('.demanding').evaluateAll(list=>list.every(p=>p.hidden)))
  assert(!await page.locator('#open-graphics').evaluate(b=>b.classList.contains('heavy')))
  // Done closes the sheet, and so does a tap beside it.
  await page.click('#done-graphics')
  assert(!(await sheet()).open)
  await openGraphics(page)
  await sheet()
  await page.mouse.click(180,40)
  assert.deepEqual(await sheet().then(({open,expanded})=>[open,expanded]),[false,'false'])
  await page.setViewportSize({width:390,height:844})
  await shot('portrait')
  // Up to here one place and one time were shown: its photo first, then the
  // previews of this time for the row and the photos of the two places beside it.
  console.log('Opening requests',resources.slice(0,9))
  const photos=[...new Set(resources.filter(path=>path.includes('/menu/')).map(path=>path.split('/').pop()))]
  assert.equal(resources.find(path=>path.endsWith('.webp')).split('/').slice(-2).join('/'),'menu/sun-2.webp')
  assert.equal(photos[0],'sun-2.webp')
  assert.deepEqual(photos.slice(1).sort(),['sun-20.webp','sun-22.webp'])
  const previews=[...new Set(resources.filter(path=>path.includes('/menu-small/')).map(path=>path.split('/').pop()))]
  assert(previews.includes('sun-2.webp') && previews.length<=20 && previews.every(file=>/^sun-\d+\.webp$/.test(file)),previews.join())
  assert(!resources.some(path=>path.endsWith('places.json')||path.endsWith('.bin')||path.includes('/assets/main-')))
  assert(await page.evaluate(()=>!window.campus))
  assert.equal(await page.locator('[data-bake]').count(),0)
  // The row has a tile for each starting point. Arrows, keys, tiles and the
  // list of all places choose the same.
  await page.click('#next-place')
  assert.equal(await page.inputValue('#spawn'),'20')
  await page.click('#prev-place')
  const stops=await page.locator('#spawn option').evaluateAll(list=>list.map(o=>Number(o.value)))
  assert.deepEqual(stops,[2,20,3,4,26,27,28,12,14,29,10,30,9,31,32,6,5,7,8,22])
  assert.deepEqual(await page.locator('#places [role=radio]').evaluateAll(list=>list.map(tile=>Number(tile.dataset.place))),stops)
  const chosen=()=>page.locator('#places [aria-checked=true]').evaluateAll(list=>list.map(tile=>tile.dataset.place).join())
  assert.equal(await chosen(),'2')
  assert.equal(await page.textContent('#place-count'),'01 / 20')
  await page.keyboard.press('ArrowRight')
  assert.equal(await chosen(),'20')
  await page.keyboard.press('ArrowLeft')
  assert.equal(await page.inputValue('#spawn'),'2')
  await page.selectOption('#spawn','14')
  assert.equal(await chosen(),'14')
  await page.click('#next-place')
  assert.equal(await page.inputValue('#spawn'),'29')
  await page.click('#prev-place')
  assert.equal(await page.inputValue('#spawn'),'14')
  // The tile before the chosen one is in view at the left end of the row.
  await page.click('#places [data-place="28"]')
  assert.equal(await page.inputValue('#spawn'),'28')
  assert.equal(await page.textContent('#start-name'),'Earth Sciences Building')
  await page.click('#all-places')
  assert.equal(await page.getAttribute('#all-places','aria-expanded'),'true')
  assert.equal(await page.locator('#places [role=radio]:visible').count(),stops.length)
  assert(await onScreen('#start-walk'),'Start walk below the list of all places')
  await page.click('#places [data-place="7"]')
  assert.equal(await page.getAttribute('#all-places','aria-expanded'),'false','A choice closes the list of all places')
  assert.equal(await page.inputValue('#spawn'),'7')
  await page.click('[data-light="night"]')
  await photo('night-7')
  assert.equal(await page.textContent('#start-time'),'22:30')
  assert.equal(await page.getAttribute('[data-light="night"]','aria-pressed'),'true')
  // The row shows the same time as the photo.
  assert(await page.locator('#places img').evaluateAll(list=>list.every(img=>img.getAttribute('src')?.startsWith('./menu-small/night-'))))
  assert(await page.evaluate(()=>!window.campus))
  await page.click('[data-light="gold"]')
  assert.equal(await page.textContent('#start-time'),'20:15')
  await openGraphics(page)
  await page.click('[data-quality="low"]')
  await page.click('[data-distance="long"]')
  await page.selectOption('#start-antialias','fxaa')
  await page.selectOption('#start-resolution','75')
  assert.match(await line(),/^Performance · \d+ × \d+$/)
  await closeGraphics(page)
  await page.setViewportSize({width:390,height:844})
  await photo('gold-7')
  await page.waitForTimeout(950)
  await shot('mobile')
  assert(await page.evaluate(()=>document.querySelector('#menu').scrollWidth<=innerWidth))
  await page.click('#start-walk')
  await ready()
  console.log('First start',await info())
  assert.deepEqual(await info(),[7,false,'gold',745,'fxaa'])
  assert(!resources.some(path=>path.includes('finishes/sun')||path.includes('/field/sun-')))
  await checkLighting()
  assert(resources.some(path=>path.includes('/field/gold-base.bin')))
  await page.keyboard.press('m')
  await page.locator('#atlas').waitFor()
  assert.equal(await page.locator('#destinations button').count(),stops.length)
  assert.deepEqual(await page.locator('#destinations button small').allTextContents(),
    await page.evaluate(ids=>ids.map(i=>campus.places[i].name),stops))
  await page.click('#close-map')
  await page.evaluate(()=>window.firstRenderer=campus.renderer)
  await page.click('#options')
  await checkLists('#')
  await page.click('#home')
  await page.click('[data-light="night"]')
  await page.click('#resume')
  await checkLighting()
  assert.deepEqual(await info(),[7,false,'gold',745,'fxaa'])
  await page.setViewportSize({width:1280,height:800})
  await page.click('#options')
  await page.click('#home')
  // Place, time and Start walk stay in use beside the open sheet.
  await openGraphics(page)
  await page.selectOption('#spawn','2')
  await page.click('[data-light="sun"]')
  await page.click('[data-quality="high"]')
  await page.click('[data-distance="standard"]')
  await page.selectOption('#start-antialias','taa-smaa')
  await page.selectOption('#start-resolution','125')
  assert((await sheet()).beside)
  await page.click('#start-walk')
  await ready()
  assert(!(await sheet()).open,'Start walk closes the sheet')
  console.log('New start',await info())
  assert.deepEqual(await info(),[2,true,'sun',555,'taa-smaa'])
  assert(await page.evaluate(()=>campus.renderer===window.firstRenderer && campus.renderer.getContext().getError()===0))
  await checkLighting()
  await shot('restart')
  await page.click('#options')
  await page.click('#home')
  await page.click('[data-light="night"]')
  await page.click('#start-walk')
  await ready()
  assert.deepEqual(await info(),[2,true,'night',555,'taa-smaa'])
  assert.equal(await page.getAttribute('#sky use','href'),'#night')
  await shot('night')
  const position=await page.evaluate(()=>campus.view.position.toArray())
  for (const [key,icon] of [['sun','sun'],['gold','evening'],['night','night']]) {
    await page.click('#sky')
    await ready()
    assert.equal((await info())[2],key)
    assert.equal(await page.getAttribute('#sky use','href'),'#'+icon)
    assert.deepEqual(await page.evaluate(()=>campus.view.position.toArray()),position)
    assert(await page.evaluate(()=>campus.renderer===window.firstRenderer && campus.renderer.getContext().getError()===0))
  }
  await checkLighting()
  await page.keyboard.press('b')
  await checkLighting(false)
  await page.click('#options')
  await page.click('#bake')
  await checkLighting()
  assert(!resources.some(path=>path.includes('/finishes/solar/') || path.includes('/finishes/baked-')))
  assert.deepEqual(await page.evaluate(()=>campus.view.position.toArray()),position)
  assert.equal((await info())[2],'night')
  // A choice of textures loads the page again and is remembered.
  await page.click('#home')
  await openGraphics(page)
  await page.click('[data-textures="small"]')
  await closeGraphics(page)
  await Promise.all([page.waitForNavigation({waitUntil:'domcontentloaded'}),page.click('#start-walk')])
  await ready()
  assert.deepEqual(await info(),[2,true,'night',555,'taa-smaa'])
  assert.equal(await page.evaluate(()=>campus.state.textures),'small')
  assert.equal(await page.evaluate(()=>JSON.parse(localStorage.getItem('ubc-walk.display.v1')).textures),'small')
  assert.deepEqual(errors,[])
} finally {await browser.close();await server?.close()}
