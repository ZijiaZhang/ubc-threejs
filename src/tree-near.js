// The near forms of the trees on a phone, kept only for the kinds that stand near. All forms of eighty kinds for the distance are 17 MB, those for
// at hand 100 MB (195 MB with single leaves), and of these a visitor sees a dozen kinds at a time. So the worker grows a kind once for its far
// forms, and once more when one of its trees comes near; until then, and when it fails, the next coarser form stands in from the first metre.
import * as T from 'three/webgpu'

// Metres before a form is due at which it is asked for, and metres after that at which it is let go: ten seconds of walking.
// Single leaves (room says whether a place for them is free) are due sooner before their time and go sooner: there are places for a few kinds only.
const AHEAD=20, STAY=16, SOON=10, BRIEF=5
// Made out here: a function made beside the arrays would keep every one of them alive.
export const sent=function(){this.array=null}
// Several pieces with the same pictures in one geometry. pieces: {position, normal, uv, color, index, grow?}. begins: [first index, count, first corner] of each.
export function laidTogetherAs(pieces,melts) {
  const g=new T.BufferGeometry(), begins=[]
  let n=0, c=0
  for (const q of pieces) {begins.push([c,q.index.length,n]);n+=q.position.length/3;c+=q.index.length}
  const many=Math.max(3,n), to={position:new Float32Array(3*many),normal:new Int8Array(4*many),uv:new Float32Array(2*many),color:new Uint8Array(4*many)}, index=n<65536?new Uint16Array(Math.max(3,c)):new Uint32Array(c)
  if (melts) to.grow=new Int16Array(4*many)
  pieces.forEach((q,i)=>{
    const [first,,base]=begins[i], size={position:3,normal:4,uv:2,color:4,grow:4}
    for (const k in to) if (q[k]) to[k].set(q[k],base*size[k])
    for (let j=0;j<q.index.length;j++) index[first+j]=q.index[j]+base
  })
  g.setAttribute('position',new T.BufferAttribute(to.position,3))
  g.setAttribute('normal',new T.BufferAttribute(to.normal,4,true))
  g.setAttribute('uv',new T.BufferAttribute(to.uv,2))
  g.setAttribute('color',new T.BufferAttribute(to.color,4,true))
  if (to.grow) g.setAttribute('grow',new T.BufferAttribute(to.grow,4,true))
  g.setIndex(new T.BufferAttribute(index,1))
  for (const a of [g.index,...Object.values(g.attributes)]) a.onUpload(sent)
  return {g,begins}
}
// One for all trees: which kinds have which of their near forms.
//   kinds: [{kind, plants, until: metres up to which each late form is seen, grow(levels) -> arrays by level, take(level, arrays), drop(level), show(first level there), room() or none}]
export function nearForms(list) {
  const waiting=new Set()
  let given=false, quiet=[], calls=0
  for (const k of list) {k.has=k.until.length;k.show(k.has)}
  // Not before the visitor stands at the first place: the camera passes through others while the page starts.
  function follow(sure=false) {
    if (sure) calls=600
    if (++calls<600) return
    const asks=[]
    for (const k of list) {
      let away=Infinity
      for (const d of k.plants.away) if (d<away) away=d
      const single=i=>!i&&k.room, due=k.until.findIndex((to,i)=>away<to+(single(i)?SOON:AHEAD)&&!(single(i)&&k.has&&!k.room())), stays=k.until.findIndex((to,i)=>away<to+(single(i)?SOON+BRIEF:AHEAD+STAY))
      const want=due<0?k.until.length:due, last=stays<0?k.until.length:stays
      if (k.has<last && !k.busy) {
        for (let i=k.has;i<last;i++) k.drop(i)
        k.has=last
        k.show(last)
        given=true
      }
      if (want<k.has && !k.busy && !k.failed) asks.push([away,k,want])
    }
    asks.sort((a,b)=>a[0]-b[0])
    for (const [,k,want] of asks) {
      const levels=Array.from({length:k.has-want},(_,i)=>want+i)
      k.busy=true
      const job=k.grow(levels).then(made=>{
        for (const i of levels.reverse()) if (k.take(i,made)!==false) k.has=i; else break
        k.show(k.has)
        given=true
      }).catch(e=>{k.failed=true;console.warn('No near form of '+k.kind,e)}).finally(()=>{k.busy=false;waiting.delete(job);if (!waiting.size) for (const f of quiet.splice(0)) f()})
      waiting.add(job)
    }
  }
  return {follow:()=>follow(),
    // Whether the lists have to be made anew since the last question.
    changed(only=false) {const was=given;if (!only) given=false;return was},
    // All that was asked for is there.
    settled:()=>(follow(true),waiting.size)?new Promise(yes=>quiet.push(yes)):Promise.resolve(),
    state:()=>list.map(k=>[k.kind,k.has,k.until.length])}
}
