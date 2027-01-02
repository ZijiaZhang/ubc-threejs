// What a frame costs the graphics chip of this computer or phone, group by group, standing still.
// ?bench=1: here, all questions, twice (two minutes). ?bench=walk: five places, fewer questions, once (three to four minutes).
// ?bench=short: five places with four measurements each, for two addresses one after the other.
// ?bench=turf&grass=1,1: lawns of several densities and reaches, one after the other, at two lawns.
// ?bench=ground: what the layers of the ground cost, one after the other left out of its material, at three places.
// Results go on the screen and, place by place, as a line in the log of the local server; numbers only.
import { Vector2 } from 'three'
import { MeshBasicNodeMaterial } from 'three/webgpu'
import { vec3 } from 'three/tsl'
import { probe } from './gpu-ground.js'
import { features } from './features.js'
import { mobile } from './device.js'
const GROUPS={
  twigs:/shoots$/, cards:/^Trees (?!wood)|^Nitobe .* leaf/, wood:/^Trees wood|limbs$|branches$|^Nitobe .* wood/, grass:/^Sod$|^Lawn$/,
  street:/props\/|^SEC_|^Base SEC/, inside:/Contents|Fabric|Plain|ground floor/, small:/Small things/, houses:/^[A-Z][A-Z0-9]{2,4}$/,
}
const ALL=[
  {name:'NEST 广场',x:228,z:52,yaw:-.35,pitch:0},
  {name:'Main Mall 橡树',x:-87.5,z:-70,yaw:-2.65,pitch:.12},
  {name:'Wyman 草坪',x:-80,z:-72,yaw:.88,pitch:-.45},
  {name:'NEST 东边红杉',x:258,z:20,yaw:-1.9,pitch:.1},
  {name:'Vanier 草地和树',x:-342,z:178,yaw:-2.34,pitch:0},
  {name:'白桦林',x:-484,z:268,yaw:0,pitch:0},
]
const WORD={noise:'不算噪声',reads:'不读图',round:'读图不加细',round4:'读图加细到4',same:'地面照旧',flat:'地面只涂一色',pattern:'地面不要花纹',field:'地面不要天光',shade:'地面不要太阳阴影',env:'地面不要环境反射',sec:'去掉地',props:'去掉街道件',all:'全部',shown:'楼后面的也画',mixed:'叶子不放最后',masked:'铺装带镂空',ao:'关环境遮蔽',volume:'关体积光',bloom:'关泛光',half:'像素减到四分之一',twigs:'去掉近处树叶',cards:'去掉远处树叶',
  wood:'去掉树枝',grass:'去掉草',street:'去掉街道',inside:'去掉室内',small:'去掉小物件',houses:'去掉楼',nothing:'什么都不画'}
const SHORT=['ao','half','twigs','cards','wood','grass','street','houses','nothing'], KEPT='ubc-bench-'+new URLSearchParams(globalThis.location?.search ?? '').get('bench')
const frame=()=>new Promise(requestAnimationFrame), pause=ms=>new Promise(r=>setTimeout(r,ms))
const middle=v=>v.sort((x,y)=>x-y)[v.length>>1]

// The chip's own clock. Two times for each pass.
function chipClock(renderer) {
  const {device}=renderer.backend, COUNT=512
  const set=device.createQuerySet({type:'timestamp',count:COUNT}), a=device.createBuffer({size:8*COUNT,usage:GPUBufferUsage.QUERY_RESOLVE|GPUBufferUsage.COPY_SRC}), b=device.createBuffer({size:8*COUNT,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ})
  const begin=GPUCommandEncoder.prototype.beginRenderPass
  let on=false, n=0
  GPUCommandEncoder.prototype.beginRenderPass=function(d) {
    if (on && 2*n+2<=COUNT && !d.timestampWrites) {
      d={...d,timestampWrites:{querySet:set,beginningOfPassWriteIndex:2*n,endOfPassWriteIndex:2*n+1}}
      n++
    }
    return begin.call(this,d)
  }
  return {name:'chip',step:frame,async once() {
    n=0;on=true
    await frame()
    on=false
    if (!n) return null
    const e=device.createCommandEncoder(), bytes=16*n
    e.resolveQuerySet(set,0,2*n,a,0);e.copyBufferToBuffer(a,0,b,0,bytes);device.queue.submit([e.finish()])
    await b.mapAsync(GPUMapMode.READ,0,bytes)
    const t=[...new BigUint64Array(b.getMappedRange(0,bytes))].map(Number);b.unmap()
    let longest=0
    for (let i=0;i<t.length;i+=2) longest=Math.max(longest,t[i+1]-t[i])
    return {all:(Math.max(...t)-Math.min(...t))/1e6,scene:longest/1e6}
  }}
}
// Without it (Safari): one frame at a time, from the start of the script until the chip is done. Some ms of script are in it.
function waitClock(renderer,tick) {
  const {queue}=renderer.backend.device
  const step=async()=>{await frame();tick(performance.now());await queue.onSubmittedWorkDone()}
  return {name:'wait',step,start:()=>renderer.setAnimationLoop(null),stop:()=>renderer.setAnimationLoop(tick),async once() {
    await frame()
    const from=performance.now()
    tick(from)
    const sent=performance.now(), tri=renderer.info.render.triangles/1e6
    await queue.onSubmittedWorkDone()
    const end=performance.now()
    return {all:end-from,scene:end-sent,tri}
  }}
}

export async function bench({scene,renderer,tick,go,state}) {
  const {device}=renderer.backend, kind=new URLSearchParams(location.search).get('bench'), layers=kind==='ground'||kind==='pattern', short=kind==='short', turf=kind==='turf', walk=kind==='walk'||layers||short||turf, PLACES=layers?[ALL[2],ALL[1],ALL[0]]:turf?[ALL[2],ALL[4]]:short?ALL.filter((_,i)=>i!==3):ALL
  const box=document.createElement('pre')
  box.id='bench'
  box.style.cssText='position:fixed;right:12px;z-index:99999;margin:0;background:#0d2a33f2;color:#fff;border-radius:12px;pointer-events:none;'+
    (mobile ? 'left:12px;bottom:12px;padding:10px 12px;font:12px/1.4 ui-monospace,Menlo,monospace;white-space:pre-wrap' : 'top:90px;padding:14px 18px;font:15px/1.5 ui-monospace,Menlo,monospace')
  document.body.append(box)
  const say=t=>{box.textContent=t}
  const light=()=>navigator.wakeLock?.request('screen').catch(()=>null)
  light()
  document.addEventListener('visibilitychange',()=>{if (!document.hidden) light()})
  const clock=device.features.has('timestamp-query') ? chipClock(renderer) : waitClock(renderer,tick)
  async function measure(count) {
    clock.start?.()
    for (let i=0;i<8;i++) await clock.step()
    const got=[]
    for (let i=0;i<count;i++) {const g=await clock.once();if (g) got.push({tri:renderer.info.render.triangles/1e6,...g})}
    clock.stop?.()
    return Object.fromEntries(['all','scene','tri'].map(k=>[k,middle(got.map(g=>g[k]))]))
  }
  const hide=re=>{const was=[];scene.traverse(o=>{if (o.isMesh&&o.layers.mask&&re.test(o.name)) {was.push([o,o.layers.mask]);o.layers.mask=0}});return ()=>{for (const [o,m] of was) o.layers.mask=m}}
  // The ground and the street tiles in another material, made from their own.
  const dressed=make=>async()=>{
    const was=[], made=new Map(), wait=async()=>{for (let i=0;i<150;i++) await frame()}
    scene.traverse(o=>{
      if (!o.isMesh || !o.layers.mask || !GROUPS.street.test(o.name)) return
      was.push([o,o.material,o.receiveShadow])
      const one=m=>{if (!made.has(m)) made.set(m,make(m,o) ?? m);return made.get(m)}
      o.material=Array.isArray(o.material)?o.material.map(one):one(o.material)
      if (make.bare) o.receiveShadow=false
    })
    await globalThis.benchPost?.();await wait()
    return async()=>{for (const [o,m,s] of was) {o.material=m;o.receiveShadow=s}await globalThis.benchPost?.();await wait()}
  }
  const copy=(m,change)=>{
    if (!m.isMeshStandardNodeMaterial) return m
    const kept=m.userData;m.userData={}
    const c=m.clone();m.userData=kept;c.userData=kept
    for (const k of Object.keys(m)) if (typeof m[k]==='function') c[k]=m[k]
    return Object.assign(c,change)
  }
  const LAYERS={flat:m=>{const c=new MeshBasicNodeMaterial({side:m.side,color:0x808078});c.maskNode=m.maskNode;return c},
    pattern:m=>copy(m,{colorNode:vec3(.3,.28,.25),roughnessNode:null,normalNode:null,metalnessNode:null,roughness:.8,setupLightingModel:Object.getPrototypeOf(m).setupLightingModel,setupFog:Object.getPrototypeOf(m).setupFog}),
    field:m=>copy(m,{aoNode:null,emissiveNode:null}),shade:Object.assign(m=>copy(m,{}),{bare:true}),env:m=>copy(m,{envNode:vec3(.2)})}
  const without=(key,value=true)=>{const dress=dressed(m=>copy(m,{customProgramCacheKey:()=>'probe '+key+value}));return async()=>{probe[key]=value;const back=await dress();delete probe[key];return back}}
  const flag=k=>()=>{globalThis[k]=true;return ()=>{globalThis[k]=false}}
  const cases={all:()=>()=>{},...(mobile ? {} : {shown:flag('benchShow')}),
    ...(globalThis.benchSort ? {mixed:()=>{globalThis.benchSort.off();return ()=>globalThis.benchSort.on()},masked:flag('benchMasked')} : {}),
    ...Object.fromEntries(['ao','volume','bloom'].filter(k=>features[k] && globalThis.benchPost).map(k=>[k,async()=>{features[k]=false;await globalThis.benchPost();return async()=>{features[k]=true;await globalThis.benchPost()}}])),
    half:()=>{const ratio=renderer.getPixelRatio();renderer.setPixelRatio(ratio/2);return ()=>renderer.setPixelRatio(ratio)},
    ...Object.fromEntries(Object.entries(GROUPS).map(([k,re])=>[k,()=>hide(re)])),nothing:()=>hide(/./)}
  // The picture of all is taken at both ends too: a chip that grows warm slows down.
  if (layers) Object.assign(cases,Object.fromEntries(Object.entries(LAYERS).map(([k,f])=>[k,dressed(f)])),{same:dressed(m=>copy(m,{})),noise:without('noise'),reads:without('reads'),round:without('round',1),round4:without('round',4),sec:()=>hide(/^SEC_|^Base SEC/),props:()=>hide(/props\//)})
  const LAWNS=[[.5,1],[1,1],[1,2],[2,1],[2,2],[4,1],[4,2]]
  if (turf) for (const [d,r] of LAWNS) {
    cases['草'+d+'×'+r]=async()=>{globalThis.regrass(d,r);for (let still=0,i=0;still<25&&i<400;i++) {const n=renderer.info.render.triangles;await frame();still=Math.abs(renderer.info.render.triangles-n)<2e3?still+1:0};return ()=>{}}
    WORD['草'+d+'×'+r]=`密度 ${d} 倍，距离 ${r} 倍`
  }
  const names=turf ? ['grass',...LAWNS.map(([d,r])=>'草'+d+'×'+r)] : short ? ['all','cards','street','all'] : layers ? kind==='pattern' ? ['all','pattern','noise','reads','round','round4','field','all'] : ['all','same','flat','pattern','field','shade','env','sec','props','street','all'] : walk ? ['all',...SHORT.filter(k=>cases[k]),'all'] : Object.keys(cases), rounds=walk?1:2
  const {vendor,architecture}=device.adapterInfo??{}
  async function here(place,title) {
    say(title+'\n等画面安静下来…')
    for (let quiet=0,i=0;quiet<40&&i<500;i++) {const n=renderer.info.render.triangles;await frame();quiet=!state.busy&&Math.abs(renderer.info.render.triangles-n)<2e4?quiet+1:0}
    const out={}
    for (let r=0;r<rounds;r++) for (const [i,name] of names.entries()) {
      say(`${title}\n测速中，请不要动 ${r*names.length+i+1}/${rounds*names.length}`)
      const back=await cases[name](), m=await measure(walk?9:14)
      await back()
      ;(out[name]??=[]).push(m)
    }
    const mean=(k,f)=>+(out[k].reduce((s,m)=>s+m[f],0)/out[k].length).toFixed(2), size=renderer.getDrawingBufferSize(new Vector2())
    const rows=Object.keys(out).map(k=>[k,mean(k,'all'),mean(k,'scene'),mean(k,'tri')])
    tell({vendor,architecture,mobile,clock:clock.name,place,size:[size.x,size.y],rows,ends:(out.all??[]).map(m=>+m.all.toFixed(1)),set:[state.lod,state.high,state.range,state.aa,state.scale,state.shadow,state.reflection,Object.keys(features).filter(k=>!features[k]).join('-')].join('/')})
    return rows
  }
  const tell=result=>fetch('/?bench-result='+encodeURIComponent(JSON.stringify(result)),{cache:'no-store'}).catch(()=>{})
  if (!walk) {
    const rows=await here('here','测速'), base=rows[0][1]
    return say('测速完成，结果已传回电脑\n\n'+rows.map(([k,t,,n])=>`${t.toFixed(1).padStart(6)} ms ${k==='all'?'      ':((t-base>0?'+':'')+(t-base).toFixed(1)).padStart(6)}  ${n.toFixed(1).padStart(5)} M  ${WORD[k]}`).join('\n'))
  }
  // A page the browser closed for want of memory comes back here and goes on with the next place.
  let kept={at:-1,done:[]}
  try {kept=JSON.parse(sessionStorage.getItem(KEPT)) ?? kept} catch {}
  const keep=()=>{try {sessionStorage.setItem(KEPT,JSON.stringify(kept))} catch {}}
  if (kept.at>=0) {
    kept.done.push([PLACES[kept.at].name,null])
    tell({vendor,architecture,mobile,place:PLACES[kept.at].name+' CLOSED',rows:[['all',0,0,0]]})
  }
  for (let i=kept.at+1;i<PLACES.length;i++) {
    const place=PLACES[i], title=`${i+1}/${PLACES.length} ${place.name}`
    kept.at=i;keep()
    say(title+'\n走过去…')
    while (state.busy) await pause(200)
    await go(place)
    while (state.busy) await pause(200)
    await pause(1500)
    const rows=await here(place.name,title), base=rows[0][1]
    if (turf) {kept.done.push([place.name,rows.map(([k,t,,n])=>`${t.toFixed(1).padStart(6)} ms ${n.toFixed(1).padStart(5)} M  ${WORD[k]}`).join('\n')]);keep();continue}
    kept.done.push([place.name,base,rows.slice(1).filter(r=>!['half','nothing'].includes(r[0])).map(([k,t])=>[k,base-t]).sort((a,b)=>b[1]-a[1]).filter(r=>r[1]>0).slice(0,3)]);keep()
  }
  try {sessionStorage.removeItem(KEPT)} catch {}
  if (turf) return say('测速完成，结果已传回电脑\n\n'+kept.done.map(([name,t])=>name+'\n'+(t??'页面被关掉了')).join('\n\n'))
  say('测速完成，结果已传回电脑\n\n'+kept.done.map(([name,t,top])=>t==null ? name+'：页面被关掉了' : `${t.toFixed(1).padStart(5)} ms  ${name}\n          最费：`+top.map(([k,d])=>WORD[k].replace('去掉','').replace('关','')+' '+d.toFixed(1)).join('，')).join('\n'))
}
