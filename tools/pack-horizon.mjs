// Group distant architectural silhouettes by neighbourhood. Their original
// quantized streams are retained independently inside the compressed block.
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { gunzipSync, gzipSync } from 'node:zlib'
import { strict as assert } from 'node:assert'

const dir='public/buildings/'
const source=(process.argv[2] || dir)+'/'
const blocks = new Map()
const table = {}
for(const {uid,origin:[x,,z]} of JSON.parse(readFileSync(source+'index.json'))) {
  const key=Math.floor(x/256)+'_'+Math.floor(z/256)
  if (!blocks.has(key)) blocks.set(key,[])
  blocks.get(key).push(uid)
}
mkdirSync(dir+'horizon',{recursive:true})
let total=0
for(const [key,uids] of blocks) {
  const parts=[]
  let cursor=0
  for(const uid of uids) {
    const data=gunzipSync(readFileSync(source+uid+'-far.bin'))
    table[uid]=[key,cursor,cursor+data.length]
    parts.push(data)
    cursor+=data.length
  }
  const packed=gzipSync(Buffer.concat(parts),{level:9})
  const check=gunzipSync(packed)
  uids.forEach((uid,i)=>{
    const [,a,b]=table[uid]
    assert(parts[i].equals(check.subarray(a,b)))
  })
  total+=packed.length
  writeFileSync(dir+'horizon/'+key+'.bin',packed)
}
writeFileSync(dir+'horizon/index.json',JSON.stringify(table))
console.log({blocks:blocks.size,total})
