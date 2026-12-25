// The row of places: one tile per starting point. "All" opens the same tiles
// as a grid with names. One tab stop, arrow keys choose, like radio buttons.
const $=id=>document.getElementById(id)
const calm=matchMedia('(prefers-reduced-motion:reduce)')

export function menuPlaces(places,stops,choose) {
  const menu=$('menu'), row=$('places'), all=$('all-places')
  const tiles=new Map()
  let place, light, measured, filled=false
  for (const i of stops) {
    const tile=document.createElement('button')
    tile.type='button'
    tile.dataset.place=i
    tile.setAttribute('role','radio')
    const frame=document.createElement('span'), img=new Image(), name=document.createElement('span')
    img.alt=''
    img.loading='lazy'
    img.decoding='async'
    img.fetchPriority='low'
    img.width=320
    img.height=180
    frame.append(img)
    name.textContent=tile.title=places[i][0]
    tile.append(frame,name)
    tile.onclick=()=>{
      choose(i)
      if (open()) expand(false)
    }
    row.append(tile)
    tiles.set(i,tile)
  }
  const open=()=>menu.classList.contains('choosing')
  function expand(on) {
    if (open()===on) return
    const inside=row.contains(document.activeElement)
    menu.classList.toggle('choosing',on)
    all.setAttribute('aria-expanded',String(on))
    label()
    reveal(false)
    if (on || inside) tiles.get(place).focus({preventScroll:true})
  }
  function label() {
    all.querySelector('span').textContent=open()?'Close':'All '+stops.length
    all.setAttribute('aria-label',open()?'Close the list of places':'All '+stops.length+' places')
    all.querySelector('use').setAttribute('href',open()?'#close':'#grid')
  }
  all.onclick=()=>expand(!open())
  const width=()=>row.children[1].offsetLeft-row.children[0].offsetLeft
  // Bring the chosen tile to the middle of the row or into the grid.
  function reveal(smooth) {
    measured=row.clientWidth
    const tile=tiles.get(place), behavior=smooth && !calm.matches?'smooth':'instant'
    if (open()) return row.scrollTo({behavior,top:tile.offsetTop-row.offsetTop-(row.clientHeight-tile.offsetHeight)/2})
    // Whole tiles before it, so that the row starts with an uncut one
    const before=Math.max(0,Math.round((row.clientWidth/width()-1)/2-.2))
    row.scrollTo({behavior,left:Math.max(0,[...tiles.keys()].indexOf(place)-before)*width()})
  }
  // A mouse wheel turns the row by two places.
  let turned=0
  row.addEventListener('wheel',e=>{
    if (open() || e.ctrlKey || Math.abs(e.deltaY)<=Math.abs(e.deltaX)) return
    e.preventDefault()
    if (e.timeStamp-turned<160) return
    turned=e.timeStamp
    row.scrollBy({behavior:calm.matches?'instant':'smooth',left:Math.sign(e.deltaY)*2*width()})
  },{passive:false})
  row.addEventListener('keydown',e=>{
    const list=[...tiles.keys()], at=list.indexOf(place)
    const columns=open() ? getComputedStyle(row).gridTemplateColumns.split(' ').length : 1
    const next={Home:0,End:list.length-1,ArrowUp:at-columns,ArrowDown:at+columns}[e.key]
    if (next===undefined) return
    e.preventDefault()
    if (list[next]!==undefined) choose(list[next])
  })
  const fill=()=>{
    if (filled) for (const [i,tile] of tiles) {
      const img=tile.querySelector('img'), file='./menu-small/'+light+'-'+i+'.webp'
      if (img.getAttribute('src')!==file) img.src=file
    }
  }
  label()
  return {
    open,
    close:()=>expand(false),
    fill() {
      filled=true
      fill()
    },
    sync(draft) {
      const moved=place!==undefined && place!==draft.place, focused=row.contains(document.activeElement)
      const other=place!==draft.place
      place=draft.place
      light=draft.light
      for (const [i,tile] of tiles) {
        tile.setAttribute('aria-checked',String(i===place))
        tile.tabIndex=i===place ? 0 : -1
      }
      if (focused) tiles.get(place).focus({preventScroll:true})
      if (other) reveal(moved)
      fill()
    },
    // A turned phone or another window: the chosen tile stays in view.
    resized() {
      if (row.clientWidth===measured) return
      reveal(false)
    },
    clear() {
      filled=false
      for (const tile of tiles.values()) tile.querySelector('img').removeAttribute('src')
    },
  }
}

// A swipe over the photo goes to the place beside it.
export function menuSwipe(menu,step) {
  let from
  menu.addEventListener('pointerdown',e=>{
    from=e.pointerType==='touch' && e.isPrimary && !e.target.closest('#launch,button,a') ? e : null
  })
  menu.addEventListener('pointercancel',()=>{from=null})
  menu.addEventListener('pointerup',e=>{
    if (!from || e.pointerId!==from.pointerId) return
    const x=e.clientX-from.clientX, y=e.clientY-from.clientY
    from=null
    if (Math.abs(x)>44 && Math.abs(x)>1.6*Math.abs(y)) step(x<0?1:-1)
  })
}
