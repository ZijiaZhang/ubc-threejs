import { library, tree, unpack } from './tree-pack.js'
let lib
self.onmessage=async({data:{id,twigs,url}})=>{
  try {
    const load=async u=>{const r=await fetch(u);if(!r.ok)throw Error(u+' '+r.status);return unpack(await r.arrayBuffer())}
    if (twigs) lib||=load(twigs).then(library)
    const pack=await load(url), began=performance.now(), levels=tree(pack,await lib)
    self.postMessage({id,levels,ms:performance.now()-began},levels.flatMap(l=>Object.values(l).flatMap(m=>['position','normal','uv','color','index'].flatMap(k=>m[k]?[m[k].buffer]:[]))))
  } catch (e) { self.postMessage({id,error:String(e)}) }
}
