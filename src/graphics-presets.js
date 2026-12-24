import { mobile } from './device.js'
import { engine } from './gpu-mode.js'
import { featureDefaults, featureVisible } from './features.js'

const tiers={low:'Low',medium:'Medium',high:'High'}
const settings={
  low:   {lod:'low',      high:false,range:'standard',aa:'off', scale:'75', shadow:'auto'},
  medium:{lod:'balanced', high:false,range:'long',    aa:'fxaa',scale:'100',shadow:'auto'},
  high:  {lod:'high',     high:true, range:'long',    aa:'taa', scale:'125',shadow:'auto'}
}

// Only graphics fields belong to a preset. Keep the current location, time,
// renderer, debug state, textures and options exclusive to a different backend.
function graphics(id,renderer) {
  const high=id==='high', mid=id!=='low'
  const options={...featureDefaults,farShadows:mid,volume:high,fog:mid,bloom:mid,ao:high,exposure:mid}
  const features=Object.fromEntries(Object.entries(options).filter(([name])=>featureVisible(name,renderer)))
  return {display:{...settings[id],pixels:'auto',reach:'auto',reflection:high && !mobile?'live':'baked',baked:true},features}
}
const profiles=Object.fromEntries(['webgpu','webgl2'].map(renderer=>
  [renderer,Object.fromEntries(Object.keys(tiers).map(id=>[id,graphics(id,renderer)]))]))
const matches=(current,values)=>Object.keys(values).every(key=>current[key]===values[key])
export function currentPreset(state) {
  const available=profiles[state.renderer??engine]
  if (available) return Object.keys(tiers).find(id=>{
    const {display,features}=available[id]
    return matches(state,display) && matches(state.features,features)
  })
}
export function presetMenu(row,apply) {
  const group=row.querySelector('[role=group]')
  let state
  for (const [id,name] of Object.entries(tiers)) {
    const button=document.createElement('button')
    button.type='button'
    button.dataset.preset=id
    button.textContent=name
    button.onclick=()=>{
      if (currentPreset(state)===id) return
      const {display,features}=profiles[state.renderer??engine][id]
      apply({...display,features:{...state.features,...features}})
    }
    group.append(button)
  }
  return next=>{
    state=next
    row.hidden=(state.renderer??engine)==='original'
    if (row.hidden) return
    const id=currentPreset(state)
    row.querySelector('small').hidden=!!id
    for (const button of group.children) {
      const on=button.dataset.preset===id
      button.classList.toggle('chosen',on)
      button.setAttribute('aria-pressed',String(on))
    }
  }
}
