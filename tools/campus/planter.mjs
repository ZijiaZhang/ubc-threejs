// Check the Main Mall planter between wells 605 and 74. For an older site
// export, run node tools/campus/planter.mjs --apply before tracing the atlas.
// Blender exports now include the 15 cm lip. Never add the lift twice.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync,openSync,readSync,closeSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import {decode,encode} from '../prop-codec.mjs'
import {decodeTerrain} from '../../src/terrain-codec.js'
import {stairCLevel,gradeSedgewick} from '../../src/sedgewick-grade.js'

const web='public/props/', raw='test-results/modular/raw/props/'
const apply=process.argv.includes('--apply')
const json=path=>JSON.parse(readFileSync(path))
const cells=json(web+'cells/index.json'), rows=json(web+'index.json')
const keys=['0_-1_0','1_-1_0','2_-2_0','2_-1_0','2_-2_1','2_-1_1']
const writes=new Map()
// Match props_pack.py's np.rint (round exact half-steps to even).
function quantize(x) {
  const n=x*8192, m=Math.round(n)
  return (m-n===.5 && m%2 ? m-1 : m)/8192
}
const top=quantize(stairCLevel+.15)
const coping=0x80849104, soil=0x5a5f5f00, grit=0x7b7e8504, cast=0x8d91a000
// Split tiles can repeat a vertex. Count triangle corners by the ten Stair C
// finishes so an omitted cell or an accidental hit on a tree well fails here.
const corners=new Map([
  [coping,1944],[soil,324],[grit,3114+162],[cast,972+162],
  [0x2c4a1e08,2916],[0x3c552808,5748],[0x4c5a2408,4392],
  [0x57693508,3288],[0x716d3908,360],[0x6b442d08,264]
])

// Match only the seven contact meshes from the original site export.
// All copies of a vertex, including normal splits and tile seams, need
// the same offset. Do this offline so mobile doesn't retain the buffers.
function seatScatter() {
  const faces=[]
  for (const suffix of [8,9]) {
    const name='SEC_004_012.'+suffix
    const tile=decodeTerrain(gunzipSync(readFileSync('public/ground/cells/'+name+'.bin')))
    const {xyz,index}=tile, old=xyz.slice()
    gradeSedgewick(tile,name)
    for(let j=0;j<index.length;j+=3) {
      const a=index[j]*3,b=index[j+1]*3,c=index[j+2]*3
      const h=old[a+1], d=xyz[a+1]-h, e=xyz[b+1]-old[b+1], f=xyz[c+1]-old[c+1]
      if (!d && !e && !f) continue
      const x=xyz[a], z=xyz[a+2], ax=xyz[b]-x, az=xyz[b+2]-z, bx=xyz[c]-x, bz=xyz[c+2]-z
      const det=ax*bz-bx*az
      if (Math.abs(det)<1e-8) continue
      faces.push({x,z,ax,az,bx,bz,det,h,ha:old[b+1]-h,hb:old[c+1]-h,d,e,f})
    }
  }
  const result=new Map(), cache='test-results/modular/props-cache/'
  const file=openSync(cache+'site.raw','r')
  let offset=0
  try {
    for(const [label,n,count,tinted] of json(cache+'site.json').objects) {
      const start=offset
      offset+=n*(tinted?15:12)+23*count
      if (!/^(Well (605|74) \| (Windblown fragments|Volunteer grass)|Turf \| (narrow margin tufts|volunteer clover)|Granite fines \| Turf and bedding)$/.test(label)) continue
      const p=new Float32Array(3*n)
      assert.equal(readSync(file,p,0,p.byteLength,start),p.byteLength)
      for(let i=0;i<p.length;i+=3) {
        const x=p[i], y=p[i+1], z=p[i+2]
        if(x< -35 || x> -23 || z<4 || z>28) continue
        for(const t of faces) {
          const u=((x-t.x)*t.bz-(z-t.z)*t.bx)/t.det
          const v=((z-t.z)*t.ax-(x-t.x)*t.az)/t.det
          if(u< -1e-6 || v< -1e-6 || u+v>1.000001 || Math.abs(y-t.h-u*t.ha-v*t.hb)>.22) continue
          const height=quantize(y+t.d+u*(t.e-t.d)+v*(t.f-t.d))
          if(height!==quantize(y)) result.set([x,y,z].map(quantize).join(','),height)
          break
        }
      }
    }
  } finally {closeSync(file)}
  assert(result.size>6000,'Incomplete Stair C scatter source')
  return result
}

let scatter
function check(folder,index,split) {
  const remaining=new Map(corners), packets=[]
  let highest=0, earth=0, north=-Infinity, south=Infinity, back=-Infinity
  for (const key of keys) {
    const parent=index.find(r=>r.slice(0,3).join('_')===key)
    for (const [i,box] of (split?.[key]??[parent]).entries()) {
      const child=box!==parent
      const path=folder+(child?'cells/'+key+'_'+i:key)+'.bin'
      const bytes=readFileSync(path)
      assert.equal(bytes.length,box.at(-1),path)
      const source=split?null:gunzipSync(bytes)
      const data=source?source.buffer.slice(source.byteOffset,source.byteOffset+source.length):decode(bytes)
      const [n]=new Uint32Array(data,0,2)
      const p=new Float32Array(data,8,3*n), ink=new DataView(data,8+12*n,4*n)
      const ids=new (n<65536?Uint16Array:Uint32Array)(data,8+19*n+n%4)
      const moved=new Map()
      for(let j=0;j<n;j++) {
        const y=p[3*j+1]
        if (y<87.129 || y>90) continue
        const code=ink.getUint32(4*j)
        // Well mulch shares the Earth finish above the top of the trough.
        if (!remaining.has(code) || (code===soil && y>top)) continue
        const x=p[3*j]-10.44009164, z=p[3*j+2]+55.54872128
        const u=.88294759*x-.46947156*z,v=-.46947156*x-.88294759*z
        if (u< -67 || u> -64.61 || v< -50 || v> -41.3) continue
        const end=v> -42.02 || v< -49.30
        const foot=y<87.14 && end && (code===cast || code===grit)
        if (y<=88.3 && !foot) continue
        // Extend the two ends into the curved drums. Move the foot only
        // horizontally. Keep rosettes and inset form ties at their stations.
        let along=0
        if (end && (code&255)!==8) {
          along=u< -66.7 ? (v> -42.02 ? .50 : -.65) : (v> -42.02 ? .05 : -.14)
          if (code===soil && u< -66.50) {
            south=Math.min(south,v)
            north=Math.max(north,v)
          }
        }
        if (code===cast && u< -66.5) back=Math.max(back,y)
        moved.set(j,{along,u,v,code})
        if (code===coping) highest=Math.max(highest,y)
        if (code===soil) earth=Math.max(earth,y)
      }
      for (const j of ids) if (moved.has(j)) {
        const code=ink.getUint32(4*j)
        remaining.set(code,remaining.get(code)-1)
      }
      packets.push({key,path,box,data,p,moved,ink})
    }
  }
  // The upper ledge backing is now a continuous stone cap on the mall side.
  if (highest===top) {
    remaining.set(grit,remaining.get(grit)-324)
    remaining.set(cast,remaining.get(cast)+324)
  }
  for (const [code,n] of remaining) assert.equal(n,0,folder+' '+code.toString(16))
  assert(Math.abs(highest-earth-.025)<.0002)
  if (highest===top) {
    assert.equal(back,top)
    assert(Math.abs(south+49.989)<.002 && Math.abs(north+41.481)<.002)
    return
  }
  const extended=highest===stairCLevel
  assert(extended || highest===quantize(89.104))
  assert(apply,'Planter needs the 89.65 m Blender correction')
  scatter??=seatScatter()
  const hits=new Set()
  for (const {key,path,box,data,p,moved,ink} of packets) {
    let dirty=moved.size>0
    for(let i=0;i<p.length;i+=3) {
      if (p[i]< -35 || p[i]> -23 || p[i+1]<89 || p[i+1]>89.7 || p[i+2]<4 || p[i+2]>28) continue
      const pos=p[i]+','+p[i+1]+','+p[i+2]
      if(!scatter.has(pos)) continue
      hits.add(pos)
      p[i+1]=scatter.get(pos)
      dirty=true
    }
    if (!dirty) continue
    for (const [j,{along,u,v,code}] of moved) {
      // Keep the buried foot and compress just the top of the backing
      // into an 181 mm stone lip. Seat the soil 25 mm below that lip.
      const y=p[3*j+1], foot=y<87.14
      const cap=code===grit && u< -65.12
      let du=0, dv=extended?0:along
      if(cap) {
        ink.setUint32(4*j,cast)
        if(!foot && u> -66) {
          du=-1.431
          dv+=(v> -45?.45:-.51)
        }
      } else if(code===soil && u< -66.7) du=.151
      p[3*j]+=quantize(.88294759*du-.46947156*dv)
      p[3*j+2]+=quantize(-.46947156*du-.88294759*dv)
      if (!foot) p[3*j+1]+=top-highest+(cap?quantize(.12):0)
      const off=box.length===5?0:3
      for(const axis of [0,1]) {
        const x=p[3*j+2*axis]
        box[off+axis]=Math.min(box[off+axis],Math.floor(x))
        box[off+axis+2]=Math.max(box[off+axis+2],Math.ceil(x))
      }
    }
    const packed=encode(data)
    if (!split) rows.find(r=>r.slice(0,3).join('_')===key)[8]=packed.length
    const bytes=split?packed:gzipSync(Buffer.from(data),{level:3})
    box[box.length-1]=bytes.length
    writes.set(path,bytes)
  }
  assert.equal(hits.size,scatter.size,folder+' scatter')
  writes.set(folder+'index.json',index)
  if (split) writes.set(folder+'cells/index.json',split)
}

check(web,rows,cells)
if (apply) {
  check(raw,json(raw+'index.json'))
  for(const [path,data] of writes) writeFileSync(path,Buffer.isBuffer(data)?data:JSON.stringify(data))
}
console.log('Main Mall planter 150 mm above pavement, soil 25 mm below rim,',writes.size,'files updated')
