import { mobile } from './device.js'
import { featureDefaults, featureVisible } from './features.js'

const groups=[
  ['建筑与路面',[
    ['facades','远处建筑精模','关闭后只精绘 34 米内的建筑，远处保留轮廓'],
    ['fittings','街具与铺装细节','关闭后略去小构件和砖边倒角'],
    ['paverEdges','铺砖边缘磨损','独立砖块的接缝、缺角和磨损'],
    ['textures','近景高清贴图','外墙、铺装和树皮的高清材质'],
  ]],
  ['植被',[
    ['plants','精细树木与灌木','关闭后简化树冠和灌木，省去草本植物与落叶'],
    ['grass','立体草坪','关闭后保留地面草坪贴图'],
  ]],
  ['光照与反射',[
    ['groundLight','地面光照 · 5 cm','关闭后使用 16 厘米基础光照'],
    ['atlas','表面光照 · WebP','分块载入附近模型的独立光照图和坐标'],
    ['shadows','实时阴影','建筑、树木和街具投下的动态阴影'],
    ['farShadows','远段阴影','标准视距最远 175 米，远景最远 240 米。需开启实时阴影。'],
    ['glass','玻璃环境反射',{baked:'近处按玻璃墙面分段取样，远处使用区域全景',live:'实时采集周围建筑和天空的倒影'},true],
    ['water','喷泉水面倒影',{baked:'预制倒影随视角和实时波纹变化',live:'随视角实时更新水中的建筑倒影'},true],
    ...(mobile ? [] : [['post','高级后期','环境遮蔽、辉光、体积光与 TAA 支持',true]]),
  ]],
  ['启动选项',[
    ['prewarm','着色器预热','提前编译树木、建筑和街具材质，减少走动时的卡顿。更改后需重新载入。'],
  ]],
]
groups.unshift(['高级效果',[
  ['fog','体积光','日间或傍晚可见光束，需开启实时阴影',true],
  ['volume','体积光阴影采样','沿视线采样 24 次阴影。需开启体积光，关闭采样后使用屏幕空间光束。',true],
  ['bloom','辉光','让阳光和灯光的亮部向外柔和扩散',true],
  ['ao','环境遮蔽（AO）','加深缝隙和物体接触处的阴影',true],
  ['exposure','自动曝光','随视野明暗变化逐渐调整画面亮度',true],
],mobile ? '开启会增加内存占用。TAA 可在抗锯齿中单独选择。' : '需开启高级后期。可在漫步设置中逐项调整。'])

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
        badge.textContent='仅精细'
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
      '重新开始漫步后生效。'+(draft.renderer!=='original'||draft.high?'关闭选项可减少载入或绘制。':'标有「仅精细」的效果在流畅档下不启用。')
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
