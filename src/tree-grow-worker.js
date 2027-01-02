import { tree } from './tree-grow.js'
import { conifer } from './tree-grow-conifer.js'
// What a tree leaves behind of a form that is not wanted now: how many corners it has.
const count=m=>({n:m.position.length/3,i:m.index.length,melts:!!m.grow})
// Where the limbs leave the stem is read from the first form or from the rings of the limbs: kept, however little else is.
function footOf({limbs,levels:[{wood}]}) {
  if (!limbs) return {position:wood.position.slice(),color:wood.color.slice()}
  const n=limbs.thick+limbs.thin, v=limbs.data, position=new Float32Array(3*n), color=new Uint8Array(4*n)
  for (let i=0;i<n;i++) {position.set(v.subarray(12*i,12*i+3),3*i);color[4*i+2]=Math.min(127,Math.floor(v[12*i+10]/10))*2}
  return {position,color}
}
// only: the forms wanted (null: all). With it a list of shoots comes only when the first form is asked for.
self.onmessage=({data:{id,recipe,only}})=>{
  try {
    const began=performance.now(), t=(recipe.con?conifer:tree)(recipe)
    if (only) {
      t.foot??=footOf(t)
      t.levels=t.levels.map((l,k)=>only.includes(k)?l:Object.fromEntries(Object.entries(l).map(([what,m])=>[what,count(m)])))
      if (t.twigs&&!only.includes(0)) {t.twigs={n:t.twigs.n,rows:t.twigs.rows};t.limbs={thick:t.limbs.thick,thin:t.limbs.thin,rows:t.limbs.rows}}
    }
    const buffers=new Set([t.twigs?.data?.buffer,t.limbs?.data?.buffer,...t.levels.flatMap(l=>Object.values(l).flatMap(m=>['position','normal','uv','color','index','grow'].map(k=>m[k]?.buffer)))].filter(Boolean))
    self.postMessage({id,tree:t,ms:performance.now()-began},[...buffers])
  } catch (e) { self.postMessage({id,error:String(e)}) }
}
