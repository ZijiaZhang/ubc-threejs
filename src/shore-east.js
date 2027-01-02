// The coast east of the map. The surveyed ground ends on the line x = 2304 in
// the middle of the sand of Spanish Banks. From there the last corners of the
// ground, sea, sand and lawn, are carried on along the coast, with the bank and
// the plateau behind them, as far as the fog. One looks at it, nobody walks on
// it. The trees that stand on it come from tools/shore/woods/export.py, which
// knows the same lines (EAST).
import { spanOf } from './far-view.js'
import * as T from 'three'

export const EDGE=2304
// How far the coast has moved south after so many metres, and the columns.
const COAST=[[0,0],[11,2],[407,76],[762,300]]
const COLUMNS=[0,6,14,24,36,52,72,96,126,162,206,260,324,400,488,588,690,790]
// Behind the lawn: the road and the wooded bank. z, height, kind, forest floor.
const INLAND=[[-1139,4.4,9,60],[-1134.6,4.45,9,120],[-1134.6,4.45,15,0],[-1128.4,4.65,15,0],[-1128.4,4.65,9,235],[-1124,6.3,9,255],
  [-1118,10.3,9,255],[-1112,14.5,9,255],[-1103,22.2,9,255],[-1094,26.4,9,255],[-1060,32.9,9,255],[-1020,37.7,9,255],[-960,45.3,9,255],[-880,56.7,9,255]]
const smooth=(a,b,x)=>{const t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)}

export function eastShift(t,z) {
  let k=1
  while (k<COAST.length-1 && COAST[k][0]<t) k++
  const [a,p]=COAST[k-1], [b,q]=COAST[k], land=smooth(-1186,-1150,z)
  const wander=(3.2*Math.sin(t/41)+1.7*Math.sin(t/15.3+.6)-.96)*smooth(6,60,t)*smooth(-1330,-1262,z)
  // The road comes to the line at a steeper angle than the shore.
  return p+(q-p)*(t-a)/(b-a)+wander+7*land*(1-Math.exp(-t/30))
}

export function eastCoast(scene,material) {
  let mesh=null, light=null, sources=null
  // rows: {z,y,kind,detail,shore:[4],nx,nz,from:[piece,vertex]|null}
  function rim(pieces) {
    const rows=[]
    for (const piece of pieces) {
      const {xyz,finish,shore,ns,n}=piece
      for (let v=0;v<n;v++) {
        if (Math.abs(xyz[3*v]-EDGE)>.02) continue
        const z=xyz[3*v+2], kind=finish[2*v]
        // The sheet of the sea is flat: a point every eight metres will do.
        if (kind===19 && z<-1264 && Math.round(z)%8) continue
        rows.push({z,y:xyz[3*v+1],kind,detail:finish[2*v+1],shore:[...shore.subarray(4*v,4*v+4)],nx:ns[3*v],nz:ns[3*v+2],from:[piece,v]})
      }
    }
    rows.sort((a,b)=>a.z-b.z || (a.kind===19 ? -1 : 0)-(b.kind===19 ? -1 : 0))
    return rows.filter((r,k)=>r.z<-1141 && !(k && rows[k-1].z===r.z && rows[k-1].kind===r.kind))
  }
  function build(pieces,sky) {
    const rows=rim(pieces)
    if (rows.length<20) return
    // Out to the depth that the open sea beside it has.
    const first=rows[0]
    rows.unshift({...first,z:first.z-60,shore:[255,0,0,0],outer:true})
    for (const [z,y,kind,wood] of INLAND)
      rows.push({z,y,kind,detail:kind===15 ? 255 : 0,shore:[wood,0,0,wood>>1],nx:0,nz:z<-1128||z>-1090 ? -6 : -70,from:null,shade:wood>200 ? 90 : 200})
    const w=rows.length, n=w*COLUMNS.length
    const xyz=new Float32Array(3*n), normal=new Int8Array(3*n), finish=new Uint8Array(2*n), shore=new Uint8Array(4*n)
    COLUMNS.forEach((t,c)=>rows.forEach((r,k)=>{
      const v=c*w+k, sea=r.kind===19, hill=smooth(-1127,-1100,r.z), z=r.z+(t ? eastShift(t,r.z) : 0)
      const y=sea ? 0 : r.y+smooth(4,40,t)*(hill*(5*Math.sin(t/67)+2.4*Math.sin(t/23+k))+(1-hill)*smooth(1.2,2.4,r.y)*.10*Math.sin(t/9+k*.7))
      xyz.set([EDGE+t,y,z],3*v)
      normal.set([r.nx,Math.round(Math.sqrt(16129-r.nx**2-r.nz**2)),r.nz],3*v)
      finish.set([r.kind,r.detail],2*v)
      shore.set(r.shore,4*v)
    }))
    const index=[]
    for (let c=0;c<COLUMNS.length-1;c++) for (let k=0;k<w-1;k++) {
      if (rows[k].kind!==rows[k+1].kind || rows[k].z===rows[k+1].z) continue
      const a=c*w+k, b=a+1, d=a+w, e=d+1
      index.push(a,b,d,d,b,e)
    }
    const g=new T.BufferGeometry(), set=(key,array,size,normalised)=>g.setAttribute(key,new T.BufferAttribute(array,size,normalised))
    set('position',xyz,3); set('normal',normal,3,true); set('finish',finish,2); set('shore',shore,4,true)
    set('bakedLight',new Uint8Array(4*n),4,true); set('shade',new Uint8Array(4*n),4,true)
    g.setIndex(index)
    g.computeBoundingSphere()
    sources=rows
    mesh=new T.Mesh(g,material)
    mesh.name='Shore east of the map'
    mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    mesh.visible=false
    setSky(sky)
    scene.add(mesh)
  }
  function setSky(sky) {
    if (!sources) return
    const read=new Map(), last=sources.findLast(r=>r.from), w=sources.length
    for (const r of sources) if (r.from && !read.has(r.from[0])) read.set(r.from[0],r.from[0].sky(sky))
    const {bakedLight,shade}=mesh.geometry.attributes
    sources.forEach((r,k)=>{
      const [piece,v]=(r.from ?? last.from), l=read.get(piece)
      const baked=l.baked.subarray(4*v,4*v+4), dark=l.shade.subarray(4*v,4*v+4), wood=r.from ? 1 : r.shade/255
      for (let c=0;c<COLUMNS.length;c++) {
        const at=4*(c*w+k)
        for (let p=0;p<3;p++) bakedLight.array[at+p]=baked[p]
        bakedLight.array[at+3]=baked[3]*(r.from ? 1 : .55+.45*wood)
        shade.array.set(dark,at)
        if (!r.from) shade.array[at]=255*wood
      }
    })
    bakedLight.needsUpdate=shade.needsUpdate=true
  }
  const show=eye=>{ if (mesh) mesh.visible=!!eye && eye.x>EDGE-spanOf(eye.distant,790,585) && eye.z<-300 }
  return {build,setSky,show,get mesh() { return mesh }}
}
