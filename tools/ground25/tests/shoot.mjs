// Pictures of the site with a run laid over it, at eye height.
//   node shoot.mjs <before|run folder> <out folder> <views.json> [day|dusk|phone]
// Serves the layers itself. A file that no layer holds ends the run with an
// error. A browser that does not get on for 45 s is closed and a new one goes on
// with the views that are missing. Ends after LIMIT seconds (170), exit code 3
// if views are left. PAGE: folder with a page built from changed sources.
import fs from 'node:fs'
import http from 'node:http'
import path from 'node:path'
import { spawnSync } from 'node:child_process'
import { createRequire } from 'node:module'
import { layered, set, state } from './site.mjs'

// The place for a browser that pictures.py took goes back in any case
if (process.env.SLOT) process.on('exit', () => fs.rmdirSync(process.env.SLOT))
const { chromium } = createRequire(set.present_code + '/package.json')('playwright-core')
const [name, out, list, look = 'day'] = process.argv.slice(2), LIMIT = 1000 * (process.env.LIMIT || 170)
const phone = look === 'phone', renderer = phone ? 'original' : 'webgpu', light = look === 'dusk' ? 'gold' : 'sun', STALL = 1000 * (process.env.STALL || (phone ? 90 : 45))
const { layers, src } = state(name === 'before' ? name : 'after', name)
if (src && !process.env.PAGE) throw new Error('This run changes sources: build the page first, PAGE=<folder> (bench.py does)')
const data = layered([...process.env.PAGE ? [process.env.PAGE] : [], ...layers])
const type = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.wasm': 'application/wasm', '.txt': 'text/plain' }
let asked = 0
const server = http.createServer((q, r) => {
  asked = Date.now()
  let p = decodeURIComponent(new URL(q.url, 'http://x').pathname).slice(1)
  if (p === '' || p.endsWith('/')) p += 'index.html'
  if (p === 'favicon.ico') { r.writeHead(204); return r.end() }
  const f = data.find(p)
  if (!f) { r.writeHead(404); return r.end() }
  r.writeHead(200, { 'content-type': type[path.extname(f)] ?? 'application/octet-stream', 'cache-control': 'no-store' })
  r.end(fs.readFileSync(f))
})
await new Promise(r => server.listen(0, '127.0.0.1', r))
const t0 = Date.now(), t = () => ((Date.now() - t0) / 1000).toFixed(0) + 's', left = () => LIMIT - (Date.now() - t0)
const within = (job, ms, what) => { let k; return Promise.race([job, new Promise((_, no) => { k = setTimeout(() => no(Error('stuck: ' + what)), Math.max(1000, Math.min(ms, left()))) })]).finally(() => clearTimeout(k)) }
fs.mkdirSync(out, { recursive: true })
let todo = JSON.parse(fs.readFileSync(list)).filter(v => !fs.existsSync(path.join(out, v.id + '.jpg')))
const notes = path.join(out, 'positions.json'), at = fs.existsSync(notes) ? JSON.parse(fs.readFileSync(notes)) : {}
async function run() {
  // a browser whose graphics hang does not close by itself: it is ended, or it keeps its memory on the card
  const process_ = await chromium.launchServer({ channel: 'chrome', args: ['--ignore-gpu-blocklist', '--enable-unsafe-webgpu', '--no-proxy-server'] }), browser = await chromium.connect(process_.wsEndpoint())
  try {
    const page = await browser.newPage(phone ? { viewport: { width: 440, height: 796 }, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true, userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1' } : { viewport: { width: 1280, height: 800 } })
    page.on('pageerror', e => console.log('ERR', e.message.slice(0, 400)))
    page.on('console', m => { if (m.type() === 'error') console.log('console', m.text().slice(0, 300)) })
    const [x, z, yaw, pitch] = todo[0].view
    page.goto(`http://127.0.0.1:${server.address().port}/?inspect=1&debug=0&renderer=${renderer}&light=${light}&pose=${x},0,${z},${yaw},${pitch}`, { waitUntil: 'commit', timeout: 60000 }).catch(() => {})
    const ready = async () => {
      let said = '', since = Date.now()
      for (;;) {
        const s = await within(page.evaluate(() => window.campus && !campus.state.busy ? 'READY' : (document.body?.innerText ?? '').replace(/[\d.]+ s\b/g, '').slice(0, 400)), STALL, 'page does not answer').catch(e => { if (/stuck/.test(e.message)) throw e; return '' })
        if (s === 'READY') return
        if (s !== said) { said = s; since = Date.now() }
        if (Date.now() - since > STALL && Date.now() - asked > STALL || left() < 0) throw Error('stuck: ' + said.replace(/\s+/g, ' ').slice(0, 90))
        await new Promise(r => setTimeout(r, 200))
      }
    }
    await ready()
    let first = true
    while (todo.length && left() > 12000) {
      const v = todo[0], [x, z, yaw, pitch] = v.view
      await within(page.evaluate(p => campus.go({ name: 'x', ...p }), { x, z, yaw, pitch, landing: v.landing }), Math.max(STALL, 60000), 'go')
      await ready()
      await within(page.evaluate(async lim => { const t = performance.now(); let q = t; while (performance.now() - q < 700 && performance.now() - t < lim) { await new Promise(r => setTimeout(r, 60)); const { active, waiting } = campus.traffic(); if ([...active, ...waiting].some(Boolean)) q = performance.now() } }, first ? 30000 : 25000), STALL, 'files')
      await page.waitForTimeout(first ? 2000 : 900)
      first = false
      await page.evaluate(() => { for (const e of document.body.querySelectorAll('*')) if (!(e instanceof HTMLCanvasElement) && !e.querySelector('canvas')) e.style.visibility = 'hidden' })
      // Reflections and fine surfaces fade in after their files: take pictures until two in a row agree
      let shot, last, calm = false
      for (let i = 0; i < 9 && !calm && left() > 5000; i++) {
        if (i) await page.waitForTimeout(500)
        shot = await page.screenshot({ type: 'jpeg', quality: 88, timeout: Math.max(5000, Math.min(60000, left())) })
        const now = await page.evaluate(async s => {
          const c = new OffscreenCanvas(64, 40), g = c.getContext('2d', { willReadFrequently: true })
          g.drawImage(await createImageBitmap(new Blob([Uint8Array.from(atob(s), q => q.charCodeAt(0))]), { resizeWidth: 64, resizeHeight: 40, resizeQuality: 'high' }), 0, 0)
          return [...g.getImageData(0, 0, 64, 40).data]
        }, shot.toString('base64'))
        // Leaves sway: a few squares may differ a little
        const off = last ? now.filter((q, k) => Math.abs(q - last[k]) > 7).length / now.length : 1
        if (process.env.TELL && last) console.log(v.id, 'picture', i, 'differs', (100 * off).toFixed(2) + ' %')
        calm = off < .004
        last = now
      }
      if (!calm && left() <= 5000) break // the next run takes it
      if (!calm) console.log(v.id, 'not calm after 9 pictures')
      fs.writeFileSync(path.join(out, v.id + '.jpg'), shot)
      at[v.id] = await page.evaluate(() => { const p = campus.view.position; return [p.x, p.y, p.z].map(q => +q.toFixed(3)) })
      fs.writeFileSync(notes, JSON.stringify(at))
      console.log(v.id, v.name, at[v.id].join(' '), t())
      todo.shift()
    }
  } catch (e) { console.log('stopped', String(e.message).slice(0, 200), t()) }
  finally {
    await Promise.race([browser.close(), new Promise(r => setTimeout(r, 4000))]).catch(() => {})
    // with everything it started, and before this program ends: a browser left over keeps gigabytes on the card
    const pid = process_.process()?.pid
    if (pid && process.platform === 'win32') spawnSync('taskkill', ['/pid', String(pid), '/T', '/F'], { stdio: 'ignore', timeout: 20000 })
    else await Promise.race([process_.kill(), new Promise(r => setTimeout(r, 4000))]).catch(() => {})
  }
}
while (todo.length && left() > 25000) await run()
if (data.lost.size) { console.log('MISSING in every layer:', [...data.lost].join(', ')); process.exit(2) }
console.log(todo.length ? todo.length + ' views left' : 'all views taken', 'files from each layer', data.asked.map(q => q.size).join(' '))
process.exit(todo.length ? 3 : 0)
