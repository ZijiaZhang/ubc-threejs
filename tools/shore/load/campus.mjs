// What the shore costs a visitor on the campus: bytes asked for below /shore/ and
// the frame, with the shore and without it, at every start place that is not a beach.
//   ROOTS=... node tools/shore/load/campus.mjs [phone]
import { site, desk, phone } from './site.mjs'

const kind=process.argv[2]==='phone' ? phone : desk
const s=await site()
try {
  const rows=[]
  for (const off of ['&shore=off','']) {
    const page=await s.open(kind,(kind===phone ? 'renderer=original&quality=high&range=long&' : '')+'place=0&light=sun'+off)
    let bytes=0
    page.on('response',async r=>{ if (r.url().includes('/shore/')) bytes+=Number(r.headers()['content-length'] ?? 0) })
    const places=await page.evaluate(()=>campus.places.map(p=>p.name))
    for (let i=0;i<22;i++) {
      await page.evaluate(i=>campus.go(campus.places[i]),i)
      await s.ready(page)
      await s.quiet(page,6000)
      const {triangles,calls}=await page.evaluate(async()=>{
        const {renderer}=campus
        await new Promise(done=>setTimeout(done,600))
        const {triangles,drawCalls,calls}=renderer.info.render
        return {triangles,calls:drawCalls ?? calls}
      })
      const row=rows[i]??={name:places[i]}
      row[off ? 'before' : 'after']=triangles
      row[off ? 'drawsBefore' : 'drawsAfter']=calls
      if (!off) row.shoreMB=+(bytes/1e6).toFixed(2)
    }
    await page.close()
  }
  console.table(rows)
} finally { await s.close() }
