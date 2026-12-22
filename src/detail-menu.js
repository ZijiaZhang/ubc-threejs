import { mobile } from './device.js'
import { featureDefaults, featureVisible } from './features.js'

const groups=[
  ['Buildings and paths',[
    ['facades','Distant buildings','When off, buildings beyond 34 m use simpler models.'],
    ['fittings','Street furniture and paving','Adds small fixtures and bevelled paving edges.'],
    ['paverEdges','Paver wear','Shows joints, chips and wear on individual pavers.'],
    ['textures','High-resolution textures','Adds detail to nearby walls, paving and bark.'],
  ]],
  ['Vegetation',[
    ['plants','Detailed trees and shrubs','When off, trees and shrubs are simpler. Small plants and fallen leaves are hidden.'],
    ['grass','3D grass','When off, lawns use a flat grass texture.'],
  ]],
  ['Lighting and reflections',[
    ['groundLight','Ground lighting · 5 cm','When off, ground lighting uses 16 cm spacing.'],
    ['atlas','Surface lighting · WebP','Loads individual lightmaps for nearby surfaces as you walk.'],
    ['shadows','Real-time shadows','Buildings, trees and street furniture cast shadows.'],
    ['farShadows','Distant shadows','Extends shadows to 175 m on Standard or 240 m on Long. Requires real-time shadows.'],
    ['glass','Glass reflections',{baked:'Uses individual glass panels up close and local panoramas farther away.',live:'Reflects nearby buildings and sky in real time.'},true],
    ['water','Fountain reflections',{baked:'Baked reflections follow your view and the ripples.',live:'Updates reflected buildings as you move.'},true],
    ...(mobile ? [] : [['post','Advanced post-processing','Enables ambient occlusion, bloom, light shafts and TAA.',true]]),
  ]],
  ['Startup',[
    ['prewarm','Shader preloading','Compiles tree, building and street shaders up front to reduce stutter. Requires a reload.'],
  ]],
]
groups.unshift(['Advanced effects',[
  ['fog','Light shafts','Shows sunbeams during the day and at sunset. Requires real-time shadows.',true],
  ['volume','Volumetric lighting','Samples shadows at 24 points along each view ray. Turn off for screen-space shafts.',true],
  ['bloom','Bloom','Adds a soft glow around sunlight and lamps.',true],
  ['ao','Ambient occlusion (AO)','Deepens shadows in crevices and where objects touch.',true],
  ['exposure','Auto exposure','Gradually adjusts brightness as the view changes.',true],
],mobile ? 'These effects use more memory. Select TAA under Anti-aliasing.' : 'Requires advanced post-processing. Adjust each effect during your walk.'])

export function detailMenu(getDraft,refresh) {
  const dialog=document.getElementById('detail-settings')
  const list=document.getElementById('detail-list')
  const inputs=new Map()
  const reflectionHints=new Map()
  const enhance=document.getElementById('enhance-details')
  enhance.hidden=!mobile
  for (const [heading,rows,description] of groups) {
    const section=document.createElement('section')
    const title=document.createElement('h2')
    title.textContent=heading
    section.append(title)
    if (description) {
      const note=document.createElement('p')
      note.textContent=description
      section.append(note)
    }
    for (const [name,label,note,highOnly] of rows) {
      const row=document.createElement('label')
      row.className='toggle'
      row.htmlFor='feature-'+name
      const copy=document.createElement('span')
      copy.append(label)
      if (highOnly) {
        const badge=document.createElement('em')
        badge.textContent='Quality only'
        copy.append(badge)
      }
      const hint=document.createElement('small')
      if (typeof note==='string') hint.textContent=note
      else reflectionHints.set(hint,note)
      copy.append(hint)
      const input=document.createElement('input')
      input.type='checkbox'
      input.defaultChecked=featureDefaults[name]
      input.setAttribute('role','switch')
      input.id=row.htmlFor
      input.setAttribute('aria-label',label)
      inputs.set(name,input)
      row.append(copy,input)
      section.append(row)
    }
    list.append(section)
  }
  document.getElementById('advanced').onclick=()=>{
    const draft=getDraft()
    for (const [name,input] of inputs) {
      input.parentElement.hidden=!featureVisible(name,draft.renderer)
      input.checked=draft.features[name]
      const badge=input.parentElement.querySelector('em')
      if (badge) badge.hidden=draft.renderer!=='original'
    }
    for (const section of list.children) section.hidden=!section.querySelector('label:not([hidden])')
    for (const [hint,notes] of reflectionHints) hint.textContent=notes[draft.reflection]
    document.getElementById('details-note').textContent=
      'Changes apply on your next walk. '+(draft.renderer!=='original'||draft.high?'Turn off details to reduce loading or rendering time.':'Performance mode skips effects marked “Quality only”.')
    dialog.showModal()
    list.scrollTop=0
  }
  function preset(checked) {
    for(const [name,input] of inputs) if (!input.parentElement.hidden) input.checked=checked(name,input)
  }
  document.getElementById('disable-details').onclick=()=>preset(()=>false)
  document.getElementById('reset-details').onclick=()=>preset((name,input)=>input.defaultChecked)
  enhance.onclick=()=>preset((name,input)=>input.checked ||
    ['fog','bloom','ao','exposure','shadows','farShadows','volume','prewarm'].includes(name))
  document.getElementById('cancel-details').onclick=()=>dialog.close()
  document.getElementById('apply-details').onclick=()=>{
    const draft=getDraft()
    for (const [name,input] of inputs) draft.features[name]=input.checked
    dialog.close()
    refresh()
  }
}
