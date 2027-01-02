// The season of the whole site is one number: 0 spring, 1 summer (the page as it always was), 2 late autumn. Trees, lawn and ground read it on the
// card, so a change of it makes no shader and builds no tree. A second number and a circle let a season run over the campus as a wave:
// inside the circle the new one, outside the one before. Only with ?season=1.6 in the address; without it nothing of this is in any shader.
// What is baked (sky and bounce light) stays that of summer.
import { Vector2, Vector4 } from 'three/webgpu'
import { Fn, If, atan, cameraProjectionMatrix, float, hash, int, length, mat4, mix, positionWorld, select, smoothstep, uint, vec2, vec3, vec4 } from 'three/tsl'
import { uniformArray } from './gpu-uniform.js'
import { calm, leafedAt, season, seasonAt, seasonNear, seasons, slider, treeSeasonAt } from './season-change.js'
export { season, seasons }

const query=new URLSearchParams(globalThis.location?.search ?? '')
const clamp=v=>Math.min(2,Math.max(0,Number.isFinite(+v)&&v!==''?+v:1)), start=clamp(query.get('season') ?? 1)
export const autumnAt=xz=>seasonAt(xz).sub(1).max(0)

// A row for every kind that changes, after the trees of Vancouver in October and November (colours by eye, as sRGB).
// colour of the leaves that turn first and of the last ones | from when on they turn (0 summer, 1 late autumn) | share that has fallen at the end | when the last turn (.84)
const FRESH=[1.35,1.22,.80]
export const ROWS={
  norway:[[238,190,40],[222,138,32],.14,.42], bmaple:[[226,178,44],[196,124,38],.14,.40], redmaple:[[206,76,38],[166,40,42],.02,.35,.66],
  jmap:[[206,88,46],[176,40,62],.05,.20,1.0], vine:[[216,112,44],[180,62,48],.02,.35], gum:[[186,50,42],[128,34,48],.0,.24,.30],
  dog:[[180,66,52],[136,48,50],.06,.35], linden:[[230,192,50],[212,148,40],.12,.40], ash:[[234,196,48],[216,152,40],.06,.42],
  katsura:[[234,184,58],[226,128,54],.05,.38], birch:[[236,196,44],[218,158,38],.12,.40], cherry:[[224,146,52],[196,78,44],.06,.38],
  mag:[[196,160,54],[156,108,44],.24,.30], plane:[[204,168,54],[170,116,46],.20,.32], elm:[[248,196,40],[238,164,32],.08,.34],
  zelkova:[[224,138,42],[174,66,36],.10,.35], pin:[[206,104,38],[166,52,34],.16,.22], oak:[[180,142,52],[146,98,46],.24,.22],
  pale:[[224,146,52],[196,78,44],.06,.38], pink:[[224,146,52],[196,78,44],.06,.38],
  beech:[[218,156,50],[178,98,40],.20,.20], hornbeam:[[206,164,54],[184,126,46],.36,.22,1.0], alder:[[146,148,52],[126,112,48],.40,.35],
  // Kinds that share a model with others: by where they stand (bloom.json, from taxa.py).
  redoak:[[206,130,48],[162,84,48],.22,.20], raywood:[[168,58,52],[112,36,54],.04,.26], tulip:[[236,186,42],[206,140,38],.08,.42],
  ginkgo:[[242,204,42],[234,184,38],.22,.40], pear:[[200,84,40],[140,38,40],.34,.16], parrotia:[[230,158,46],[188,64,40],.06,.30],
  // Memorial Road: 'Akebono' as the pale ones, a little pinker.
  blush:[[224,146,52],[196,78,44],.06,.38],
}
// The same kinds in the middle of April: green of the young leaf beside that of summer, how large it is by then, how many are out; and for those that
// flower the share of flowers and their colour (linear, as they look in the sun). By eye, after what these kinds do in Vancouver; an estimate.
const APRIL={
  norway:[[3.5,2.4,.70],.48,.80], bmaple:[[3.1,2.2,.70],.52,.80], redmaple:[[3.4,.80,.95],.42,.72], jmap:[[1.9,1.25,.75],.80,1], vine:[[1.75,1.45,.65],.65,.9],
  gum:[[1.8,1.5,.65],.42,.68], linden:[[2.2,1.7,.65],.52,.8], ash:[[1.7,1.3,.7],.42,.66], katsura:[[1.9,1.40,.85],.60,.95], birch:[[2.3,1.8,.60],.58,.9],
  plane:[[1.6,1.4,.75],.45,.70], elm:[[2.4,1.8,.60],.55,.85], zelkova:[[1.8,1.4,.65],.52,.8], pin:[[4.0,2.75,.85],.38,.56], oak:[[3.8,2.75,.80],.38,.56], redoak:[[4.3,2.85,.90],.36,.54],
  beech:[[1.8,1.55,.60],.60,.85], hornbeam:[[1.7,1.5,.60],.65,.95], alder:[[1.5,1.35,.7],.65,.9], tulip:[[1.75,1.5,.60],.50,.85], ginkgo:[[1.8,1.6,.70],.48,.85],
  raywood:[[1.9,1.2,.8],.45,.7], parrotia:[[1.7,1.35,.7],.6,.9],
  dog:[[1.6,1.4,.7],.75,.9,.62,[.70,.47,.38]], mag:[[1.7,1.4,.7],.85,.85,.80,[.66,.24,.36]], pear:[[1.6,1.4,.7],.70,.92,.78,[.72,.49,.44]],
}, LEAF=[.048,.069,.021]
const KINDS=[['evergreen|mgran|rhodo|azalea|fern|iris|tuft|niwaki',null],['bmaple','bmaple'],['norway','norway'],['redmaple|redlow|colm','redmaple'],['jmap|^maple','jmap'],['vine','vine'],['gum','gum'],['dog','dog'],
  ['linden','linden'],['beech','beech'],['ash','ash'],['katsura|heart','katsura'],['weep|birch','birch'],['cherry|umb|kanzan','cherry'],['mag','mag'],['plane','plane'],['zel','zelkova'],['elm','elm'],['colo$|pin(oak)?$','pin'],
  ['colb|horn','hornbeam'],['alder','alder'],['oak[tfe]?$','redoak'],['oak|young','oak']].map(([k,v])=>[RegExp(k),v]), names=Object.keys(ROWS)
const conifer=/^(thuja|dfir|tsuga|spruce|pinus|sawara|deodar|column|sequoia|calocedrus|cedar|fir|hemlock|omorika)/
// Which cherries flower pale, which deep pink (nest/bloom.json, by where they stand); the others, elms on the same model, do not.
const blooms=new Map()
export function flowering(lists) {for (const [name,all] of Object.entries(lists)) for (const [x,z] of all) blooms.set(Math.round(x*10)+'/'+Math.round(z*10),name)}
function bloomOf(x,z) {
  const X=Math.round(x*10), Z=Math.round(z*10)
  for (const i of [0,-1,1]) for (const j of [0,-1,1]) {const b=blooms.get((X+i)+'/'+(Z+j));if (b) return b}
}
// Which row a planted kind has; 0: it stays as it is.
export function rowOf(kind,x,z) {
  const k=kind.replace(/^q/,'').replace(/_[a-d]$/,'')
  if (conifer.test(k)) return 0
  const name=KINDS.find(([r])=>r.test(k.replace(/^f(?!ern)/,'')))?.[1], bloom=name&&x!==undefined&&bloomOf(x,z)
  if (bloom&&ROWS[bloom]&&(name==='cherry'||!/^(pale|pink|blush)$/.test(bloom))) return names.indexOf(bloom)+1
  return name ? names.indexOf(name)+1 : 0
}
const light=c=>(c/255)**2.2, GAIN=+(query.get('gold') ?? .55), cells=[new Vector4(0,0,0,9),new Vector4(0,0,0,0),new Vector4(1,1,1,1)]
// The third four of a row: the green of young leaves beside that of summer, and when the last leaf turns.
cells.push(new Vector4(1,1,0,0),new Vector4(1,1,1,0))
for (const [name,[a,b,from,falls,last=.84]] of Object.entries(ROWS)) {
  const [fresh=FRESH,size=.55,out=1,flowers=0,colour=LEAF]=APRIL[name] ?? []
  cells.push(new Vector4(...a.map(c=>light(c)*GAIN),from),new Vector4(...b.map(c=>light(c)*GAIN),falls),new Vector4(...fresh,last),new Vector4(size,out,flowers,0),new Vector4(...colour.map((c,i)=>c/LEAF[i]),0))
}
const rows=seasons ? uniformArray(cells,'vec4') : null
// The number of the row rides on the red of the tree's own colour, which never reaches 8: so every form of a tree, near or far, knows it.
export const marked=(red,kind,x,z)=>seasons ? red+8*rowOf(kind,x,z) : red
export const how=c=>c.dot(vec3(.25,.65,.10))
// How light the picture of a leaf is, with its dye; measured. So that the colours above come out as they stand there.
const LIGHT={mathash:.057,mathbirch:.079,mathcherry:.061,mathdog:.062,mathelm:.096,mathheart:.063,mathjmap:.074,mathlinden:.062,mathmag:.056,mathmaple:.05,mathnorway:.052,mathoakf:.06,mathpin:.052,mathplane:.064,mathvine:.078,mathyoung:.05}
export const lightOf=leaf=>1/(LIGHT[leaf] ?? .06)

// For the corners. raw: the tree's own colour with its row; root: where it stands; grain: a number from 0 to 1 that a leaf (or a card) has for itself.
// green: what is left of the summer colour; gold: red and green of the autumn colour; keep: how much of a card is still there; leaf: how large a single leaf is.
// bloom: for cherries. One number says what hangs there: below 0 a flower of that size, above 0 a leaf; the flower of a place is gone before its leaf
// begins. spot: {at: where the leaf is, outer: 0 deep in the crown to 1 at its skin}. pick: 0 leaf, 1 pale, 2 pink; off: where its pictures lie in those of mathbloom (bloom_files.py).
const WHILE=.13, YOUNG=.55, is=(row,name)=>row.equal(names.indexOf(name)+1)
// Kinds with many small leaves. Strong computers show more of them at a distance, each smaller (nitobe.js): as far as from so many metres all, this large.
// The shoots of a Japanese maple lie in flat layers: how much wider and lower than they are drawn.
export const SMALL={far:1.75,size:.72,layer:vec3(.75,-.5,.75)}
export const fineRow=red=>[names.indexOf('jmap')+1,names.indexOf('hornbeam')+1].includes(Math.floor(red/8))
// The flowers of a cherry sit in dense tufts along its limbs, with sky between: what a place in a crown has of them.
const tuft=(at,row)=>{
  const w=at.dot(vec3(3.9,2.3,-1.7)).sin().add(at.dot(vec3(-1.9,3.1,4.1)).add(1.3).sin()).add(at.dot(vec3(2.7,-3.7,2.9)).add(4.1).sin()).add(at.dot(vec3(7.1,5.3,-6.3)).sin().mul(.5))
  return smoothstep(-.14,.14,w.add(select(is(row,'blush'),.80,1.35)))
}
// For the flowers at hand (bloom-near.js): is there a tuft where this shoot stands; and the light and hue of its petals.
export const tuftAt=(at,red)=>{const row=red.div(8).floor();return is(row,'pink').or(tuft(at,row).greaterThan(.5))}
const BLUSH=vec3(1.03,.89,.935)
export const petalOf=(red,g,b)=>vec3(how(vec3(red.mod(8),g,b))).mul(select(is(red.div(8).floor(),'blush'),BLUSH,vec3(1)))
// In summer at rest all of it is known beforehand, and the vertices of the leaves, the dearest of the page, are spared it.
export function dressed(raw_,root_,grain_,spot_,bloom=false) {
  const all=Fn(()=>{
    const raw=vec3(raw_).toVar(), root=vec3(root_).toVar(), grain=float(grain_).toVar(), spot=spot_ ? {...spot_,at:vec3(spot_.at).toVar(),outer:spot_.outer===undefined ? undefined : float(spot_.outer).toVar()} : spot_
    const a=vec4(raw.x.mod(8),raw.yz,0).toVar(), b=vec4(0,-20,1,1).toVar(), c=vec4(0,1,0,0).toVar()
    If(calm.lessThan(1.5),()=>{const d=worked(raw,root,grain,spot,bloom);a.assign(vec4(d.green,d.gold.x));b.assign(vec4(d.gold.y,d.prog,d.keep,d.leaf));if (bloom) c.assign(vec4(d.pick,d.wood,0,0))})
    return mat4(a,b,c,vec4(0))
  })().toVar(), [a,b,c]=[0,1,2].map(k=>all.element(k)), row=raw_.x.div(8).floor(), fine=is(row,'jmap').or(is(row,'hornbeam')), flat=is(row,'jmap')
  return {green:a.xyz,gold:vec2(a.w,b.x),prog:b.y,keep:b.z,leaf:b.w,fine,flat,...bloom&&{pick:c.x,wood:c.y,off:vec2(select(c.x.equal(1),1,0),select(c.x.equal(2),1,0))}}
}
function worked(raw,root,grain,spot,bloom) {
  const row=raw.x.div(8).floor().toVar(), plain=vec3(raw.x.sub(row.mul(8)),raw.yz).toVar(), look=k=>rows.element(int(row).mul(5).add(k)).toVar(), [one,two,young_,april,open_]=[0,1,2,3,4].map(look)
  const s=treeSeasonAt(root.xz).toVar(), leafed=select(row.greaterThan(0),leafedAt(root.xz,grain),1).toVar(), a=s.sub(1).max(0).toVar(), spring=s.oneMinus().max(0).toVar()
  const place=uint(root.x.mul(4).floor().add(4e6)).mul(uint(7919)).add(uint(root.z.mul(4).floor().add(4e6))).toVar(), early=hash(place), warm=hash(place.add(uint(31)))
  const other=grain.mul(57.31).add(warm).fract(), luck=grain.mul(91.73).add(early).fract()
  // Every tree has its own time, whole limbs of it run ahead or lag behind, and the skin of a crown turns before what hangs in its shade.
  const limb=spot ? spot.at.dot(vec3(1.15,.75,.5)).add(early.mul(40)).sin().add(spot.at.dot(vec3(-.6,.95,1.2)).add(warm.mul(40)).sin()).add(spot.at.dot(vec3(.45,-1.25,.9)).add(early.mul(23)).sin()).mul(.25).toVar() : float(0)
  const up=spot ? spot.at.sub(root).toVar() : null, high=up ? up.y.div(up.y.add(8)).saturate() : float(.5), south=up ? up.z.div(up.xz.length().add(2)) : float(0)
  const late=early.mul(.43).add((spot?.outer ?? float(.6)).saturate().oneMinus().mul(.14)).add(high.oneMinus().mul(.15)).sub(south.mul(.05)).add(limb.mul(.18)).add(grain.mul(.30))
    // Japanese maples: whole limbs far ahead of others, the low ones last.
    .add(select(is(row,'jmap'),limb.mul(.42).add(high.sub(.36).mul(-.9).max(0)),0)).saturate()
  // How far a leaf has come: below 0 green, by 1 turned, by 3 in its last colour. In spring far below. The points make a border of it that runs over the leaf.
  const prog=a.sub(mix(one.w,young_.w,late)).div(WHILE).sub(smoothstep(0,.06,a).oneMinus().mul(3)).sub(spring.mul(20)).toVar()
  const colour=mix(one.xyz,two.xyz,warm.mul(1.05).add(other.mul(.45)).sub(limb.mul(select(is(row,'jmap'),1.1,.35))).add(a.mul(.40)).sub(.62).clamp(-.25,1.05)).max(0).toVar()
  const share=smoothstep(.40,1,a).mul(two.w).mul(spot ? mix(.65,1.6,high) : 1).min(.8).toVar()      // the top of a tree is bare first
 , grown=mix(1,april.x,spring), closed=share.max(spring.mul(april.y.oneMinus())).toVar(), thin=mix(1,april.y.mul(april.x.mul(.44).add(.56)),spring)
  const young=vec4(select(grain.mul(23.7).add(early).fract().lessThan(april.z),open_.xyz,young_.xyz),young_.w).toVar()
  const fine=is(row,'jmap').or(is(row,'hornbeam'))
  if (bloom) {
    const pink=is(row,'pink'), blush=is(row,'blush'), flowers=pink.or(blush).or(is(row,'pale')), by=(a,b)=>select(pink,b,a), g=spot.card ? grain.mul(.65).add(.35) : grain      // a picture with a whole twig shows leaves only when most flowers round it have gone
    const f=smoothstep(by(.10,.22).add(g.mul(.28)),by(.16,.28).add(g.mul(.28)),s).oneMinus(), l=smoothstep(by(.17,.29).add(g.mul(.28)),by(.42,.54).add(g.mul(.28)),s)      // the leaf follows its flower at once: no tree ever stands bare
    const open=select(flowers,l.sub(f),1).toVar(), flower=open.lessThan(0).toVar(), some=select(pink,1,tuft(spot.at,row)).toVar(), there=open.abs().mul(select(flower,some,1)).toVar()
    const pick=select(flower,by(1,2),0).toVar(), fresh=mix(vec3(1),young.xyz,spring)
    // wood: a twig between two tufts carries nothing and would hang in the air as a loose stick; it comes with its leaves.
    return {pick,wood:select(flowers,some.max(l),1),off:vec2(select(pick.equal(1),1,0),select(pick.equal(2),1,0)),
      green:select(flower,vec3(how(plain)).mul(select(blush,BLUSH,vec3(1))),plain.mul(fresh)),gold:colour.xy.mul(how(plain)),prog,
      keep:leafed.mul(share.mul(select(cameraProjectionMatrix.element(3).w.greaterThan(.5),.3,1)).oneMinus()).mul(there).mul(select(flowers,1,thin)),
      leaf:leafed.mul(luck.sub(select(flowers,share,closed)).div(.05).add(1).saturate()).mul(select(flowers,there,grown)),fine,flat:is(row,'jmap')}
  }
  return {green:plain.mul(mix(vec3(1),young.xyz,spring)),gold:colour.xy.mul(how(plain)),prog,
    // The map of the sun reads the small copies of the pictures: with as much taken away as on the screen whole crowns threw no shadow.
    keep:leafed.mul(share.mul(select(cameraProjectionMatrix.element(3).w.greaterThan(.5),.3,1)).oneMinus()).mul(thin),leaf:leafed.mul(luck.sub(closed).div(.05).add(1).saturate()).mul(grown),fine,flat:is(row,'jmap')}
}
// How far into flower a cherry is, for its wood: thin twigs are brown and lie in the light between flowers.
export function blossomAt(raw,root) {
  const row=raw.x.div(8).floor(), s=treeSeasonAt(root.xz)
  return select(is(row,'pale').or(is(row,'blush')),smoothstep(.08,.42,s).oneMinus(),select(is(row,'pink'),smoothstep(.20,.54,s).oneMinus(),0))
}
// The flowers with real shape near the eye (bloom-near.js) are made for full bloom: before the first one falls they draw back. Metres, for script.
const START={pale:.10,pink:.22}
export const rowIs=(red,name)=>{const row=names[Math.floor(red/8)-1];return row===name||name==='pale'&&row==='blush'}
export function bloomReach(name,x,z) {
  const {season:s,bare}=seasonNear(x,z)
  if (bare) return 0
  const u=Math.min(1,Math.max(0,(s-START[name]+.08)/.08))
  return 5*(1-u*u*(3-2*u))
}
// For the points. c: the picture with its dye; norm: lightOf() the picture; prog: how far this point has turned. A leaf goes from green over yellow to
// its last colour; the bronze of a young one costs nothing more.
export const turnedAt=prog=>smoothstep(-.45,1.45,prog)
export function painted(c_,green_,gold_,norm,prog_,rim_=null,tone_=null) {
  return Fn(()=>{
    const c=vec3(c_).toVar(), green=vec3(green_).toVar(), gold=vec2(gold_).toVar(), prog=float(prog_).toVar(), rim=rim_&&float(rim_).toVar(), tone=tone_&&float(tone_).toVar(), out=c.mul(green).toVar()
    If(calm.lessThan(1.5),()=>{out.assign(coloured(c,green,gold,norm,prog,rim,tone))})
    return out
  })()
}
function coloured(c,green,gold,norm,prog,rim,tone) {
  // Kinds that end red go over orange, those that end gold over a greenish yellow.
  // Crimson ones are yellow and orange on the way, and have a little blue at the end.
  const crimson=smoothstep(.20,.08,gold.y.div(gold.x.max(1e-4)))
  const y_=gold.y.mul(mix(mix(1.02,1.42,smoothstep(.28,.58,gold.y.div(gold.x.max(1e-4)))),.90,smoothstep(.2,3.2,prog))).add(gold.x.mul(crimson.mul(.40)).mul(smoothstep(.5,2.4,prog).oneMinus())), y=tone ? y_.mul(tone) : y_
  const last=vec3(gold.x,y,gold.x.mul(crimson.mul(smoothstep(.6,2.6,prog)).mul(.085).add(.035)).add(y.mul(.035))).mul(how(c).mul(norm))
  return mix(c.mul(green),rim ? last.mul(mix(vec3(1),vec3(.42,.36,.9),rim)) : last,turnedAt(prog))
}
// Where a point lies on its leaf: the single leaves stand five by three in the last quarter of their picture, tip up. st: 0 to 1 over that picture, vein: how
// much lighter than the leaf. The colour comes in from edge and tip, along the veins it stays green longest. Gives what to add to prog, and the brown rim.
export function overLeaf(st_,vein_,seed_,prog_) {
  const all=Fn(()=>{
    const st=vec2(st_).toVar(), vein=float(vein_).toVar(), seed=float(seed_).toVar(), prog=float(prog_).toVar(), out=vec3(0,1,0).toVar()
    If(calm.lessThan(1.5),()=>{const d=onLeaf(st,vein,seed,prog);out.assign(vec3(d.more,d.tone,d.rim))})
    return out
  })().toVar()
  return {more:all.x,tone:all.y,rim:all.z}
}
function onLeaf(st,vein,seed,prog) {
  const q=st.mul(2).sub(1).mul(vec2(5,3)).fract(), side=q.x.sub(.5).abs().mul(2), tip=q.y.oneMinus(), s=seed.mul(61)
  const patch=q.x.mul(8).add(s).sin().mul(q.y.mul(7).add(s.mul(1.7)).sin()).add(q.x.mul(19).sub(q.y.mul(11)).add(s).sin().mul(.35))
  const edge=side.mul(.75).add(tip.mul(.62)).add(patch.mul(.22)).sub(vein.saturate().mul(.9)).toVar()
  return {more:edge.sub(.60).mul(2.6),tone:edge.sub(.60).mul(-.95).add(1).clamp(.55,1.7),rim:smoothstep(.95,1.30,edge).mul(smoothstep(2.2,4.2,prog)).mul(s.sin().mul(.5).add(.62)).saturate()}
}
// Light through a leaf that has turned: more of it, and redder.
export const THROUGH={tint:vec3(1.26,1.22,.42),glow:1.40,sky:1.06}

// Shrubs in beds: most stay green; some drifts turn to russet and gold. each, patch: numbers of the plant and of its drift.
// (First so faint, and on so few of them, that the user saw no change at all.) Spring: young, yellow green. Autumn: three drifts in five turn to russet,
// gold or crimson, the others get dull.
export const bedTint=(xz,each,patch)=>{
  const s=seasonAt(xz), green=s.oneMinus().max(0), late=smoothstep(.05,.62,s.sub(1).sub(each.mul(.22))), of=patch.mul(7.3).add(xz.x.mul(.045)).fract()
  const warm=select(of.lessThan(.42),vec3(2.9,.86,.50),select(of.lessThan(.75),vec3(3.1,1.62,.42),vec3(2.5,.52,.58))).mul(each.mul(.4).add(.75))
  return mix(vec3(1),vec3(1.95,1.72,.62),green).mul(mix(vec3(1),mix(vec3(1.10,.80,.66),warm,smoothstep(.36,.48,patch)),late))
}
// Clipped hedges, laurel, ivy and what else stays green: new shoots in spring, in autumn darker and duller.
export const greenTint=xz=>{const s=seasonAt(xz);return mix(vec3(1),vec3(1.62,1.45,.74),s.oneMinus().max(0)).mul(mix(vec3(1),vec3(.92,.78,.74),smoothstep(.05,.6,s.sub(1))))}
// Rhododendrons and azaleas: on this campus most of them flower in April, whole drifts in one colour. Heads of flowers as large as a fist between the
// leaves. p: place in the plant, a drift in four has them (an estimate, for the kinds are not on record). Gives the colour and how much of it.
export function azalea(xz,p,each,patch) {
  const of=xz.x.mul(.061).add(xz.y.mul(.047)).sin().mul(43.7).fract(), cell=p.mul(vec3(8.5,9.5,8.5)).add(each.mul(17)).toVar(), i=cell.floor(), die=i.dot(vec3(12.99,78.23,37.72)).sin().mul(43758.5).fract()
  const head=smoothstep(.62,.40,cell.fract().sub(.5).length()).mul(select(die.lessThan(mix(.35,.75,each)),1,0)).mul(smoothstep(-.35,.05,p.y))
  const colour=select(of.lessThan(.45),vec3(.44,.060,.34),select(of.lessThan(.65),vec3(.58,.19,.30),select(of.lessThan(.85),vec3(.62,.58,.50),vec3(.46,.035,.055))))
  return vec4(colour.mul(die.mul(.5).add(.75)),head.mul(smoothstep(.70,.74,patch)).mul(smoothstep(.55,.85,springAt(xz))))
}
// Boston ivy: crimson, with patches still yellow green; few leaves in early spring. at: two numbers from 0 to 1 that change over the wall.
export function ivy(green,red,at,shade) {
  const s=seasonAt(positionWorld.xz), come=smoothstep(.0,.26,s.sub(1).sub(at.x.mul(.42)).sub(at.y.mul(.22))), gold=vec3(.20,.19,.028).mul(shade)
  const young=mix(vec3(1),vec3(1.5,1.28,.8),s.oneMinus().max(0))
  return mix(mix(green.mul(young),gold,smoothstep(0,.45,come)),red,smoothstep(.45,1,come))
}
export const bareWall=()=>seasonAt(positionWorld.xz).oneMinus().max(0).mul(.16)

// The lawn: rain makes it green again.
export const dryness=a=>mix(1,.22,smoothstep(.05,.55,a))
// In April it has had rain all winter: no straw, a lighter and yellower green, twice the daisies and dandelions.
export const springAt=xz=>seasonAt(xz).oneMinus().max(0)
// Summer after Main Mall in June 2022 (street view): greener than the dry August the map of the lawn was made for. The same without the seasons.
// The user's wish: summer is the green one, spring and autumn have withered grass in it. (Main Mall is yellow brown in a photograph of February 2013 and
// green on 30 April 2014; the cherries flower between the two.) wetAt: how much of the dry places on the map counts; witherAt: dead blades everywhere, in
// patches of some metres.
const SUMMER_=vec3(.72,.95,.50), DRY=.35, lateAt=xz=>smoothstep(.10,.75,seasonAt(xz).sub(1))
export const wetAt=xz=>seasons ? mix(DRY,.95,springAt(xz).max(lateAt(xz))) : float(DRY)
export const witherAt=xz=>{
  const patch=xz.x.mul(.31).add(xz.y.mul(.17).sin().mul(2.1)).sin().mul(xz.y.mul(.27).add(xz.x.mul(.13).sin().mul(1.7)).sin()).mul(.5).add(xz.x.mul(1.13).add(xz.y.mul(.94)).sin().mul(.16)).add(1)
  return springAt(xz).mul(.24).add(lateAt(xz).mul(.44)).mul(patch)
}
export const lush=xz=>seasons ? mix(mix(SUMMER_,vec3(1.12,1.10,.74),springAt(xz)),vec3(1.02,.86,.66),lateAt(xz)) : SUMMER_
// Leaves on the ground: the map of them (grass-map.js) is made for August, dull and few.
export const freshly=c=>{const t=c.div(.66), l=t.dot(vec3(.3,.6,.1));return mix(vec3(l),t,1.28).max(.004)}
export const strewn=a=>smoothstep(.15,1,a)
// Leaves lie in drifts under their tree, with green grass between: p in metres.
const drift=p=>p.x.mul(1.7).add(p.y.mul(.9).sin().mul(1.3)).sin().mul(p.y.mul(1.5).add(p.x.mul(.7).sin().mul(1.6)).sin()).mul(.5).add(.5)
export const carpet=(a,time,p)=>a.oneMinus().max(0).pow(3).oneMinus().mul(strewn(time)).mul(drift(p).mul(1.1).add(.22)).min(1)
// One layer of single leaves on the ground, the same for the painted ground and for the blades standing in it: where one lies the grass is pressed down.
export const LAYERS=[[6.4,0,0],[8.1,.9,53],[10.7,2.1,101]]
export function leafAt(p,[size,turn,seed]) {
  const c=Math.cos(turn), n=Math.sin(turn), q=vec2(p.x.mul(c).add(p.y.mul(n)),p.y.mul(c).sub(p.x.mul(n))).mul(size).toVar(), cell=q.floor().add(seed)
  const a=vec3(cell.x,cell.y,cell.x).mul(vec3(.1031,.1030,.0973)).fract().toVar(), b=a.add(a.dot(a.yxz.add(33.33))).toVar(), die=b.xxy.add(b.yzz).mul(b.zyx).fract().toVar()
  const way=die.z.mul(6.28), off=q.fract().sub(vec2(die.y,die.z).mul(.44).add(.28)), x=off.x.mul(way.cos()).add(off.y.mul(way.sin())), y=off.y.mul(way.cos()).sub(off.x.mul(way.sin()))
  return {die,on:smoothstep(.85,1.05,length(vec2(x.mul(2.5),y.mul(3.7))).mul(die.y.mul(-.75).add(1.5)).add(atan(y,x).mul(5).add(die.x.mul(9)).sin().mul(.20))).oneMinus()}
}
export const leafTint=(tint,die)=>mix(tint,vec3(.30,.13,.03),.55).mul(mix(vec3(1.7,1.35,.75),vec3(1.05,.55,.60),die.y)).mul(die.z.mul(.7).add(.55))

if (seasons && globalThis.document) slider()      // season-change.js
