// The built page for the browser tests. ROOTS lists folders, the first one that
// has a file wins; without it the finished dist is used.
//   ROOTS='<dist>;<clone>/public;<project>/public' node tools/shore/load/phone.mjs
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright-core'

const roots=(process.env.ROOTS ?? 'dist').split(';').filter(Boolean)
const types={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json',
  '.webp':'image/webp','.png':'image/png','.jpg':'image/jpeg','.wasm':'application/wasm'}
export const phone={viewport:{width:440,height:796},deviceScaleFactor:2,isMobile:true,hasTouch:true,
  userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1'}
export const desk={viewport:{width:1280,height:800}}

// missing(path) turns a file into a 404. requests collects what the page asked for.
export async function site() {
  const state={requests:[],failed:[],missing:()=>false}
  const server=http.createServer((q,r)=>{
    let p=decodeURIComponent(new URL(q.url,'http://x').pathname)
    if (p.endsWith('/')) p+='index.html'
    state.requests.push(p)
    const file=state.missing(p) ? null : roots.map(root=>path.join(root,p)).find(f=>fs.existsSync(f) && fs.statSync(f).isFile())
    if (!file) {
      if (p!=='/favicon.ico') state.failed.push(p)
      r.writeHead(404)
      return r.end()
    }
    const data=fs.readFileSync(file)
    r.writeHead(200,{'content-type':types[path.extname(file)] ?? 'application/octet-stream','content-length':data.length,'cache-control':'no-store'})
    r.end(data)
  })
  await new Promise(done=>server.listen(0,'127.0.0.1',done))
  const browser=await chromium.launch({channel:process.env.CHANNEL || 'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
  // One tab at the given address, ready to walk. A graphics driver that is busy
  // elsewhere can hold up a start for minutes, so a stuck tab gets two more tries.
  state.open=async(mode,query)=>{
    for (let left=2;;left--) {
      const seen=state.failed.length
      try { return await open(mode,query,left ? 110000 : 280000) }
      catch (error) {
        if (!left) throw error
        console.log('once more, the page did not get ready')
        state.failed.length=seen
        await Promise.race([Promise.all(browser.contexts().map(c=>c.close())),new Promise(r=>setTimeout(r,8000))])
      }
    }
  }
  const open=async(mode,query,patience)=>{
    const page=await browser.newPage(mode)
    page.log=[]
    page.on('pageerror',e=>page.log.push('error '+e.message))
    // Left out: what drivers say about speed (the street meter of phones reads frames back) and known notes of the shader compiler.
    page.on('console',m=>{
      if (['error','warning'].includes(m.type()) && !/powerPreference|ReadPixels|READ-usage buffer|deprecat|index count of 0|X3577|X3595|status of 404/i.test(m.text()))
        page.log.push(m.type()+' '+m.text())
    })
    await page.goto(`http://127.0.0.1:${server.address().port}/?inspect=1&debug=0&${query}`,{timeout:patience})
    await state.ready(page,patience)
    return page
  }
  state.ready=(page,patience=280000)=>page.waitForFunction(()=>window.campus&&!campus.state.busy ||
    document.getElementById('retry')?.hidden===false,null,{timeout:patience,polling:100})
  // Until nothing has been in flight for a moment.
  state.quiet=(page,limit=25000)=>page.evaluate(async limit=>{
    const t=performance.now()
    let last=t
    while (performance.now()-last<900 && performance.now()-t<limit) {
      await new Promise(r=>setTimeout(r,60))
      const {active,waiting}=campus.traffic()
      if ([...active,...waiting].some(Boolean)) last=performance.now()
    }
  },limit)
  state.go=async(page,place)=>{
    await page.evaluate(p=>campus.go({name:'x',pitch:0,...p}),place)
    await state.ready(page)
  }
  state.close=async()=>{
    await Promise.race([browser.close(),new Promise(r=>setTimeout(r,8000))])
    server.close()
  }
  return state
}
// The four starting points and what else must hold on every kind of device.
const places=roots.map(r=>r+'/places.json').find(f=>fs.existsSync(f))
export const starts=(places ? JSON.parse(fs.readFileSync(places)).places : []).slice(22)
