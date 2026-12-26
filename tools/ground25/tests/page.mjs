// Builds the page with the changed sources of a run in place of the present ones.
//   node page.mjs <run folder> <out folder>
import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import { set } from './site.mjs'

const [run, out] = process.argv.slice(2).map(p => path.resolve(p).replaceAll('\\', '/')), code = path.resolve(set.present_code).replaceAll('\\', '/')
const vite = path.dirname(createRequire(code + '/package.json').resolve('vite/package.json')), { build } = await import(pathToFileURL(vite + '/dist/node/index.js'))
const used = new Set(), all = !fs.existsSync(run + '/src') ? [] : fs.readdirSync(run + '/src', { recursive: true }).map(f => f.replaceAll('\\', '/')).filter(f => fs.statSync(run + '/src/' + f).isFile())
await build({
  root: code, base: './', publicDir: false, configFile: false, logLevel: 'warn', cacheDir: out + '.cache', build: { outDir: out, emptyOutDir: true, chunkSizeWarningLimit: 9999 },
  plugins: [{ name: 'run', enforce: 'pre', load(id) {
    const f = id.split('?')[0].replaceAll('\\', '/'), n = f.startsWith(code + '/src/') && f.slice(code.length + 5)
    if (n && all.includes(n)) { used.add(n); return fs.readFileSync(run + '/src/' + n, 'utf8') }
  } }],
})
const idle = all.filter(f => !used.has(f))
if (idle.length) { console.log('Sources of the run that the page does not load:', idle.join(', ')); process.exit(1) }
console.log('page built with', used.size, 'changed sources')
