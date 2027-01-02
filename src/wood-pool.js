// The trees of the beach and of the outer map are the same trees as on the campus. There are 40,000 of them and the campus has
// 12,000, so only those near the walker get a place in the table of campus trees: a few thousand places stand empty, and are
// filled and freed as one walks. Farther off stands a picture of the very same tree (shore-woods.js, woods.json).
// ?woods=old: the trees of before.
import { mobile } from './device.js'
import { newTrees } from './nitobe-area.js'
import { marked } from './season.js'
const address=new URLSearchParams(location.search)
export const pooled=newTrees && !mobile && address.get('woods')!=='old'
// What stands for a tree of the woods, by its height: [up to which height, [campus kind, ...]]. The more often a kind is named, the more often it comes.
const conifer=['dfir_a','dfir_a','dfir_b','tsuga_a']
export const STANDIN={
  cedar_a:[[999,['thuja_b','thuja_b','thuja_a']]],
  cedar_b:[[9,['thuja_c']],[999,['thuja_a','thuja_a','tsuga_a']]],
  fir_a:[[999,conifer]], fir_c:[[999,['dfir_a','dfir_a','dfir_b']]],
  fir_b:[[10,['dfir_c']],[999,['dfir_b','dfir_b','tsuga_a']]],
  maple_a:[[999,['fbmaple_a','fbmaple_b']]], maple_b:[[8,['fbvine_a']],[999,['fbmaple_a','fbmaple_b']]],
  alder:[[999,['falder_a','falder_b']]],
  maple_s:[[999,['fnorway_a','fnorway_b']]], maple_red:[[999,['fnorway_a','fnorway_b']],[1.55,.34,.55]],
  young:[[999,['fash_b']]], young_red:[[999,['fash_b']],[1.55,.34,.55]],
  birch:[[999,['fbirch_a']]], plum:[[999,['fcherry_a']],[1.5,.30,.62]], cherry:[[999,['fcherry_b']]], magnolia:[[999,['fmag_a']]],
  spruce:[[999,['spruce_a']]], spruce_blue:[[999,['spruce_a']],[1.0,1.06,1.45]], column:[[999,['column_a']]],
}
// Crowns of the cliffs in late summer: [share of the trees, colour, how full the crown is]. Yellow green, gold, rust, and thin grey ones.
// Estimated after an air picture of Wreck Beach; the same tree always has the same colour.
export const HUES={
  maple_a:[[.24,[1.75,1.42,.90],1],[.10,[2.35,1.40,.70],1],[.035,[2.4,.95,.55],1],[.07,[2.9,1.62,3.7],.32]],
  maple_b:[[.26,[1.75,1.42,.90],1],[.12,[2.35,1.40,.70],1],[.05,[2.4,.95,.55],1],[.05,[2.9,1.62,3.7],.32]],
  alder:[[.28,[1.65,1.40,.90],1],[.10,[2.2,1.40,.70],1],[.02,[2.3,.95,.55],1],[.10,[2.9,1.62,3.7],.32]],
}
export const ROOM=450      // trees of one kind within reach at once; the densest place has 250 (thin/dens.py)
// Metres by which a tree of the wood changes its form sooner: 300 stand near where the campus has thirty.
export const SOONER={strong:96,light:0}
const names=new Set(Object.values(STANDIN).flat().flatMap(r=>Array.isArray(r)&&Array.isArray(r[1])?r[1]:[]))
export const poolKinds=pooled?[...names]:[]
const AWAY=1e6
// A row of plants.json that stands nowhere yet: seed, density, rise, lean, widths, offsets, shape, looseness, cut.
export const emptyRows=()=>poolKinds.flatMap(kind=>Array.from({length:ROOM},()=>Object.assign([kind,AWAY,0,AWAY,10,5,0,1,1,1,.5,1,0,0,0,1,1,0,0,0,.25,0],{slot:true})))

// One per page: nitobe.js hands over the places, shore-woods.js fills them.
export const pool={kinds:new Map(),at:new Map(),table:null,renderer:null,late:new Set(),changed:false,full:0,
  open({known,table,width,strong,crowd}) {
    Object.assign(pool,{table,width,strong,crowd})
    for (const {kind,plants,form} of known) {
      const free=plants.filter(q=>q.slot)
      if (!free.length) continue
      plants.slots=true
      pool.kinds.set(kind,{plants,free,height:form[0],radius:form[1]})
    }
  },
  write(q) {
    const {table,width}=pool, {data}=table.image, at=q.first+q.index
    data.set(q.row,width*at)
    q.home.fresh=pool.changed=true
    pool.late.add(at)
  },
  // Only the rows that changed go to the card: the whole table is 2.2 MB, and sending it at every step took up to 100 ms of a frame.
  send() {
    const {table,width,late,renderer}=pool, there=renderer?.backend.get(table).texture
    if (!there || late.size>600) table.needsUpdate=true
    else {
      const {data,width:w}=table.image, wide=width/4, rows=w/wide, bytesPerRow=16*wide
      for (const at of late) renderer.backend.device.queue.writeTexture({texture:there,origin:[at%rows*wide,Math.floor(at/rows)]},data.buffer,{offset:data.byteOffset+4*width*at,bytesPerRow},[wide,1])
    }
    late.clear()
  },
  // wanted: numbers of trees, the nearest first. read(k): what stands there.
  fill(wanted,read,force) {
    const keep=new Set(wanted), {at}=pool, sooner=pool.strong?SOONER.strong:SOONER.light
    for (const [k,q] of at) if (!keep.has(k) || force && read(k).kind!==q.kind) {
      q.x=q.z=q.row[0]=q.row[2]=AWAY
      pool.kinds.get(q.kind).free.push(q)
      at.delete(k)
      pool.write(q)
    }
    for (const k of wanted) {
      let q=at.get(k)
      if (q && !force) continue
      const t=read(k)
      if (!q) {
        q=pool.kinds.get(t.kind).free.pop()
        if (!q) { pool.full++;continue }
        q.kind=t.kind
        at.set(k,q)
      }
      q.x=t.x;q.y=t.y;q.z=t.z;q.ball=q.balls=q.block=null
      q.row.splice(0,28,t.x,t.y,t.z,t.sy,t.sx*Math.cos(t.turn),t.sx*Math.sin(t.turn),marked(t.rgb[0],t.kind),t.rgb[1],t.rgb[2],t.seed,t.full ?? 1,0,t.leanX,t.leanZ,t.wide,1/t.wide,0,0,t.shape,.25,Math.min(1.5,Math.max(.7,t.sx**-.35)),t.cut,q.row[22],sooner,...t.sky,t.end)
      pool.write(q)
    }
    pool.send()
  },
  lift(k,y) { const q=pool.at.get(k);if (q) { q.y=q.row[1]=y;q.ball=q.balls=null;pool.write(q);pool.send() } },
}
if (address.has('inspect')) globalThis.woodPool=pool      // for the measuring scripts
