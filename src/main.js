import * as T from 'three';
import { mobile, retryAt } from './device.js';
import { makeRenderer, daylight } from './light.js';
import { gpuMode } from './gpu-mode.js';
import { setLod } from './lod.js';
import { createBeaty } from './beaty.js';
import { createBuildings } from './buildings.js';
import { createGround } from './ground.js';
import { createProps } from './props.js';
import { createTrees } from './trees.js';
import { createGardenBeds } from './garden-beds.js';
import { Soundscape } from './sound.js';
import { walker, footprints } from './walk.js';
import { json, traffic, streamScans, walkingStream } from './assets.js';
import { atlas } from './map.js';
import { controls } from './controls.js';
import { createHorizon } from './horizon.js';
import { lightingViews } from './lighting-views.js';
import { trackMemory } from './gl-budget.js';
import { configureASTC } from './astc-textures.js';
import { monitor } from './debug.js';
import { renderStats } from './capture-budget.js';

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const canvas = $('world');
let failed = false;
let debug;
function progress(percent, text) {
  if (failed) return;
  $('track').firstElementChild.style.width = percent + '%';
  $('status').textContent = text;
}
function fail(error) {
  if (failed) return;
  debug?.done('载入失败');
  console.error(error);
  failed = true;
  $('loading').hidden = false;
  $('loading').classList.remove('fade');
  $('status').textContent = '载入失败 · ' + error.message;
  $('retry').hidden = false;
  $('retry').onclick = () => location.reload();
}

export async function init(options,openMenu) {
  try {return await setup(options,openMenu);}
  catch (error) {debug?.done('载入失败');throw error;}
}
async function setup(options,openMenu) {
  // Count completed same-origin transfers while the first view is loading.
  // Include cached resources, so revisiting a walk still shows progress.
  const meter = $('transfer');
  let totalBytes=0;
  const observer = new PerformanceObserver(list=>{
    for (const r of list.getEntries()) if(r.name.startsWith(location.origin+'/')) totalBytes+=r.encodedBodySize||0;
    if(totalBytes) meter.textContent='已读取 '+(totalBytes/1048576).toFixed(1)+' MiB';
  });
  observer.observe({entryTypes:['resource']});
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(62,1,.11,900);
  const comparison = gpuMode ? await (await import('./gpu-renderer.js')).comparisonView(canvas,scene,camera,fail) : null;
  const renderer = comparison?.renderer ?? makeRenderer(canvas);
  if (!comparison) configureASTC(renderer);
  const readMemory = comparison ? () => null : trackMemory(renderer.getContext());
  const light = comparison?.light ?? daylight(scene,camera,renderer);
  const horizon = comparison ? null : createHorizon(scene);
  const sound = new Soundscape();
  const state = {
    ...options, busy:true, baked:options.baked ?? params.get('bake')!=='off',
    get gold() { return this.light==='gold'; },
    get distant() { return this.range==='auto' ? this.high : this.range==='long'; },
  };
  setLod(state);
  light.quality(state.high,state.distant,state.aa,state.scale);
  light.bake(state.baked);
  debug=monitor(renderer,readMemory,state,camera,light.display);
  debug.loading('读取地形与植被');

  let view;
  canvas.addEventListener('webglcontextlost',event=>{
    event.preventDefault();
    renderer.setAnimationLoop(null);
    sound.setEnabled(false);
    if (!mobile) return fail(new Error('显卡上下文已断开，请重新载入'));
    failed=true;
    debug.done('WebGL 已中断');
    const point=state.busy ? null : view;
    state.busy=true;
    $('menu').hidden=true;
    $('loading').hidden=false;
    $('loading').classList.remove('fade');
    $('status').textContent='图形渲染已中断';
    $('retry').textContent=point ? '用流畅画质回到原位' : '用流畅画质重新载入';
    $('retry').hidden=false;
    $('retry').onclick=()=>retryAt(state.place,state.light,point,state.baked);
  });
  progress(10,'读取地形与植被');
  const data=await json('./places.json');
  const places=data.places;
  light.reflection.places=places;
  const first = {...(places[state.place] ?? places[2])};
  const preset = params.has('menu') ? null : params.get('view');
  if (Object.hasOwn(lightingViews,preset)) Object.assign(first,lightingViews[preset]);
  for (const key of ['yaw','pitch']) {
    const degrees=Number(params.get(key)), limit=key==='yaw'?360:80;
    if (!params.has('menu') && params.has(key) && Number.isFinite(degrees))
      first[key]=T.MathUtils.degToRad(T.MathUtils.clamp(degrees,-limit,limit));
  }
  if (options.pose) Object.assign(first,{landing:undefined},options.pose);
  const [ground,props,buildings,trees,beds] = await Promise.all([
    createGround(scene,renderer),createProps(scene,renderer,light.reflection,light.attach),
    createBuildings(scene,renderer,light.reflection,camera),createTrees(scene,renderer,camera),
    createGardenBeds(scene,camera),
    light.setSky(state.light,first,state.distant)
  ]);
  const beaty = createBeaty(scene,state,light.reflection);
  ground.setOaks(trees.mall.trunks);
  const walls = footprints(data.buildings);
  view = walker(camera,{ground,props,buildings,trees},walls);
  comparison?.enableSwap(state,view,first,params);
  const map = atlas(data,view,walls,go);
  const input = controls(view,sound,state,{go,places,map,changeQuality,changeSky,changeBake,
    display:light.display,changeDisplay,changeEffects:light.configurePost,menu:pause});
  function changeDisplay(aa,scale) {
    state.aa=aa;
    state.scale=scale;
    light.graphics(aa,scale);
    scanDirty=true;
  }
  let resizeTimer;
  function resize() {
    light.resize();
    input.refresh();
    scanDirty=true;
  }
  window.addEventListener('resize',()=>{
    if (!mobile) return resize();
    // Safari can send intermediate viewport sizes as the toolbar animates.
    clearTimeout(resizeTimer);
    resizeTimer=setTimeout(resize,140);
  });
  const last = new T.Vector3(Infinity,0,0);
  let pending = null, loadedLod;
  let nextStream=0, probeDue=0, scanDirty=true;
  function warmMaterials() {
    scanDirty=false;
    const point=view.position.clone();
    Promise.all([streamScans(scene,renderer,camera,point),ground.prepareScans(point),trees.mall.prepareBark(point)])
      .catch(error=>{
        console.warn('材质稍后重试',error);
        setTimeout(()=>{scanDirty=true;},12000);
      });
  }
  function loadAround(point,yaw=view.yaw) {
    loadedLod=state.lod;
    point.yaw=yaw;
    // Lead the next terrain disk along the actual path, including strafing.
    // A map jump instead uses its selected camera heading.
    const dx=point.x-last.x,dz=point.z-last.z,d=Math.hypot(dx,dz);
    point.travelYaw=d>1 && d<24 && !state.busy ? Math.atan2(-dx,-dz) : yaw;
    last.copy(point);
    pending = Promise.all([
      ground.update(point,state.distant),buildings.update(point,state.distant),props.update(point,state.distant),
      trees.prepare(point,state.distant),light.prepare(point,state.distant),
      beds.prepare(point,state.distant,gpuMode ? state.lod!=='low' : state.high),beaty.update(point),
    ]).then(()=>{
      trees.mall.floor(point,ground.sample);
      scanDirty=true;
      light.bind();
      light.invalidate();
    }).finally(()=>{pending=null;});
    return pending;
  }
  function show(text) {
    state.busy = true;
    walkingStream(false);
    debug.loading(text);
    input.reset();
    $('loading').hidden = false;
    $('loading').classList.remove('fade');
    progress(46,text);
  }
  const museumButton=$('museum');
  let insideMuseum=false;
  museumButton.onclick=()=>{
    $('preferences').hidden=true;
    go(insideMuseum ? lightingViews['beaty-door'] : lightingViews.beaty);
  };
  function museumLocation() {
    const {x,z}=view.position;
    const door=lightingViews['beaty-door'], facade=lightingViews['beaty-window'];
    const nearby=view.museum || Math.hypot(x-door.x,z-door.z)<27 || Math.hypot(x-facade.x,z-facade.z)<23;
    if (nearby===museumButton.hidden) museumButton.hidden=!nearby;
    if (insideMuseum!==view.museum) {
      insideMuseum=view.museum;
      museumButton.querySelector('span').textContent=insideMuseum?'回到馆外':'进入蓝鲸展厅';
      if (!state.busy) map.locate(insideMuseum ? lightingViews.beaty : door);
    }
  }
  async function reveal() {
    museumLocation();
    if (failed) return;
    beaty.setSky(state.light);
    beds.update();
    horizon?.update(camera.position,state.light);
    light.invalidate(true);
    if (comparison) {
      progress(92,'准备材质与光照')
      await light.compile(props.reflect,state.light)
      if (failed) return
    }
    debug.sample('绘制首帧');
    walkingStream(true);
    draw();
    debug.done();
    start=performance.now();
    frames=0;
    progress(100,'准备就绪');
    $('hud').hidden = false;
    requestAnimationFrame(()=>{
      if (failed) return;
      state.busy = false;
      $('loading').classList.add('fade');
      setTimeout(()=>{if (!state.busy && !failed) $('loading').hidden=true;},420);
    });
  }
  async function go(place,initial=false) {
    if (!initial && state.busy) return;
    map.close();
    show('正在前往' + (place.zh || place.name));
    try {
      await pending;
      await loadAround(new T.Vector3(place.x,0,place.z),place.yaw);
      progress(85,gpuMode ? '准备对照场景和着色器' : '计算光影与环境反射');
      if (!view.enter(place)) {
        if (initial) throw new Error('起点缺少可行走地面');
        await loadAround(view.position.clone());
        input.hint('此处无法落脚，请选择附近的步道');
      } else {
        const index=places.findIndex(p=>p.name===place.name);
        if (index>=0) state.place=index;
        map.locate(place);
      }
      trees.update(camera.position,state.distant);
      await reveal();
    } catch(error) { fail(error); }
  }
  async function changeQuality(high,range=state.range) {
    if (state.busy) return;
    const previous = state.distant;
    state.range = range;
    if (high===state.high && previous===state.distant) return;
    show(high===state.high ? '调整视距' : gpuMode ? '调整阴影精度' : '调整画质');
    state.high = high;
    setLod(state);
    try {
      await pending;
      light.quality(high,state.distant);
      await loadAround(view.position.clone());
      trees.update(camera.position,state.distant);
      await reveal();
    } catch (error) { fail(error); }
  }
  function changeBake(enabled) {
    state.baked=enabled;
    light.bake(enabled);
  }
  async function changeSky(next) {
    if (state.busy) return;
    show('读取附近的光照');
    state.light = next;
    try {
      await pending;
      await light.setSky(state.light,{x:view.position.x,y:view.position.y,z:view.position.z,yaw:view.yaw},state.distant);
      trees.update(camera.position,state.distant);
      await reveal();
    } catch(error) { fail(error); }
  }
  let restoreAudio=false;
  function pause() {
    if (state.busy) return;
    debug.sample();
    debug.timing.reset();
    input.reset();
    state.busy=true;
    restoreAudio=sound.enabled;
    sound.setEnabled(false);
    openMenu(state,()=>{
      sound.setEnabled(restoreAudio);
      $('hud').hidden=false;
      state.busy=false;
      start=performance.now();
      frames=0;
      canvas.focus();
    });
  }
  async function restart(options) {
    show('正在准备漫步');
    sound.setEnabled(restoreAudio);
    await pending;
    const oldHigh=state.high,oldDistance=state.distant,oldLight=state.light;
    Object.assign(state,options);
    setLod(state);
    debug.sync();
    if (oldHigh!==state.high || oldDistance!==state.distant)
      light.quality(state.high,state.distant,state.aa,state.scale);
    else light.graphics(state.aa,state.scale);
    const destination=places[state.place]??places[2];
    if (state.light!==oldLight) await light.setSky(state.light,destination,state.distant);
    light.bake(state.baked);
    input.refresh();
    await go(destination,true);
  }
  let time=0, frames=0, start=0;
  let lastYaw;
  function draw() {
    light.draw(props.reflect,state.light);
  }
  function tick(now) {
    // Render every foreground animation callback, including at rest.
    if (state.busy || failed || document.hidden) return;
    if (state.debug) debug.timing.begin();
    const dt = Math.min(.085,(now-time)/1000);
    time=now;
    input.step(dt);
    const {x,z} = view.position;
    museumLocation();
    sound.update(dt,x,z,view.yaw,view.speed,view.surface,view.museum);
    if (!pending && (loadedLod!==state.lod || Math.hypot(last.x-x,last.z-z)>8))
      loadAround(view.position.clone()).catch(fail);
    if (scanDirty) warmMaterials();
    const fieldChanged=light.stream(camera,state.distant);
    if (fieldChanged && !probeDue) probeDue=now+1800;
    if (now>=nextStream && !pending) {
      nextStream=now+170;
      // Allow a glimpse to use the resident skyline before downloading its
      // facade, while continuing to stream collisions and the walker's path.
      const turning=mobile && lastYaw!=null && Math.abs(view.yaw-lastYaw)>.14;
      lastYaw=view.yaw;
      const exterior=buildings.stream(camera,state.distant,turning);
      const street=props.stream(camera,state.distant,turning);
      const terrain=ground.stream(camera,state.distant,turning);
      const rootsChanged=terrain && trees.mall.floor(camera.position,ground.sample);
      if (exterior || street || terrain) {
        light.bind();
        // Ground and grass receive shadows. Only new casters change the map.
        if (exterior || street || rootsChanged) light.invalidate();
        if (!probeDue) probeDue=now+1200;
      }
    }
    if (probeDue && now>=probeDue) {
      // Indirect lighting changes reflections without changing sun occlusion.
      light.refreshProbes();
      probeDue=0;
    }
    if (trees.update(camera.position,state.distant)) light.invalidate();
    if (beds.update()) light.invalidate();
    horizon?.update(camera.position,state.light);
    map.update();
    if (state.debug) debug.timing.beforeDraw();
    draw();
    if (state.debug) debug.timing.end(light.display().shadowUpdated);
    frames++;
    if (now-start>750) {
      const fps=Math.round(1000*frames/(now-start));
      debug.sample(null,fps);
      start=now; frames=0;
    }
  }
  if (import.meta.env.DEV || params.has('inspect')) {
    window.campus = {beaty,camera,scene,renderer,state,go,view,places,sound,ground,light,trees,traffic,readMemory,renderStats};
  }

  await go(first,true);
  observer.disconnect();
  meter.textContent='';
  if (!failed) await renderer.setAnimationLoop(tick);
  return restart;
}
