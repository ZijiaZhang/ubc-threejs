import { mobile } from './device.js'
import { strong } from './power.js'
import { choiceNames } from './choices.js'
import { featureDefaults, featureVisible } from './features.js'

const tiers={low:'Low',medium:'Medium',high:'High',ultra:'Ultra'}
// A phone and a computer have a table each. A phone's High is about 30 pictures a second on the user's
// good iPhone; Medium and Low leave room for weaker ones and take less memory. Ultra is for who wants to try.
const settings=mobile ? {
  low:   {lod:'low',      high:false,range:'standard',aa:'off', scale:'75', shadow:'auto',pixels:'0.5'},
  medium:{lod:'balanced', high:false,range:'long',    aa:'fxaa',scale:'100',shadow:'auto',pixels:'0.7'},
  high:  {lod:'high',     high:true, range:'long',    aa:'taa', scale:'100',shadow:'auto',pixels:'1'},
  ultra: {lod:'ultra',    high:true, range:'long',    aa:'taa', scale:'125',shadow:'auto',pixels:'1.3'}
} : {
  low:   {lod:'low',      high:false,range:'standard',aa:'off', scale:'75', shadow:'auto'},
  medium:{lod:'balanced', high:false,range:'long',    aa:'fxaa',scale:'100',shadow:'auto'},
  high:  {lod:'high',     high:true, range:'long',    aa:'taa', scale:'125',shadow:'auto'},
  ultra: {lod:'ultra',    high:true, range:'long',    aa:'taa', scale:strong?'150':'125',shadow:'4096'}
}

// Only graphics fields belong to a preset. Keep the current location, time,
// debug state and textures.
function graphics(id) {
  const high=mobile ? id==='ultra' : id==='high' || id==='ultra', mid=id!=='low'
  const options={...featureDefaults,farShadows:mid,volume:high,fog:mid,bloom:mid,ao:high,exposure:mid}
  const features=Object.fromEntries(Object.entries(options).filter(([name])=>featureVisible(name)))
  return {display:{pixels:'auto',...settings[id],reach:'auto',...Object.fromEntries(choiceNames.map(name=>[name,'auto'])),reflection:high && !mobile?'live':'baked',baked:true},features}
}
const profiles=Object.fromEntries(Object.keys(tiers).map(id=>[id,graphics(id)]))
// ?preset=low|medium|high|ultra: a walk with exactly this preset, whatever the visitor chose before.
export const presetSettings=id=>Object.hasOwn(profiles,id) ? profiles[id] : null
const matches=(current,values)=>Object.keys(values).every(key=>current[key]===values[key])
export function currentPreset(state) {
  return Object.keys(tiers).find(id=>{
    const {display,features}=profiles[id]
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
      const {display,features}=profiles[id]
      apply({...display,features:{...state.features,...features}})
    }
    group.append(button)
  }
  return next=>{
    state=next
    const id=currentPreset(state)
    row.querySelector('small').hidden=!!id
    for (const button of group.children) {
      const on=button.dataset.preset===id
      button.classList.toggle('chosen',on)
      button.setAttribute('aria-pressed',String(on))
    }
  }
}
