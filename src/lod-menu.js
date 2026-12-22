import { engine } from './gpu-mode.js'
import { lodRows } from './lod.js'

const $=id=>document.getElementById(id)
function child(parent,tag,style) {
  const el=document.createElement(tag)
  if (style) el.className=style
  parent.append(el)
  return el
}
function text(el,value) {
  if (el.textContent!==value) el.textContent=value
}

// Build once per opening. One distance can affect several other distances
// and notes, but the thumb under the user's finger must keep its DOM node.
function mountRow(section,key,edit) {
  const item=child(section,'div',key?'lod-item':'lod-item readonly')
  const summary=child(item,'div','lod-summary')
  const title=child(summary,key?'label':'span')
  const output=child(summary,'output')
  const note=child(item,'p')
  let input,low,high
  if (key) {
    const track=child(item,'div','lod-track')
    low=child(track,'span')
    input=child(track,'input')
    high=child(track,'span')
    input.type='range'
    input.id=title.htmlFor='lod-'+key
    output.id=input.id+'-value'
    output.setAttribute('for',input.id)
    note.id=input.id+'-note'
    input.setAttribute('aria-describedby',note.id)
    input.oninput=()=>edit(key,input.valueAsNumber)
  }
  return ({label,hint,value,min,max,step,disabled})=>{
    const distance=typeof value==='number' ? value+' 米' : value??''
    text(title,label)
    text(output,distance)
    text(note,hint??'')
    output.hidden=!distance
    note.hidden=!hint
    if (!input) return
    item.classList.toggle('is-disabled',!!disabled)
    input.disabled=!!disabled
    text(low,String(min))
    text(high,String(max))
    if (input.min!==String(min)) input.min=min
    if (input.max!==String(max)) input.max=max
    if (input.step!==String(step)) input.step=step
    if (input.valueAsNumber!==value) input.value=value
    input.setAttribute('aria-valuetext',distance)
    const fill=max>min ? (input.valueAsNumber-min)/(max-min) : 0
    input.style.setProperty('--fill',100*fill+'%')
  }
}

function open(settings,commit) {
  const dialog=$('lod-settings'), list=$('lod-list'), jump=$('lod-jump')
  const draft={...settings,lod:{...settings.lod}}
  const groups=new Map(), rows=[]
  function refresh() {
    lodRows(draft).forEach((row,i)=>rows[i](row))
  }
  function edit(key,value) {
    draft.lod[key]=value
    refresh()
  }
  list.replaceChildren()
  jump.replaceChildren(new Option('跳转分组',''))
  for (const row of lodRows(draft)) {
    if (!groups.has(row.group)) {
      const section=child(list,'section')
      child(section,'h2').textContent=row.group
      groups.set(row.group,section)
      jump.add(new Option(row.group,row.group))
    }
    const update=mountRow(groups.get(row.group),row.key,edit)
    update(row)
    rows.push(update)
  }
  jump.parentElement.hidden=groups.size<2
  jump.onchange=()=>{
    const section=groups.get(jump.value)
    if (section) list.scrollTop=section.offsetTop
    jump.selectedIndex=0
  }
  // Keep the walk's settings open and let the dialog own keyboard input,
  // including native slider navigation and Escape to discard the draft.
  dialog.onpointerdown=dialog.onkeydown=event=>event.stopPropagation()
  $('reset-lod').onclick=()=>{
    draft.lod={}
    refresh()
  }
  $('cancel-lod').onclick=()=>dialog.close()
  $('apply-lod').onclick=()=>{
    // Keep manual ranges ordered even after moving an adjacent slider.
    for (const {key,value} of lodRows(draft)) {
      if (key && Object.hasOwn(draft.lod,key)) draft.lod[key]=value
    }
    dialog.close()
    commit(draft.lod)
  }
  dialog.showModal()
  list.scrollTop=0
}

export function lodMenu(button,commit) {
  let settings
  button.onclick=()=>open(settings,commit)
  return next=>{
    settings=next
    button.closest('.lod-control').hidden=(settings.renderer??engine)==='original'
  }
}
