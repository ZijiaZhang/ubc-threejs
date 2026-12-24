// The list of the outer map's files. A changed file has a new address, so a
// browser never pairs an old mesh with a new index.
import { json, unpack } from './assets.js'

// ?outer=off keeps the campus as it was and asks for nothing.
export const outerOn=new URLSearchParams(globalThis.location?.search ?? '').get('outer')!=='off'

let index
export function outerIndex() {
  if (!outerOn) return Promise.resolve(null)
  return index??=json('./outer/index.json').catch(error=>{
    index=null
    throw error
  })
}
export async function outerUrl(file) {
  const {files}=await outerIndex()
  if (!files[file]) throw Error('Not in the outer index: '+file)
  return './outer/'+file+'?v='+files[file][1]
}
// The unpacked bytes of one file in public/outer.
export const outerLoad=async(file,priority=1)=>unpack(await outerUrl(file),priority)
