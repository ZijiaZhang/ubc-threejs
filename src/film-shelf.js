// What a film that has all of its way ready before it begins (film-stops.js,
// `whole`) keeps. A walk lets go of what lies behind the visitor and fetches it
// again when he comes back. That film crosses the campus in a minute, by the same
// squares up to twenty times over, and every one of them was fetched, unpacked and
// sent to the graphics card again. While stays() is true a loader follows its own
// rules as ever about what is there and what is not, but what it lets go of it
// puts on a shelf, and takes from there when it is wanted again:
//
//   if (stays()) return shelve(row,()=>mesh.dispose(),...)
//
// Computers only. The shelves are emptied when the film leaves the page.
//
// In a walk (?fast=1, WebGPU, computers) the same shelves hold what was let go of last,
// up to a number of bytes: whoever turns round finds the houses, tiles, ground and
// lawns behind him without another download. What has been there longest goes first.
// Another light or other settings empty them, see show() in main.js.
//
// stays(): a film keeps all of its way. keeps(): something goes on a shelf.
let on=false, room=0, used=0
const shelves=new Map()
export const stays=()=>on
export const keeps=()=>on || room>0
export function shelfRoom(bytes) {room=bytes}
// The camera of a film zooms a little in every picture. What is chosen by the
// opening of its lens is not chosen anew for a hundredth of it.
// (Once only for a film that keeps all of its way. The film of the morning is another one: all shrubs of the campus
// were sorted anew in every picture of it, 3 ms at a time, 2027-01-01.)
export const sameLens=(a,b)=>a===b || Math.abs(a-b)<.03*Math.abs(b)
// While the title card has the page there is no picture to keep smooth: the
// loaders may have several times as many files on their way.
let hurry=1
export const lanes=n=>n*hurry
export function rush(value) {hurry=value ? 4 : 1}
export function staying(value) {
  on=!!value
  if (on) return
  hurry=1
  clearShelves()
}
export function clearShelves() {
  for (const holder of [...shelves.keys()]) discard(holder)
}
function discard(holder) {
  const {drop}=take(holder)
  drop()
}
function take(holder) {
  const row=shelves.get(holder)
  shelves.delete(holder)
  used-=row.bytes
  return row
}
// What the corners of these meshes take on the graphics card.
function sizeOf(meshes) {
  let bytes=0
  const count=a=>{bytes+=(a?.isInterleavedBufferAttribute ? a.data : a)?.array?.byteLength ?? 0}
  for (const mesh of meshes) mesh?.traverse(({geometry,instanceMatrix,instanceColor})=>{
    if (geometry) for (const name in geometry.attributes) count(geometry.attributes[name])
    count(geometry?.index)
    count(instanceMatrix)
    count(instanceColor)
  })
  return bytes
}
// holder: an object or a string that names the thing. what: anything. drop(): lets go of it for good.
// mesh: what of it is on the graphics card.
export function shelve(holder,what,drop,mesh) {
  if (shelves.has(holder)) discard(holder)
  // Shelves of thousands of empty lawn patches would not be bytes, but not nothing either.
  const bytes=1024+sizeOf([mesh])
  shelves.set(holder,{what,drop,bytes})
  used+=bytes
  if (!on) while (used>room) discard(shelves.keys().next().value)
}
export const shelved=holder=>shelves.size>0 && shelves.has(holder)
export function unshelve(holder) {
  if (!shelves.size) return null
  return shelves.has(holder) ? take(holder).what : null
}
// Things of one kind are no longer what they were.
export function forget(start) {
  for (const holder of [...shelves.keys()]) if (typeof holder==='string' && holder.startsWith(start)) discard(holder)
}
export const onShelves=()=>({count:shelves.size,bytes:used})
