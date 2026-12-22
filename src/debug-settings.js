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
    item.querySelector('summary').textContent='Last debug report · '+new Date(data.time).toLocaleTimeString('en-GB',{hour12:false})
    // Older versions saved preformatted text. Show any portable measurements
    // without rewriting the original report or guessing at its labels.
    const lines=data.text.split('\n')
    const report=lines.filter(line=>!/\p{Script=Han}/u.test(line))
    if (report.length!==lines.length) report.push('Some details from an older report are unavailable in English.')
    if (data.text.includes('WebGL estimate')) report.push('WebGL estimates exclude browser and decoding memory.')
    item.querySelector('pre').textContent=report.join('\n')
    item.open=false
    item.hidden=false
  } catch {}
}
