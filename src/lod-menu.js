import { mobile } from './device.js'
import { engine } from './gpu-mode.js'
import { lodNames, lodRows, lodLabel } from './lod.js'

function add(parent,tag,text) {
  const node=document.createElement(tag)
  if (text!=null) node.textContent=text
  parent.append(node)
  return node
}

// Build the comparison from the same clamped distances the renderer uses.
function compare(settings) {
  const dialog=document.getElementById('lod-settings'), list=document.getElementById('lod-list')
  const tiers=Object.keys(lodNames)
  if (typeof settings.lod!=='string') tiers.unshift(settings.lod)
  const columns=tiers.map(lod=>lodRows({...settings,lod}))
  list.replaceChildren()
  const table=add(list,'table')
  table.setAttribute('aria-label','LOD switch distances in metres')
  const header=add(add(table,'thead'),'tr')
  add(header,'th','Range (m)').scope='col'
  const mark=(node,tier)=>{
    node.dataset.tier=typeof tier==='string'?tier:'legacy'
    if (tier===settings.lod) node.className='active'
  }
  for (const tier of tiers) {
    const th=add(header,'th',lodLabel(tier))
    th.scope='col'
    mark(th,tier)
  }
  let section,group
  columns[0].forEach(({key,group:name,label,disabled},i)=>{
    if (name!==group) {
      group=name
      section=add(table,'tbody')
      const title=add(add(section,'tr'),'th',name)
      title.scope='rowgroup'
      title.colSpan=tiers.length+1
    }
    const row=add(section,'tr')
    row.dataset.key=key
    if (disabled) row.className='inactive'
    add(row,'th',label).scope='row'
    tiers.forEach((tier,j)=>mark(add(row,'td',columns[j][i].value),tier))
  })
  const view=settings.range==='long'?'Long':'Standard'
  document.getElementById('lod-note').textContent=lodLabel(settings.lod)+' · '+view+
    ' view distance. Models may switch sooner in dense areas.'+(columns[0].some(r=>r.disabled)?' Grey rows are off.':'')
  dialog.onpointerdown=dialog.onkeydown=event=>event.stopPropagation()
  document.getElementById('cancel-lod').onclick=()=>dialog.close()
  dialog.showModal()
  list.scrollTop=0
}

export function lodMenu(button,commit) {
  const row=button.closest('.lod-control'), container=row.parentElement
  const group=row.querySelector('.lod-tiers')
  const quality=container.querySelector('.quality-control')
  const [low,high]=quality.querySelectorAll('button')
  const auto=container.querySelector('[data-range="auto"],[data-distance="auto"]')
  let settings
  for (const [tier,label] of Object.entries(lodNames)) {
    const option=add(group,'button',label)
    option.type='button'
    option.dataset.lod=tier
    option.onclick=()=>{if (tier!==settings.lod) commit(tier)}
  }
  button.onclick=()=>compare(settings)
  return next=>{
    settings=next
    const original=(settings.renderer??engine)==='original'
    row.hidden=original
    auto.hidden=!original
    // The original renderer retains its two bundled quality modes.
    const name=original?'Quality':'Shadow size'
    quality.querySelector('b').textContent=name
    quality.lastElementChild.setAttribute('aria-label',name)
    low.textContent=original?'Performance':mobile?'768':'2048'
    high.textContent=original?'Quality':mobile?'1536':'4096'
    quality.hidden=!original && !settings.features.shadows
    if (original) return
    button.querySelector('small').textContent=typeof settings.lod==='string'?'Distances ›':'Custom ›'
    for (const option of group.children) {
      const active=settings.lod===option.dataset.lod
      option.classList.toggle('chosen',active)
      option.setAttribute('aria-pressed',String(active))
    }
  }
}
