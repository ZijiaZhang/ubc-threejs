import { mobile } from './device.js'
import { gpuMode } from './gpu-mode.js'

// Use the same distance limits for the editor, URL and renderer. Only
// manually changed values persist, so a new view range still sets defaults.
function profile(settings) {
  const {high,range,features={},lod={}}=settings
  const far=range==='long'||(range==='auto' && high)
  const rows=[], values={}
  let group
  function slider(key,label,min,max,initial,hint,disabled=false,step=1) {
    const raw=Number.isFinite(lod[key])?lod[key]:initial
    const value=Number((Math.round(Math.max(min,Math.min(max,raw))/step)*step).toFixed(1))
    values[key]=value
    rows.push({group,key,label,min,max,step,value,hint:typeof hint==='function'?hint(value):hint,disabled})
    return value
  }
  const note=(label,value,hint)=>rows.push({group,label,value,hint})
  const plants=features.plants!==false
  const horizon=far?780:580

  group='建筑与场地'
  slider('facade','建筑精模',34,mobile?300:far?600:550,mobile?68:far?300:155,
    m=>features.facades===false ? '远处建筑精模已关闭。保留 34 米内的入口。' :
      '34 米内保留入口。已加载精模保留到 '+(m+(mobile?15:35))+' 米，轮廓到 '+(far?780:590)+' 米。',features.facades===false)
  slider('museum','Beaty 展厅',60,300,160,m=>'按展厅外缘计算。远离到 '+(m+40)+' 米后释放内部模型。')
  const structure=slider('structure','街景大构件',64,510,far?366:226,'包括钟楼、工程纪念碑和部分灯具。',false,2)
  const band=(reduction,base)=>m=>'按密度在 '+2*Math.round(m*(1-reduction/base)/2)+'–'+m+' 米停止绘制，密集区更早简化。'
  const fittings=slider('fittings','街具与铺装',36,Math.min(360,structure),far?212:120,
    far?band(70,212):band(36,120),false,2)
  slider('bevel','小构件与砖边倒角',20,Math.min(240,fittings),far?118:64,
    features.fittings===false?'街具与铺装细节已关闭。':far?band(58,118):band(28,64),features.fittings===false,2)
  note('道路与地形',(far?790:585)+' 米','按地块边界加载，超过 '+(far?838:633)+' 米释放。未到齐时使用备用地形。')
  note('绿篱枝叶','12 米','按分块边界显示细枝，超过 19 米释放。')

  group='Main Mall 红橡树'
  const oak=slider('oak','精细树冠',5,200,mobile?(far?25:11):(far?142:75),
    plants?'从树干中心量起，到此距离后转为中等模型。':'精细树木已关闭，近景使用中等模型。',!plants)
  const mid=slider('oakMid','中等树冠',oak+5,400,mobile?Math.round(oak*(far?48/21:26/9)):Math.round(oak*(far?282/142:156/75)),
    '超过此距离后改用简化枝干和叶片。')
  if (mobile) slider('oakFar','简化树冠',mid+12,540,Math.round(oak*(far?100/21:68/9)),
    '再远使用树冠贴片，最远到 '+horizon+' 米。')
  else note('简化树冠',horizon+' 米','保留街道尽头的树木轮廓。')
  const wood=slider('wood','近看枝干细节',0,Math.min(oak-3,mobile?20:90),mobile?0:far?58:0,
    '0 米关闭最高精度枝干。开启会增加显存和绘制量。',!plants)
  const distance=mobile?[0,wood,oak,mid,values.oakFar,horizon]:[0,wood,oak,mid,horizon]
  // Keep the two sides of a transition complementary, even when users
  // move adjacent LOD thresholds close together. A zero width skips LOD0.
  const widths=mobile?[0,1,2,4,9,22]:[0,5,10,18,22]
  const fade=widths.map((w,i)=>i===0?0:Math.min(w,(distance[i]-distance[i-1])*.45,
    i===distance.length-1?Infinity:(distance[i+1]-distance[i])*.45))
  values.oakProfile={distance,fade}
  note('树根与落叶','54 / 60 米','树根在 44–54 米渐隐，超过 58 米释放。落叶超过 76 米释放。')

  group='其他植被与景石'
  const mesh=(key,label,base,end,outer,disabled=!plants)=>{
    slider(key,label,1,end,Math.round(base*(mobile?1.18:1)),
      '中等模型最远到 '+end+' 米'+(outer?'，远景贴片最远到 '+outer+' 米。':'。'),disabled)
  }
  mesh('tree','乔木精模',far?52:32,far?156:88,horizon)
  mesh('shrub','灌木精模',far?20:12,far?56:34,far?185:122)
  mesh('herb','草本植物精模',far?13:8,far?44:27)
  mesh('stone','景石精模',far?38:23,far?150:95,0,false)
  slider('bed','花坛精模',2,high?64:48,mobile?(high?18:14):(high?26:18),
    '矮小植物更早切换。花坛贴片最远到 '+(far?140:92)+' 米。',!plants)
  const grassBase=far?5.6:4.6
  slider('grass','最密草层',.5,far?20:16,grassBase,
    '近、中、远草块分别覆盖到 '+(far?'20、48、108':'16、30、64')+' 米。',features.grass===false,.1)
  values.grassScale=values.grass/grassBase

  group='视距与光影'
  note('太阳阴影',features.shadows===false?'已关闭':features.farShadows===false?'仅近段':(far?240:175)+' 米',
    '近段约 '+(far?63:46)+' 米。模型距离不改变阴影图范围。')
  note('远景雾',(far?'48–745':'39–555')+' 米','远处的模型会逐渐融入背景。')
  if (high && features.glass!==false && settings.reflection==='baked')
    note('逐墙预制反射','110–155 米','远处玻璃过渡到区域全景。')
  return {rows,values}
}

export const lodRows=settings=>profile(settings).rows
export let levels=null
export let lod={}
export function setLod(settings) {
  lod=settings.lod??{}
  levels=gpuMode?profile(settings).values:null
}

export function readLod(params,saved,settings) {
  let input
  if (params.has('lod')) {
    try {input=JSON.parse(params.get('lod'))} catch {}
  } else if (!params.has('triangles') && saved?.lod) input=saved.lod
  else {
    // Older saved triangle targets approximate several independent ranges.
    const n=Number(params.get('triangles')??saved?.triangleTarget)
    if (!Number.isFinite(n)||n<=0) return {}
    const delta=n-(mobile?4:14)
    const detail=Math.max(-1,Math.min(1,delta/(mobile?(delta<0?2:6):10)))
    const far=settings.range==='long'||(settings.range==='auto'&&settings.high)
    const base=mobile?(far?21:9):(far?142:75)
    const ratio=1+detail*(detail<0 ? .48 : mobile ? .62 : .34)
    const close=1+.55*detail
    input={oak:Math.round(base*ratio),tree:(far?52:32)*close,shrub:(far?20:12)*close,
      herb:(far?13:8)*close,stone:(far?38:23)*close,
      bed:(mobile?(settings.high?16:12):(settings.high?26:18))*(1+.45*detail),
      grass:far?5.6:4.6}
  }
  if (!input || typeof input!=='object') return {}
  const clean={}
  for(const {key,value} of lodRows({...settings,lod:input})) {
    if (key && Number.isFinite(input[key])) clean[key]=value
  }
  return clean
}
