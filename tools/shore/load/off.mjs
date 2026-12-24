// ?shore=off is the campus as it was: no request below /shore/, and the same
// picture as the build without the shore.
//   ROOTS=... BEFORE='<old dist>;<project>/public' node tools/shore/load/off.mjs [folder for pictures]
import assert from 'node:assert/strict'
import { writeFile, mkdir } from 'node:fs/promises'
import { site, desk, starts } from './site.mjs'

const out=process.argv[2]
if (out) await mkdir(out,{recursive:true})
const views=[...starts.slice(0,2),{name:'Main Mall',x:-87.5,z:-70,yaw:-2.6529}]
async function pictures(roots,query) {
  if (roots) process.env.ROOTS=roots
  const s=await (await import('./site.mjs?'+encodeURIComponent(roots ?? 'now'))).site()
  const shots=[]
  try {
    const p=views[0], page=await s.open(desk,`renderer=original&light=sun${query}&pose=${p.x},0,${p.z},${p.yaw},0`)
    for (const v of views) {
      await s.go(page,v)
      await s.quiet(page)
      await page.waitForTimeout(1200)
      // Halt time: the same frame twice, without clouds or water in motion.
      shots.push(await page.evaluate(()=>{
        const {renderer,light}=campus, gl=renderer.getContext()
        renderer.setAnimationLoop(null)
        light.draw()
        const w=gl.drawingBufferWidth, h=gl.drawingBufferHeight, all=new Uint8Array(4*w*h), small=[]
        gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,all)
        for (let y=0;y<h;y+=4) for (let x=0;x<w;x+=4) for (let c=0;c<3;c++) small.push(all[4*(x+w*y)+c])
        return {small,data:renderer.domElement.toDataURL('image/webp',.9)}
      }))
      // The loop was only paused for the picture.
      await page.reload()
      await s.ready(page)
    }
    return {shots,requests:s.requests,failed:s.failed,log:page.log}
  } finally { await s.close() }
}
const off=await pictures(null,'&shore=off')
assert.deepEqual(off.requests.filter(p=>p.startsWith('/shore/')),[],'?shore=off asks for shore files')
assert.deepEqual(off.failed,[])
assert.deepEqual(off.log,[])
console.log('?shore=off: no request below /shore/ in',off.requests.length)
if (process.env.BEFORE) {
  const before=await pictures(process.env.BEFORE,'')
  for (const [i,v] of views.entries()) {
    const a=off.shots[i].small, b=before.shots[i].small
    assert.equal(a.length,b.length)
    let sum=0
    for (let k=0;k<a.length;k++) sum+=Math.abs(a[k]-b[k])
    const mean=sum/a.length
    console.log(v.name,'mean difference to the page before',mean.toFixed(2),'of 255')
    if (out) for (const [name,shot] of [['off',off.shots[i]],['before',before.shots[i]]])
      await writeFile(`${out}/${v.name.replace(' ','-')}-${name}.webp`,Buffer.from(shot.data.split(',')[1],'base64'))
    // Water, leaves and grain move; the haze and the hills were allowed to change.
    assert(mean<4,v.name+' looks different without the shore')
  }
}
