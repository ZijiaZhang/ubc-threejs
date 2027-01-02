// A mown lawn, blade by blade (local trial, ?sod=0 brings the old tufts back).
// One tuft fills more than its own place in the grid, so that neighbours grow into
// each other: what a tuft has in common (its lean, height and colour) makes the
// clumps of a real lawn, and no bare ground shows between them.
import { mobile } from './device.js'
import { strong } from './power.js'
import { BufferAttribute, BufferGeometry } from 'three'

export const sod=new URLSearchParams(globalThis.location?.search ?? '').get('sod')!=='0'
// Phones have fewer and wider blades over a shorter distance (the second row of each layer in groundTurf.js); ?dense=0: the old tufts on the new ground.
export const dense=sod && new URLSearchParams(globalThis.location?.search ?? '').get('dense')!=='0'

// Metres. near: all blades stand up to here, then fewer and wider ones. power: how fast.
export const SOD={near:strong ? 2.6 : 2.1,power:1.35,width:strong ? .0036 : .0056}
export const share=d=>Math.min(1,(SOD.near/Math.max(d,.01))**SOD.power)

const part=v=>v-Math.floor(v)
function seeded(seed) {
  let s=seed>>>0
  return ()=>((s=Math.imul(s,1664525)+1013904223>>>0)/4294967296)
}

// blades: how many a tuft has. from, to: metres between which they end. spread: radius of the tuft.
// extras: clover leaves and flowers, shown where the lawn has them.
export function sodGeometry({blades,from,to,spread,fine=9,extras=0,seed=7}) {
  const random=seeded(seed*7919+blades), list=[]
  for (let i=0;i<blades;i++) {
    // The share of blades that still stand at a distance is the share() of it.
    const reach=from ? from*((to/from)**((i+.5)/blades)) : Math.min(to,SOD.near*((blades/(i+.5))**(1/SOD.power)))
    // Even over the disc in both directions (R2 series): chance alone leaves holes.
    const r=spread*Math.sqrt((((i*.7548776662)%1)+.08*random())/1.08), a=((i*.5698402909)%1)*6.2831853+.3*random()
    list.push({reach,x:r*Math.cos(a),z:r*Math.sin(a),turn:random(),tall:random(),lean:random(),hue:random(),fine:reach<fine})
  }
  const p=[],b=[],f=[],c=[],index=[],cuts=[]
  const point=(o,t,form,type)=>{p.push(o.x,t,o.z);b.push(o.turn,o.tall,o.lean,o.hue);f.push(...form);c.push(o.reach,type);return c.length/2-1}
  const grass=o=>{
    if (o.fine) {
      // Cut by the mower: the tip is blunt.
      const v=[[0,.8],[.55,1],[1,.42]].map(([t,w])=>[point(o,t,[-w,0,0],0),point(o,t,[w,0,0],0)])
      for (let k=0;k<2;k++) index.push(v[k][0],v[k][1],v[k+1][0],v[k+1][0],v[k][1],v[k+1][1])
    } else index.push(point(o,0,[-1,0,0],0),point(o,0,[1,0,0],0),point(o,1,[0,0,0],0))
  }
  // Three round leaflets of clover.
  const clover=o=>{
    for (let k=0;k<3;k++) {
      const w=o.angle+k*2.0944, at=(l,s,h)=>point(o,1,[Math.cos(w)*l-Math.sin(w)*s,h,Math.sin(w)*l+Math.cos(w)*s],1)
      const stem=at(0,0,0), left=at(o.size*.95,-o.size*.62,.0022), tip=at(o.size*1.55,0,.0004), right=at(o.size*.95,o.size*.62,.0022)
      index.push(stem,left,tip,stem,tip,right)
    }
  }
  // Flowers. The type carries the shade in its fraction (0 light, .4 dark, .45 the stem): the gaps between petals, the foot of a heart.
  // Each is built once per kind of tuft, leaning its own way; the shader turns and sizes it for every tuft (sod-gpu.js).
  const bloom=o=>{
    const way=o.hue*6.2832, slope=.10+.34*o.lean, cx=Math.cos(way)*slope, cz=Math.sin(way)*slope
    return (x,h,z,type,shade=0)=>point(o,1,[x+cx*h,h-x*cx-z*cz,z+cz*h],type+shade*.4)
  }
  // Blunt petals in one piece: two corners at the end of each, one between it and the next.
  const petals=(o,at,{n,size,gap,low,high,type,turn,wide=.30,dark=.8,mid=.25})=>{
    const middle=at(0,low,0,type,mid), ring=[]
    for (let k=0;k<n;k++) {
      // No two are quite as long or as high.
      const q=part(o.hue*13.7+k*.618), r=part(o.tall*29.3+k*.755), a=turn+(k+.28*(q-.5))*6.2832/n, l=size*(.86+.20*q), h=high+size*.20*(r-.5), half=3.1416/n
      ring.push(at(Math.cos(a-half*2*wide)*l,h,Math.sin(a-half*2*wide)*l,type,.20*r),at(Math.cos(a+half*2*wide)*l,h,Math.sin(a+half*2*wide)*l,type,.20*r),
        at(Math.cos(a+half)*size*gap,low+(high-low)*gap-size*.05,Math.sin(a+half)*size*gap,type,dark))
    }
    for (let k=0;k<3*n;k++) index.push(middle,ring[(k+1)%(3*n)],ring[k])
  }
  const mound=(at,n,rings,top,type)=>{
    let below=null
    for (const [r,h,light,dark] of rings) {
      const ring=Array.from({length:n},(_,k)=>at(Math.cos(k*6.2832/n)*r,h,Math.sin(k*6.2832/n)*r,type,k%2?dark:light))
      if (below) for (let k=0;k<n;k++) index.push(below[k],ring[k],ring[(k+1)%n],below[k],ring[(k+1)%n],below[(k+1)%n])
      below=ring
    }
    const tip=at(0,top,0,type,.05)
    for (let k=0;k<n;k++) index.push(tip,below[(k+1)%n],below[k])
  }
  const stem=(o,type)=>{
    for (const [x,z] of [[.0008,0],[0,.0008]]) {
      const v=[[0,-1],[0,1],[1,-1],[1,1]].map(([t,s])=>point(o,t,[s*x,0,s*z],type+.45))
      index.push(v[0],v[1],v[2],v[2],v[1],v[3])
    }
  }
  const near=strong ? 6 : 3
  // White rays round a yellow heart of a third of the width. Close by a second row of rays, a rounder heart and the stem.
  const daisy=o=>{
    const at=bloom(o), cup=.0010+.0022*o.lean, turn=o.turn*6
    petals(o,at,{n:13,size:.0112,gap:.50,low:.0006,high:cup,type:2,turn})
    mound(at,6,[[.0036,.0014,.5,.7]],.0030,3)
  }
  const daisyNear=o=>{
    const at=bloom(o), cup=.0010+.0022*o.lean, turn=o.turn*6
    petals(o,at,{n:13,size:.0116,gap:.55,low:-.0002,high:cup-.0010,type:2,turn:turn+.2417,dark:1,mid:.6})
    mound(at,10,[[.0039,.0010,.6,1],[.0031,.0028,.05,.45]],.0036,3)
    stem(o,2)
  }
  const dandelion=o=>{
    const at=bloom(o)
    petals(o,at,{n:15,size:.0165,gap:.66,low:.0020,high:.0030,type:4,turn:o.turn*6,wide:.24,dark:.9})
    petals(o,at,{n:10,size:.0105,gap:.62,low:.0058,high:.0060,type:4,turn:o.turn*6+.2,wide:.24,dark:.7,mid:.45})
  }
  const dandelionNear=o=>{
    petals(o,bloom(o),{n:14,size:.0140,gap:.66,low:.0040,high:.0047,type:4,turn:o.turn*6+.1,wide:.22,dark:.8})
    stem(o,4)
  }
  // The round head of clover: small florets, light and dark by turns.
  const head=o=>mound(bloom(o),8,[[.0062,-.0010,.7,1],[.0088,.0042,.1,.75],[.0058,.0096,.55,0]],.0118,5)
  const headNear=o=>stem(o,5)
  for (const o of list) o.make=grass
  for (let i=0;i<extras;i++) {
    const r=spread*Math.sqrt(random()), a=random()*6.2832
    list.push({reach:8,x:r*Math.cos(a),z:r*Math.sin(a),turn:random(),tall:random(),lean:random(),hue:random(),angle:random()*6.2832,size:.0068+.004*random(),make:clover})
  }
  for (let i=0;extras&&i<4;i++) {
    const r=spread*Math.sqrt(random()), a=random()*6.2832
    const o={reach:18,x:r*Math.cos(a),z:r*Math.sin(a),turn:random(),tall:.6+.4*random(),lean:random(),hue:random(),make:[daisy,daisy,dandelion,head][i]}
    list.push(o,{...o,reach:near,make:[daisyNear,daisyNear,dandelionNear,headNear][i]})
  }
  // Fallen leaves, a little curled, lying on the tips in all directions.
  const leaf=o=>{
    const s=o.size, l=(o.lean-.5)*.7, k=(o.tall-.8)*1.2
    const at=(u,v,h)=>point(o,1,[(Math.cos(o.angle)*u-Math.sin(o.angle)*v)*s,Math.max(0,.004+(u*l+v*k+h)*s),(Math.sin(o.angle)*u+Math.cos(o.angle)*v)*s],6)
    const v=[at(-1,0,.16),at(-.42,-.52,.10),at(-.30,.50,.12),at(-.05,0,-.02),at(.38,-.40,.12),at(.45,.38,.08),at(1,0,.24)]
    index.push(v[0],v[1],v[3],v[0],v[3],v[2],v[1],v[4],v[3],v[2],v[3],v[5],v[4],v[6],v[3],v[3],v[6],v[5])
  }
  for (let i=0;extras&&i<3;i++) {
    const r=spread*1.2*Math.sqrt(random()), a=random()*6.2832
    list.push({reach:22,x:r*Math.cos(a),z:r*Math.sin(a),turn:random(),tall:.6+.4*random(),lean:random(),hue:random(),angle:random()*6.2832,size:.021+.017*random(),make:leaf})
  }
  // In steps, from the blades that reach furthest to those near the feet. What is left of the last step has no size any more
  // but still costs the card its corners: with nine steps that was up to half of a patch in the distance.
  list.sort((a,b)=>b.reach-a.reach)
  const size=Math.ceil(list.length/(strong ? 64 : 9))
  for (let i=0;i<list.length;i+=size) {
    for (const o of list.slice(i,i+size)) o.make(o)
    cuts.push({radius:list[i].reach,count:index.length})
  }
  const g=new BufferGeometry(), count=c.length/2
  g.setAttribute('position',new BufferAttribute(new Float32Array(p),3))
  g.setAttribute('normal',new BufferAttribute(new Int8Array(count*4).map((_,i)=>i%4===1?127:0),4,true))
  g.setAttribute('blade',new BufferAttribute(new Uint8Array(b.map(v=>Math.round(v*255))),4,true))
  g.setAttribute('form',new BufferAttribute(new Float32Array(f),3))
  g.setAttribute('cut',new BufferAttribute(new Float32Array(c),2))
  g.setIndex(new BufferAttribute(count<65536 ? new Uint16Array(index) : new Uint32Array(index),1))
  return {geometry:g,cuts}
}
