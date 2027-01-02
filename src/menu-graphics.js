import { currentPreset } from './graphics-presets.js'
import { demanding, preferences, resolveRange } from './display.js'
import { mobile } from './device.js'
import { featureSettings, featureVisible } from './features.js'

const $=id=>document.getElementById(id)
const names={low:'Low',medium:'Medium',high:'High',ultra:'Ultra'}

// Everything as on a first visit. Neither the link nor the browser may bring
// other settings in.
export function suggestedGraphics() {
  const {light:_,place:__,...settings}=preferences(new URLSearchParams(),{})
  const values={...settings,reflection:mobile?'baked':'live',
    features:featureSettings(new URLSearchParams('off=&on='))}
  resolveRange(values)
  return values
}
function untouched(draft) {
  const {features,...values}=suggestedGraphics()
  return Object.keys(values).every(key=>draft[key]===values[key]) &&
    Object.keys(features).every(key=>!featureVisible(key) || draft.features[key]===features[key])
}

// One line in the corner says what is set. It opens the settings: at the side
// of a wide window, where the menu stays in use beside them, and from below on
// an upright screen.
export function menuGraphics() {
  const sheet=$('graphics'), button=$('open-graphics')
  const beside=matchMedia('(min-width:760px) and (orientation:landscape)')
  function show() {
    if (beside.matches) sheet.show()
    else sheet.showModal()
    button.setAttribute('aria-expanded','true')
    $('menu').classList.toggle('beside',beside.matches)
  }
  function close() {
    if (sheet.open) sheet.close()
    closed()
  }
  function closed() {
    if (sheet.open) return
    button.setAttribute('aria-expanded','false')
    $('menu').classList.remove('beside')
  }
  button.onclick=()=>{
    if (sheet.open) return close()
    show()
    sheet.querySelector('.sheet-list').scrollTop=0
  }
  $('close-graphics').onclick=$('done-graphics').onclick=close
  // A tap beside the sheet
  sheet.onclick=e=>{if (e.target===sheet && sheet.matches(':modal')) close()}
  sheet.onclose=closed
  // Turned while open: the same settings, in their other place.
  beside.addEventListener('change',()=>{
    if (!sheet.open) return
    const {scrollTop}=sheet.querySelector('.sheet-list')
    sheet.close()
    show()
    sheet.querySelector('.sheet-list').scrollTop=scrollTop
  })
  return {
    close,
    open:()=>{if (!sheet.open) show()},
    isOpen:()=>sheet.open,
    sync(draft,{width,height}) {
      const own=!currentPreset(draft)
      const plain=untouched(draft), heavy=demanding(draft)
      if (own) document.querySelector('#graphics .preset-row small').textContent=plain?'Suggested':'Custom'
      $('graphics-now').textContent=(own ? plain?'Suggested':'Custom' : names[currentPreset(draft)])+' · '+width+' × '+height
      button.classList.toggle('heavy',heavy)
      button.title=heavy?'Above the suggested settings for this device':'Graphics settings'
    },
  }
}
