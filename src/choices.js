// The finer choices of the menu, all in one table: lists in the start menu and in the walk's own settings.
// "Auto" follows the level of detail and the device; it never locks anything.
import { mobile } from './device.js'

export const choices={
  sharpen:{group:'sharpness',label:'Sharpening',options:{off:'Off',soft:'Soft',strong:'Strong'}},
  turf:{group:'distance',label:'Grass density',options:{'0.5':'Sparse','1':'Normal','2':'Thick','4':'Very thick'}},
  lawn:{group:'distance',label:'Grass distance',options:{'1':'Near','1.5':'Medium','2':'Far'}},
  // The forms of the trees are made while the walk loads.
  leaves:{group:'distance',label:'Tree leaves nearby',options:{cards:'Twigs',single:'Single leaves'},reload:true},
}
export const choiceNames=Object.keys(choices)
// Low, Balanced, High, Ultra. Reach costs little: a tuft has 12 triangles in the distance and hundreds at the feet.
// Phones: High is what the user's good iPhone draws thirty times a second (2026-12-31); Low is far below it, for the others.
const one=['single','single','single','single']
const auto=mobile ? {turf:['0.5','1','2','4'],lawn:['1','1.5','2','2'],leaves:['cards','cards','single','single']} :
  {turf:['1','1','1','2'],lawn:['1','1','1.5','2'],leaves:one}
const tiers=['low','balanced','high','ultra']

export function readChoices(params,saved) {
  return Object.fromEntries(choiceNames.map(name=>{
    const value=params.get(name)??saved?.[name]
    return [name,Object.hasOwn(choices[name].options,value) ? value : 'auto']
  }))
}
export const pickChoices=settings=>Object.fromEntries(choiceNames.map(name=>[name,settings[name]??'auto']))
export function resolved(settings,name) {
  const value=settings[name]??'auto'
  if (value!=='auto') return value
  if (name==='sharpen') return /^taa/.test(settings.aa) || settings.aa==='auto' && settings.high && !mobile ? 'soft' : 'off'
  return auto[name][Math.max(0,typeof settings.lod==='string' ? tiers.indexOf(settings.lod) : settings.high ? 2 : 0)]
}
let current={}
export function setChoices(settings) {current=Object.fromEntries(choiceNames.map(name=>[name,resolved(settings,name)]))}
export const chosen=name=>current[name]

// Rows for one place in the page: every element with data-choices="group" gets the lists of that group ("" for all).
export function choiceRows(container,commit,walking=false) {
  const lists=[]
  for (const place of container.querySelectorAll('[data-choices]')) for (const [name,{group,label,options,reload}] of Object.entries(choices)) {
    if (place.dataset.choices && place.dataset.choices!==group || walking && reload) continue
    const row=document.createElement('div'), text=document.createElement('label'), box=document.createElement('span'), list=document.createElement('select')
    row.className='row';box.className='select-box'
    list.id=(walking?'walk-':'start-')+name;text.htmlFor=list.id;text.textContent=label
    list.add(new Option('Auto','auto'))
    for (const [value,word] of Object.entries(options).sort(([a],[b])=>a-b || 0)) list.add(new Option(word,value))
    list.onchange=()=>commit({[name]:list.value})
    box.append(list);row.append(text,box);place.append(row);lists.push([name,list])
  }
  return settings=>{
    for (const [name,list] of lists) {
      list.options[0].textContent='Auto · '+(name==='turf' && mobile && settings.lod==='low' ? 'None' : choices[name].options[resolved(settings,name)])
      list.value=settings[name]??'auto'
    }
  }
}
