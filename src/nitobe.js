// Nitobe Memorial Garden, local trial: trees by kind and measured size, moss, gravel, the pond with a true mirror
// and the stone things of the garden. WebGPU only.
import * as T from 'three/webgpu'
import {
  context, attribute, Fn, If, hash, uint, normalLocal, vertexIndex, cameraPosition, cameraViewMatrix, cameraWorldMatrix, faceDirection, float, interleavedGradientNoise, instanceIndex, int, ivec2, materialColor, mix, normalView, normalWorld, positionGeometry, positionView,
  positionViewDirection, positionWorld, referenceAttribute, reflector, screenCoordinate, select, smoothstep, texture, textureLoad, storage, textureSize, time, transformNormalToView, uv, varying, vec2, vec3, vec4,
 frameId, cameraProjectionMatrix } from 'three/tsl'
import { given, uniform } from './gpu-uniform.js'
import { diffuseColor, uniform as ownNumber, uniformTexture } from 'three/tsl'
import { GROW } from './tree-grow.js'
import { FIT } from './tree-fit.js'
// How much larger the cards of each form are, so that a crown covers as much as with all its leaves; measured, see tree-fit.js.
const fitOf=kind=>{const f=FIT[mobile?'phone':strong?'full':'light'];return f?.[kind]??f?.[kind.replace(/^f|_.$/g,'').replace('kanzan','umb')]??[1,1,1,1]}
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { LeafLight } from './gpu-plants.js'
import { crowns } from './season-fx.js'
import { bloomNear } from './bloom-near.js'
import { PetalLight } from './petal-light.js'
import { bloomReach, blossomAt, THROUGH, SMALL, dressed, fineRow, flowering, petalOf, tuftAt, lightOf, marked, painted, how, overLeaf, rowIs, seasons, turnedAt } from './season.js'
import { airLight } from './tree-air.js'
import { inParts } from './gpu-parts.js'
import { lean } from './lean.js'
import { cleared, inGarden, newTrees } from './nitobe-area.js'
import { laidTogetherAs, nearForms, sent } from './tree-near.js'
import { followTrees, pictureOfSize, streams, wantedBy } from './tree-pictures.js'
import { mobile } from './device.js'
import { lap } from './frame-notes.js'
import { walking } from './arrival.js'
import { squeezesNow, squeezedTexture, squeezeAll } from './squeeze.js'
import { onceUploaded } from './gpu-release.js'
import { strong, limits } from './power.js'
import { card, shootsTable, placeShoots, shootsPlaced, forget } from './shoot-table.js'
import { emptyRows, pool, pooled } from './wood-pool.js'
import { lowPlant } from './low-plants.js'
import { shadeOf } from './tree-shade.js'
import { air as breath, swayed, windAt } from './wind.js'

const base='./nitobe/'
const matrix=referenceAttribute('instanceMatrix','mat4'), p=positionGeometry
const root=matrix.element(3).xyz, trembles=cameraProjectionMatrix.element(2).xy.abs(),
  // While the picture is averaged over time the noise moves too, and the dots of a change of level melt (as in gpu-shore-woods.js).
  noise=interleavedGradientNoise(screenCoordinate.xy).add(select(trembles.x.add(trembles.y).greaterThan(0),float(frameId).mod(8).mul(.618034),0)).fract()
const pose=v=>matrix.mul(vec4(v,1)).xyz
const get=async(name,type,from=base)=>{
  const r=await fetch(from+name)
  if (!r.ok) throw Error(name+' '+r.status)
  return r[type]()
}
async function picture(name,color,clamp=false,flip=false,from=base) {
  const blob=await get(name,'blob',from), few_=listed&&streams&&(from.includes('nest')||!/^(moss|gravel|litter)/.test(name))
  let bits=few_?null:await createImageBitmap(blob,{premultiplyAlpha:'none',colorSpaceConversion:'none'})
  // Sixteen leaves of a kind at 2048 points take 21 MB, twice for each of fourteen kinds: half as large where memory is shared.
  // On a phone the single leaves of the trees at hand need 128 points each and no more.
  const most=mobile&&/^math/.test(name)&&!/-card/.test(name)?512:strong?4096:1024
  if (bits && listed && bits.width>most && bits.width===bits.height) { const small=await createImageBitmap(bits,{premultiplyAlpha:'none',colorSpaceConversion:'none',resizeWidth:most,resizeHeight:most,resizeQuality:'high'});bits.close();bits=small }
  const t=few_?await pictureOfSize(name,blob,most,color):new T.Texture(bits)
  t.userData.file=name
  t.flipY=flip
  t.colorSpace=color?T.SRGBColorSpace:T.NoColorSpace
  t.wrapS=t.wrapT=clamp?T.ClampToEdgeWrapping:T.RepeatWrapping
  t.anisotropy=8
  t.generateMipmaps=!t.isCompressedTexture
  t.minFilter=T.LinearMipmapLinearFilter
  t.magFilter=T.LinearFilter
  t.needsUpdate=true
  return t
}
// Linear reflectance of a leaf, against the light tones the pictures were drawn in.
const dye={mathnorway:[.62,.60,.62],mathlinden:[.66,.66,.64],mathjmap:[.72,.68,.62],mathvine:[.72,.68,.62],mathdog:[.62,.62,.62],mathbirch:[.70,.68,.60],mathash:[.62,.62,.58],mathmag:[.58,.58,.56],mathyoung:[.62,.62,.58],mathheart:[0.66, 0.66, 0.64],mathcherry:[0.68, 0.66, 0.64],mathelm:[0.8, 0.78, 0.68],mathplane:[0.66, 0.64, 0.6],mathmaple:[0.62, 0.6, 0.62],mathpin:[0.56, 0.56, 0.54],tuftcedar:[.62,.62,.62],tuftseq:[.56,.64,.66],maple:[.44,.47,.52],cherry:[.50,.50,.55],cedar:[.52,.49,.42],hemlock:[.55,.54,.43],fir:[.61,.55,.41],pine:[.64,.56,.42],azalea:[.56,.54,.56],rhodo:[.52,.54,.60],fern:[.36,.40,.40],iris:[.55,.55,.62],
  pinoak:[.40,.42,.42],robur:[.42,.44,.44],redmaple:[.43,.42,.50],plane:[.42,.44,.42],katsura:[.40,.42,.42],elm:[.46,.48,.46],evergreen:[.42,.44,.46],sequoia:[.46,.46,.50],epicoak:[.62,.88,.58],mathoak:[0.86,0.78,0.65],mathoakf:[0.66,0.68,0.58],epicheart:[.62,.92,.66],epicmaple:[.60,.86,.60],epicplane:[.68,.90,.55]}
// The twigs on cards have the shade between their sprays in the picture already.
const cardDye={cedar:[.47,.44,.44],hemlock:[.61,.57,.54],fir:[.66,.57,.51],pine:[.67,.59,.48],sequoia:[.46,.50,.59]}
// Brightness of the cards where they take over from single leaves at 20 m, measured on both sides (computers).
import { preferences } from './display.js'
import { rough as isRough, sparing, startLook } from './tier.js'
import { resolved } from './choices.js'
const meets={mathcherry:1.22,mathjmap:1.20,mathvine:1.18,mathdog:1.12,mathyoung:1.15,mathmag:1.10,evergreen:1.16,mathoakf:1.08,mathelm:.92}
// How much skylight a crown scatters inside, and how much sun a leaf lets through.
const lit={mathnorway:[1.35,.7],mathlinden:[1.6,.85],mathjmap:[1.5,.95],mathvine:[1.5,.95],mathdog:[1.4,.75],mathbirch:[1.5,.9],mathash:[1.4,.8],mathmag:[1.25,.6],pine:[1.35,.6],mathyoung:[1.25,.6],mathheart:[1.6,.85],mathcherry:[1.4, 0.8],mathelm:[1.45, 0.85],mathplane:[1.35, 0.75],mathmaple:[1.35, 0.7],mathpin:[1.2, 0.55],tuftcedar:[1.3,.6],tuftseq:[1.3,.6],maple:[1.75,1.25],cherry:[1.6,1.0],rhodo:[1.4,.7],azalea:[1.35,.6],fern:[1.3,.9],iris:[1.3,.9],pinoak:[1.6,1.0],robur:[1.55,.9],epicoak:[1.4,.75],mathoak:[1.4,.75],mathoakf:[1.30,.70],epicheart:[1.45,.9],epicmaple:[1.45,.85],epicplane:[1.45,.85],redmaple:[1.6,1.0],plane:[1.6,1.0],katsura:[1.6,1.1],elm:[1.6,.95],evergreen:[1.35,.5]}
// Lists have a fifth form for what stands beyond 260 m, where no tree throws a shadow any more: a quarter of the cards.
const address=new URLSearchParams(location.search), listed=newTrees
const only=new URLSearchParams(location.search).get('only')
// ?game=1: the oaks the way games draw them, whole branches on about 1,650 cards (trial)
// ?pads=1: the oaks with their leaves in pads (trial)
const padWay=address.has('pads')?/^foak/:/^$/
// Without ?game= a phone takes the form 2 and a computer the form 3; ?game=0 is the form before the cards.
const form=address.get('game')??(listed?resolved(startLook()??preferences(address),'leaves')==='single'?'3':'2':null), gameWay=form==='1'?/^foak/:/^$/
// ?game=2: every broadleaf on cards laid over its pads, 10,000 triangles for a large tree and 3,000 for a small one, fewer with the distance (phones).
// ?game=3: the same from 20 m on, single leaves before that (computers).
const few=/^[23]$/.test(form), nearLeaves=form==='3', OAK=/^foak/, cardOf={tuftseq:'sequoia',tuftcedar:'cedar'}
// ?near=14: up to where a tree has single leaves; beyond it cards with whole twigs.
const near=+(new URLSearchParams(location.search).get('near')||26), farMix=address.has('mix')?address.get('mix').split(',').map(Number):mobile?[0,+(address.get('near')||14),30,62,140,260,900]:strong?[0,+(address.get('near')||110),150,190,240,900]:[0,+(address.get('near')||22),55,110,190,900]
// Low on a phone: a sixth form from 400 m on, where a tree is a dozen points high and most of the trees in view stand.
const sixth=listed&&sparing(startLook())&&address.get('sixth')!=='0'
// Low on a phone, see rough() in tier.js: no single twigs of the finest form, coarser forms sooner.
const rough=sixth&&!nearLeaves&&isRough(), sharing=listed&&mobile&&address.get('gardentrees')!=='0'
const far=listed?sixth?rough?[0,near,62,120,180,300,900]:[0,near,62,140,260,400,900]:[0,near,62,140,260,900]:[0,26,62,140,900], soft=listed?[0,3,7,12,16,20,24]:[0,3,7,12,20]
const low=[0,9,24,150,150], lowSoft=[0,1.5,3,12,12]

// Metres to both sides of a change over which one form melts into the next.
// Phones: conifers near the eye keep small sprays too; a card with a whole branch reads as a maple leaf there (user, 2026-12-30).
const sprayed=address.has('needled')?+address.get('needled'):2
const softMix=mobile?[0,3,4,7,12,16,20]:strong?[0,14,18,20,40,20]:[0,4,6,12,40,20]
// sooner: metres by which a tree in a crowd changes earlier, see crowded().
// end: metres at which a tree of the woods becomes a picture, on the same dots as the picture (gpu-shore-woods.js).
// The limits are metres, so whoever stopped between them saw the leaves as a net of dots for good; in the woods, where trees change
// 96 m sooner on a strong card, that was every tree from the stem to 28 m (user, 2026-12-31). Now a change is as wide as the way of
// MELTS seconds, at most as the limits say: as before in a fast flight, 4 m at a walk, and nothing once one stands. ?settle=0: as before.
const MELTS=3, settles=address.get('settle')!=='0', pace={half:uniform(settles?0:1e4),rate:0,at:0,from:new T.Vector3(),least:.004}
if (address.has('inspect')) globalThis.treePace=pace      // for the measuring scripts: least=1e4 is the former band
// True once when everything has come to rest: the shadows are drawn with the same forms then.
function paced({position}) {
  const now=performance.now(), dt=(now-pace.at)/1000
  if (!settles || dt<.004) return false
  const way=position.distanceTo(pace.from), was=pace.rate
  // A jump to another place is no walk.
  pace.rate=dt>.5||way>40?0:was+(way/dt-was)*Math.min(1,dt*3.5)
  if (pace.rate<.03) pace.rate=0
  pace.at=now
  pace.from.copy(position)
  pace.half.value=Math.max(pace.least,pace.rate*MELTS/2)
  return was>0&&!pace.rate
}
const turning=(a,b,d)=>{const mid=a.add(b).mul(.5), half=b.sub(a).mul(.5).min(pace.half);return smoothstep(mid.sub(half),mid.add(half),d)}
function fading(m,limits,eye,at=root,sooner=0,end=null) {
  const real=eye.xz.sub(at.xz).length(), d=real.add(sooner), out=turning(limits.z,limits.w,d)
  const f=varying(vec2(turning(limits.x,limits.y,d),end?out.max(smoothstep(end.mul(.975),end.mul(1.025),real)):out))
  m.maskNode=noise.lessThan(f.x).and(noise.greaterThanEqual(f.y))
}
// A tree that is a list: ten shoots are kept once, and for every shoot of the tree only which one, where, how
// turned and how bright (48 bytes). The graphics card lays them out, so no leaf is stored in place.
// Every tree has numbers of its own, kept in one small table (six texels a tree). The model gives the kinds of
// branches; which way each main limb points, how long and how steep it is, whether it is there at all, the clear
// stem, the lean, the two widths, the lopsided crown and the density come from the tree. Near leaves, limbs and the
// models for the distance all go through here, so a tree keeps its shape at every distance.
// The seventh, for trees of the woods: open sky low, half way up and at the top, and where the tree ends (see fading).
const OWN=pooled?7:6
// How much of the sky a tree sees at this height.
const skyAt=(s,y,H)=>{const t=y.sub(s[0].y).div(s[0].w.mul(H));return mix(mix(s[6].x,s[6].y,t.sub(.3).div(.32).saturate()),s[6].z,t.sub(.62).div(.3).saturate())}
const fetchOwn=(stand,k)=>Array.from({length:OWN},(_,j)=>textureLoad(stand,ivec2(int(j),k)).toVar())
const BESIDE=64, fetchTree=(trees,k)=>Array.from({length:OWN},(_,j)=>textureLoad(trees,ivec2(k.bitAnd(int(BESIDE-1)).mul(OWN).add(j),k.div(BESIDE))).toVar())
// A sine of a large number has other last digits on every card, so the same tree stood otherwise on a phone, on a computer and in
// the baked light. Whole numbers are alike everywhere (chance() below and bakefull/trees.mjs do the same).
const chanceOf=seed=>uint(seed.mul(65536).floor()).mul(uint(2654435761))
const falls=(seed,which)=>hash(chanceOf(seed).bitXor(uint(0x5bd1e995)).add(uint(which)))      // against the density: is this shoot there?
const chance=(seed,g,n)=>{const state=(Math.imul((Math.imul(Math.floor(Math.fround(seed)*65536),2654435761)+Math.imul(g,73)+n)>>>0,747796405)+2891336453)>>>0, word=Math.imul(((state>>>((state>>>28)+4))^state)>>>0,277803737)>>>0;return (((word>>>22)^word)>>>0)/4294967296}
function ownShape(s,g,H,R,feet,row=0) {
  const seed=s[2].y, key=chanceOf(seed).add(uint(g).mul(uint(73))).toVar(), loose=s[4].w, on=g.greaterThan(.5)
  const rnd=n=>hash(key.add(uint(n)))
  const phi=select(on,rnd(1).sub(.5).mul(loose).mul(1.9),0).toVar(), c=phi.cos().toVar(), n=phi.sin().toVar()
  const long=select(on,rnd(2).sub(.5).mul(loose).mul(.62).add(1),1).toVar(), lift=select(on,rnd(3).sub(.5).mul(loose).mul(.5),0).toVar()
  // Low limbs are cut off or die, as on real trees: every limb that leaves the stem below the clear height goes.
  const gone=on.and(rnd(4).lessThan(loose.mul(.10)).or(textureLoad(feet,ivec2(int(g),row)).x.lessThan(s[5].y))).toVar()
  const turned=v=>{const x=v.x.mul(c).add(v.z.mul(n)), z=v.z.mul(c).sub(v.x.mul(n));return [s[1].x.mul(x).add(s[1].y.mul(z)),s[1].x.mul(z).sub(s[1].y.mul(x))]}
  const at=v=>{
    const [x,z]=turned(v), r=v.xz.length().toVar(), t=v.y.div(H), hh=s[0].w.mul(H)
    const wide=t.sub(.5).mul(s[4].z).mul(1.1).mul(smoothstep(0,.3,r.div(R))).add(1).mul(long)
    const y1=v.y.add(r.mul(lift)), t1=y1.div(H), y=select(y1.greaterThan(0),y1.add(y1.mul(t1.oneMinus()).mul(s[2].w)),y1).mul(s[0].w).toVar()
    const f=y.max(0).div(hh).pow(1.4).mul(hh), edge=r.div(R).min(1.2), sway=y.max(0).mul(.25).min(1).mul(hh).mul(.002)
    return vec3(x.mul(wide).mul(s[3].z).add(s[3].x.mul(f)).add(s[4].x.mul(edge)).add(y.mul(.9).add(seed.mul(40)).sin().mul(sway)),y,
      z.mul(wide).mul(s[3].w).add(s[3].y.mul(f)).add(s[4].y.mul(edge)).add(y.mul(.8).add(seed.mul(71)).sin().mul(sway))).add(s[0].xyz)
  }
  const way=v=>{const [x,z]=turned(v);return vec3(x,v.y.mul(s[0].w),z)}
  // Leaves keep their form however tall or wide the tree is: turned with the limb, one size in all directions.
  const rigid=v=>{const [x,z]=turned(v), a=s[1].xy.length(), m=a.mul(a).mul(s[0].w).pow(1/3);return vec3(x.div(a).mul(m),v.y.mul(m),z.div(a).mul(m))}
  return {at,way,gone,rnd,rigid}
}
// Numbers for a tree that was only placed and measured: small differences drawn from where it stands.
function ownNumbers([kind,x,y,z,h,w,turn,r,g,b,...more],s,small) {
  const rnd=n=>Math.abs(Math.sin(x*12.9898+z*78.233+n*41.7)*43758.5453)%1, d=(n,v)=>(rnd(n)-.5)*2*v
  const con=/^(thuja|dfir|tsuga|spruce|pinus|sawara|deodar|column|sequoia|q?calocedrus|cedar|fir|hemlock|omorika)/.test(kind), ex=small?1:1+d(5,.08)
  const [seed,dens,rise,lx,lz,wx,wz,ox,oz,shape,loose,cut=0]=more.length?more:[rnd(1),1,small?0:d(2,.15),small?0:d(3,.022),small?0:d(4,.022),ex,1/ex,small?0:d(6,.03*w),small?0:d(7,.03*w),small||con?0:d(8,.2),small?0:con?.3:.5]
  const a=w/s.width
  return [x,y,z,h/s.height,a*Math.cos(turn),a*Math.sin(turn),marked(r,kind,x,z),g,b,seed,dens,rise,lx,lz,wx,wz,ox,oz,shape,loose,Math.min(1.5,Math.max(.7,a**-.35)),cut,0,0,...(pooled?[1,1,1,1e5]:[])]
}
const spin=(q,v)=>v.add(q.xyz.cross(q.xyz.cross(v).add(v.mul(q.w))).mul(2))
const numbers=(data,w,h)=>{const t=new T.DataTexture(data,w,h,T.RGBAFormat,T.FloatType);t.needsUpdate=true;return t}
// A shoot some way off needs fewer leaves: up to FULL metres all of them, then a share that falls with the distance, and what is left
// grows about its foot so that together they cover the same (after Cook and others 2007, and Preserve Area of Unreal's Nanite foliage).
// Every leaf has its place in that order, and shrinks away and comes back slowly while one walks. Shadows make do with a fixed share.
const FULL=+(address.get('full')||(mobile?5:8)), LEAST=+(address.get('least')||(nearLeaves?.15:.25)), DARK=+(address.get('dark')||.35), BAND=.14, SIDE=mobile?6:9
const shareAt=gap=>Math.min(1,Math.max(LEAST,FULL/Math.max(gap,.01)))
async function shootsOf(name,from) {
  const b=await get(name+'.shoots','arrayBuffer',from), [quads,rows]=new Uint32Array(b,0,2)
  const g=new T.BufferGeometry(), at=new Float32Array(quads*12), index=new Uint16Array(quads*6)
  for (let q=0;q<quads;q++) { for (let c=0;c<4;c++) at.set([q,c,0],(q*4+c)*3);index.set([0,1,2,1,3,2].map(c=>q*4+c),q*6) }
  g.setAttribute('position',new T.BufferAttribute(at,3))
  g.setIndex(new T.BufferAttribute(index,1))
  // In the table: the main twigs, the leaves well mixed, the side twigs. A sixth place holds the foot of the leaf and its turn in the order.
  const old=new Float32Array(b,8), table=new Float32Array(quads*rows*24), leaves=[], mains=[], orders=[], kindOf=(r,q)=>old[(r*quads+q)*20+19]
  for (let r=0;r<rows;r++) {
    const all=Array.from({length:quads},(_,q)=>q), leaf=all.filter(q=>kindOf(r,q)>.5), main=all.filter(q=>kindOf(r,q)===-1), side=all.filter(q=>kindOf(r,q)<-1.5)
    const turn=new Map(leaf.map((q,i)=>[q,(i*.6180339887+.31)%1])), order=[...main,...leaf.sort((a,b)=>turn.get(a)-turn.get(b)),...side]
    leaves.push(leaf.length);mains.push(main.length);orders.push(order)
    order.forEach((q,i)=>{
      const o=(r*quads+q)*20, t=(r*quads+i)*24
      for (let k=0;k<20;k++) table[t+k]=old[o+k]
      for (let k=0;k<3;k++) table[t+20+k]=(old[o+8+k]+old[o+12+k])/2
      table[t+23]=(i-main.length+.5)/leaf.length
    })
  }
  // Strong computers: flowers with real shape near the eye.
  const near=rows===30&&strong?await Promise.all([['pale','mathyoshino'],['pink','mathkanzan']].map(async([which,name],i)=>({which,name,bits:await get(name+'.blooms','arrayBuffer',from),sheet:await picture(name+'-near.webp',true,true,false,from),orders:orders.slice(10*i+10,10*i+20)}))):null
  const upTo=share=>share>=1?quads:Math.max(...leaves.map((l,r)=>mains[r]+Math.ceil(l*Math.min(1,share*(1+BAND)))))
  return {table:numbers(table,quads*6,rows),geometry:g,quads,upTo,bloom:rows===30,near}
}
// The shoots of a tree in clusters of neighbours, each drawn by itself: what is out of view is left out, and each has as many leaves as its distance asks for.
const CLUSTER=360
function clustered(list,n) {
  const o=[...Array(n).keys()], out=[], limb=i=>Math.floor(list[12*i+3]/20)
  const split=(ids)=>{
    if (ids.length<=CLUSTER) return void out.push(ids)
    const lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9]
    for (const i of ids) for (let k=0;k<3;k++) {const v=list[12*i+k];lo[k]=Math.min(lo[k],v);hi[k]=Math.max(hi[k],v)}
    const k=[0,1,2].reduce((a,b)=>hi[b]-lo[b]>hi[a]-lo[a]?b:a)
    ids.sort((a,b)=>list[12*a+k]-list[12*b+k])
    split(ids.slice(0,ids.length>>1));split(ids.slice(ids.length>>1))
  }
  split(o)
  const next=new Float32Array(list.length), groups=[]
  let at=0
  for (const ids of out) {groups.push([at,ids.length]);for (const i of ids) next.set(list.subarray(12*i,12*i+12),12*at++)}
  return {data:next,groups}
}
// The same as ownShape(): where a point of the model stands for one tree.
function standsAt(row,feet,H,R) {
  const [X,Y,Z,hs,ca,sa,,,,seed,,rise,lx,lz,wx,wz,ox,oz,shape,loose]=row, smooth=t=>(t=Math.min(1,Math.max(0,t)),t*t*(3-2*t)), limbs=new Map()
  return (vx,vy,vz,g,out)=>{
    let l=limbs.get(g)
    if (!l) {const rnd=n=>chance(seed,g,n), phi=g>.5?(rnd(1)-.5)*loose*1.9:0;limbs.set(g,l=[Math.cos(phi),Math.sin(phi),g>.5?(rnd(2)-.5)*loose*.62+1:1,g>.5?(rnd(3)-.5)*loose*.5:0])}
    const [c,n,long,lift]=l, x0=vx*c+vz*n, z0=vz*c-vx*n, x=ca*x0+sa*z0, z=ca*z0-sa*x0, r=Math.hypot(vx,vz), t=vy/H, hh=hs*H
    const wide=((t-.5)*shape*1.1*smooth(r/R/.3)+1)*long, y1=vy+r*lift, y=(y1>0?y1+y1*(1-y1/H)*rise:y1)*hs, f=(Math.max(0,y)/hh)**1.4*hh, edge=Math.min(1.2,r/R)
    out[0]=x*wide*wx+lx*f+ox*edge+X;out[1]=y+Y;out[2]=z*wide*wz+lz*f+oz*edge+Z
  }
}
function spheresOf(row,{data,groups},H,R) {
  const at=standsAt(row,null,H,R), q=[0,0,0]
  return groups.map(([from,n])=>{
    const box=new T.Box3().makeEmpty(), v=new T.Vector3()
    for (let i=from;i<from+n;i++) {at(data[12*i],data[12*i+1],data[12*i+2],Math.floor(data[12*i+3]/20),q);box.expandByPoint(v.set(...q))}
    const s=box.getBoundingSphere(new T.Sphere());s.radius+=.6
    return s
  })
}
async function listOf(name,from,plants,ready) {
  if (ready&&inParts()) {const own=clustered(ready.data,ready.n);return {n:ready.n,own,list:numbers(own.data,3072,ready.rows),stand:numbers(new Float32Array(4*OWN*plants),OWN,plants)}}
  if (ready) return {n:ready.n,list:numbers(ready.data,3072,ready.rows),stand:numbers(new Float32Array(4*OWN*plants),OWN,plants)}
  const b=await get(name+'.twigs','arrayBuffer',from), [n,rows]=new Uint32Array(b,0,2)
  return {n,list:numbers(new Float32Array(b,8),3072,rows),stand:numbers(new Float32Array(4*OWN*plants),OWN,plants)}
}
// The limbs are numbers too: rings along the middle line of every branch. Thick ones become tubes, thin ones
// a ribbon that turns to the eye (in the shadow pass: to the sun).
// The low plants of the garden: fern, iris and mondo grass are grown in low-plants.js, and the sheets of the shrubs have true leaves.
const LOWLY=listed&&address.get('lowplants')!=='0', newLeaves=LOWLY?{fern:'fern-leaves',iris:'iris-leaves',rhodo:'rhodo-leaves',azalea:'azalea-leaves'}:{}
if (LOWLY) Object.assign(dye,{fern:[.48,.46,.58],iris:[.66,.63,.80],rhodo:[.69,.66,.88],azalea:[.72,.73,.88]}), Object.assign(lit,{fern:[1.3,.7],iris:[1.3,.75]})
// Several of them in one geometry, the finest first: `kinds` says where the corners of each begin and how many it has.
function tube(...forms) {
  const g=new T.BufferGeometry(), at=[], index=[], kinds=[]
  for (const [around,along] of forms) {
    const w=around+1, base=at.length/3, from=index.length
    for (let j=0;j<=along;j++) for (let i=0;i<=around;i++) at.push(i/around,j/along,0)
    for (let j=0;j<along;j++) for (let i=0;i<around;i++) { const a=base+j*w+i;index.push(a,a+1,a+w,a+1,a+w+1,a+w) }
    kinds.push([from,index.length-from])
  }
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(at),3))
  g.setIndex(index)
  g.setDrawRange(0,kinds[0][1])
  g.userData.kinds=kinds
  return g
}
const limbShapes=[tube([16,1],[8,1],[6,1]),tube([1,2],[1,1])]
// For computers that share their memory with the picture: the branches in order, the stem first, then from thick to thin, so that the first so
// many can be drawn; and the limbs once more with every second ring, for some way off (bends of a centimetre go, there less than a pixel).
function ordered({thick,thin,data:v}) {
  const chains=[[],[]], sets=[], out=[]
  let from=0
  for (let i=0;i<thick+thin;i++) if (v[12*i+11]===1||i===thick-1||i===thick+thin-1) {chains[i<thick?0:1].push({from,to:i,stem:v[12*from+11]===2,r:v[12*from+9]});from=i+1}
  for (const [k,all] of chains.entries()) {
    all.sort((a,b)=>b.stem-a.stem||b.r-a.r)
    const start=out.length
    for (const every of k?[1]:[1,2]) {
      const set=[]
      for (const c of all) {
        const last=set.at(-1), class_=c.stem?9:c.r>.1?c.r:c.r>.05?.1:c.r>.01?.05:.01
        if (last?.r!==class_) set.push({r:class_,stem:c.stem,at:out.length-start,n:0})
        for (let i=c.from;i<=c.to;i++) if ((i-c.from)%every===0||i===c.to) {out.push(i);set.at(-1).n++}
      }
      sets.push(set)
    }
    if (!k) thick=out.length
  }
  const rows=Math.ceil(out.length/1024), data=new Float32Array(rows*1024*12)
  out.forEach((i,j)=>data.set(v.subarray(12*i,12*i+12),12*j))
  return {thick,thin:out.length-thick,data,rows,sets}
}
// How high every main limb leaves the stem, as a share of the height: its point nearest to the middle.
function footing(n,point) {
  const near=new Float32Array(128).fill(Infinity), foot=new Float32Array(4*128).fill(1e3)
  for (let i=0;i<n;i++) { const [x,y,z,g]=point(i), d=x*x+z*z;if (g<128&&d<near[g]) {near[g]=d;foot[4*g]=y} }
  return {foot,over(H){const t=foot.map(v=>v/H);t[0]=1e3;return numbers(t,128,1)}}
}
const none=numbers(new Float32Array(4*128).fill(1e3),128,1)
async function limbsOf(name,from,ready) {
  const b=!ready&&await get(name+'.limbs','arrayBuffer',from), [thick,thin,rows]=ready?[ready.thick,ready.thin,ready.rows]:new Uint32Array(b,0,3)
  const v=ready?ready.data:new Float32Array(b,16), feet=footing((thick+thin),i=>[v[12*i],v[12*i+1],v[12*i+2],Math.floor(v[12*i+10]/10)])
  if (ready&&!strong&&nearLeaves&&inParts()&&address.get('branches')!=='0') {const o=ordered(ready);return {...o,data:null,table:numbers(o.data,3072,o.rows),feet}}
  return {thick,thin,table:numbers(v,3072,rows),feet}
}
function limbMaterial({thick,thin,table,feet,numbers:given,blossom},trunk,stand,round,bark,relief,limits,eye,H_,R_) {
  // As uniforms and not written into the shader, or every one of sixty kinds has shaders of its own (two minutes of loading on a phone).
  const n=ownNumber(round?thick:thin,'int'), begins=ownNumber(round?0:thick,'int'), H=ownNumber(H_), R=ownNumber(R_), stem=ownNumber(Math.min(.11,trunk*.6)), i=int(instanceIndex), k=i.div(n).toVar(), at=i.sub(k.mul(n)).add(begins).toVar(), look=(m,x,y)=>textureLoad(m,ivec2(x,y))
  const ring=j=>[0,1,2].map(c=>look(table,j.bitAnd(int(1023)).mul(3).add(c),j.shiftRight(int(10))).toVar())
  const [a,qa,ea]=ring(at), [b,qb,eb]=ring(at.add(1)), t=p.y, last=ea.w.greaterThan(.5).and(ea.w.lessThan(1.5))
  const s_=fetchOwn(stand,k), s0=s_[0], s1=s_[1], group=ea.z.div(10).floor().toVar(), own=ownShape(s_,group,H,R,feet), place=own.way
  const q=mix(qa,qb,t).normalize().toVar(), long=b.xyz.sub(a.xyz).length(), da=spin(qa,vec3(0,0,1)).mul(long), db=spin(qb,vec3(0,0,1)).mul(long), t2=t.mul(t), t3=t2.mul(t)
  const mid=a.xyz.mul(t3.mul(2).sub(t2.mul(3)).add(1)).add(da.mul(t3.sub(t2.mul(2)).add(t))).add(b.xyz.mul(t2.mul(3).sub(t3.mul(2)))).add(db.mul(t3.sub(t2))).toVar()
  const r=select(last.or(own.gone),0,mix(a.w,b.w,t)).toVar(), s=mix(ea.x,eb.x,t), big=ea.y, ph=ea.z.sub(group.mul(10)), axis=place(spin(q,vec3(0,0,1))).normalize()
  const m=new T.MeshStandardNodeMaterial({roughness:.93,metalness:0,side:round?T.FrontSide:T.DoubleSide})
  fading(m,limits,eye,s0.xyz,s_[5].w)
  const turns=big.mul(2*Math.PI/.62).round().max(1)
  let st,normal,across
  if (round) {
    const w=p.x.mul(2*Math.PI), lump=w.mul(2).add(s.mul(1.9).div(big.mul(4).max(.25))).add(ph).sin().mul(.055).add(w.mul(3).sub(s.mul(2.7)).add(ph.mul(1.7)).sin().mul(.04)).add(w.add(s.mul(5.1)).add(ph.mul(2.3)).sin().mul(.035)).mul(big.div(.05).min(1)).add(1)
    const flare=select(ea.w.greaterThan(1.5),mid.y.max(0).div(-.42).exp().mul(w.mul(5).add(ph.mul(3.1)).sin().mul(.26).add(w.mul(3).add(ph.mul(.7)).sin().mul(.14)).add(.42)),0).add(1)
    const out=spin(q,vec3(w.cos(),w.sin(),0))
    const resting=select(own.gone,s0.xyz,own.at(mid.add(out.mul(r).mul(lump).mul(flare)))).toVar()
    m.positionNode=swayed(resting,s0.xyz)
    m.castShadowPositionNode=resting
    normal=place(out).normalize();across=place(spin(q,vec3(w.sin().negate(),w.cos(),0))).normalize();st=vec2(p.x.mul(turns),s.div(1.24))
  } else {
    const c=select(own.gone,s0.xyz,own.at(mid)).toVar(), wide=r.mul(s1.xy.length()), x=p.x.mul(2).sub(1), to=eye.sub(c).normalize(), side=axis.cross(to).normalize()
    m.positionNode=swayed(c,s0.xyz).add(side.mul(wide).mul(x))
    const sun=cameraWorldMatrix.element(2).xyz.normalize()
    m.castShadowPositionNode=c.add(axis.cross(sun).normalize().mul(wide).mul(x)).sub(sun.mul(wide))
    normal=side.mul(x).mul(1.2).add(to).normalize();across=side;st=vec2(p.x.mul(.5).mul(turns),s.div(1.24))
  }
  const at2=varying(st), see=v=>varying(cameraViewMatrix.mul(vec4(v,0)).xyz), up=varying(normal.y), foot=varying(smoothstep(0,1.6,mid.y)), dim=varying(big.div(stem).min(1).mul(.7).add(.3).mul(.62))
  const moss=smoothstep(.15,.75,up.add(texture(bark,at2.mul(.37)).g.sub(.12).mul(2.4)).add(foot.oneMinus().mul(.55)).sub(.12))
  m.colorNode=vec4(mix(texture(bark,at2).rgb,vec3(.062,.078,.016).mul(texture(bark,at2.mul(3.1)).g.mul(5).add(.5)),moss.mul(.62)).mul(mix(.45,1,foot)).mul(dim),1)
  const pale=blossom?varying(blossomAt(vec3(s1.zw,s_[2].x),s0.xyz)):null
  if (pale) {
    const slim=varying(smoothstep(.004,.055,big).oneMinus()), skin=vec3(.205,.148,.120).mul(texture(bark,at2.mul(vec2(1,2.2))).g.mul(6).add(.66).min(1.5))
    m.colorNode=vec4(mix(m.colorNode.rgb.mul(pale.mul(1.1).add(1)),skin,slim.mul(pale)),1)
  }
  const bump=texture(relief,at2).xy.mul(2).sub(1).mul(1.1), nv=see(normal).normalize()
  m.normalNode=nv.add(see(across).normalize().mul(bump.x)).add(see(axis).normalize().mul(bump.y)).normalize()
  m.aoNode=varying(pooled?mix(.35,.62,smoothstep(0,12,mid.y)).mul(skyAt(s_,own.at(mid).y,H)):mix(.35,.62,smoothstep(0,12,mid.y)))
  if (pale) m.aoNode=m.aoNode.mul(pale.mul(.9).add(1))
  m.userData.plainShadow=false
  m.userData.ownSway=true
  if (given) given.push({n,begins,H,R,stem,round})
  return m
}
function laidOut({table,bloom},{n:n_,list,stand},H_,R_,feet) {
  const n=ownNumber(n_,'int'), H=ownNumber(H_), R=ownNumber(R_)
  const i=int(instanceIndex), k=i.div(n).toVar(), t=i.sub(k.mul(n)).toVar(), q=int(p.x).mul(6), look=(m,x,y)=>textureLoad(m,ivec2(x,y))
  const x=t.bitAnd(int(1023)).mul(3), y=t.shiftRight(int(10))
  const a=look(list,x,y).toVar(), turn=look(list,x.add(1),y).toVar(), o=look(list,x.add(2),y).toVar()
  const s_=fetchOwn(stand,k), [s0,s1,s2]=s_, group=a.w.div(20).floor().toVar(), rest=a.w.sub(group.mul(20)), kind=int(rest.mul(.5).floor()), size=rest.sub(float(kind).mul(2)).mul(s_[5].x)
  const shape=ownShape(s_,group,H,R,feet), away=shape.gone.or(falls(s2.y,t).greaterThan(s2.z))
  const grain=float(t).mul(12.9898).add(p.x.mul(78.233)).sin().mul(43758.5453).fract(), worn=seasons?dressed(vec3(s1.zw,s2.x),s0.xyz,grain.toVar(),{at:shape.at(a.xyz),outer:o.w},bloom):null, row_=worn?.pick?kind.add(int(worn.pick).mul(10)).toVar():kind
  const c=look(table,q.add(int(p.y)),row_).toVar(), f=look(table,q.add(4),row_).toVar(), h=look(table,q.add(5),row_).toVar(), eye=uniform(new T.Vector3())
  const place=shape.way
  const stick=f.w.lessThan(-.5), base=shape.at(a.xyz).toVar(), gap=eye.sub(base).length().toVar()
  const fine=strong&&worn?select(worn.fine,1,0):null, grow_=share=>select(stick,1,share.mul(1+BAND).sub(h.w).div(BAND).clamp(0,1).mul(share.sqrt().reciprocal())), grow=worn?share=>grow_(share).mul(select(stick,worn.wood??1,fine?worn.leaf.mul(mix(1,SMALL.size,fine)):worn.leaf)):grow_
  const layer=fine?spin(turn,select(stick,c.xyz,h.xyz).mul(size)).mul(SMALL.layer).mul(select(worn.flat,1,0)):null, reaching=share=>{const v=spin(turn,mix(h.xyz,c.xyz,grow(share)).mul(size));return layer?v.add(layer):v}, reach=reaching(float(FULL).mul(fine?mix(1,SMALL.far,fine):1).div(gap.max(.01)).clamp(LEAST,1)).toVar(), own=a.xyz.add(reach).toVar()
  const foot=select(away,s0.xyz,base.add(shape.rigid(reach))).toVar(), dark=select(away,s0.xyz,base.add(shape.rigid(reaching(float(DARK))))), along=place(spin(turn,f.xyz)), to=eye.sub(foot)
  // A twig is a ribbon that always turns to the eye; side twigs in the shade are left out.
  const thin=smoothstep(SIDE-2,SIDE,gap).oneMinus(), thick=c.w.mul(size).mul(select(away.or(f.w.lessThan(-1.5).and(o.w.lessThan(.7))),0,select(f.w.lessThan(-1.5),thin,1))), side=along.cross(to).normalize()
  const edge=thick.mul(p.y.mod(2).mul(2).sub(1)), world=select(stick,foot.add(side.mul(edge)),foot), shade=select(stick,foot.add(along.cross(cameraWorldMatrix.element(2).xyz).normalize().mul(edge)),dark)
  const long=o.xyz.length(), out=o.xyz.div(long), n0=spin(turn,f.xyz)
  const mine=float(+(address.get('own')||.38)), round=n0.mul(select(n0.dot(out).lessThan(0),mine.negate(),mine)).add(out.mul(mine.oneMinus()))
  const lean=n0.mul(select(n0.dot(out).lessThan(0),-.78,.78)).add(out.mul(.22))
  const tone=o.w.mul(grain.mul(grain).mul(.72).add(.70)).mul(200/255)      // leaf beside leaf, light and dark: else a whole shoot reads as one large leaf
  return {eye,root:s0.xyz,sooner:s_[5].w,open:pooled?skyAt(s_,world.y,H):null,world,shade,height:own.y,stick:varying(select(stick,worn?.pick?select(worn.pick.greaterThan(.5),2,1):1,0)),own:vec3(s1.zw,s2.x),worn,...(both=>({light:both.x,hue:both.y,gold:both.z,behind:both.w,ahead:select(p.y.lessThan(1.5),.5,-.5)}))(varying(worn?vec4(tone,tone.mul(long.sub(1)),worn.gold.y,out.dot(to).negate().div(to.length().max(.01))):vec2(tone,tone.mul(long.sub(1))))),
    st:vec2(c.w.mod(4096).div(4095),c.w.div(4096).floor().div(4095)),normal:select(stick,to,place(lean)).normalize(),round:select(stick,to,place(round)).normalize()}
}
// The same without asking for every corner where its shoot stands: on a shared chip (M1 Pro: 7 of 40 ms for four oaks) that is
// worked out here, once, when a tree comes near, and kept for all shoots at hand in one table of five rows each:
// where it stands and which it is; how it is turned and its height in the model; which way it looks out of the crown and its
// shade; the foot of the tree; the colours and the two scales of the tree. ?worked=0: as on a strong card.
const worked=nearLeaves && address.get('worked')!=='0' && (!strong||!!limits.maxStorageBufferBindingSize), ROWS=5
const byCard=strong && worked && address.get('worked')!=='js'
// close: the kinds of every planting (the campus, the garden), for they share the table. Each planting made it anew for itself
// alone, and whichever came last, the garden now and then, left the oaks of the campus without a leaf at hand.
const shootTable={data:null,node:null,blocks:[],size:0,close:[]}
const hashOf=u=>{const state=(Math.imul(u>>>0,747796405)+2891336453)>>>0, word=Math.imul(((state>>>((state>>>28)+4))^state)>>>0,277803737)>>>0;return (((word>>>22)^word)>>>0)/4294967296}
// The numbers of the shoots a tree has, and how many of each cluster: the same choice as in workOut.
function whichHas(row,{data,groups},keep,feet) {
  const seed=row[9], most=row[10]*keep, loose=row[19], cut=row[21], key=(Math.imul(Math.floor(Math.fround(seed)*65536),2654435761)^0x5bd1e995)>>>0, limbs=[]
  const there=new Uint32Array(data.length/12)
  let next=0
  const counts=groups.map(([from,n])=>{
    const before=next
    for (let i=from;i<from+n;i++) {
      if (hashOf(key+i)>most) continue
      const g=Math.floor(data[12*i+3]/20)
      if (!(limbs[g]??=g>.5&&(chance(seed,g,4)<loose*.10||feet[4*g]<cut))) there[next++]=i
    }
    return next-before
  })
  return {there:there.subarray(0,next),counts}
}
// Shoots that this tree does not have are left out; returns how many each cluster has.
function workOut(row,{data,groups},keep,H,R,feet,to) {
  const [X,Y,Z,hs,ca,sa,red,green,blue,seed,dens,rise,lx,lz,wx,wz,ox,oz,shape,loose,big,cut,,sooner,sky0=1,sky1=1,sky2=1]=row, a=Math.hypot(ca,sa), psi=Math.atan2(sa,ca), hh=hs*H, limbs=new Map()
  const smooth=t=>(t=Math.min(1,Math.max(0,t)),t*t*(3-2*t)), key=(Math.imul(Math.floor(Math.fround(seed)*65536),2654435761)^0x5bd1e995)>>>0
  let next=0
  return groups.map(([from,n])=>{
    const before=next
    for (let i=from;i<from+n;i++) {
    if (hashOf(key+i)>dens*keep) continue
    const o=12*i, vx=data[o], vy=data[o+1], vz=data[o+2], g=Math.floor(data[o+3]/20), rest=data[o+3]-20*g, kind=Math.floor(rest/2)
    let l=limbs.get(g)
    if (!l) {
      const rnd=k=>chance(seed,g,k), phi=g>.5?(rnd(1)-.5)*loose*1.9:0, h=(phi+psi)/2
      limbs.set(g,l=[Math.cos(phi),Math.sin(phi),g>.5?(rnd(2)-.5)*loose*.62+1:1,g>.5?(rnd(3)-.5)*loose*.5:0,g>.5&&(rnd(4)<loose*.10||feet[4*g]<cut),Math.cos(h),Math.sin(h),Math.cos(phi+psi),Math.sin(phi+psi)])
    }
    const [c,s,long,lift,gone,ch,sh,ct,st]=l, x0=vx*c+vz*s, z0=vz*c-vx*s, x=ca*x0+sa*z0, z=ca*z0-sa*x0, r=Math.hypot(vx,vz), t=vy/H
    const wide=((t-.5)*shape*1.1*smooth(r/R/.3)+1)*long, y1=vy+r*lift, y=(y1>0?y1+y1*(1-y1/H)*rise:y1)*hs, up=Math.max(0,y), f=(up/hh)**1.4*hh, edge=Math.min(1.2,r/R), sway=Math.min(1,up*.25)*hh*.002
    if (gone) continue
    let tx=data[o+4], ty=data[o+5], tz=data[o+6], tw=data[o+7], qx=ch*tx+sh*tz, qy=ch*ty+sh*tw, qz=ch*tz-sh*tx, qw=ch*tw-sh*ty
    const q=(qw<0?-1:1)/Math.hypot(qx,qy,qz,qw), ax=data[o+8], ay=data[o+9], az=data[o+10], w=4*ROWS*next++
    to[w]=x*wide*wx+lx*f+ox*edge+Math.sin(y*.9+seed*40)*sway+X
    to[w+1]=y+Y
    to[w+2]=z*wide*wz+lz*f+oz*edge+Math.sin(y*.8+seed*71)*sway+Z
    to[w+3]=(256*sooner+8*kind+(rest-2*kind)*big+.001)
    to[w+4]=qx*q;to[w+5]=qy*q;to[w+6]=qz*q;to[w+7]=vy
    to[w+8]=ax*ct+az*st;to[w+9]=ay;to[w+10]=az*ct-ax*st;to[w+11]=data[o+11]*(sky0===1?1:Math.sqrt(t<.3?sky0:t<.62?sky0+(sky1-sky0)*(t-.3)/.32:sky1+(sky2-sky1)*Math.min(1,(t-.62)/.3)))
    to[w+12]=X;to[w+13]=Y;to[w+14]=Z;to[w+15]=blue
    to[w+16]=red;to[w+17]=green;to[w+18]=hs;to[w+19]=a
    }
    return next-before
  })
}
// In the birch grove by the residences 120 trees stand within the reach of single leaves: 41 million triangles. Where more than CROWD
// shoots are at hand, the trees change to cards that much sooner that about so many remain.
const CROWD=mobile?70e3:200e3, PLACES=8, STANDS=48      // kinds with single leaves at a time, and trees of each
function crowded(entries) {
  const all=entries.flatMap(({plants,n,to})=>plants.filter(q=>!q.slot).map(q=>({q,n,to}))), cells=new Map(), key=(x,z)=>Math.floor(x/32)+'/'+Math.floor(z/32)
  for (const a of all) {const k=key(a.q.x,a.q.z);(cells.get(k)||cells.set(k,[]).get(k)).push(a)}
  const round=(q,to)=>{
    let sum=0
    for (let i=-1;i<2;i++) for (let j=-1;j<2;j++) for (const b of cells.get(key(q.x+32*i,q.z+32*j))||[]) if (Math.hypot(b.q.x-q.x,b.q.z-q.z)<to) sum+=b.n
    return Math.max(CROWD,sum)
  }
  for (const {q,to} of all) q.row[23]=Math.min(12,Math.round(to-to*Math.sqrt(CROWD/round(q,to))))
  // Stems of one clump have a whole crown each: there every one keeps a share of its shoots.
  for (const {q,to} of all) q.keep=q.row[23]>9 ? Math.max(.3,CROWD/round(q,to-q.row[23])) : 1
}
// Room for the most shoots that can be at hand anywhere.
function roomFor(more) {
  const STEP=4, cells=new Map(), entries=shootTable.close
  entries.push(...more)
  for (const {plants,n,to} of entries) for (const {x,z,row,slot,keep=1,reach=to-row[23]+STEP*.75} of plants) if (!slot)
    for (let i=Math.ceil((x-reach)/STEP);i*STEP<=x+reach;i++) for (let j=Math.ceil((z-reach)/STEP);j*STEP<=z+reach;j++)
      if (Math.hypot(i*STEP-x,j*STEP-z)<reach) {const k=i*65536+j;cells.set(k,(cells.get(k)||0)+n*Math.min(1,keep*1.05))}
  const size=Math.max([...cells.values()].reduce((a,b)=>Math.max(a,b),64),pool.table?CROWD*1.25:0)|0
  if (size<=shootTable.size) return
  shootTable.size=globalThis.shootRoom=size
  if (byCard) {
    shootTable.made=false
    if (!card.backend) return
  } else shootTable.data.value=new T.StorageBufferAttribute(new Float32Array(4*ROWS*size),4)
  allBlocks()
}
// Everything at hand once more, one behind the other.
function allBlocks() {
  if (byCard) {
    if (!shootTable.made) {shootTable.data.value=shootsTable(shootTable.size);shootTable.made=true}
    forget()
  }
  const all=shootTable.close.flatMap(e=>e.here.map(i=>[e,e.plants[i]]))
  shootTable.blocks=[]
  for (const [e,q] of all) q.block=blockFor(e,q)
}
function blockFor(e,q) {
  const {blocks,size}=shootTable, all=shootTable.data.value
  if (byCard) {
    // The card works out where they are; which of them the tree has is soon counted here.
    const {there,counts}=whichHas(q.row,e.own,q.keep??1,e.feet.image.data), n=there.length
    let at=0, k=0
    for (;k<blocks.length&&blocks[k].at-at<n;k++) at=blocks[k].at+blocks[k].n
    if (at+n>size) return null
    const block={at,n,q,e,counts,there}
    blocks.splice(k,0,block)
    placeShoots(q.row,e.own.data,there,at,e.tall,e.wide/2)
    return block
  }
  if (!(shootTable.sheet?.length>=4*ROWS*e.n)) shootTable.sheet=new Float32Array(4*ROWS*e.n)
  const {sheet}=shootTable, counts=workOut(q.row,e.own,q.keep??1,e.tall,e.wide/2,e.feet.image.data,sheet), n=counts.reduce((a,b)=>a+b,0)
  let at=0, k=0
  for (;k<blocks.length&&blocks[k].at-at<n;k++) at=blocks[k].at+blocks[k].n
  if (at+n>size) return null
  const block={at,n,q,e,counts}
  blocks.splice(k,0,block)
  all.array.set(sheet.subarray(0,4*ROWS*n),4*ROWS*at)
  all.addUpdateRange(4*ROWS*at,4*ROWS*n)
  all.needsUpdate=true
  return block
}
function laidReady(ten) {
  const {table,bloom}=ten
  shootTable.data??=storage(new T.StorageBufferAttribute(new Float32Array(4*ROWS),4),'vec4',0).toReadOnly()
  if (ten.near) ten.flowers??=ten.near.map(({which,...file})=>{
    const {dye,sky,glow,lift,much,back,gain}=PETAL[which]
    return bloomNear({...file,table:shootTable.data,paler,much,tuftAt,petalOf,mine:q=>rowIs(q.row[6],which),extent:(x,z)=>bloomReach(which,x,z),light:{Light:PetalLight,dye,lit:[sky,glow],lift,skin:SKIN,back,gain}})
  })
  const i=int(instanceIndex).mul(ROWS), q=int(p.x).mul(6), [A,B,C,E,F]=[0,1,2,3,4].map(k=>shootTable.data.element(i.add(k)).toVar())
  const whole=A.w.sub(.001).toVar(), sooner=whole.div(256).floor().toVar(), what=whole.sub(sooner.mul(256)).toVar(), kind=int(what.div(8).floor()), size=what.sub(float(kind).mul(8)), base=A.xyz
  const turn=vec4(B.xyz,B.xyz.dot(B.xyz).oneMinus().max(0).sqrt()).toVar(), hs=F.z, a=F.w, scale=vec3(a,hs,a), m=a.mul(a).mul(hs).pow(1/3)
  const grain=base.x.mul(7.13).add(base.z.mul(3.7)).fract().mul(977).add(p.x.mul(78.233)).sin().mul(43758.5453).fract(), worn=seasons?dressed(vec3(F.xy,E.w),E.xyz,grain.toVar(),{at:base,outer:C.w},bloom):null, row_=worn?.pick?kind.add(int(worn.pick).mul(10)).toVar():kind
  const look=x=>textureLoad(table,ivec2(x,row_)).toVar(), c=look(q.add(int(p.y))), f=look(q.add(4)), h=look(q.add(5)), eye=uniform(new T.Vector3())
  const stick=f.w.lessThan(-.5), gap=eye.sub(base).length().toVar(), root=E.xyz
  const fine=strong&&worn?select(worn.fine,1,0):null, grow_=share=>select(stick,1,share.mul(1+BAND).sub(h.w).div(BAND).clamp(0,1).mul(share.sqrt().reciprocal())), grow=worn?share=>grow_(share).mul(select(stick,worn.wood??1,fine?worn.leaf.mul(mix(1,SMALL.size,fine)):worn.leaf)):grow_
  const layer=fine?spin(turn,select(stick,c.xyz,h.xyz).mul(size)).mul(SMALL.layer).mul(select(worn.flat,1,0)):null, reaching=share=>{const v=spin(turn,mix(h.xyz,c.xyz,grow(share)).mul(size));return layer?v.add(layer):v}, reach=reaching(float(FULL).mul(fine?mix(1,SMALL.far,fine):1).div(gap.max(.01)).clamp(LEAST,1)).toVar()
  const foot=base.add(reach.mul(m)).toVar(), dark=base.add(reaching(float(DARK)).mul(m)), n0=spin(turn,f.xyz).toVar(), along=n0.mul(scale), to=eye.sub(foot)
  const thin=smoothstep(SIDE-2,SIDE,gap).oneMinus(), thick=c.w.mul(size).mul(select(f.w.lessThan(-1.5).and(C.w.lessThan(.7)),0,select(f.w.lessThan(-1.5),thin,1))), side=along.cross(to).normalize()
  const edge=thick.mul(p.y.mod(2).mul(2).sub(1)), world=select(stick,foot.add(side.mul(edge)),foot), shade=select(stick,foot.add(along.cross(cameraWorldMatrix.element(2).xyz).normalize().mul(edge)),dark)
  const long=C.xyz.length(), out=C.xyz.div(long)
  const mine=float(+(address.get('own')||.38)), round=n0.mul(select(n0.dot(out).lessThan(0),mine.negate(),mine)).add(out.mul(mine.oneMinus()))
  const lean=n0.mul(select(n0.dot(out).lessThan(0),-.78,.78)).add(out.mul(.22))
  const tone=C.w.mul(grain.mul(grain).mul(.72).add(.70)).mul(200/255)
  const taken=ten.flowers?worn.pick.equal(1).and(ten.flowers[0].gone(base)).or(worn.pick.equal(2).and(ten.flowers[1].gone(base))):null
  return {eye,root,sooner,world:taken?select(taken,base,world):world,shade,height:B.w.add(reach.y),stick:varying(select(stick,worn?.pick?select(worn.pick.greaterThan(.5),2,1):1,0)),own:vec3(F.xy,E.w),worn,...(both=>({light:both.x,hue:both.y,gold:both.z,behind:both.w,ahead:select(p.y.lessThan(1.5),.5,-.5)}))(varying(worn?vec4(tone,tone.mul(long.sub(1)),worn.gold.y,out.dot(to).negate().div(to.length().max(.01))):vec2(tone,tone.mul(long.sub(1))))),
    st:vec2(c.w.mod(4096).div(4095),c.w.div(4096).floor().div(4095)),normal:select(stick,to,lean.mul(scale)).normalize(),round:select(stick,to,round.mul(scale)).normalize()}
}
function stood(stand,H,R,corners,feet) {
  const s=fetchOwn(stand,int(instanceIndex)), byte=attribute('color','vec4').z.mul(255).round(), shape=ownShape(s,byte.div(2).floor().toVar(),H,R,feet)
  const spray=corners?float(int(vertexIndex).div(int(corners))):0
  const away=corners?shape.gone.or(falls(s[2].y,spray).greaterThan(s[2].z)):shape.gone
  const world=select(away,s[0].xyz,shape.at(p))
  return {root:s[0].xyz,sooner:s[5].w,end:pooled?s[6].w:null,open:pooled?skyAt(s,world.y,H):null,world,way:shape.way,own:vec3(s[1].zw,s[2].x),worn:seasons&&corners?dressed(vec3(s[1].zw,s[2].x),s[0].xyz,hash(uint(spray).add(uint(177))).toVar(),{card:true,at:world,outer:attribute('color','vec4').x.mul(255/200)}):null}
}
// All kinds that share their pictures are one mesh, drawn in parts (gpu-parts.js). A list says for every tree drawn which row of
// the one table of trees it is, and at which distance level; a second table holds what the kinds need to know at each level.
const STEP=32768
// ?melt=0: one form dissolves into the next. Otherwise the cards change slowly on the way: those the next form does not
// have draw back into their twig, the others grow to its size, and where the forms change place they are alike.
const MELT=address.get('melt')!=='0'
// ?fine=0: the leaves of a large card are as large as the card makes them.
const FINE=address.get('fine')!=='0'
function gathered({trees,kinds,feet},who,leaf,eye,melts,bloom=false) {
  const i=int(instanceIndex), v=textureLoad(who,ivec2(i.bitAnd(int(1023)),i.shiftRight(int(10)))).x.toVar(), level=v.div(STEP).floor().toVar()
  const s=fetchTree(trees,int(v.sub(level.mul(STEP))).toVar()), kind=int(s[5].z).toVar(), look=x=>textureLoad(kinds,ivec2(x,kind)).toVar()
  const form=look(int(0)), at=int(level).mul(2), limits=look(at.add(1)), more=look(at.add(2))
  const byte=attribute('color','vec4').z.mul(255).round(), shape=ownShape(s,byte.div(2).floor().toVar(),form.x,form.y,feet,kind)
  const spray=leaf?float(int(vertexIndex).sub(int(more.x)).div(int(more.y.max(1)))):0
  let at_=p, grain=more.z
  if (melts) {
    const d=eye.xz.sub(s[0].xz).length().add(s[5].w), grow=attribute('grow','vec4'), from=mix(limits.y.max(0),limits.z,.45), t=d.sub(from).div(limits.z.sub(from).max(.01)).saturate().toVar()
    // Card by card, each at a distance of its own: mixed point by point, whoever stood still saw a net over the edges (user, 2026-12-31).
    if (leaf) grain=mix(more.z,more.w,t.mul(1+1/12).sub(hash(uint(spray).add(uint(77)))).mul(12).saturate())
    at_=p.add(grow.xyz.mul(GROW).mul(select(grow.w.greaterThan(.5),t.oneMinus().sqrt().oneMinus(),t)))
  }
  const away=leaf?shape.gone.or(more.y.greaterThan(.5).and(falls(s[2].y,spray).greaterThan(s[2].z))):shape.gone
  const world=select(away,s[0].xyz,shape.at(at_))
  return {root:s[0].xyz,sooner:s[5].w,end:pooled?s[6].w:null,open:pooled?skyAt(s,world.y,form.x):null,world,way:shape.way,worn:seasons&&leaf?dressed(vec3(s[1].zw,s[2].x),s[0].xyz,hash(uint(spray).add(uint(177))).toVar(),{card:true,at:world,outer:attribute('color','vec4').x.mul(255/200)},bloom):null,own:vec3(s[1].zw,s[2].x),limits,shaded:form.z,grain:leaf?varying(grain):null}
}
const laced=/^(cedar|fir|hemlock|math.+)$/, broad=/^math/, needled=/^(cedar|fir|hemlock|pine|sequoia|tuft.+)$/
// Light that wanders from leaf to leaf into the shaded side of a crown, and the sky the skin of a leaf mirrors.
// Measured against the road in twelve street view pictures taken from the shaded side (2026-12-30): crowns were 3 to 8 times too dark there.
// dye, skylight inside the crown, light that comes through, brightness of the cards beside the single flowers, light in the shaded side.
// back, gain: of the flowers with real shape at hand.
const V=(...c)=>vec3(...c), PETAL={pale:{dye:[.975,1.04,1.005],sky:V(1.38,1.37,1.38),glow:.95,meets:1.03,lift:[1.04,.99,.98],much:.80,back:[.97,.91,.94],gain:1.02},pink:{dye:[1.00,.70,.82],sky:V(1.38,1.28,1.02),glow:.58,meets:1.35,lift:[.90,.76,.74],much:.58,back:[.93,.74,.82],gain:1.22}}
const paler=(c,much)=>mix(vec3(c.dot(vec3(.3,.6,.1))),c,much)
// Through a petal comes light of its own colour, not the yellow green of a leaf.
class BloomLight extends LeafLight {
  constructor(tint,...all) {super(...all);this.tint=tint}
  transmission() {return diffuseColor.rgb.mul(this.tint).mul(this.glow)}
}
const LIFT=vec3(.80,.72,.50), SKIN=.018, NEEDLES=Number(address.get('needles')??.8)      // conifers against the road in street view: 0.36 in the sun, ours had 0.10
function leafMaterial(kind,sheet,tilt,limits,eye,laid,bark,there,big) {
  const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide,alphaTest:.36})
  const mine_=laid??there, off=mine_.worn?.off, worn=mine_.worn
  fading(m,limits,eye,mine_.root,mine_.sooner??0,mine_.end)
  const air=airLight(mine_.world,mine_.root,mine_.open)
  if (mine_.open && !air) m.aoNode=varying(mine_.open)
  const cell=attribute('color','vec4').mul(255).round().zw.mod(2)
  // How far a leaf has turned rides beside the place of its picture: the number of varyings stays. Tips run ahead of the foot.
  let prog_=null
  const carried=at=>{
    if (!worn) return varying(at)
    const ahead=laid?strong?0:laid.ahead:uv().y.oneMinus().sub(.5).mul(.9), all=varying(vec4(at,worn.prog.add(ahead),0))
    prog_=all.z
    return all.xy
  }
  const st=laid?carried(off?laid.st.add(1).mul(.5).add(off).mul(.5):laid.st.add(1).mul(.5)):carried(off?uv().add(cell).mul(.5).add(off).mul(.5):uv().add(cell).mul(.5)), size=sheet?.userData.full?vec2(sheet.userData.full):vec2(textureSize(sheet?texture(sheet):0,0))
  // Petals: other numbers than a leaf has. Which it is stands in where the picture is read.
  const petal=off?(leaf,pale,pink)=>select(st.x.greaterThan(.5),pale,select(st.y.greaterThan(.5),pink,leaf)):null
  const grain=attribute('color','vec4'), own=laid?laid.own:there.own
  const fine=big&&few&&broad.test(kind)&&there.grain&&FINE?finer(sheet,cell,there.grain,off):null
  const texel=fine??texture(sheet,st).bias(laid&&broad.test(kind)||big&&few?-1.35:-.6)      // near leaves stay single leaves: blurred together, a shoot looks like one big lobed leaf
  // Small copies of the picture lose thin needles: count more of what is left.
  const lod=st.mul(size).fwidth().length().log2().max(0)
  // From some way off the needles of a spray run together to a flat pad: the picture itself, laid over once more at a
  // third of its size, brings light and dark between the twigs back and frays the edge.
  const lace=!laid&&!big&&laced.test(kind)?mix(1,texture(sheet,st.mul(broad.test(kind)?2.7:3.4)).bias(-.4).a,smoothstep(1.2,3.2,lod)):null
  const both=laid?null:varying(worn?vec4(vec2(grain.x,grain.y.sub(grain.x)).mul(255/200),worn.gold.y,worn.keep):vec2(grain.x,grain.y.sub(grain.x)).mul(255/200))
  let turned=null
  const dyed=c=>{
    if (!worn) return c.mul(varying(own))
    const green=varying(vec4(worn.green,worn.gold.x)), gold=vec2(green.w,laid?laid.gold:both.z), norm=given(lightOf(kind))
    let prog=prog_, rim=null, tone=null
    if (strong&&laid) {
      const leaf=overLeaf(off?st.mul(2):st,how(texel.rgb).mul(norm).mul(.8).sub(1),laid.light,prog_)
      prog=prog_.add(leaf.more);rim=leaf.rim;tone=leaf.tone
    } else if (strong) {const t=texture(tilt,st).bias(-.4);prog=prog_.add(t.x.mul(23).add(t.y.mul(17)).sin().mul(1.1))}      // on a picture every leaf has its own lean: so has it its own time
    prog=prog.toVar()
    turned=turnedAt(prog)
    return painted(c,green.xyz,gold,norm,prog,rim,tone)
  }
  const alpha_=big?bigAlpha(texel.a,lod,there.world,needled.test(kind)):lace?texel.a.mul(lod.mul(.05).add(1)).mul(lace.mul(.55).add(.62)):laid?mix(texel.a.mul(lod.mul(.05).add(1)),1,off?laid.stick.min(1):laid.stick):texel.a.mul(lod.mul(.05).add(1)), alpha=worn&&!laid?alpha_.mul(both.w):alpha_
  const light=laid?laid.light.mul(255/200):both.x
  const hue=(laid?laid.hue.mul(255/200):both.y).mul(petal?petal(1,.25,.25):1)
  m.colorNode=vec4(dyed((petal?paler(texel.rgb,petal(1,PETAL.pale.much,PETAL.pink.much)):texel.rgb).mul(petal?petal(vec3(given(new T.Vector3(...dye[kind]))),V(...PETAL.pale.dye),V(...PETAL.pink.dye)):vec3(given(new T.Vector3(...(big&&cardDye[kind]||dye[kind])))))).mul(mix(.55,1,light)).mul(vec3(1.0,.45,-.6).mul(hue).add(1)),alpha)
  if (big&&!few) m.colorNode=vec4(m.colorNode.rgb.mul(vec3(.86,1.02,1.06)),alpha)
  if (lace) m.colorNode=vec4(m.colorNode.rgb.mul(lace.mul(.80).add(.42)),alpha)
  if (laid) m.colorNode=vec4(mix(m.colorNode.rgb,off?mix(texture(bark,vec2(.5)).level(9).rgb.mul(light.mul(.35).add(.38)),vec3(.174,.123,.099).mul(light.mul(.25).add(.44)),laid.stick.greaterThan(1.5).select(1,0)):texture(bark,vec2(.5)).level(9).rgb.mul(light.mul(.35).add(.38)),off?laid.stick.min(1):laid.stick),alpha)
  // The last form throws no shadow, so its leaves lie in none of their own and the crown would light up on the way out.
  if (big) m.colorNode=vec4(m.colorNode.rgb.mul(varying(select(limits.x.greaterThan(nearLeaves?strong?195:125:150),given(kind==='mathoakf'?.69:.76),1)).mul(given(nearLeaves&&meets[kind]||1))).mul(petal?petal(1,PETAL.pale.meets/meets.mathcherry,PETAL.pink.meets/meets.mathcherry):1),alpha)
  // Inside a crown in flower the twigs on pictures are a blur at hand: they go, flower by flower, between 5 and 3 metres.
  if (petal&&!laid&&strong) {const far=positionWorld.sub(cameraPosition).length().greaterThan(hash(uint(st.x.mul(112).floor().add(st.y.mul(112).floor().mul(113)))).mul(2).add(3)).select(1,0);m.colorNode=vec4(m.colorNode.rgb,m.colorNode.a.mul(petal(1,far,far)))}
  const t=texture(tilt,st).bias(-.4)
  // The normal leans out of the crown on both sides of a spray.
  const n=laid?varying(cameraViewMatrix.mul(vec4((address.get('pads')>'1'||nearLeaves)&&kind==='mathoakf'?laid.round:laid.normal,0)).xyz).normalize():varying(cameraViewMatrix.mul(vec4(there.way(attribute('normal','vec4').xyz).normalize(),0)).xyz).normalize()
  m.normalNode=n.add(vec3(t.x.sub(.5),t.y.sub(.5),0).mul(big?few?2.3:3.4:1.5)).normalize()
  const inPads=big?few&&broad.test(kind):kind==='mathoakf'&&(address.has('pads')||nearLeaves), [sky0,glow0]=lit[kind]||[1.5,.85], [sky,glow]=!inPads?[sky0,glow0]:kind==='mathoakf'?[1.3,+(address.get('glow')||1.25)]:[sky0,Math.min(1.4,glow0*1.55)]
  // Numbers that differ from tree to tree are given to the shader, not written into it: the trees share their shaders.
  const skyLeaf=turned?given(sky).mul(mix(1,THROUGH.sky,turned)):given(sky), glowLeaf=turned?given(glow).mul(mix(1,THROUGH.glow,turned)):given(glow), skyOf=petal?petal(vec3(skyLeaf),PETAL.pale.sky,PETAL.pink.sky):skyLeaf, glowOf=petal?petal(glowLeaf,PETAL.pale.glow,PETAL.pink.glow):float(glowLeaf)
  const leafTint=turned?mix(vec3(1.22,1.30,.55),THROUGH.tint,turned):vec3(1.22,1.30,.55), model=petal?(...all)=>new PetalLight({flower:(laid?petal(0,1,1).mul(laid.stick.lessThan(.5).select(1,0)):petal(0,1,1)).greaterThan(.5),place:light,behind:laid?laid.behind:null,thin:t.z.mul(laid?1.28:1.9).min(1)},petal(leafTint,vec3(1.10,.98,1.0),vec3(1.10,.98,1.0)),...all):turned?(...all)=>new BloomLight(!petal?leafTint:petal(leafTint,vec3(1.10,.98,1.0),vec3(1.10,.98,1.0)),...all):(...all)=>new LeafLight(...all), lift=petal?petal(LIFT,V(...PETAL.pale.lift),V(...PETAL.pink.lift)):LIFT
  m.setupLightingModel=()=>model((broad.test(kind)||needled.test(kind)?vec3(light.mul(1.2).add(.2)).add(lift.mul(inPads?light.mul(1.05).add(.38):broad.test(kind)?1:NEEDLES)):light.mul(1.2).add(.2)).mul(skyOf),t.z.mul(.5),null,float(big?.010:.05),{open:inPads?light.mul(.65).add(.38):light.mul(.3).add(.7),glow:glowOf,skin:broad.test(kind)?SKIN:needled.test(kind)?SKIN*.6:0,air})
  // The same wind for the crown and its limbs (wind.js); every leaf flutters in its own time, in a strong wind also fast.
  const wind=laid?laid.world:there.world.toVar(), here=windAt(mine_.root.xz), clock=breath.z
  const gust=wind.xz.dot(vec2(.32,.24)).add(clock.mul(1.4)).add(here.w).sin().add(wind.y.mul(2.7).add(wind.x.mul(1.8)).add(clock.mul(2.9)).sin().mul(.4))
    .add(wind.y.mul(5.3).add(wind.x.mul(4.1)).sub(wind.z.mul(3.7)).add(clock.mul(6.1)).sin().mul(smoothstep(1,4,breath.x)).mul(.45)).mul(here.z.mul(breath.x))
  const tip=laid?laid.st.y.oneMinus():uv().y.oneMinus()
  m.positionNode=swayed(wind,mine_.root,here).add(vec3(.014,.004,.009).mul(gust).mul(tip).mul(smoothstep(0,3,laid?laid.height:p.y).add(.25)))
  m.castShadowPositionNode=laid?laid.shade:wind
  return m
}
// A large card of the distance keeps leaves of nearly their true size: three or four twigs lie on it in place of one, each turned
// another way, moved to its own corner and darker than the one before. They are laid together into one picture while the page loads;
// laid together at every point on the screen they cost an iPhone up to twice the time of a whole frame (birch grove 9 -> 18 ms, 2026-12-31).
// Two such pictures lie side by side, with twigs 1.4 and 1.9 times as small as on a card at hand, each with the four kinds of twig.
const TWIGS=[[-1.25,-.9,.5,1],[1.15,-1.1,-.7,.776],[-.1,1.3,-1.2,.603],[.9,1.0,1.0,.5]], SMALLER=[1.4,1.9], LIT=1.16, CELL=mobile?rough?64:128:256
const layFor=sheet=>sheet.userData.twigs??=laidTogether(sheet)
function laidTogether(sheet) {
  const pics=sheet.userData.file?.startsWith('mathbloom')?3:1, across=pics>1?2:1
  const from=sheet.userData.first??sheet.image, half=from.width/2/across, canvas=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return [c,c.getContext('2d',{willReadFrequently:true})]}
  const [all,on]=canvas(4*CELL,2*CELL*pics), [one,ink]=canvas(CELL,CELL), [little,small]=canvas(CELL,CELL)
  on.imageSmoothingQuality=ink.imageSmoothingQuality=small.imageSmoothingQuality='high'
  for (let n=0;n<4*pics;n++) {
    const kind=n%4, pic=n>>2, cx=kind%2, cy=kind>>1
    small.clearRect(0,0,CELL,CELL)
    small.drawImage(from,(cx+2*(pic%2))*half,(cy+2*(pic>>1))*half,half,half,0,0,CELL,CELL)
    for (const [k,s] of SMALLER.entries()) for (let i=k?3:2;i>=0;i--) {
      const [x,y,turn,shade]=TWIGS[i], o=(1-1/s)/2
      ink.setTransform(1,0,0,1,0,0)
      ink.globalCompositeOperation='source-over'
      ink.clearRect(0,0,CELL,CELL)
      ink.translate((.5+x*o)*CELL,(.5+y*o)*CELL)
      ink.rotate(-turn)
      ink.scale(1/s,1/s)
      ink.drawImage(little,-CELL/2,-CELL/2)
      ink.setTransform(1,0,0,1,0,0)
      ink.globalCompositeOperation='source-atop'
      ink.fillStyle=`rgba(0,0,0,${1-shade**(1/2.2)})`
      ink.fillRect(0,0,CELL,CELL)
      on.drawImage(one,(2*k+cx)*CELL,(cy+2*pic)*CELL)
    }
  }
  // Empty points take the mean colour of their twig, or its small copies would have a black rim.
  const bits=on.getImageData(0,0,all.width,all.height), b=bits.data, w=all.width
  for (let cx=0;cx<4;cx++) for (let cy=0;cy<2*pics;cy++) {
    const sum=[0,0,0,0], each=f=>{for (let y=cy*CELL;y<(cy+1)*CELL;y++) for (let x=cx*CELL;x<(cx+1)*CELL;x++) f(4*(y*w+x))}
    each(q=>{if (b[q+3]>200) {sum[0]+=b[q];sum[1]+=b[q+1];sum[2]+=b[q+2];sum[3]++}})
    const mean=sum.slice(0,3).map(v=>v/Math.max(1,sum[3]))
    each(q=>{if (b[q+3]<24) {b[q]=mean[0];b[q+1]=mean[1];b[q+2]=mean[2]}})
  }
  sheet.userData.first?.close()
  sheet.userData.first=null
  const packs=squeezesNow(), t=packs?squeezedTexture(squeezeAll(new Uint8Array(b.buffer),w,all.height,true),true):new T.DataTexture(new Uint8Array(b.buffer),w,all.height)
  t.colorSpace=sheet.colorSpace
  t.wrapS=t.wrapT=T.ClampToEdgeWrapping
  t.magFilter=T.LinearFilter
  t.minFilter=T.LinearMipmapLinearFilter
  t.generateMipmaps=!packs
  t.anisotropy=mobile?2:4
  t.needsUpdate=true
  if (streams&&!packs) onceUploaded(t)
  return t
}
// Which picture a form carries: 0 the one twig, 1 and 2 the two above. Between two forms the cards change one by one, over many metres.
const pictureOf=grain=>{const s=Math.min(1.9,Math.max(1,grain)**.85);return s<1.12?0:s<1.65?1:2}
function finer(sheet,cell,which,off) {
  const twigs=layFor(sheet)
  if (off) return Fn(()=>{
    const q=varying(uv()).toVar(), at=varying(cell.add(off.mul(2))).round().toVar(), dx=q.dFdx().mul(.39).toVar(), dy=q.dFdy().mul(.39).toVar(), k=which.add(noise).floor().toVar(), all=vec4(0).toVar()
    If(k.lessThan(.5),()=>{all.assign(texture(sheet,q.add(at).mul(.25)).grad(dx.mul(.25),dy.mul(.25)))})
      .Else(()=>{const g=vec2(.25,1/6), one=at.mod(2), which=at.div(2).floor();const t=texture(twigs,q.clamp(.004,.996).add(one).mul(g).add(vec2(k.sub(1).mul(.5),which.x.add(which.y.mul(2)).div(3)))).grad(dx.mul(g),dy.mul(g));all.assign(vec4(t.rgb.mul(LIT),t.a))})
    return all
  })().toVar()
  return Fn(()=>{
    const q=varying(uv()).toVar(), at=varying(cell).round().toVar(), dx=q.dFdx().mul(.39).toVar(), dy=q.dFdy().mul(.39).toVar(), k=which.add(noise).floor().toVar(), all=vec4(0).toVar()
    If(k.lessThan(.5),()=>{all.assign(texture(sheet,q.add(at).mul(.5)).grad(dx.mul(.5),dy.mul(.5)))})
      .Else(()=>{const g=vec2(.25,.5);const t=texture(twigs,q.clamp(.004,.996).add(at).mul(g).add(vec2(k.sub(1).mul(.5),0))).grad(dx.mul(g),dy.mul(g));all.assign(vec4(t.rgb.mul(LIT),t.a))})
    return all
  })().toVar()
}
// Cards seen edge on would be streaks: they give way. And small copies keep as much leaf as the large one.
function bigAlpha(a,lod,world,needles) {
  const at=varying(world), [from,to]=needles?[.05,.20]:few?[.20,.50]:[.14,.46], flat=at.dFdx().cross(at.dFdy()).normalize(), edge=flat.dot(cameraPosition.sub(at).normalize()).abs()
  return a.mul(lod.mul(few?.05:.11).add(1)).mul(smoothstep(from,to,edge))
}
function barkMaterial(bark,relief,limits,eye,shaded,there) {
  const m=new T.MeshStandardNodeMaterial({roughness:.93,metalness:0})
  fading(m,limits,eye,there.root,there.sooner??0,there.end)
  const foot=smoothstep(0,1.6,p.y), st=uv()
  const moss=smoothstep(.15,.75,normalWorld.y.add(texture(bark,st.mul(.37)).g.sub(.12).mul(2.4)).add(foot.oneMinus().mul(.55)).sub(.12))
  m.colorNode=vec4(mix(texture(bark,st).rgb,vec3(.062,.078,.016).mul(texture(bark,st.mul(3.1)).g.mul(5).add(.5)),moss.mul(.62)).mul(varying(shaded?mix(.45,1,foot).mul(mix(1,attribute('color','vec4').x.mul(.70).add(.26),shaded===true?1:shaded)):mix(.45,1,foot))),1)      // shaded: thin wood inside the crown is dark
  const pale=seasons&&/cherry/.test(bark.userData.file??'')&&there.own?varying(blossomAt(there.own,there.root)):null
  if (pale) m.colorNode=vec4(m.colorNode.rgb.mul(pale.mul(1.6).add(1)),1)
  m.normalMap=relief
  m.normalScale.set(1.1,1.1)
  m.aoNode=varying(there.open?mix(.35,.62,smoothstep(0,12,p.y)).mul(there.open):mix(.35,.62,smoothstep(0,12,p.y)))
  m.positionNode=Fn(()=>{normalLocal.assign(there.way(attribute('normal','vec4').xyz).normalize());return swayed(there.world,there.root)})()
  m.castShadowPositionNode=there.world
  m.userData.ownSway=true
  m.userData.plainShadow=false
  return m
}
// Small files are spread out by a few workers, so that walking goes on meanwhile.
const packed=address.get('raw')===null&&!address.get('oak')&&!listed
const hands=[], asked=new Map()
function spreadOut(from,kind,twigs=true) {
  if (!hands.length) for (let i=0;i<4;i++) {
    const w=new Worker(new URL('./tree-worker.js',import.meta.url),{type:'module'})
    w.onmessage=({data})=>{const [yes,no]=asked.get(data.id);asked.delete(data.id);if(data.error)no(Error(data.error));else{(globalThis.treeTimes||=[]).push([data.id,Math.round(data.ms)]);yes(data.levels)}}
    hands.push(w)
  }
  const url=new URL(from+kind+'.tree',location.href).href, w=hands[asked.size%hands.length]
  return new Promise((yes,no)=>{asked.set(url,[yes,no]);w.postMessage({id:url,url,twigs:twigs?new URL('./packed/nest/twigs.tree',location.href).href:null})})
}
// Broadleaf trees come as a recipe and are worked out here, by a few workers; ?files=1 reads the files made beforehand.
const growers=[], growing=new Map()
let asking=0
let resting=0
function growTree(kind,recipe,only=null) {
  if (!growers.length) for (let i=0;i<Math.min(mobile?3:6,Math.max(2,(navigator.hardwareConcurrency||4)-2));i++) {
    const w=new Worker(new URL('./tree-grow-worker.js',import.meta.url),{type:'module'})
    w.onmessage=({data})=>{const [yes,no]=growing.get(data.id);growing.delete(data.id);if(data.error)no(Error(kind+': '+data.error));else{(globalThis.treeTimes||=[]).push([data.id,Math.round(data.ms)]);yes(data.tree)}
      // Idle workers keep all they ever grew: some hundred MB on a phone.
      clearTimeout(resting);if (!growing.size) resting=setTimeout(()=>{if (!growing.size) for (const g of growers.splice(0)) g.terminate()},mobile?400:1500)}
    growers.push(w)
  }
  clearTimeout(resting)
  const id=kind+(only?' '+(asking++):'')
  return new Promise((yes,no)=>{growing.set(id,[yes,no]);growers[growing.size%growers.length].postMessage({id,recipe,only})})
}
function grown({position,normal,uv:st,color,index,grow}) {
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(position,3))
  g.setAttribute('normal',new T.BufferAttribute(normal,4,true))
  g.setAttribute('uv',new T.BufferAttribute(st,2))
  g.setAttribute('color',new T.BufferAttribute(color,4,true))
  if (grow) g.setAttribute('grow',new T.BufferAttribute(grow,4,true))
  g.setIndex(new T.BufferAttribute(index,1))
  g.computeBoundingSphere()
  return g
}
function made({position,normal,uv:st,color,index,ball}) {
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(position,3))
  g.setAttribute('normal',new T.BufferAttribute(normal,4,true))
  g.setAttribute('uv',new T.BufferAttribute(st,2,!!color))
  if (color) g.setAttribute('color',new T.BufferAttribute(color,4,true))
  g.setIndex(new T.BufferAttribute(index,1))
  g.boundingSphere=new T.Sphere(new T.Vector3(ball[0],ball[1],ball[2]),ball[3])
  return g
}
// What part() makes of the large files, from the small ones of this garden: the pieces are laid together as bare rows of numbers.
function alike({position,normal,uv:st,color,index,tone,tones}) {
  if (!color) {
    color=new Uint8Array(position.length/3*4)
    for (let k=0,v=0;k<color.length;k+=4,v++) color[k]=color[k+1]=tones?tones[v]:tone
  }
  return grown({position,normal,uv:st instanceof Uint16Array?Float32Array.from(st,v=>v/65535):st,color,index})
}
function part(blob,{at,n,i}) {
  const g=new T.BufferGeometry()
  let o=at
  const next=(Type,size)=>{const a=new Type(blob,o,n*size);o+=a.byteLength;return a}
  g.setAttribute('position',new T.BufferAttribute(next(Float32Array,3),3))
  g.setAttribute('normal',new T.BufferAttribute(next(Int8Array,4),4,true))
  g.setAttribute('uv',new T.BufferAttribute(next(Float32Array,2),2))
  const tone=next(Uint8Array,4), cell=next(Uint8Array,4)
  for (let k=0;k<tone.length;k+=4) { tone[k+2]=cell[k];tone[k+3]=cell[k+1] }
  g.setAttribute('color',new T.BufferAttribute(tone,4,true))
  g.setIndex(new T.BufferAttribute(new Uint32Array(blob,o,i),1))
  g.computeBoundingSphere()
  return g
}

// The form for the far distance from the one before it: every fourth card, grown to cover the same; of the wood only the stem.
function thinner(g,leaf,share=.40,swell=1.52) {
  const P=g.attributes.position.array, C=g.attributes.color.array, I=g.index.array, out=new T.BufferGeometry(), keep=[], index=[]
  if (leaf) for (let c=0;c*4<P.length/3;c++) { if ((c*.618034)%1<share) { const n=keep.length;for (let j=0;j<4;j++) keep.push(4*c+j);for (let j=0;j<6;j++) index.push(n+I[6*c+j]-4*c) } }
  else { const now=new Map();for (let i=0;i<I.length;i+=3) if (!(C[4*I[i]+2]>>1)) for (let j=0;j<3;j++) { const v=I[i+j];if (!now.has(v)) { now.set(v,keep.length);keep.push(v) } index.push(now.get(v)) } }
  for (const [name,a] of Object.entries(g.attributes)) { const s=a.itemSize, v=new a.array.constructor(keep.length*s);keep.forEach((k,i)=>{for (let j=0;j<s;j++) v[i*s+j]=a.array[k*s+j]});out.setAttribute(name,new T.BufferAttribute(v,s,a.normalized)) }
  if (leaf) { const v=out.attributes.position.array;for (let i=0;i<v.length;i+=12) for (let j=0;j<3;j++) { const m=(v[i+j]+v[i+3+j]+v[i+6+j]+v[i+9+j])/4;for (let k=0;k<4;k++) v[i+3*k+j]=m+(v[i+3*k+j]-m)*swell } }
  out.setIndex(new T.BufferAttribute(new Uint32Array(index),1))
  out.computeBoundingSphere()
  return out
}
// The stem alone, three sides from the foot to the top: 6 triangles. The first tube of the wood is the stem in every tree grown by recipe.
function stick(g) {
  const I=g.index.array, first=I[0], w=I[2]-first, m=w-1, out=new T.BufferGeometry()
  let s=1
  while (I[6*m*s]===first+s*w) s++
  const keep=[0,s].flatMap(r=>[0,Math.round(m/3),Math.round(2*m/3),m].map(j=>first+r*w+j))
  for (const [name,a] of Object.entries(g.attributes)) {const n=a.itemSize, v=new a.array.constructor(8*n);keep.forEach((k,i)=>{for (let j=0;j<n;j++) v[i*n+j]=a.array[k*n+j]});out.setAttribute(name,new T.BufferAttribute(v,n,a.normalized))}
  out.setIndex(new T.BufferAttribute(new Uint32Array([0,1,2].flatMap(j=>[j,j+1,j+4,j+1,j+5,j+4])),1))
  out.computeBoundingSphere()
  return out
}
const arraysOf=g=>Object.fromEntries([['index',g.index.array],...Object.entries(g.attributes).map(([k,a])=>[k,a.array])])
// One mesh for all pieces with the same pictures.
function gather(pieces,known,camera) {
  // Computers: the far map of the sun has points of 10 cm, so there too the form 3 stands in for the finer ones in it. ?shade=0: each form for itself.
  const afar=new Set(mobile||address.get('shade')==='0'?[]:pieces.filter(q=>q.k===3&&q.casts&&!q.late).map(q=>q.plants))
  const count=known.reduce((n,{plants})=>n+plants.length,0), trees=new Float32Array(4*OWN*BESIDE*Math.ceil(count/BESIDE)), kinds=new Float32Array(4*13*known.length), feet=new Float32Array(4*128*known.length).fill(1e3)
  let first=0
  const at=new Map(known.map(({kind,plants,feet:f,form},i)=>{
    plants.first=first
    plants.forEach(q=>{q.row[22]=i;trees.set(q.row,4*OWN*first++)})
    if (plants.some(q=>q.slot)) plants.forEach((q,j)=>{if (q.slot) {q.first=plants.first;q.index=j;q.home=plants}})
    kinds.set(form,4*13*i)
    feet.set(f.image.data,4*128*i)
    return [kind,i]
  }))
  const sets=new Map()
  for (const q of pieces) (sets.get(q.key)||sets.set(q.key,[]).get(q.key)).push(q)
  const tables={}, made=[]
  for (const [key,set] of sets) {
    const melting=MELT&&set.some(q=>q.g?q.g.attributes.grow:q.late.melts), late=set.filter(q=>q.late)
    for (const q of late) {
      const row=4*(13*at.get(q.kind)+1+2*q.k)
      kinds.set(q.limits,row)
      if (q.corners) kinds.set([0,q.corners,...(FINE&&q.grain?q.grain.map(pictureOf):[0,0])],row+4)
      q.row=row
    }
    if (late.length) {
      const here=set.filter(q=>q.g), {g,begins}=laidTogetherAs(here.map(q=>arraysOf(q.g)),melting)
      here.forEach((q,i)=>{
        const row=4*(13*at.get(q.kind)+1+2*q.k), [start,count,base]=begins[i]
        kinds.set(q.limits,row)
        if (q.corners) kinds.set([base,q.corners,...(FINE&&q.grain?q.grain.map(pictureOf):[0,0])],row+4)
        Object.assign(q,{start,count,row,g:null})
      })
      const rows=Math.ceil(2*[...new Set(set.map(q=>q.plants))].reduce((n,p)=>n+p.length,0)/1024), who=new T.DataTexture(new Float32Array(1024*rows),1024,rows,T.RedFormat,T.FloatType)
      made.push({key,set,all:g,who,melting,late})
      continue
    }
    const total=set.reduce((t,{g})=>[t[0]+g.attributes.position.count,t[1]+g.index.count],[0,0]), all=new T.BufferGeometry(), index=new Uint32Array(total[1])
    const to={position:new Float32Array(3*total[0]),normal:new Int8Array(4*total[0]),uv:new Float32Array(2*total[0]),color:new Uint8Array(4*total[0])}
    if (MELT&&set.some(q=>q.g.attributes.grow)) to.grow=new Int16Array(4*total[0])
    let n=0, c=0
    for (const q of set) {
      const {g,k,kind,corners,limits,grain}=q, {array}=g.index
      for (const name in to) if (g.attributes[name]) to[name].set(g.attributes[name].array,n*g.attributes[name].itemSize)
      for (let i=0;i<array.length;i++) index[c+i]=array[i]+n
      const row=4*(13*at.get(kind)+1+2*k)
      kinds.set(limits,row)
      if (corners) kinds.set([n,corners,...(FINE&&grain?grain.map(pictureOf):[0,0])],row+4)
      q.start=c
      q.count=array.length
      q.g=null      // or every shape stays twice in the memory of the page
      n+=g.attributes.position.count
      c+=array.length
    }
    all.setAttribute('position',new T.BufferAttribute(to.position,3))
    all.setAttribute('normal',new T.BufferAttribute(to.normal,4,true))
    all.setAttribute('uv',new T.BufferAttribute(to.uv,2))
    all.setAttribute('color',new T.BufferAttribute(to.color,4,true))
    if (to.grow) all.setAttribute('grow',new T.BufferAttribute(to.grow,4,true))
    all.setIndex(new T.BufferAttribute(index,1))
    // On a phone the page lets go of them once the card has them, see gpu-release.js.
    for (const a of [all.index,...Object.values(all.attributes)]) a.onUpload(sent)
    const rows=Math.ceil(2*[...new Set(set.map(q=>q.plants))].reduce((n,p)=>n+p.length,0)/1024), who=new T.DataTexture(new Float32Array(1024*rows),1024,rows,T.RedFormat,T.FloatType)
    made.push({key,set,all,who})
  }
  Object.assign(tables,{trees:numbers(trees,OWN*BESIDE,Math.ceil(count/BESIDE)),kinds:numbers(kinds,13,known.length),feet:numbers(feet,128,known.length)})
  shadeOf(known)
  if (known.some(k=>k.plants.some(q=>q.slot))) pool.open({known,table:tables.trees,width:4*OWN,strong})
  return made.map(({key,set,all,who,late,melting})=>{
    const {what,leaf,sheet,tilt,bark,relief,big}=set[0], melts=!!all.attributes.grow, eye=uniform(camera.position), there=gathered(tables,who,what==='leaf',eye,melts,leaf==='mathcherry')
    const mesh=new T.Mesh(all,what==='leaf'?leafMaterial(leaf,sheet,tilt,there.limits,eye,null,null,there,big):barkMaterial(bark,relief,there.limits,eye,there.shaded,there)), of={mesh,who,parts:mesh.userData.parts=[]}
    mesh.name='Trees '+key
    mesh.userData.behind=1      // after the shoots of the trees at hand, see leavesBehind()
    mesh.castShadow=set.some(q=>q.casts)
    mesh.receiveShadow=true
    mesh.frustumCulled=false      // each part is asked by itself
    mesh.visible=false
    // The near forms of these kinds, for as long as one of them is near: a second mesh with the same material and the same list.
    if (late) {
      const near=new T.Mesh(laidTogetherAs([],melting).g,mesh.material)
      Object.assign(near,{name:mesh.name+' near',castShadow:mesh.castShadow,receiveShadow:true,frustumCulled:false,visible:false})
      near.userData.behind=1
      near.userData.parts=[]
      const there=new Map()
      of.near={mesh:near,set(q,arrays) {if (arrays) there.set(q,arrays);else there.delete(q);of.stale=true},
        build() {
          of.stale=false
          const all=[...there], {g,begins}=laidTogetherAs(all.map(([,a])=>a),melting)
          all.forEach(([q],i)=>{const [start,count,base]=begins[i];q.entry.start=start;q.entry.count=count;if (q.corners) kinds[q.row+4]=base})
          near.geometry.dispose()
          near.geometry=g
          tables.kinds.needsUpdate=true
        }}
    }
    // Low on a phone: the form 3 also throws the shadow of the nearer trees where the finer forms lie in another mesh (the needles of conifers).
    const third=rough&&!late&&set.some(q=>q.k===3)?new Set(set.filter(q=>q.k===3).map(q=>q.plants)):null
    if (late||third||set.some(q=>afar.has(q.plants))) mesh.material.maskShadowNode=float(1).greaterThan(0)      // the fade between two forms is for the eye, not for the sun
    // from which metre a form is seen: the finest one that is there stands in for those that are not
    of.shown=(q,first)=>{kinds[q.row]=first?-1e6:q.limits[0];tables.kinds.needsUpdate=true}
    return Object.assign(of,{entries:set.map(q=>({of,plants:q.plants,from:q.from,to:q.to,ids:0,ahead:q.ahead,tall:q.tall,wide:q.wide,level:q.k,start:q.start,count:q.count,casts:q.casts,late:!!q.late,ways:[],here:[]})).map((e,i)=>{
      const q=set[i]
      q.entry=e
      q.of=of
      // Phones: a map of the sun has points of 12 and of 40 cm. Single leaves and twigs drawn into both made every third picture of a walk three
      // times as large as the others (18 million triangles). Into the near map goes no finer form than the first on cards, into the far
      // one that of 62 m, for trees at hand as well: shade says which form stands in for the finer ones, and in which map.
      if (!of.near&&afar.has(q.plants)) {
        if (q.casts) e.casts=q.k<3?1:true
        if (q.k===3) q.shade=6
        return e
      }
      if (!of.near&&!third?.has(q.plants)) return e
      const middle=nearLeaves||rough?3:2
      e.casts=rough?q.k===3?3:0:q.k<(nearLeaves?1:0)?0:q.k<middle?1:q.casts?3:0
      q.shade=q.k===middle?rough?7:6:nearLeaves&&q.k===1?5:0
      return e
    })})
  })
}
// What of the branches of one tree is drawn, by how large a pixel is at the nearest of them: a tube of n sides is flat by r(1-cos(pi/n)).
const PIXEL=.00107
function limbParts({limbs,shape,parts,wide,tall,casts=true},q,first,ball,eye) {
  const {row}=q, gap=Math.max(.01,Math.hypot(Math.max(0,Math.hypot(q.x-eye.x,q.z-eye.z)-wide/2*Math.hypot(row[4],row[5])*1.1),Math.max(0,q.y+row[21]*tall*row[3]-1.5-eye.y))-1.5), pixel=PIXEL*gap
  const [fine,coarse]=limbs, {kinds}=shape.userData, add=(kind,at,n)=>n&&parts.push([kinds[kind][1],n,kinds[kind][0],first+at,casts,ball])
  if (coarse) {
    // The foot of a stem has five ribs: it keeps all its sides.
    fine.forEach((c,i)=>{const far=!c.stem&&pixel>.0095, use=far?coarse[i]:c;add(c.stem||c.r*.076>pixel*.75?0:c.r*.134>pixel*.75?1:2,use.at,use.n)})
    return
  }
  // Where a crowded tree has fewer shoots it has fewer of the finest twigs as well.
  for (const c of fine) add(pixel>.0095?1:0,c.at,c.r<=.01?Math.round(c.n*(q.keep??1)):c.n)
}
function nearParts(e,eye) {
  const {mesh,here,plants,n,own,ten,shape,parts,tall,wide}=e
  parts.length=0
  here.forEach((i,j)=>{
    const q=plants[i], corners=shape.userData.kinds?shape.userData.kinds[0][1]:shape.index.count      // `kinds` lie one behind the other: only the first
    if (!own) {
      const up=tall*q.row[3]/2, ball=q.ball||=new T.Sphere(new T.Vector3(q.x,q.y+up,q.z),Math.hypot(up,wide*Math.hypot(q.row[4],q.row[5])*.85)+1)
      if (e.limbs) return limbParts(e,q,j*n,ball,eye)
      parts.push([corners,n,0,j*n,e.casts??true,ball])
      return
    }
    if (!q.balls) {
      q.balls=spheresOf(q.row,own,tall,wide/2)
      // Behind a house no shoot of it is drawn (gpu-hidden.js).
      if (!mobile) {const box=new T.Box3(), one=new T.Box3();for (const b of q.balls) box.union(b.getBoundingBox(one));q.whole={box}}
    }
    const at=e.ready?q.block?.at:j*n
    if (at===undefined) return
    let first=at
    own.groups.forEach(([from,all],c)=>{
      const count=e.ready?q.block.counts[c]:all, begins=e.ready?first:at+from
      first+=count
      if (!count) return
      const ball=q.balls[c], gap=Math.max(0,ball.center.distanceTo(eye)-ball.radius-1.5)      // the list is made anew every 1.2 m
      parts.push([6*(gap<SIDE?ten.quads:ten.upTo(shareAt(seasons&&strong&&fineRow(q.row[6])?gap/SMALL.far:gap))),count,0,begins,e.casts??true,ball,6*ten.upTo(DARK),q.whole])
    })
  })
  mesh.visible=parts.length>0
}
// Farther off they go by squares of ground instead: a square that stands wholly behind houses is not drawn (gpu-hidden.js). ?squares=0: without.
const SQUARE=mobile?0:address.has('squares')?+address.get('squares'):96, SQUARED=40, ground=new Map()
function squareOf(q) {
  const k=Math.floor(q.x/SQUARE)+'/'+Math.floor(q.z/SQUARE)
  return ground.get(k)||ground.set(k,{box:new T.Box3(),ball:new T.Sphere(),key:k}).get(k)
}
const WAYS=address.has('ways')?+address.get('ways'):12      // ?ways=1: one ball for all, as before
function settle(gatherings) {
  for (const of of gatherings) {
    if (of.stale) {of.near.build();of.fresh=true}
    if (!of.fresh) continue
    of.fresh=false
    const {parts,who,mesh}=of, {data}=who.image, close=of.near?.mesh.userData.parts
    let n=0
    parts.length=0
    if (close) close.length=0
    // The levels are bands of distance: near before far, so that the leaves in front spare the card those behind.
    for (const {here:all,ways,plants,level,start,count,casts,late} of of.entries) {
      if (!all.length) continue
      for (const {here,ball,square} of ways) {
        ;(late?close:parts).push([count,here.length,start,n,casts,ball,undefined,square])
        for (const i of here) data[n++]=plants.first+i+level*STEP
      }
    }
    who.needsUpdate=true
    mesh.visible=parts.length>0
    if (close) of.near.mesh.visible=close.length>0
  }
}
export async function plants(scene,camera,trunks,from=base,lists=['plants.json']) {
  const store=packed?from.replace('./','./packed/'):from, type=packed?'.webp':'.png', slim=listed&&from===base&&!whole, compact=slim||listed&&from==='./nest/'&&!address.has('png')
  const [spec,recipes,...parts]=await Promise.all([get('trees.json','json',store),listed&&from==='./nest/'&&!address.has('files')?get('recipes.json','json',store):{},...lists.map(l=>get(l,'json',from))]), rows=parts.flat()
  // With the seasons the cherries have leaf, pale and pink flower in one picture.
  const blooming=seasons&&from==='./nest/'
  if (blooming) flowering(await get('bloom.json','json',store))
  // Oaks from scanned leaves and bark; ?oak=old shows the drawn ones.
  if (new URLSearchParams(location.search).get('oak')!=='old') rows.forEach((r,i)=>{
    const [kind0,letter]=r[0].split('_'), kind=kind0==='redmaple'&&r[4]<12?'redlow':kind0, forms=['a','b','c'].map(v=>'q'+kind+'_'+v).filter(v=>spec[v])
    if (spec['q'+r[0]] && !letter) r[0]='q'+r[0]
    else if (forms.length) r[0]=forms[Math.floor(Math.abs(Math.sin(r[1]*12.9898+r[3]*78.233)*43758.5453)%1*forms.length)]
  })
  // ?oak=math: the big oaks grown by formula alone.
  if (['math','formula','dense'].includes(address.get('oak'))) rows.forEach(r=>{if(/^q?oak_/.test(r[0]))r[0]=({math:'moak_',formula:'foak_',dense:'foakd_'})[address.get('oak')]+'abc'[Math.floor(Math.abs(Math.sin(r[1]*7.13+r[3]*3.7)*9137.31)%1*3)]})
  // Every broadleaf from formulas, its near leaves laid out by the graphics card.
  if (listed) rows.forEach(r=>{
    const kind=({oak:'foakt',pinoak:'fpin',youngoak:'fyoung',maple:'fjmap'})[r[0].replace(/^q?([a-z]+).*/,'$1')]||'f'+r[0].replace(/^q?([a-z]+).*/,'$1'), forms=['a','b','c'].map(v=>kind+'_'+v).filter(v=>spec[v]?.twigs)
    if (forms.length) r[0]=forms[Math.floor(Math.abs(Math.sin(r[1]*7.13+r[3]*3.7)*9137.31)%1*forms.length)]
    // The measured crowns of the cherries run together; by eye in street view they are taller and rounder.
    if (kind==='fkatsura') r[5]*=.78      // by eye in street view: slimmer
    if (kind==='fcherry') {r[4]*=1.25;r[5]=Math.min(r[5],1.35*r[4])}
  })
  crowns(rows,camera)
  // ?same=1, a trial: one broadleaf and one conifer shape for the whole campus. How much do the many shapes cost?
  if (listed&&address.has('same')) rows.forEach(r=>{if (spec[r[0]].levels.length>3||recipes[r[0]]) r[0]=needled.test(spec[r[0]].leaf)?'thuja_a':broad.test(spec[r[0]].leaf)?'foakt_a':r[0]})
  // Places for the trees of the woods near the walker, see wood-pool.js.
  const pools=pooled&&listed&&from==='./nest/'&&inParts()
  if (pools) for (const row of emptyRows()) rows.push(row)
  const shoots=new Map(), shootsFor=name_=>{const name=blooming&&name_==='mathcherry'?'mathbloom':name_;if(!shoots.has(name))shoots.set(name,shootsOf(name,store));return shoots.get(name)}
  const kinds=[...new Set(rows.map(r=>r[0]))], pictures=new Map()
  const once=(name_,color,clamp)=>{const name=blooming?name_.replace(/^mathcherry(?=-|$)/,'mathbloom'):name_, k=name+color;if(!pictures.has(k))pictures.set(k,picture(name+(compact?color?'.webp':'.avif':type),color,clamp,false,store));return pictures.get(k)}
  const lately=[], limbPlaces=[], shootMeshes=new Map()
  const group=new T.Group(), list=[], pieces=[], known=[], close=[], together=listed&&!address.has('apart')&&inParts()
  group.name='Planting '+from
  scene.add(group)
  await Promise.all(kinds.map(async kind=>{
    const recipe=recipes[kind], big=few?!!recipe&&(broad.test(spec[kind].leaf)||needled.test(spec[kind].leaf)):gameWay.test(kind), needles=big&&!broad.test(spec[kind].leaf)
    const pads=OAK.test(kind)?{least:+(address.get('floor')||.16),flat:+(address.get('flat')||.36),round:address.get('pads')!=='1'}:{flat:1,pull:1,dome:0,round:true}
    // On a phone the forms up to 62 m come when they are due, see tree-near.js.
    const later=streams&&together&&big&&few, forms_=nearLeaves?5:4, lateForms=later?(nearLeaves?[0,1,2]:[0,1]):[]
    const recipe_=recipe&&(big?few?{...recipe,card:{...recipe.card,fit:fitOf(kind)},game:{steps:true,mix:nearLeaves&&(mobile?'phone':strong||'lean')},pads}:{...recipe,game:{}}:padWay.test(kind)?{...recipe,pads}:recipe), fresh=recipe&&await growTree(kind,recipe_,later?Array.from({length:forms_},(_,k)=>k).filter(k=>!lateForms.includes(k)):null), own=rows.filter(r=>r[0]===kind)
    const lowly=LOWLY&&from===base&&lowPlant(kind,mobile), leafFile=from===base&&newLeaves[spec[kind].leaf]||spec[kind].leaf
    const s=lowly?{...spec[kind],levels:lowly.map(l=>({leaf:{n:l.leaf.position.length/3,i:l.leaf.index.length}}))}:fresh?{...spec[kind],height:fresh.height,width:recipe.width,trunk:fresh.trunk,levels:fresh.levels.map(l=>Object.fromEntries(Object.entries(l).map(([k,m])=>[k,m.position?{n:m.position.length/3,i:m.index.length}:m])))}:spec[kind], leaf=s.leaf
    let [blob,sheet,tilt,bark,relief,broadFar,broadFarTilt]=await Promise.all([fresh||lowly?0:packed||slim?spreadOut(store,kind,packed):get(kind+'.bin','arrayBuffer',from),...(big&&few&&!nearLeaves&&!(needles&&sprayed)?[null,null]:[once(leafFile,true,!laced.test(leaf)),once(leafFile+'-tilt',false,true)]),once('bark-'+s.bark,true,false),once('bark-'+s.bark+'-n',false,false),...(s.far&&!big?[once(leaf+'-far',true,!laced.test(leaf)),once(leaf+'-far-tilt',false,true)]:[])])
    let card=null, cardTilt=null
    const of_=cardOf[leaf]||leaf, tiny='-s'      // a quarter of the points: they are for the distance only, and at full size took 1.7 GB
    if (big) {[card,cardTilt]=await Promise.all([once(few?of_+'-card'+tiny:'oakbig',true,true),once(few?of_+'-card'+tiny+'-tilt':'oakbig-tilt',false,true)]);broadFar=broadFarTilt=null}
    const [ten,twigs,limbs]=later&&nearLeaves&&fresh.twigs?[await shootsFor(leaf),{n:fresh.twigs.n,own:{data:null,groups:null}},{thick:0,thin:0}]:s.twigs&&(!big||nearLeaves)?await Promise.all([shootsFor(leaf),listOf(kind,store,own.length,fresh?.twigs),limbsOf(kind,store,fresh?.limbs)]):[]
    let feet=none
    if (limbs?.feet) feet=limbs.feet=limbs.feet.over(s.height)
    else if (fresh) {
      const {position:v,color:c}=fresh.foot||fresh.levels[0].wood
      feet=footing(c.length/4,i=>[v[3*i],v[3*i+1],v[3*i+2],c[4*i+2]>>1]).over(s.height)
    } else if (!packed && s.far) {
      const {at,n}=s.levels[0].wood, v=new Float32Array(blob,at,3*n), c=new Uint8Array(blob,at+28*n,4*n)
      feet=footing(n,i=>[v[3*i],v[3*i+1],v[3*i+2],c[4*i]>>1]).over(s.height)
    }
    const small=s.levels.length<4, more=listed&&!small&&!(big&&nearLeaves&&!mobile), last=s.levels.length-1, D=small?low:big&&nearLeaves?farMix:far, F=small?lowSoft:big&&nearLeaves?softMix:soft, extra=more?sixth&&!nearLeaves?2:1:0, N=s.levels.length+extra
    const plants=own.map(line=>{
      const [,x,y,z,,w]=line
      const a=w/s.width
      if (line.slot) return {x,y,z,row:ownNumbers(line,s,small),slot:true}
      if (!small) trunks.push([x,z,(s.trunk*a+.23)**2])
      else if (/rhodo|azalea/.test(kind)) trunks.push([x,z,(w*.33+.15)**2])
      return {x,y,z,row:ownNumbers(line,s,small)}
    })
    // How near a tree has to be for its large pictures: twigs on cards, single leaves (seen only at hand), sprays of needles, bark.
    if (streams) {
      // A cell of the picture is 2 m of a broadleaf crown, 1.3 m of a conifer on cards, .8 m of single sprays (thin/dens.mjs).
      const wide=s.width/2, conifer=needled.test(leaf), density=(t,cell)=>(t?.userData.full||0)/2/cell
      wantedBy(card,plants,density(card,conifer?1.3:2),1.35,wide)
      wantedBy(cardTilt,plants,density(cardTilt,conifer?1.3:2),.4,wide)
      for (const t of [sheet,broadFar]) broad.test(leaf)&&big?wantedBy(t,plants,1,0,0,farMix[1]+9):wantedBy(t,plants,density(t,.8),.6,wide)
      for (const t of [tilt,broadFarTilt]) broad.test(leaf)&&big?wantedBy(t,plants,1,0,0,farMix[1]+9):wantedBy(t,plants,density(t,.8),.4,wide)
      for (const t of [bark,relief]) wantedBy(t,plants,density(t,.62),0,1)
    }
    if (together) known.push({kind,plants,feet,form:[s.height,s.width/2,/^math.+[^k]$/.test(leaf)||leaf==='mathoakf'?1:0,0]})
    const shapes=[], mine={kind,plants,recipe:recipe_,feet,round:big&&!needles,until:lateForms.map(k=>rough&&!k?-Infinity:D[k+1]+F[k+1]+2),pieces:[]}
    if (later) lately.push(mine)
    
    // The garden's trees have all their forms at all times: on a phone Low begins with the third, Medium with the second (?gardentrees=0: with all).
    const least=!sharing||!together||later||small?0:rough?2:nearLeaves?0:1
    ;[...s.levels,...Array(extra).fill(s.levels[last])].forEach((level,k)=>{
      if (k<least) return
      const start=D[k], end=k===N-1?(small?130:900):D[k+1]
      const limits=uniform(new T.Vector4(k?start-F[k]:-2,k?start+F[k]:-1,end-F[k+1],end+F[k+1])), eye=uniform(camera.position)
      const stand=numbers(new Float32Array(4*OWN*plants.length),OWN,plants.length)
      for (const [what,range] of Object.entries(level)) {
        const onCard=big&&what==='leaf'&&!(needles&&(nearLeaves?k<3:k<sprayed))
        const waits=later&&lateForms.includes(k), g=waits?null:k>last?rough&&fresh&&what==='wood'?stick(shapes[what]):rough&&k===N-1?thinner(shapes[what],what==='leaf',.25,1.92):thinner(shapes[what],what==='leaf'):lowly?grown(lowly[k][what]):fresh?grown(fresh.levels[k][what]):packed?made(blob[k][what]):slim?alike(blob[k][what]):part(blob,range)
        if (k>=last) shapes[what]=g
        if (together) {
          if (!k&&only==='shoots') continue
          const isFar=k>1&&!!broadFar, end2=end+F[k+1]
          if (later) mine.pieces.push(null)
          pieces.push({late:waits?{melts:range.melts}:null,big:onCard,key:what==='leaf'?(onCard?of_:leaf)+(onCard?'-big':isFar?'-far':''):'wood '+s.bark,what,g,kind,k,leaf:onCard?of_:leaf,sheet:onCard?card:isFar?broadFar:sheet,tilt:onCard?cardTilt:isFar?broadFarTilt:tilt,bark,relief,casts:small?k<2:k<4,ahead:k>=4,
            grain:onCard&&!needles&&fresh?.grain?[fresh.grain[k]??fresh.grain.at(-1),fresh.grain[k+1]??fresh.grain[k]??fresh.grain.at(-1)]:null,
            corners:what==='leaf'?(range.i/range.n>2.4?9:range.i/range.n>1.7?6:4):0,limits:[k>least?start-F[k]:-2,k>least?start+F[k]:-1,end-F[k+1],end2],plants,from:k>least?start-F[k]-2:-1,to:end2+2,tall:s.height,wide:s.width})
          if (later) mine.pieces[mine.pieces.length-1]=pieces.at(-1)
          continue
        }
        const there=stood(stand,s.height,s.width/2,what==='leaf'?(range.i/range.n>2.4?9:range.i/range.n>1.7?6:4):0,feet)
        const m=what==='leaf'?leafMaterial(onCard?of_:leaf,onCard?card:k>1&&broadFar||sheet,onCard?cardTilt:k>1&&broadFarTilt||tilt,limits,eye,null,null,there,onCard):barkMaterial(bark,relief,limits,eye,/^math.+[^k]$/.test(leaf)||leaf==='mathoakf',there)
        const mesh=new T.Mesh(g,m)
        mesh.name=`Nitobe ${kind} ${what} ${k}`
        mesh.boundingSphere=new T.Sphere()
        mesh.castShadow=small?k<2:k<4
        mesh.receiveShadow=true
        mesh.count=0
        mesh.visible=false
        if (!k&&only==='shoots') continue
        group.add(mesh)
        list.push({mesh,plants,from:k?start-F[k]-2:-1,to:end+F[k+1]+2,ids:0,stand,n:1,ahead:k>=4,tall:s.height,wide:s.width})
      }
      if (!k && twigs && later) {
        // One mesh of shoots for all kinds with the same leaves; the limbs take one of a few places while the kind is at hand.
        let shoots=shootMeshes.get(leaf)
        if (!shoots) {
          const laid=laidReady(ten)
          laid.eye.value=camera.position
          const mesh=new T.Mesh(ten.geometry,leafMaterial(leaf,sheet,tilt,limits,eye,laid,bark))
          Object.assign(mesh,{name:'Trees '+leaf+' shoots',castShadow:false,receiveShadow:true,frustumCulled:false,visible:false})
          mesh.userData.parts=[]
          group.add(mesh)
          shootMeshes.set(leaf,shoots={mesh,entries:[]})
        }
        const e={casts:0,mesh:shoots.mesh,plants,from:Infinity,to:end+F[1]+2,ids:0,shared:true,n:twigs.n,tall:s.height,wide:s.width,here:[],shape:ten.geometry,own:twigs.own,limbs:null,feet,ready:true,ten,parts:[]}
        shoots.entries.push(e)
        list.push(e)
        close.push(e)
        Object.assign(mine,{shoots:e,wood:{bark,relief,trunk:s.trunk,limits,eye,feet}})
      } else if (!k && twigs) {
        const ready=worked&&twigs.own, laid=ready?laidReady(ten):laidOut(ten,twigs,s.height,s.width/2,feet)
        if (ten.flowers) for (const f of ten.flowers) if (!f.group.parent) group.add(f.group)
        laid.eye.value=camera.position
        for (const [what,shape,m,n] of [['shoots',ten.geometry,leafMaterial(leaf,sheet,tilt,limits,eye,laid,bark),twigs.n],['limbs',limbShapes[0],limbMaterial(blooming&&leaf==='mathcherry'?{...limbs,blossom:true}:limbs,s.trunk,twigs.stand,true,bark,relief,limits,eye,s.height,s.width/2),limbs.thick],['branches',limbShapes[1],limbMaterial(blooming&&leaf==='mathcherry'?{...limbs,blossom:true}:limbs,s.trunk,twigs.stand,false,bark,relief,limits,eye,s.height,s.width/2),limbs.thin]]) {
          const mesh=new T.Mesh(shape,m)
          mesh.name=`Nitobe ${kind} ${what}`
          if (only==='cards'&&what==='shoots') continue
          mesh.boundingSphere=new T.Sphere()
          mesh.castShadow=mesh.receiveShadow=true
          mesh.count=0
          mesh.visible=false
          group.add(mesh)
          const e={mesh,plants,from:-1,to:end+F[1]+2,ids:0,stand:twigs.stand,n,tall:s.height,wide:s.width}
          if (twigs.own) {mesh.frustumCulled=false;close.push(Object.assign(e,{here:[],shape,own:what==='shoots'?twigs.own:null,limbs:what==='limbs'?limbs.sets?.slice(0,2):what==='branches'?limbs.sets?.slice(2):null,feet,ready:ready&&what==='shoots',ten,parts:mesh.userData.parts=[]}))}
          list.push(e)
        }
      }
    })
  }))
  if (worked&&!strong) crowded(close.filter(e=>e.ready))
  const gatherings=together?gather(pieces,known,camera):[]
  for (const {mesh,entries,near} of gatherings) {group.add(mesh);if (near) group.add(near.mesh);list.push(...entries)}
  // Low on a phone the stand-in casts for every tree nearer than itself, also for kinds that never call show() below.
  const light=new Set(mobile?[]:pieces.filter(q=>q.shade&&!q.late).map(q=>q.plants))
  for (const e of close) if (light.has(e.plants)) e.casts??=1
  for (const q of pieces) if (q.shade) {
    const {entry}=q, e={...entry,from:-1,to:rough||light.has(q.plants)?entry.from:-1,casts:q.shade,ways:[],here:[],ahead:false,get start(){return entry.start},get count(){return entry.count}}
    q.stand=e
    q.of.entries.push(e)
    list.push(e)
  }
  if (SQUARE) for (const plants of new Set(gatherings.flatMap(g=>g.entries.map(e=>e.plants)))) {
    const {tall,wide}=gatherings.flatMap(g=>g.entries).find(e=>e.plants===plants), at=new T.Vector3()
    for (const q of plants) {
      if (q.slot) continue
      const r=wide*Math.hypot(q.row[4],q.row[5])*.85+1.5
      q.square=squareOf(q)
      q.square.box.expandByPoint(at.set(q.x-r,q.y-1,q.z-r)).expandByPoint(at.set(q.x+r,q.y+tall*q.row[3]*1.1+1,q.z+r)).getBoundingSphere(q.square.ball)
    }
  }
  for (const {entries} of gatherings) entries.sort((a,b)=>a.level-b.level)
  if (worked) roomFor(close.filter(e=>e.ready))
  // The kinds whose near forms come and go.
  const placesFor=()=>{
    const [{wood:w}]=lately.filter(m=>m.wood), t=texture_=>uniformTexture(texture_), empty=()=>numbers(new Float32Array(4*128),128,1)
    for (let i=0;i<PLACES;i++) {      // empty until a kind comes near
      const at={kind:null,bark:t(w.bark),relief:t(w.relief),table:t(empty()),stand:t(numbers(new Float32Array(4*OWN*STANDS),OWN,STANDS)),feet:t(empty()),numbers:[]}
      at.entries=[[limbShapes[0],true],[limbShapes[1],false]].map(([shape,round])=>{
        const mesh=new T.Mesh(shape,limbMaterial({thick:1,thin:1,table:at.table,feet:at.feet,numbers:at.numbers},w.trunk,at.stand,round,at.bark,at.relief,w.limits,w.eye,10,5))
        Object.assign(mesh,{name:'Trees at hand '+(round?'limbs':'branches')+' '+i,castShadow:false,receiveShadow:true,frustumCulled:false,visible:false})
        mesh.userData.parts=[]
        mesh.boundingSphere=new T.Sphere()
        group.add(mesh)
        const e={casts:0,mesh,plants:[],away:[],from:-1,to:0,ids:0,stand:at.stand.value,most:STANDS,n:1,tall:1,wide:1,here:[],shape,own:null,limbs:null,feet:null,ready:false,ten:null,parts:mesh.userData.parts}
        list.push(e)
        close.push(e)
        return e
      })
      limbPlaces.push(at)
    }
  }
  if (lately.some(m=>m.wood)) placesFor()
  const forms=lately.length?nearForms(lately.map(m=>{
    const entries=m.pieces.map(q=>({q,e:q.entry,from:q.from}))
    let at=null
    return {kind:m.kind,plants:m.plants,until:m.until,room:m.shoots&&(()=>!!at||limbPlaces.some(p=>!p.kind)),grow:only=>growTree(m.kind,m.recipe,only),
      take(k,made) {
        if (!k&&m.shoots) {
          at=limbPlaces.find(p=>!p.kind)
          if (!at) return false
          at.kind=m.kind
          const o=ordered(made.limbs), {wood:w,shoots}=m
          Object.assign(shoots.own,clustered(made.twigs.data,made.twigs.n))
          at.table.value=numbers(o.data,3072,o.rows)
          at.feet.value=m.feet
          at.bark.value=w.bark
          at.relief.value=w.relief
          for (const u of at.numbers) {u.n.value=u.round?o.thick:o.thin;u.begins.value=u.round?0:o.thick;u.H.value=shoots.tall;u.R.value=shoots.wide/2;u.stem.value=Math.min(.11,w.trunk*.6)}
          at.entries.forEach((e,i)=>Object.assign(e,{plants:m.plants,away:m.plants.away,to:shoots.to,n:i?o.thin:o.thick,limbs:i?o.sets.slice(2):o.sets.slice(0,2),tall:shoots.tall,wide:shoots.wide,ids:NaN}))
          shoots.from=-1
          shoots.ids=NaN
        }
        for (const q of m.pieces) if (q.k===k&&q.late&&!(rough&&m.round&&q.what==='leaf')) q.of.near.set(q,made.levels[k][q.what])
      },
      drop(k) {
        if (!k&&m.shoots&&at) {
          at.table.value.dispose()
          at.table.value=numbers(new Float32Array(4*128),128,1)
          for (const e of at.entries) Object.assign(e,{plants:[],away:[],limbs:null,ids:NaN})
          at.kind=at=null
          Object.assign(m.shoots.own,{data:null,groups:null})
          m.shoots.from=Infinity
          m.shoots.ids=NaN
          for (const q of m.plants) q.balls=null
        }
        for (const q of m.pieces) if (q.k===k&&q.late) q.of.near.set(q,null)
      },
      show(first) {
        // Low on a phone: the crown of a broadleaf at hand is the form 2, its wood the form 1. Both share a row in the table of forms.
        const own=q=>rough&&m.round&&q.what==='leaf'?Math.max(first,2):first, firsts=new Set(entries.map(({q})=>own(q)))
        for (const {q,e,from} of entries) {
          const f=own(q)
          e.from=q.k<f?Infinity:q.k===f&&f?-1:from
          e.ids=NaN
          q.of.shown(q,f>0&&firsts.has(q.k))
          if (q.stand) {q.stand.to=f<q.k?from:-1;q.stand.ids=NaN}
        }
      }}
  })):null
  const last=new T.Vector3(Infinity,0,0), looked=new T.Vector3(), look=new T.Vector3()
  // What is far and behind the camera is left out: the list follows the view in steps of five degrees, fifteen to spare.
  const inView=()=>{
    camera.getWorldDirection(look)
    const level=Math.hypot(look.x,look.z), half=Math.atan(Math.tan(camera.fov*Math.PI/360)*(rough?camera.aspect:Math.max(1,camera.aspect)))+.26
    if (level<.6 || half>1.5) return null
    return [look.x/level,look.z/level,Math.cos(half)]
  }
  for (const e of list) e.away??=e.plants.away||=new Float32Array(e.plants.length)
  const sets=[...new Set(list.map(e=>e.plants))].filter(p=>p.length), ahead=list.filter(e=>e.ahead), ball=new T.Sphere()
  const choose=(e,at,view)=>{
    const here=[], {plants,away,from,to}=e, {slots}=plants
    let ids=1
    for (let i=0;i<away.length;i++) {
      const d=away[i]
      if (!(d>from&&d<to)) continue
      if (slots && d-plants[i].row[23]>plants[i].row[27]*1.03+2) continue
      if (view) { const q=plants[i];if ((q.x-at.x)*view[0]+(q.z-at.z)*view[1]<view[2]*(d-q.row[23])) continue }
      here.push(i)
      ids=Math.imul(ids,31)+i+1|0
    }
    if (here.length) ids=ids*4096+here.length; else ids=0
    if (ids===e.ids && !plants.fresh) return false
    e.ids=ids
    if (e.parts) e.here=here
    if (e.shared) return true
    if (here.length>e.most) here.sort((a,b)=>away[a]-away[b]).length=e.most
    if (e.of) {
      e.here=here
      e.of.fresh=true
      // Trees of a kind stand all round the walker, and one ball round them all is always in view: a ball for each direction.
      const ways=new Map()
      if (SQUARE && from>=SQUARED) {
        for (const i of here) {
          const {square}=plants[i]
          if (!square) { aside(i);continue }
          let q=ways.get(square)
          if (!q) ways.set(square,q={ball:square.ball,square,away:away[i],here:[]})
          q.here.push(i)
          q.away=Math.min(q.away,away[i])
        }
        e.ways=[...ways.values()].sort((a,b)=>a.away-b.away)
        return true
      }
      for (const i of here) aside(i)
      e.ways=[...ways.values()]
      return true
      function aside(i) {
        const {x,y,z,row}=plants[i], up=e.tall*row[3]/2, way=here.length>1?Math.floor((Math.atan2(z-at.z,x-at.x)/Math.PI+1)*WAYS/2)%WAYS:0
        let q=ways.get(way)
        if (!q) ways.set(way,q={ball:new T.Sphere().makeEmpty(),here:[]})
        q.here.push(i)
        ball.center.set(x,y+up,z)
        ball.radius=Math.hypot(up,e.wide*Math.hypot(row[4],row[5])*.85)+1
        q.ball.union(ball)
        q.away=Math.min(q.away??Infinity,away[i])
      }
    }
    const {stand,n}=e, all=e.mesh.boundingSphere.makeEmpty()
    here.forEach((i,j)=>{const {x,y,z,row}=plants[i], up=e.tall*row[3]/2;stand.image.data.set(row,4*OWN*j);ball.center.set(x,y+up,z);ball.radius=Math.hypot(up,e.wide*Math.hypot(row[4],row[5])*.85)+1;all.union(ball)})
    stand.needsUpdate=true
    e.mesh.count=here.length*n
    show(e.mesh,here.length>0)
    return true
  }
  // In a fast flight one new kind of tree after the other: three.js writes the shader of each when it is first drawn, 7 ms and more, and
  // several of them in one picture were a jerk.
  let since=0, hurried=false
  const unmet=new Set()
  function show(mesh,on) {
    unmet.delete(mesh)
    if (on && hurried && !mesh.userData.met) {unmet.add(mesh);on=false}
    else if (on) mesh.userData.met=true
    mesh.visible=on
  }
  // On a phone the choice is made over a few pictures, 2 ms in each: all of it at once was 20 to 45 ms every 1.2 m of the way.
  // The lists go to the card together at the end, and the forms overlap by far more than is walked meanwhile.
  let under=null, moved=false
  const SLICE=2, spot=new T.Vector3()
  const go=until=>{
    while (!under.next().done) if (performance.now()>until) return false
    under=null
    return true
  }
  let flowers=null
  const flowersAtHand=()=>{flowers??=[...new Set(close.map(e=>e.ten))].flatMap(t=>t?.flowers||[]);for (const f of flowers) f.choose(camera,shootTable.blocks,standsAt)}
  const follow=at=>{
    if (blooming) flowersAtHand()
    camera.getWorldDirection(look)
    let shown=paced(camera)
    if (under) {
      if (!forms?.changed(true) && !(pools && pool.changed) && at.distanceToSquared(spot)<9 && walking()) {
        if (!go(performance.now()+SLICE)) return shown
        const all=moved||shown
        moved=false
        return all
      }
      go(Infinity)
    }
    for (const mesh of unmet) {hurried=false;show(mesh,true);shown=true;break}
    let whole=!mobile || !walking()
    if (forms?.changed()) {last.x=Infinity;whole=true}
    if (pools && pool.changed) { pool.changed=false;last.x=Infinity;whole=true }
    // In a fast flight every third metre is enough: a form melts over 28 and more.
    const now=performance.now(), way=last.distanceToSquared(at), quick=way>1.5&&way<9&&way/(now-since)**2>2e-4
    if (way<1.5||quick) {
      if (ahead.length && look.dot(looked)<.996) { looked.copy(look);const view=inView();for (const e of ahead) choose(e,at,view);settle(gatherings) }
      return shown
    }
    hurried=way/(now-since)**2>2e-4 && way<1600
    last.copy(at)
    since=now
    looked.copy(look)
    spot.copy(at)
    moved=moved||shown
    under=steps(spot,whole ? null : performance.now())
    if (!go(whole || way>=9 ? Infinity : performance.now()+SLICE)) return shown
    const all=moved
    moved=false
    return all
  }
  function* steps(at) {
    let changed=false, hurry=false
    for (const own of sets) {
      for (let i=0;i<own.length;i++) own.away[i]=Math.hypot(own[i].x-at.x,own[i].z-at.z)+own[i].row[23]
      yield
    }
    lap('trees: distances')
    if (streams) {
      followTrees(camera)
      yield
      forms?.follow()
      // A form that was let go is gone at once: then the rest of the choice belongs into this picture.
      hurry=!!forms?.changed(true)
    }
    lap('trees: near forms')
    if (!hurry) yield
    camera.getWorldDirection(look)
    const view=inView()
    for (const e of list) {
      if (choose(e,at,e.ahead?view:null) && !e.ahead) changed=true
      if (!hurry) yield
    }
    lap('trees: choosing')
    settle(gatherings)
    lap('trees: lists')
    const waiting=[]
    if (byCard&&!shootTable.made&&shootTable.size) allBlocks()
    for (const e of close) if (e.ready) {
      const now=new Set(e.here.map(i=>e.plants[i]))
      shootTable.blocks=shootTable.blocks.filter(b=>b.e!==e||now.has(b.q)||(b.q.block=null))
      for (const q of now) if (!q.block) waiting.push([e,q])
    }
    if (waiting.some(([e,q])=>!(q.block=blockFor(e,q)))) {
      // Room enough, but in pieces: put them together anew.
      allBlocks()
      for (const e of shootTable.close) if (!close.includes(e)) nearParts(e,camera.position)
    }
    if (byCard) shootsPlaced()
    for (const e of close) {nearParts(e,camera.position);show(e.mesh,e.parts.length>0)}
    if (blooming) flowersAtHand()
    if (pools) for (const {plants} of pool.kinds.values()) plants.fresh=false
    for (const {mesh,entries} of shootMeshes.values()) {const all=mesh.userData.parts;all.length=0;for (const e of entries) all.push(...e.parts);mesh.visible=all.length>0}
    lap('trees: shoots')
    if (changed) moved=true
  }
  // For a loading screen: the near forms of the trees round this place are there.
  follow.settled=at=>{follow(at);return forms?forms.settled():Promise.resolve()}
  if (forms) globalThis.treeForms=forms.state
  if (address.has('inspect') && pools) globalThis.treeShots=renderer=>import('./wood-shots.js').then(m=>m.shoot({renderer,camera,gatherings,known,pool}))
  if (address.has('inspect')) (globalThis.treeLists??=[]).push(list)      // for the measuring scripts
  return follow
}

const whole=address.get('nitobe')==='whole', unzipped=async name=>new Response((await get(name,'blob')).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
async function floor(scene) {
  const [data,...maps]=await Promise.all([whole?get('ground.bin','arrayBuffer'):unzipped('floor.bin'),...['moss','gravel','litter'].flatMap(k=>[picture(k+(whole?'.png':'.webp'),true),picture(k+(whole?'-n.png':'-n.avif'),false)])])
  const [n,i]=new Uint32Array(data,0,2), g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(data,8,3*n),3))
  g.setAttribute('normal',new T.BufferAttribute(new Float32Array(data,8+12*n,3*n),3))
  g.setAttribute('mixture',new T.BufferAttribute(new Uint8Array(data,8+24*n,4*n),4,true))
  g.setIndex(new T.BufferAttribute(new Uint32Array(data,8+28*n,i),1))
  const [moss,mossN,gravel,gravelN,litter,litterN]=maps
  const m=new T.MeshStandardNodeMaterial({roughness:.95,metalness:0})
  const q=positionWorld.xz, w=attribute('mixture','vec4')
  const a=texture(moss,q.div(2.1)), a2=texture(moss,vec2(q.y,q.x.negate()).div(7.3)), b=texture(gravel,q.div(1.05)), c=texture(litter,q.div(1.6)), c2=texture(litter,vec2(q.y,q.x).div(5.1))
  // The taller material wins where two meet: moss creeps between the stones.
  const patch=a2.g.sub(.10).mul(3.2)
  const sm=w.x.add(patch.mul(.35)), sg=w.y.add(b.g.sub(.12).mul(1.1)), sl=float(1).sub(w.x).sub(w.y).add(patch.mul(-.5))
  const top=sm.max(sg).max(sl).sub(.16)
  const x=sm.sub(top).max(0), y=sg.sub(top).max(0), v=sl.sub(top).max(0), all=x.add(y).add(v)
  const green=a.rgb.mul(a2.rgb.div(vec3(.085,.105,.016)).clamp(.5,1.7)).mul(vec3(.92,1.16,1.0))
  // Bare humus shows through the forest's own moss.
  const humus=mix(c.rgb,green.mul(.72),smoothstep(.10,.17,c2.r.add(a2.g.mul(.55))).mul(.75)).mul(c2.r.mul(6).add(.72))
  const wet=smoothstep(76.30,76.55,positionWorld.y).mul(.55).add(.45)
  m.colorNode=vec4(green.mul(x).add(b.rgb.mul(vec3(1.12,1.06,1.0)).mul(y)).add(humus.mul(v)).div(all).mul(wet),1)
  const bump=texture(mossN,q.div(2.1)).xy.mul(x).add(texture(gravelN,q.div(1.05)).xy.mul(y)).add(texture(litterN,q.div(1.6)).xy.mul(v)).div(all).sub(.5).mul(2.3)
  m.normalNode=transformNormalToView(attribute('normal','vec3').add(vec3(bump.x,0,bump.y)).normalize())
  m.aoNode=varying(w.z.mul(.85).add(.25))
  m.maskNode=noise.lessThan(varying(w.w).mul(1.05))
  m.polygonOffset=true
  m.polygonOffsetFactor=m.polygonOffsetUnits=-1
  const mesh=new T.Mesh(g,m)
  mesh.name='Nitobe ground'
  mesh.receiveShadow=true
  scene.add(mesh)
}

async function water(scene) {
  const {pond,levels,split}=await get('site.json','json')
  const [[ax,az],[bx,bz]]=split, below=(x,z)=>(z-az)*(bx-ax)-(x-ax)*(bz-az)>0
  const c=pond.reduce((s,q)=>[s[0]+q[0]/pond.length,s[1]+q[1]/pond.length],[0,0])
  const wide=(ring,r)=>ring.map((q,i)=>{const a=ring[(i+ring.length-2)%ring.length],b=ring[(i+2)%ring.length],l=Math.hypot(b[0]-a[0],b[1]-a[1])||1;return [q[0]+(b[1]-a[1])/l*r,q[1]-(b[0]-a[0])/l*r]})
  const area=pond.reduce((s,q,i)=>{const n=pond[(i+1)%pond.length];return s+q[0]*n[1]-n[0]*q[1]},0)
  const ring=wide(pond,area>0?.9:-.9), up=[]
  const mirrors=!rough      // Low on a phone: the plain sheet with the sky in it, no second picture of the garden
  levels.forEach((level,k)=>{
    const part=ring.filter(([x,z])=>below(x,z)===!!k), shape=new T.Shape(part.map(([x,z])=>new T.Vector2(x,-z)))
    const g=new T.ShapeGeometry(shape).rotateX(-Math.PI/2)
    const still=mirrors?new T.MeshStandardNodeMaterial({color:new T.Color(.045,.060,.030),roughness:.12,metalness:0}):new T.MeshLambertNodeMaterial()
    // No mirror: dark water with the far bank drawn upside down by a few waves over the direction of the look, trees in uneven columns, the
    // light sky above them. A reflected ray rises as steeply as the look goes down. Lit by the scene, so the night stays dark.
    if (!mirrors) {
      const q=positionWorld.xz, away=positionWorld.sub(cameraPosition), flat=away.xz.length().max(.5)
      const ripple=q.dot(vec2(2.5,1.9)).add(time.mul(.9)).sin().add(q.dot(vec2(-2.6,4.5)).add(time.mul(1.3)).sin().mul(.6)).add(q.dot(vec2(1.9,-9.5)).add(time.mul(1.9)).sin().mul(.35))
      const turn=away.x.atan(away.z).add(ripple.mul(.006)), rise=away.y.negate().div(flat).add(ripple.mul(.012))
      const crown=turn.mul(23).sin().mul(.5).add(turn.mul(61).add(1.7).sin().mul(.3)).add(turn.mul(143).add(.6).sin().mul(.2)), top=crown.mul(.16).add(.42)
      const sky=smoothstep(top.sub(.10),top.add(.10),rise)
      const facing=away.y.negate().div(away.length()).saturate(), fresnel=facing.oneMinus().pow(5).mul(.98).add(.02)
      const seen=mix(mix(vec3(.022,.030,.014),vec3(.058,.074,.030),crown.mul(.5).add(.5)),vec3(.30,.36,.42),sky)
      still.colorNode=vec3(.030,.038,.017).mul(fresnel.oneMinus()).add(seen.mul(fresnel.mul(.92).add(.03)))
    }
    const plain=new T.Mesh(g,still)
    plain.position.y=level
    plain.receiveShadow=mirrors
    plain.visible=!mirrors
    scene.add(plain)
    if (!mirrors) return
    const mirror=reflector({resolutionScale:.6,generateMipmaps:false,bounces:false})
    mirror.target.rotateX(-Math.PI/2)
    const {reflector:own}=mirror, draws=own.updateBefore
    // The garden lies behind a wall of trees. The coarse ground under the real one, the beach with the sea and the cars on the parkades were drawn
    // in the pond all the same, and their shaders for it, made when the pond came into view, stopped an iPhone for ten seconds.
    own.updateBefore=function(frame) {return lean(scene,()=>draws.call(this,frame),/^(Base SEC_|Parked |Shore |Open sea|Shield )/)}
    mirror.target.position.y=level
    scene.add(mirror.target)
    const m=new T.MeshLambertNodeMaterial()
    const q=positionWorld.xz, d=positionView.length()
    const wave=(s,a,b,v)=>q.dot(vec2(a,b)).mul(s).add(time.mul(v)).sin()
    const calm=float(1).div(d.mul(.06).add(1))
    const slope=vec2(wave(3.1,.8,.6,.9).add(wave(5.3,-.5,.86,1.3).mul(.6)).add(wave(9.7,.2,-.98,1.9).mul(.35)),
      wave(2.7,-.7,.7,.8).add(wave(6.1,.9,.42,1.2).mul(.6)).add(wave(11.3,-.8,.6,2.2).mul(.3))).mul(.0042).mul(calm)
    mirror.uvNode=mirror.uvNode.add(slope)
    const facing=positionViewDirection.dot(cameraViewMatrix.mul(vec4(slope.x.mul(3),1,slope.y.mul(3),0)).xyz.normalize()).saturate()
    const fresnel=facing.oneMinus().pow(5).mul(.98).add(.02)
    // Still water of a garden pond: brown green, a metre of it hides the bed.
    m.colorNode=vec4(vec3(.042,.054,.021).mul(fresnel.oneMinus()),1)
    m.emissiveNode=mirror.rgb.mul(fresnel.mul(.92).add(.012))
    const mesh=new T.Mesh(g,m)
    mesh.position.y=level
    mesh.name='Nitobe water '+k
    mesh.receiveShadow=true
    mesh.renderOrder=3
    scene.add(mesh)
    // Each mirror draws the campus again: from afar the plain sheet takes its place.
    mesh.userData.far=at=>{const off=Math.hypot(at.x-c[0],at.y-level,at.z-c[1])>160;plain.visible=off;mesh.visible=!off}
    up.push(mesh)
  })
  return up
}

async function things(scene) {
  const {scene:model}=await (whole?new GLTFLoader().loadAsync(base+'things.glb'):new GLTFLoader().parseAsync(await unzipped('things.bin'),''))
  model.position.set(-415,0,65)
  model.name='Nitobe things'
  model.traverse(o=>{
    if (!o.isMesh) return
    o.castShadow=!/water/i.test(o.material.name)
    o.receiveShadow=true
  })
  scene.add(model)
  model.updateMatrixWorld(true)
}

// The nine maples and the bushes of the old garden model come with the street tiles: leave them out.
const seen=new WeakSet()
function thin(scene) {
  scene.traverse(o=>{
    if (!o.isMesh || seen.has(o) || !/^\.\/props\/(1_-9_1|1_-10_1|2_-18_)/.test(o.name) || !o.geometry.index) return
    seen.add(o)
    const {position:P,finish:F}=o.geometry.attributes, I=o.geometry.index, a=I.array
    let k=0
    for (let i=0;i<a.length;i+=3) {
      const v=a[i], [r,g,b]=[F.array[4*v],F.array[4*v+1],F.array[4*v+2]]
      const leaf=Math.max(Math.abs(r-g),Math.abs(g-b),Math.abs(r-b))>18
      if (leaf && inGarden(P.getX(v),P.getZ(v))) continue
      a[k]=a[i];a[k+1]=a[i+1];a[k+2]=a[i+2];k+=3
    }
    a.fill(0,k)
    I.needsUpdate=true
  })
}

// The bank of the campus terrain runs flat into the pond, above this water. Sink it inside the pond's outline.
function sink(scene,{pond,levels,split}) {
  const [[ax,az],[bx,bz]]=split
  const box=[Math.min(...pond.map(q=>q[0])),Math.max(...pond.map(q=>q[0])),Math.min(...pond.map(q=>q[1])),Math.max(...pond.map(q=>q[1]))]
  // The sides of the outline by the metre of z they cross: asked side by side for every corner of the ground, this held a flight up for 0.4 s.
  const rows=Array.from({length:Math.floor(box[3]-box[2])+1},()=>[])
  pond.forEach(([a,b],i)=>{
    const [c,d]=pond[(i||pond.length)-1]
    for (let r=Math.floor(Math.min(b,d)-box[2]);r<=Math.floor(Math.max(b,d)-box[2]);r++) rows[r].push([a,b,c,d])
  })
  const wet=(x,z)=>{
    if (x<box[0]||x>box[1]||z<box[2]||z>box[3]) return false
    let odd=false
    for (const [a,b,c,d] of rows[Math.floor(z-box[2])] ?? []) if ((b>z)!==(d>z) && x<(c-a)*(z-b)/(d-b)+a) odd=!odd
    return odd
  }
  scene.traverse(o=>{
    if (!o.isMesh || seen.has(o) || !/^(Base )?SEC_003_012/.test(o.name)) return
    const P=o.geometry.attributes.position
    if (!P?.array) return
    seen.add(o)
    const at=new T.Vector3(), back=o.matrixWorld.clone().invert()
    let n=0
    // The old blue surface reaches past the outline: under the pond with it. The triangles stay, baked light counts them.
    const F=o.geometry.attributes.finish
    for (let i=0;i<P.count;i++) {
      at.fromBufferAttribute(P,i).applyMatrix4(o.matrixWorld)
      const old=F?.getX(i)===18&&inGarden(at.x,at.z)
      if (!old && !wet(at.x,at.z)) continue
      const level=levels[(at.z-az)*(bx-ax)-(at.x-ax)*(bz-az)>0?1:0]-(old?1.1:.42)
      if (at.y<=level) continue
      at.y=level
      at.applyMatrix4(back)
      P.setY(i,at.y)
      n++
    }
    if (n) P.needsUpdate=true
  })
}

export async function createNitobe(scene,camera,trees) {
  const trunks=[], site=await get('site.json','json')
  const [update,,pond]=await Promise.all([plants(scene,camera,trunks),floor(scene),water(scene),things(scene).catch(e=>console.warn('No things yet',e))])
  const others=trees.also
  trees.also=(x,z)=>others?.(x,z)||x>-475&&x<-335&&trunks.some(([a,b,r])=>(x-a)**2+(z-b)**2<r)
  let next=0
  return at=>{
    const now=performance.now()
    if (now>next) { next=now+700; thin(scene); sink(scene,site) }
    for (const sheet of pond) sheet.userData.far(at)
    return update(at)
  }
}
