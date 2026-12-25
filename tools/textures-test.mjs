// Small and full textures on a phone and on a computer. Each may choose either,
// outdoors on Main Mall and in the Earth Sciences Building. Build first.
// RENDERER=webgpu|original and DEVICE=phone|computer exercise one of them.
// BEFORE=folder of an older build: the automatic choice must request the same
// files as that build.
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import {lightingViews} from '../src/lighting-views.js'
import {mobileMaps,mobileParts} from '../src/mobile-maps.js'
import {scanParts} from '../src/scan-parts.js'
import {openGraphics,closeGraphics} from './menu-controls.mjs'

const modes=process.env.RENDERER?[process.env.RENDERER]:['webgpu','original'], before=process.env.BEFORE
const serve=outDir=>preview({configFile:false,build:{outDir},preview:{host:'127.0.0.1',port:0}})
const servers=[await serve('dist'),...before?[await serve(before)]:[]]
const [base,old]=servers.map(server=>server.resolvedUrls.local[0]), out='test-results/textures'
await mkdir(out,{recursive:true})
const browser=await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
const devices={
  phone:{viewport:{width:412,height:892},deviceScaleFactor:2,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (Linux; Android 16; Pixel 10 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36'},
  computer:{viewport:{width:1280,height:800}},
}
const chosen=process.env.DEVICE?[process.env.DEVICE]:Object.keys(devices)
const parts=path=>mobileParts[path] ?? scanParts[path] ?? [path]
const names=list=>new Set(list.flatMap(parts).map(path=>path.slice(2)))
// The filtered previews in mips/ belong to both sizes.
const small=names(Object.values(mobileMaps).filter(path=>!path.startsWith('./mips/')))
const full=names(Object.keys(mobileMaps))
const smallRoom=/^rooms\/(skins(-fine)?-s\.webp|\w+\/Light\w+S\.bin)$/
const fullRoom=/^rooms\/(skins(-fine)?\.webp|\w+\/Light(Sun|Gold|Night|Lamps)\.bin)$/
// With full textures the light of a room next door still comes in the small pages.
const foreign={small:file=>full.has(file) || fullRoom.test(file),full:file=>small.has(file) || /^rooms\/skins.*-s\./.test(file)}
const errors=[]

async function visit(url,renderer,device,textures,shot) {
  const start=performance.now(), context=await browser.newContext(devices[device]), page=await context.newPage(), files={}
  let seen=new Set(), last=0
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{
    if (m.type()==='error' || /Could not load/.test(m.text())) errors.push(m.text().slice(0,400))
  })
  const local=r=>r.url().startsWith(url)
  page.on('request',r=>{
    if (!local(r)) return
    seen.add(new URL(r.url()).pathname.slice(1))
    last=performance.now()
  })
  page.on('response',r=>{if (local(r) && r.status()>=400) errors.push(r.status()+' '+r.url())})
  page.on('requestfailed',r=>{if (local(r)) errors.push(r.failure().errorText+' '+r.url())})
  const query={renderer,inspect:1,light:'sun',view:'mall-crossing',...textures && {textures}}
  await page.addInitScript(()=>addEventListener('DOMContentLoaded',()=>
    document.head.append(Object.assign(document.createElement('style'),{textContent:'#hud,#stats{visibility:hidden}'}))))
  await page.goto(url+'?'+new URLSearchParams(query),{waitUntil:'domcontentloaded'})
  async function settle() {
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
      ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),[await page.textContent('#status'),...errors].join('\n'))
    for (const start=performance.now();;await page.waitForTimeout(250)) {
      const {active,waiting}=await page.evaluate(()=>campus.traffic())
      if (![...active,...waiting].some(Boolean) && performance.now()-last>2500) {
        // The walk asks for more between frames, which take long on a busy machine.
        const latest=last
        await page.evaluate(()=>new Promise(done=>{
          let n=60
          function next() {if (n--) requestAnimationFrame(next); else done()}
          next()
        }))
        if (last===latest) return
      }
      assert(performance.now()-start<60000,'Still loading')
    }
  }
  const pictures=[], times=[]
  for (const place of ['mall','room']) {
    if (place==='room') await page.evaluate(view=>campus.go(view),lightingViews.esb)
    await settle()
    times.push(Math.round((performance.now()-start)/1000))
    files[place]=seen
    seen=new Set()
    if (shot) pictures.push((await page.screenshot({path:out+'/'+[renderer,device,shot,place].join('-')+'.jpg',quality:92})).toString('base64'))
  }
  const sizes=await page.evaluate(()=>{
    const {pages,uniforms}=campus.rooms.list.find(room=>room.code==='ESB'), size=({image:{width,depth}})=>[width,depth]
    // Only the original renderer counts its memory.
    const {textures}=campus.readMemory() ?? {}
    return {mib:textures && Math.round(textures/1048576),pages:size(pages.uniforms.pageMap.value),views:uniforms.roomMap.value.image.width,skins:uniforms.skinMap.value.image.width}
  })
  await context.close()
  const {mib,...loaded}=sizes
  console.log(renderer,device,textures ?? 'automatic','loaded after '+times.join(' and ')+' s')
  return {files,sizes:loaded,pictures,mib}
}

// The row of the start menu on a first visit and back to automatic during the walk
async function choose(renderer,device,other) {
  const context=await browser.newContext(devices[device]), page=await context.newPage(), own=other==='full' ? 'small' : 'full'
  page.on('pageerror',e=>errors.push(e.message))
  let files=[]
  page.on('request',r=>{
    // The walk behind the menu may still ask for a last file while the page reloads.
    if (r.isNavigationRequest()) files=[]
    if (r.url().startsWith(base)) files.push(new URL(r.url()).pathname.slice(1))
  })
  await page.goto(base+'?'+new URLSearchParams({renderer,menu:1,inspect:1}),{waitUntil:'domcontentloaded'})
  for (const [button,size] of [[other,other],['auto',own]]) {
    if (button==='auto') await page.evaluate(()=>document.querySelector('#home').click())
    // The row is in the graphics sheet, which lies over Start walk on a phone.
    await openGraphics(page)
    await page.click('#launch [data-textures="'+button+'"]')
    assert.equal(await page.textContent('#start-walk span'),'Reload & walk')
    await closeGraphics(page)
    await Promise.all([page.waitForEvent('domcontentloaded'),page.click('#start-walk')])
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
      ||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.textContent('#status'))
    await page.waitForTimeout(3000)
    const key='./ground/paving.jpg', count=[small,full].map(list=>files.filter(file=>list.has(file)).length)
    console.log(renderer,device,'menu',button,'small and full files',count.join(' and '))
    assert.deepEqual(files.filter(foreign[size]),[])
    for (const file of parts(size==='small' ? mobileMaps[key] : key)) assert(files.includes(file.slice(2)),file)
    assert.deepEqual(await page.evaluate(()=>[campus.state.textures,JSON.parse(localStorage.getItem('ubc-walk.display.v1')).textures]),[button,button])
  }
  await context.close()
}

// Mean brightness of two pictures and how far their blocks of 16 pixels are apart
async function compare(page,a,b) {
  return page.evaluate(async list=>{
    const [p,q]=await Promise.all(list.map(async data=>{
      const image=await createImageBitmap(await (await fetch('data:image/jpeg;base64,'+data)).blob())
      const canvas=new OffscreenCanvas(image.width>>4,image.height>>4), context=canvas.getContext('2d')
      context.imageSmoothingQuality='high'
      context.drawImage(image,0,0,canvas.width,canvas.height)
      return context.getImageData(0,0,canvas.width,canvas.height).data
    }))
    const mean=list=>list.reduce((a,b)=>a+b,0)/list.length
    const apart=Array.from(p,(value,i)=>Math.abs(value-q[i])).filter((_,i)=>i%4<3)
    return {light:[mean(p),mean(q)].map(Math.round),mean:mean(apart),far:apart.filter(d=>d>40).length/apart.length}
  },[a,b])
}

try {
  for (const renderer of modes) for (const device of chosen) {
    const auto=device==='phone'?'small':'full', results={}
    if (before) {
      const [now,then]=[await visit(base,renderer,device),await visit(old,renderer,device)]
      for (const place of ['mall','room']) {
        const [a,b]=[now,then].map(({files})=>[...files[place]].filter(file=>!file.startsWith('assets/')).sort())
        console.log(renderer,device,place,'automatic',a.length,'files, before',b.length)
        assert.deepEqual(a,b)
      }
      assert.deepEqual(now.sizes,then.sizes)
      continue
    }
    for (const textures of ['small','full']) {
      const {files:{mall,room:inside},sizes,mib}=results[textures]=await visit(base,renderer,device,textures,textures)
      const all=[...mall,...inside], own=textures==='small' ? smallRoom : fullRoom
      console.log(renderer,device,textures,JSON.stringify(sizes),all.length,'files',mib ? mib+' MiB of textures' : '')
      assert.deepEqual(all.filter(foreign[textures]),[],'Files of the other size')
      for (const path of ['ground/paving','ground/Condition','finishes/normal0','trees/red-oak/bark','trees/red-oak/leaf']) {
        const key=Object.keys(mobileMaps).find(key=>key.startsWith('./'+path+'.'))
        for (const file of parts(textures==='small'?mobileMaps[key]:key)) assert(all.includes(file.slice(2)),file)
      }
      // Two pictures of the materials, the daylight and the lamps
      assert(inside.size && all.filter(file=>own.test(file)).length>=4,'Room files')
      assert.deepEqual(sizes,textures==='small' ? {pages:[321,36],views:128,skins:448} : {pages:[642,54],views:256,skins:1024})
      // Only a phone draws the far oaks as crowns on cards.
      assert.equal(all.includes('mobile/trees/red-oak/crown.png'),device==='phone')
    }
    const page=await browser.newPage()
    for (const [i,place] of ['mall','room'].entries()) {
      const apart=await compare(page,results.small.pictures[i],results.full.pictures[i])
      console.log(renderer,device,place,'small and full',JSON.stringify(apart))
      assert(apart.light.every(light=>light>25) && apart.mean<8 && apart.far<.03,'The two sizes look different')
    }
    await page.close()
    assert.deepEqual(errors,[])
    await choose(renderer,device,auto==='small' ? 'full' : 'small')
    // The automatic choice is the one of the device.
    const {files}=await visit(base,renderer,device)
    for (const place of ['mall','room']) assert.deepEqual([...files[place]].sort(),[...results[auto].files[place]].sort())
  }
  assert.deepEqual(errors,[])
} finally {
  await browser.close()
  await Promise.all(servers.map(server=>server.close()))
}
