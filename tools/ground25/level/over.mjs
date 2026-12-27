// Lets a node tool of the site work on the site with an overlay on top, without a copy of either:
//   ROOT=<folder of the site> LAYERS="<overlay>/public;<public>;<more>" TO=<overlay> node --import ./over.mjs <ROOT>/tools/x.mjs
// What the tool reads below ROOT/public comes from the first layer that has it, ROOT/src first from TO/src. What it writes
// below ROOT lands in TO: public in TO/public, src in TO/src, all else in TO/work. ROOT itself is never written.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { registerHooks, syncBuiltinESMExports } from 'node:module'

const slash = p => path.resolve(p instanceof URL || String(p).startsWith('file:') ? fileURLToPath(p) : String(p)).replaceAll('\\', '/')
const root = slash(process.env.ROOT), to = slash(process.env.TO), layers = process.env.LAYERS.split(';').filter(Boolean).map(slash)
const has = fs.existsSync
const below = p => (typeof p === 'string' || p instanceof URL) && slash(p).toLowerCase().startsWith(root.toLowerCase() + '/') ? slash(p).slice(root.length + 1) : null
function from(p) {
  const name = below(p)
  if (name === null) return p
  const list = name.startsWith('public/') ? layers.map(q => q + name.slice(6)) : [name.startsWith('src/') ? `${to}/${name}` : `${to}/work/${name}`]
  return list.find(q => has(q)) ?? p
}
function into(p) {
  const name = below(p)
  if (name === null) return p
  const q = /^(public|src)\//.test(name) ? `${to}/${name}` : `${to}/work/${name}`
  fs.mkdirSync(path.dirname(q), { recursive: true })
  return q
}
const wrap = (names, turn) => { for (const n of names) { const old = fs[n]; fs[n] = (p, ...rest) => old(turn(p), ...rest) } }
const make = fs.mkdirSync
wrap(['readFileSync', 'existsSync', 'statSync', 'openSync', 'readdirSync', 'createReadStream'], from)
wrap(['writeFileSync', 'appendFileSync', 'rmSync', 'unlinkSync', 'createWriteStream'], into)
fs.mkdirSync = (p, ...rest) => make(below(p) === null ? p : `${to}/work/${below(p)}`, ...rest)
for (const n of ['copyFileSync', 'renameSync']) { const old = fs[n]; fs[n] = (a, b, ...rest) => old(n[0] === 'c' ? from(a) : into(a), into(b), ...rest) }
syncBuiltinESMExports()
// a site without node_modules takes the packages of this repository
registerHooks({ resolve: (name, context, next) => {
  try { return next(name, context) } catch (error) {
    if (/^[./]|:/.test(name)) throw error
    return next(name, { ...context, parentURL: import.meta.url })
  }
} })
