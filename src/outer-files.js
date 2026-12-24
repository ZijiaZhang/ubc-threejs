// The list of the outer map's files. A changed file has a new address, so a
// browser never pairs an old mesh with a new index.
import { json, unpack } from './assets.js'

// ?outer=off keeps the campus as it was and asks for nothing.
export const outerOn=new URLSearchParams(globalThis.location?.search ?? '').get('outer')!=='off'

// All who wait for the list give up at the same time, counted from the first
// question. An answer that comes later still counts for the next who ask.
const PATIENCE=30000
let index, until=0, here=false
export function outerIndex() {
  if (!outerOn) return Promise.resolve(null)
  if (!index) {
    until=performance.now()+PATIENCE
    index=json('./outer/index.json').then(list=>{
      here=true
      return list
    },error=>{
      index=null
      throw error
    })
  }
  if (here) return index
  return Promise.race([index,new Promise((_,no)=>setTimeout(()=>no(Error('No answer in time')),Math.max(0,until-performance.now())))])
}
export async function outerUrl(file) {
  const {files}=await outerIndex()
  if (!files[file]) throw Error('Not in the outer index: '+file)
  return './outer/'+file+'?v='+files[file][1]
}
// The unpacked bytes of one file in public/outer.
export const outerLoad=async(file,priority=1)=>unpack(await outerUrl(file),priority)
