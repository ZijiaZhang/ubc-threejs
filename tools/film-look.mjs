// A film in a real browser, for whoever writes one: pictures at seconds of the
// take, or the whole of it in real time with a list of what stood still.
//
//   node tools/film-look.mjs --film inside --dist <build> --public <data> --at 3,12.5,20 [--out <folder>]
//   node tools/film-look.mjs --film inside --dist <build> --public <data> --play [--net 100]
//
// --dist    folder of a build: node node_modules/vite/bin/vite.js build --base ./ --outDir <folder>
// --public  the site's data folder, for what the build has not got (a build without publicDir)
// --at      the film's clock is set to each second and held there until what belongs to it is there and the eye has
//           got used to it, then a picture is taken: <out>/<film>-<second>.jpg
// --run 3   with --at: the film runs the three seconds before each picture, so that the picture is as the eye has it by
//           then and not as it would be after a while: look at the seconds behind a door with this
// --play    the film runs by itself. Printed: how long each picture stood (over 50 ms, over a quarter second), what
//           was done in those, how long before its door each house was there, and what was still open at the door
// --profile 39,42   with --play: which functions took the time between these seconds of the take. A build with
//           --minify false gives them their names
// --net     megabits a second the page gets, with 30 ms to the server. Not given: as fast as this machine
// --size    1280x720 if not given
// --query   more of the address, 'fast=1'
// --lightmaps <folder>, --tls <folder with k.pem and c.pem>   serve the light pages of the campus from a copy on this
//           machine in place of the network. Without them the page fetches them as every visitor does
// --runner <module>   takeSlot, freeSlot, guard and kill of a machine that shares its browsers out
//
// It works through globalThis.filmClock, which film.js sets with ?inspect=1.
import http from 'node:http'
import http2 from 'node:http2'
import fs from 'node:fs'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import {chromium} from 'playwright-core'

const word=(name,otherwise)=>process.argv.includes('--'+name) ? process.argv[process.argv.indexOf('--'+name)+1] : otherwise
const film=word('film','inside'), dist=word('dist','dist'), data=word('public','public'), out=word('out','test-results')
const seconds=word('at')?.split(',').map(Number), play=process.argv.includes('--play')
const net=+word('net',0), [width,height]=word('size','1280x720').split('x').map(Number)
const lightmaps=word('lightmaps'), tls=word('tls'), runner=word('runner') ? await import(pathToFileURL(word('runner')).href) : {}
if (!seconds && !play) throw Error('--at <seconds> or --play')

const kinds={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8',
  '.webp':'image/webp','.png':'image/png','.jpg':'image/jpeg','.svg':'image/svg+xml','.wasm':'application/wasm'}
const missing=new Set()
function answer(request,response) {
  const host=request.headers[':authority'] ?? request.headers.host ?? ''
  let name=decodeURIComponent(new URL(request.url,'http://x').pathname)
  if (name==='/') name='/index.html'
  const files=name.includes('..') ? [] : host.startsWith('raw.') ? [lightmaps+name.replace(/^(\/[^/]+){3}/,'')] : [dist+name,data+name]
  const file=files.find(file=>fs.statSync(file,{throwIfNoEntry:false})?.isFile())
  response.on('error',()=>{})
  if (!file) { missing.add(name); response.writeHead(404); return response.end() }
  const {size}=fs.statSync(file), range=/bytes=(\d+)-(\d*)/.exec(request.headers.range ?? '')
  const from=range ? +range[1] : 0, to=range?.[2] ? Math.min(size-1,+range[2]) : size-1
  response.writeHead(range ? 206 : 200,{'content-type':kinds[path.extname(file)] ?? 'application/octet-stream','content-length':Math.max(0,to-from+1),
    'access-control-allow-origin':'*','timing-allow-origin':'*','cache-control':'max-age=600',...(range && {'content-range':`bytes ${from}-${to}/${size}`})})
  if (request.method==='HEAD' || to<from) return response.end()
  fs.createReadStream(file,{start:from,end:to}).on('error',()=>response.destroy()).pipe(response)
}
const server=tls ? http2.createSecureServer({key:fs.readFileSync(tls+'/k.pem'),cert:fs.readFileSync(tls+'/c.pem'),allowHTTP1:true,settings:{initialWindowSize:4194304}},answer) : http.createServer(answer)
server.on('sessionError',()=>{})
await new Promise(done=>server.listen(0,'127.0.0.1',done))
const {port}=server.address(), base=`${tls ? 'https' : 'http'}://localhost:${port}/`

await runner.takeSlot?.(+word('limit',300)*1000,40*60e3)
runner.guard?.()
const args=['--ignore-gpu-blocklist','--enable-unsafe-webgpu']
if (tls) args.push('--ignore-certificate-errors')
if (tls && lightmaps) args.push(`--host-resolver-rules=MAP raw.githubusercontent.com:443 127.0.0.1:${port}`)
const browser=await chromium.launch({channel:'chrome',timeout:30000,args})
const began=Date.now(), since=()=>((Date.now()-began)/1000).toFixed(1)+' s'
let code=0
try {
  const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:1})
  // The graphics process of a new browser can need a while: not on the film's clock.
  const first=await context.newPage()
  await first.goto(base+'credits.html').catch(()=>{})
  await first.evaluate(async()=>(await navigator.gpu?.requestAdapter({powerPreference:'high-performance'}))?.requestDevice().then(device=>device.destroy())).catch(()=>{})
  await first.close()
  const page=await context.newPage()
  page.on('pageerror',error=>console.log('PAGE ERROR',error.stack?.slice(0,600) ?? error.message))
  page.on('console',message=>(message.type()==='error' || message.type()==='warning') && console.log(message.type().toUpperCase(),message.text().slice(0,300)))
  if (net) {
    const session=await context.newCDPSession(page)
    await session.send('Network.enable')
    await session.send('Network.emulateNetworkConditions',{offline:false,latency:30,downloadThroughput:net*125000,uploadThroughput:net*25000})
  }
  await page.goto(base+'?'+new URLSearchParams({demo:film,inspect:1,debug:0})+(word('query') ? '&'+word('query') : ''),{waitUntil:'commit'})
  await page.waitForFunction(()=>globalThis.filmClock,null,{timeout:150000,polling:50})
  console.log('the title card stands after',since())
  if (play) await run(page)
  else await pictures(page)
  if (missing.size) console.log('files that are not there:',[...missing].slice(0,8).join(' '))
} catch (error) {
  console.log('FAILED',error.message.slice(0,400))
  code=1
} finally {
  await Promise.race([browser.close(),new Promise(done=>setTimeout(done,6000))])
  runner.kill?.()
  runner.freeSlot?.()
  process.exit(code)
}

async function pictures(page) {
  fs.mkdirSync(out,{recursive:true})
  const before=+word('run',0)
  await page.addStyleTag({content:'.film-live,.film-caption,.film-skip{visibility:hidden}'})
  for (const second of seconds) {
    if (!await page.evaluate(second=>filmClock.seek(second),Math.max(0,second-before))) throw Error('the film is over')
    // Nothing on its way for a while, twenty seconds at most. Then the eye.
    const left=await page.evaluate(async()=>{
      const pause=ms=>new Promise(done=>setTimeout(done,ms)), start=performance.now()
      const busy=open=>open.houses.length || open.files || open.area || open.ground
      await pause(600)
      let quiet=performance.now(), open
      while (performance.now()-start<20000 && performance.now()-quiet<900) {
        await pause(60)
        open=filmClock.open()
        if (busy(open)) quiet=performance.now()
      }
      await pause(2200)
      return busy(open) ? open : null
    })
    if (before) await page.evaluate(second=>new Promise(done=>{
      filmClock.run(second)
      const look=()=>filmClock.still==null ? requestAnimationFrame(look) : done()
      look()
    }),second)
    const file=`${out}/${film}-${String(second).padStart(4,'0')}.jpg`
    await page.screenshot({path:file,type:'jpeg',quality:88,timeout:60000})
    const seen=await page.evaluate(()=>{const {position:p,rotation:r}=campus.camera;return {p:p.toArray().map(v=>+v.toFixed(2)),yaw:Math.round(r.y*180/Math.PI),indoors:campus.view.indoors,museum:campus.view.museum}})
    console.log(`${file} · ${since()} · camera ${seen.p.join(', ')} yaw ${seen.yaw}${seen.museum ? ' · in the museum' : seen.indoors ? ' · indoors' : ''}${left ? ' · still open: '+JSON.stringify(left) : ''}`)
  }
}

async function run(page) {
  // Every frame of the take with its second and its length; and what is open once a second and at each door.
  await page.evaluate(()=>{
    const log=globalThis.filmLog={frames:[],open:[],doors:[],ended:false}
    let last=null, second=-1, doors=null, t=0
    const look=now=>{
      if (!globalThis.filmClock || filmClock.phase==='result') { log.ended=true; return }
      if (filmClock.phase==='play' || filmClock.phase==='hold') {
        if (last!=null) log.frames.push([filmClock.t,now-last,filmClock.did.join('+')])
        last=now
        doors??=filmClock.doors()?.map(row=>row.door) ?? []
        for (const door of doors) if (t<door && filmClock.t>=door) log.doors.push({door,...filmClock.open(),memory:performance.memory?.usedJSHeapSize})
        t=filmClock.t
        if (Math.floor(t)!==second) {
          second=Math.floor(t)
          log.open.push({t:second,...filmClock.open()})
        }
      }
      requestAnimationFrame(look)
    }
    requestAnimationFrame(look)
  })
  if (word('profile')) {
    const [from,to]=word('profile').split(',').map(Number), session=await page.context().newCDPSession(page)
    await session.send('Profiler.enable')
    await session.send('Profiler.setSamplingInterval',{interval:500})
    await page.waitForFunction(from=>filmClock.t>=from,from,{timeout:240000,polling:50})
    await session.send('Profiler.start')
    await page.waitForFunction(to=>filmClock.t>=to || filmClock.phase==='result',to,{timeout:240000,polling:50})
    const {profile}=await session.send('Profiler.stop')
    const nodes=new Map(profile.nodes.map(node=>[node.id,node])), parent=new Map(profile.nodes.flatMap(node=>(node.children ?? []).map(child=>[child,node.id])))
    // Stretches of work without a rest: the longest five, each with the functions that were running.
    const name=node=>node.callFrame.functionName || '(anonymous '+node.callFrame.lineNumber+')'
    const stretches=[]
    let open=null, at=profile.startTime
    profile.samples.forEach((id,i)=>{
      const ms=(profile.timeDeltas[i+1] ?? 0)/1000
      at+=profile.timeDeltas[i]
      if (/^\((idle|program)\)$/.test(name(nodes.get(id)))) { open=null; return }
      open ?? stretches.push(open={at:(at-profile.startTime)/1e6,ms:0,within:new Map()})
      open.ms+=ms
      const seen=new Set()
      for (let n=id;n!=null;n=parent.get(n)) {
        const key=name(nodes.get(n))
        if (!seen.has(key)) open.within.set(key,(open.within.get(key) ?? 0)+ms)
        seen.add(key)
      }
    })
    for (const {at,ms,within} of stretches.sort((a,b)=>b.ms-a.ms).slice(0,5))
      console.log(`  ${ms.toFixed(0)} ms, ${at.toFixed(2)} s after second ${from}: `+[...within].sort((a,b)=>b[1]-a[1]).slice(1,22).map(([key,took])=>key+' '+took.toFixed(0)).join(' · '))
  }
  await page.waitForFunction(()=>filmLog.ended,null,{timeout:240000,polling:250})
  const {log,result}=await page.evaluate(()=>({log:filmLog,result:filmClock.result()}))
  const {pass,flight,start,clock,facts}=result, all=log.frames.map(([,ms])=>ms), sorted=[...all].sort((a,b)=>b-a)
  const total=all.reduce((a,b)=>a+b,0)
  console.log(`${facts.renderer} · ${facts.size} · ${facts.gpu} · ${facts.settings}`)
  console.log(`first picture ${start.first.toFixed(1)} s after the scene stood`+(start.opened ? `, shown although ${start.opened.gave}: ${start.opened.what?.join(', ')}` : ', complete'))
  console.log(`${all.length} frames in ${(total/1000).toFixed(1)} s for ${result.length} s of film: ${(1000*all.length/total).toFixed(1)} fps · slowest 1 % ${(1000/(sorted.slice(0,Math.ceil(all.length/100)).reduce((a,b)=>a+b,0)/Math.ceil(all.length/100))).toFixed(1)} fps`)
  for (const ms of [33,50,100,250]) console.log(`  over ${ms} ms: ${all.filter(v=>v>ms).length}`)
  console.log(`film clock: ran faster for ${clock.quick.toFixed(1)} s, still ${clock.owed.toFixed(1)} s behind at the end`)
  console.log('frames over 50 ms, by the second of the take:')
  console.log('  '+(log.frames.filter(([,ms])=>ms>50).map(([t,ms,did])=>`${t.toFixed(1)}: ${Math.round(ms)}${ms>100 ? ' '+(did || 'only drew') : ''}`).join(' · ') || 'none'))
  for (const part of [pass,flight]) for (const freeze of part?.freezes.list ?? []) console.log(`  STOOD STILL ${Math.round(freeze.ms)} ms at ${freeze.t.toFixed(1)} s with ${freeze.did.join(', ') || 'nothing that is counted'}`)
  for (const row of result.doors ?? []) console.log(`  ${row.name}: door at ${row.door} s · ${row.ready==null ? 'NEVER READY, missing '+row.missing?.join(', ') : `ready ${(row.door-row.ready).toFixed(1)} s before it`}${row.waited>.05 ? ` · the camera eased off for ${row.waited.toFixed(1)} s` : ''}`)
  for (const row of log.doors) console.log(`  at the door of ${row.door} s still open: ${row.houses.join(', ') || 'no house'}, ${row.files} files, ${row.ground} pieces of ground${row.area ? ', the area' : ''} · ${Math.round((row.memory ?? 0)/1048576)} MB of script memory`)
  console.log('open by the second (files · ground): '+log.open.map(row=>`${row.t}:${row.files}·${row.ground}${row.houses.length ? '('+row.houses.join(',')+')' : ''}`).join(' '))
}
