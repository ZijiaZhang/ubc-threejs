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
// Computers only. clear() empties all shelves when the film leaves the page.
let on=false
const shelves=new Map()
export const stays=()=>on
// The camera of a film zooms a little in every picture. What is chosen by the
// opening of its lens is not chosen anew for a hundredth of it.
export const sameLens=(a,b)=>a===b || on && Math.abs(a-b)<.03*Math.abs(b)
// While the title card has the page there is no picture to keep smooth: the
// loaders may have several times as many files on their way.
let hurry=1
export const lanes=n=>n*hurry
export function rush(value) {hurry=value ? 4 : 1}
export function staying(value) {
  on=!!value
  if (on) return
  hurry=1
  for (const [holder,{drop}] of shelves) {
    shelves.delete(holder)
    drop()
  }
}
// holder: an object or a string that names the thing. what: anything. drop(): lets go of it for good.
export function shelve(holder,what,drop) {
  shelves.get(holder)?.drop()
  shelves.set(holder,{what,drop})
}
export const shelved=holder=>shelves.size>0 && shelves.has(holder)
export function unshelve(holder) {
  if (!shelves.size) return null
  const row=shelves.get(holder)
  if (!row) return null
  shelves.delete(holder)
  return row.what
}
// Things of one kind are no longer what they were.
export function forget(start) {
  for (const [holder,{drop}] of shelves) if (typeof holder==='string' && holder.startsWith(start)) {
    shelves.delete(holder)
    drop()
  }
}
export const onShelves=()=>shelves.size
