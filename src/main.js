import * as T from 'three';
import { makeRenderer, daylight } from './light.js';
import { createBuildings } from './buildings.js';
import { createGround } from './ground.js';
import { createProps } from './props.js';
import { createTrees } from './trees.js';
import { Soundscape } from './sound.js';
import { walker, footprints } from './walk.js';
import { json } from './assets.js';
import { atlas } from './map.js';
import { controls } from './controls.js';
import { createHorizon } from './horizon.js';
import { lightingViews } from './lighting-views.js';

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const canvas = $('world');
let failed = false;
function progress(percent, text) {
  if (failed) return;
  $('track').firstElementChild.style.width = percent + '%';
  $('status').textContent = text;
}
function fail(error) {
  console.error(error);
  failed = true;
  $('loading').hidden = false;
  $('loading').classList.remove('fade');
  $('status').textContent = '载入失败 · ' + error.message;
  $('retry').hidden = false;
  $('retry').onclick = () => location.reload();
}

async function init() {
  // Count completed same-origin transfers while the first view is loading.
  // Include cached resources, so revisiting a walk still shows progress.
  const meter = $('transfer');
  let totalBytes=0;
  const observer = new PerformanceObserver(list=>{
    for (const r of list.getEntries()) if(r.name.startsWith(location.origin+'/')) totalBytes+=r.encodedBodySize||0;
    if(totalBytes) meter.textContent='已读取 '+(totalBytes/1048576).toFixed(1)+' MiB';
  });
  observer.observe({entryTypes:['resource']});
  const renderer = makeRenderer(canvas);
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(62,1,.11,900);
  const light = daylight(scene,camera,renderer);
  const horizon = createHorizon(scene);
  const sound = new Soundscape();
  const high = params.has('quality') ? params.get('quality')!=='low' : !matchMedia('(pointer:coarse)').matches;
  const range = params.get('range');
  const state = {
    high, gold:params.get('light')==='gold', busy:true, baked:params.get('bake')!=='off',
    range:['standard','long'].includes(range) ? range : 'auto',
    get distant() { return this.range==='auto' ? this.high : this.range==='long'; },
  };
  light.quality(high,state.distant);
  light.bake(state.baked);
  window.addEventListener('resize',light.resize);
  canvas.addEventListener('webglcontextlost',event=>{
    event.preventDefault();
    fail(new Error('显卡上下文已断开，请重新载入'));
  });
  progress(10,'读取地形与植被');
  const [data,ground,props,buildings,trees] = await Promise.all([
    json('./places.json'),createGround(scene,renderer),createProps(scene,renderer,light.reflection),
    createBuildings(scene,renderer,light.reflection),createTrees(scene,renderer,camera),light.setSky(state.gold)
  ]);
  ground.setOaks(trees.mall.trunks);
  const walls = footprints(data.buildings);
  const view = walker(camera,{ground,props,buildings,trees},walls);
  const places = data.places;
  const map = atlas(data,view,walls,go);
  const input = controls(view,sound,state,{go,places,map,changeQuality,changeSky,bake:light.bake});
  const last = new T.Vector3(Infinity,0,0);
  let pending = null;
  function loadAround(point) {
    last.copy(point);
    pending = Promise.all([
      ground.update(point,state.distant),buildings.update(point,state.distant),props.update(point,state.distant),
    ]).then(()=>{
      trees.mall.floor(point,ground.sample);
      light.bind();
      light.invalidate();
    }).finally(()=>{pending=null;});
    return pending;
  }
  function show(text) {
    state.busy = true;
    input.reset();
    $('loading').hidden = false;
    $('loading').classList.remove('fade');
    progress(46,text);
  }
  function reveal() {
    horizon.update(camera.position,state.gold);
    light.invalidate(true);
    props.reflect(camera,state.high,state.gold);
    light.draw();
    progress(100,'准备就绪');
    $('hud').hidden = false;
    requestAnimationFrame(()=>{
      state.busy = false;
      $('loading').classList.add('fade');
      setTimeout(()=>{if (!state.busy) $('loading').hidden=true;},420);
    });
  }
  async function go(place,initial=false) {
    if (!initial && state.busy) return;
    map.close();
    show('正在前往' + (place.zh || place.name));
    try {
      await pending;
      await loadAround(new T.Vector3(place.x,0,place.z));
      progress(85,'计算光影与环境反射');
      if (!view.enter(place)) {
        if (initial) throw new Error('起点缺少可行走地面');
        await loadAround(view.position.clone());
        input.hint('此处无法落脚，请选择附近的步道');
      } else {
        map.locate(place);
      }
      trees.update(camera.position,state.distant);
      reveal();
    } catch(error) { fail(error); }
  }
  async function changeQuality(high,range=state.range) {
    if (state.busy) return;
    const previous = state.distant;
    state.range = range;
    if (high===state.high && previous===state.distant) return;
    show(high===state.high ? '调整视距' : '调整画质');
    state.high = high;
    try {
      await pending;
      light.quality(high,state.distant);
      trees.update(camera.position,state.distant);
      await loadAround(view.position.clone());
      reveal();
    } catch (error) { fail(error); }
  }
  async function changeSky() {
    if (state.busy) return;
    state.busy = true;
    input.reset();
    state.gold = !state.gold;
    try {
      await light.setSky(state.gold);
      state.busy = false;
    } catch(error) { fail(error); }
  }
  let time=0, frames=0, start=0;
  const stats=$('stats');
  function tick(now) {
    if (state.busy || failed || document.hidden) return;
    // Keep the ambient mix and wind moving when paused at a viewpoint.
    if (now-time<32 && input.resting() && view.speed<.01) return;
    const dt = Math.min(.085,(now-time)/1000);
    time=now;
    input.step(dt);
    const {x,z} = view.position;
    sound.update(dt,x,z,view.yaw,view.speed,view.surface);
    if (!pending && Math.hypot(last.x-x,last.z-z)>8) loadAround(view.position.clone()).catch(fail);
    if (trees.update(camera.position,state.distant)) light.invalidate();
    horizon.update(camera.position,state.gold);
    props.reflect(camera,state.high,state.gold);
    light.draw();
    map.update();
    frames++;
    if (now-start>750) {
      const fps=Math.round(1000*frames/(now-start));
      stats.textContent = fps+' fps · '+(renderer.info.render.triangles/1e6).toFixed(1)+' M △ · '+renderer.info.render.calls+' calls';
      start=now; frames=0;
    }
  }
  if (import.meta.env.DEV || params.has('inspect')) {
    window.campus = {camera,scene,renderer,state,go,view,places,sound,ground,light,trees};
  }
  const first = {...(places[Number(params.get('place') ?? 2)] ?? places[2])};
  const preset = params.get('view');
  if (Object.hasOwn(lightingViews,preset)) Object.assign(first,lightingViews[preset]);
  for (const key of ['yaw','pitch']) {
    const degrees=Number(params.get(key)), limit=key==='yaw'?360:80;
    if (params.has(key) && Number.isFinite(degrees))
      first[key]=T.MathUtils.degToRad(T.MathUtils.clamp(degrees,-limit,limit));
  }
  await go(first,true);
  observer.disconnect();
  meter.textContent='';
  renderer.setAnimationLoop(tick);
}

init().catch(fail);
