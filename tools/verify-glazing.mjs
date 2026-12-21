// node tools/verify-glazing.mjs [dist|public]
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {gunzipSync} from 'node:zlib'
import {geometry} from '../src/assets.js'
import {markWindows} from '../src/buildings.js'
import {separatePanels} from '../src/glazing.js'
import panels from '../src/open-glazing.json' with {type:'json'}

const dir=join(process.argv[2] || 'dist','buildings')
const read=name=>readFileSync(join(dir,name))
const rows=JSON.parse(read('index.json')).filter(row=>panels[row.code])
const blocks=JSON.parse(read('horizon/index.json'))
assert.equal(new Set(rows.map(r=>r.code)).size,90)

// These meshes reuse a clear-glass swatch on opaque surfaces. Counts were
// checked against the source material slots before the colours were packed.
const restricted={
  BALM:[4658,1650], BRCE:[12,12], BRCS:[396,132], GWHB:[204,68],
  KLIB:[1200,400], REGE:[3060,1020], VIST:[3432,1144], WYND:[876,300],
}
const totals=[0,0]
for (const {uid,code,origin,glazing=[],triangles,proxy} of rows) {
  const {colours,opacity,ranges}=panels[code]
  assert(opacity>0 && opacity<1,code)
  assert.equal(!!ranges,!!restricted[code],code)
  const swatches=new Set(colours.map(hex=>parseInt(hex,16)))
  for (const lod of [0,1]) {
    const label=code+(lod?' proxy':' full')
    const [block,start,end]=blocks[uid]
    const raw=lod ? gunzipSync(read('horizon/'+block+'.bin')).subarray(start,end)
                  : gunzipSync(read(uid+'.bin'))
    const g=geometry(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength))
    const ids=g.index.array, finish=g.attributes.finish.array
    assert.equal(ids.length,3*(lod ? proxy : triangles),label)
    const limit=ids.length-3*glazing.reduce((sum,group)=>sum+group[lod+1],0)
    const existing=ids.slice(limit)
    const count=separatePanels(g,swatches,limit,ranges?.[lod])
    const opaque=limit-count
    assert(count>0 && opaque>0,label)
    totals[lod]+=count/3
    if (ranges) assert.equal(count/3,restricted[code][lod],label)
    // The old Koerner frit screens must remain intact before the new panels.
    if (code==='KLIB') assert.equal(existing.length,3*(lod ? 464 : 720),label)
    assert.deepEqual(ids.subarray(opaque,opaque+existing.length),existing,label)
    markWindows(g,origin,opaque)
    let guards=0
    for (let i=opaque;i<ids.length;i+=3) {
      const j=4*ids[i], rgb=(finish[j]<<16)|(finish[j+1]<<8)|finish[j+2]
      for (let k=0;k<3;k++) assert.equal(finish[4*ids[i+k]+3],1,label+' marked as a room')
      if (i<opaque+existing.length) continue
      assert(swatches.has(rgb),label)
      if (rgb===0x4e616e) guards++
    }
    if (code==='IBLC') {
      assert.equal(guards,lod ? 72 : 216,label+' stair guards')
      assert.equal(count/3-guards,lod ? 132 : 396,label+' gallery')
    }
  }
}
assert.deepEqual(totals,[496012,166374])
console.log('Verified',rows.length,'buildings, clear triangles by LOD',totals)

// The reading terrace and south entrance are separate street furniture.
// Check every overlapping tile at every tier, including the thin cap faces.
const props=join(dir,'..','props')
const cells=JSON.parse(readFileSync(join(props,'cells/index.json')))
const split=[0,0]
for (const [tier,x,z,left,top,right,bottom] of JSON.parse(readFileSync(join(props,'index.json')))) {
  if (left>101 || right<68 || top> -10 || bottom< -44) continue
  const key=[tier,x,z].join('_')
  for(const file of cells[key]?.map((_,n)=>'cells/'+key+'_'+n) ?? [key]) {
    const raw=gunzipSync(readFileSync(join(props,file+'.bin')))
    const g=geometry(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength))
    const length=separatePanels(g)
    const p=g.attributes.position.array,ids=g.index.array
    for(let i=ids.length-length;i<ids.length;i+=3){
      const j=3*ids[i]
      if(p[j+1]<88.19 || p[j+1]>89.18 || p[j+2]< -43.1 || p[j+2]> -10) continue
      if(p[j]>=68 && p[j]<=89) split[0]++
      else if(p[j]>=94 && p[j]<=101) split[1]++
    }
  }
}
assert.deepEqual(split,[32*12,6*12],'IBLC reading terrace and south entrance')
console.log('Verified IBLC terrace and south entrance glass',split)
