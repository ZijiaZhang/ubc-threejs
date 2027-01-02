// Phones: hands a ground cell to terrain-worker.js. Returns nothing where there is no worker; then the walk does it itself.
import { mobile } from './device.js'
import { fast } from './fast.js'

let worker = null, works = mobile && fast && typeof Worker === 'function' && new URLSearchParams(location.search).get('beside') !== '0', next = 0
const jobs = new Map()
function start() {
  worker = new Worker(new URL('./terrain-worker.js', import.meta.url), { type: 'module' })
  worker.onmessage = ({ data }) => {
    const [yes, no] = jobs.get(data.id)
    jobs.delete(data.id)
    data.error ? no(Error(data.error)) : yes(data)
  }
  worker.onerror = event => {
    event.preventDefault?.()
    works = false
    for (const [, no] of jobs.values()) no(Error('The worker of the ground stopped'))
    jobs.clear()
  }
}
// bytes: the unpacked file, which goes to the worker for good. how: see shapeForAtlas().
export function shapedBeside(bytes, { codes, open, cut, laid }, where) {
  if (!works) return null
  try { if (!worker) start() } catch { works = false; return null }
  // These are views into large tables that stay here.
  const own = x => x && ArrayBuffer.isView(x) ? x.slice() : x
  const how = { codes: own(codes), open, cut: own(cut), laid: laid && { rows: own(laid.rows), xyz: own(laid.xyz) } }
  return new Promise((yes, no) => {
    const id = next++, all = [bytes.buffer ?? bytes]
    jobs.set(id, [yes, no])
    worker.postMessage({ id, bytes, how, where }, all)
  })
}
