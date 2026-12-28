// The photo behind the menu. The small preview of a new choice is there at
// once, the photo follows and fades in over it.
const photo=key=>'./menu/'+key+'.webp', small=key=>'./menu-small/'+key+'.webp'
const calm=matchMedia('(prefers-reduced-motion:reduce)')
// An upright screen shows about a quarter of the width of a photo. Where the
// place is not in the middle, this is the part to keep, from left to right.
const upright={3:50,6:58,7:55,9:64,10:66,12:46,14:40,20:62,22:60,28:48,29:46,30:38,31:66}

export function menuPhotos(vista) {
  const loaded=new Set()
  let wanted, pending, timer, idle, first=true, near=[], neighbours=[], waiting=[]

  function layer(key,file,name) {
    const img=new Image()
    img.alt=''
    img.className=name
    img.style.objectPosition=(upright[key.split('-')[1]]??50)+'% 50%'
    img.fetchPriority=name?'auto':'high'
    // Decode before the fade, so that the fade does not stutter. Only the
    // first photo is shown as early as possible.
    const put=()=>{
      if (wanted!==key || name && vista.lastElementChild?.dataset.key===key) return
      const before=[...vista.children]
      img.dataset.key=key
      vista.append(img)
      setTimeout(()=>before.forEach(old=>old.remove()),calm.matches?0:650)
      if (!name) arrived(key)
    }
    img.onload=()=>first ? put() : img.decode().then(put,put)
    img.src=file
    return img
  }
  function arrived(key) {
    pending=null
    loaded.add(key)
    settle()
    clearTimeout(idle)
    idle=setTimeout(()=>{
      if (navigator.connection?.saveData) return
      // Keep only the neighbours of the present photo.
      for (const old of near) if (!old.complete) old.src=''
      near=[]
      for (const next of neighbours) {
        const img=new Image()
        img.fetchPriority='low'
        img.onload=()=>loaded.add(next)
        img.src=photo(next)
        near.push(img)
      }
    },700)
  }
  function settle() {
    if (!first) return
    first=false
    for (const run of waiting) run()
    waiting=[]
  }
  return {
    show(key,beside) {
      neighbours=beside
      if (wanted===key) return
      wanted=key
      clearTimeout(timer)
      clearTimeout(idle)
      if (pending) {pending.onload=null;pending.src=''}
      pending=null
      const load=()=>{pending=layer(key,photo(key),'')}
      if (first || loaded.has(key)) load()
      // Do not start ten photos while somebody runs through the row.
      else timer=setTimeout(load,120)
      if (!loaded.has(key)) layer(key,small(key),'small')
    },
    // The previews of the row wait for the first photo, on a slow line for 3 s.
    afterFirst(run) {
      if (!first) return run()
      if (!waiting.length) setTimeout(settle,3000)
      waiting.push(run)
    },
    // Drop the decoded photos before the first scene is loaded on a phone.
    clear() {
      clearTimeout(timer)
      clearTimeout(idle)
      if (pending) {pending.onload=null;pending.src=''}
      wanted=pending=null
      near=[]
      vista.replaceChildren()
    },
  }
}
