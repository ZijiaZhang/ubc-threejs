const key='ubc-walk.debug.v1', sampleKey=key+'.sample'
export function debugEnabled(params) {
  if (params.has('debug')) return params.get('debug')!=='0'
  try {return localStorage.getItem(key)==='1'} catch {return false}
}
export function saveDebug(enabled) {
  try {localStorage.setItem(key,enabled?'1':'0')} catch {}
}
export function saveSample(text) {
  try {
    localStorage.setItem(sampleKey,JSON.stringify({time:Date.now(),text}))
  } catch {}
}
export function showLastSample() {
  const item=document.getElementById('last-debug')
  item.hidden=true
  try {
    const data=JSON.parse(localStorage.getItem(sampleKey))
    if (typeof data?.text!=='string' || !Number.isFinite(data.time)) return
    item.querySelector('summary').textContent='上次调试记录 · '+new Date(data.time).toLocaleTimeString('zh-CN',{hour12:false})
    item.querySelector('pre').textContent=data.text+(data.text.includes('WebGL 估算') ?
      '\n仅估算 WebGL 资源，不含浏览器和解码内存。' : '')
    item.open=false
    item.hidden=false
  } catch {}
}
