// The list of the shore's files. A changed file has a new address, so a browser
// never pairs an old mesh with a new index.
import { json, unpack } from './assets.js'

// ?shore=off keeps the campus as it was and asks for nothing.
export const shoreOn=new URLSearchParams(globalThis.location?.search ?? '').get('shore')!=='off'

let index
export function shoreIndex() {
  if (!shoreOn) return Promise.resolve(null)
  return index??=json('./shore/index.json').catch(error=>{
    index=null
    throw error
  })
}
export async function shoreUrl(file) {
  const {files}=await shoreIndex()
  if (!files[file]) throw Error('Not in the shore index: '+file)
  return './shore/'+file+'?v='+files[file][1]
}
// Outlines of sea, sand and wood in whole metres, for the map and the sound of the waves.
let coast
export const shoreCoast=()=>coast??=shoreUrl('coast.json').then(url=>json(url,2)).catch(error=>{
  coast=null
  throw error
})
// The unpacked bytes of one file in public/shore.
export const shoreLoad=async(file,priority=1)=>unpack(await shoreUrl(file),priority)
