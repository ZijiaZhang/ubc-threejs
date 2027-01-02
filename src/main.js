import { isEndless, wide } from './far-view.js';
import * as T from 'three';
import { mobile, retryAt } from './device.js';
import { needsFresh } from './tier.js';
import { levels, setLod } from './lod.js';
import { startLoad, loadStage, loadGroup, stopLoad } from './loading.js';
import { displayMode, savePreferences } from './display.js';
import { features, needsFeatureReload, saveFeatures, saveReflection } from './features.js';
import { createBeaty } from './beaty.js';
import { createRooms } from './rooms.js';
import { createShore } from './shore-world.js';
import { createOuter } from './outer.js';
import { outerSolid, besideHouses } from './outer-walk.js';
import { createBuildings } from './buildings.js';
import { createGround } from './ground.js';
import { createProps } from './props.js';
import { createTrees } from './trees.js';
import { nest, nitobe } from './nitobe-area.js';
import { createGardenBeds } from './garden-beds.js';
import { Soundscape } from './sound.js';
import { blow } from './wind.js';
import { closedBy } from './season-fx.js';
import { laySheet } from './tree-shade.js';
import { walker, footprints } from './walk.js';
import { coveredGround } from './covered.js';
import { json, traffic, streamScans, walkingStream, turningStream } from './assets.js';
import { atlasTraffic } from './atlas-source.js';
import { atlas } from './map.js';
import { controls } from './controls.js';
import { lightingViews, roomDoors } from './lighting-views.js';
import { monitor } from './debug.js';
import { renderStats } from './capture-budget.js';
import { fast } from './fast.js';
import { mended, filmCamera, filmHouses, housed } from './film-mode.js';
import { staying, stays, rush, shelfRoom, clearShelves } from './film-shelf.js';
import { fetchAhead } from './ahead.js';
import { aimGround, groundAwaited } from './terrain-cells.js';
import { hurry } from './eyes.js';
import { setLooks } from './next-view.js';
import { atlasUniforms } from './atlas-light.js';
import { holdPanorama, keepPanorama, panoramaState } from './reflection-maps.js';
import { lap } from './frame-notes.js';

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const canvas = $('world');
let failed = false;
let debug;
function fail(error) {
  if (failed) return;
  debug?.done('Loading failed');
  console.error(error);
  failed = true;
  $('loading').hidden = false;
  $('loading').classList.remove('fade');
  stopLoad('Loading failed · '+error.message);
  $('retry').hidden = false;
  $('retry').onclick = () => location.reload();
}

export async function init(options,openMenu) {
  try {return await setup(options,openMenu);}
  catch (error) {debug?.done('Loading failed');throw error;}
}
async function setup(options,openMenu) {
  loadStage('renderer');
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(62,1,.11,900);
  const {renderer,light,reloadView} = await (await import('./gpu-renderer.js')).comparisonView(canvas,scene,camera,lost);
  // Else three.js multiplies the matrix of every mesh again for each picture. Each
  // mesh still does it for itself when it has moved.
  const lean=fast;
  if (lean) scene.matrixAutoUpdate=false;
  // What a walk on a computer keeps of the way behind it, see film-shelf.js. A phone
  // keeps nothing: Safari closes a page that takes too much.
  if (lean && !mobile) shelfRoom((navigator.deviceMemory ?? 4)>=8 ? 1.5e9 : 4e8);
  const sound = new Soundscape();
  const state = {
    ...options, busy:true, baked:options.baked ?? params.get('bake')!=='off',
    get gold() { return this.light==='gold'; },
    get distant() { return wide(this); },
  };
  setLod(state);
  // The wood and the houses at the far end lie beyond the usual end of the picture.
  const setQuality=()=>{
    const far=isEndless() ? 6000 : 900;
    if (camera.far!==far) { camera.far=far; camera.updateProjectionMatrix(); }
    light.quality(state.high,state.distant,state.aa,state.scale,state.shadow,state.pixels);
  };
  setQuality();
  light.bake(state.baked);
  debug=monitor(renderer,state,camera,light.display);
  debug.loading('Loading campus');

  let view;
  function lost() {
    if (failed) return;
    renderer.setAnimationLoop(null);
    sound.setEnabled(false);
    if (!mobile) return fail(new Error('Graphics device lost. Please reload.'));
    failed=true;
    debug.done('Graphics device lost');
    const point=state.busy ? null : view;
    state.busy=true;
    $('menu').hidden=true;
    $('loading').hidden=false;
    $('loading').classList.remove('fade');
    stopLoad('Graphics device lost');
    $('retry').textContent=point ? 'Resume in Performance mode' : 'Reload in Performance mode';
    $('retry').hidden=false;
    $('retry').onclick=()=>retryAt(state.place,state.light,point,state.baked);
  }
  loadStage('map');
  const [data,open,outside]=await Promise.all([json('./places.json'),coveredGround(),outerSolid()]);
  const places=data.places;
  // No glass and no pool near the beaches, the last four starting points.
  light.reflection.places=places.slice(0,22);
  const first = {...(places[state.place] ?? places[2])};
  const preset = params.has('menu') ? null : params.get('view');
  if (Object.hasOwn(lightingViews,preset)) Object.assign(first,lightingViews[preset]);
  for (const key of ['yaw','pitch']) {
    const degrees=Number(params.get(key)), limit=key==='yaw'?360:80;
    if (!params.has('menu') && params.has(key) && Number.isFinite(degrees))
      first[key]=T.MathUtils.degToRad(T.MathUtils.clamp(degrees,-limit,limit));
  }
  const values=params.get('pose')?.split(',');
  if (!params.has('menu') && values?.length===5 && values.every(v=>v && Number.isFinite(Number(v)))) {
    const [x,landing,z,yaw,pitch]=values.map(Number);
    if (Math.max(Math.abs(x),Math.abs(landing),Math.abs(z))<5000 && Math.abs(pitch)<=Math.PI/2)
      Object.assign(first,{x,landing,z,yaw,pitch});
  }
  if (options.pose) Object.assign(first,{landing:undefined},options.pose);
  const [ground,props,buildings,trees,beds] = await loadGroup('base',[
    createGround(scene,renderer),createProps(scene,renderer,light.reflection,light.attach),
    createBuildings(scene,renderer,light.reflection,camera),createTrees(scene,renderer,camera),
    createGardenBeds(scene,camera),
    light.setSky(state.light,first,state.distant)
  ]);
  const beaty = createBeaty(scene,state,light.reflection);
  const rooms = createRooms(scene,state,light.reflection,buildings,camera,renderer);
  const shore = createShore(scene,state,{ground,trees,camera,renderer});
  const outer = createOuter(scene,state,{ground,trees,buildings,camera,renderer,attach:light.attach,toScreen:light.toScreen});
  const trials = [];
  if (nest) trials.push(await (await import('./nest.js')).createNest(scene,camera,trees));
  if (nest) await (await import('./bed-hedges.js')).createBedHedges(scene);
  if (nest) { const move=await (await import('./places.js')).createPlaces(scene).catch(e=>console.warn('places',e.message));if (move) trials.push(move); }
  if (nest) { const move=await (await import('./busloop.js')).createBusloop(scene).catch(e=>console.warn('busloop',e.message));if (move) trials.push(move); }
  if (nest) { const move=await (await import('./parked.js')).createParked(scene,props.carry).catch(e=>console.warn('parked',e.message));if (move) trials.push(move); }
  if (nest) { const move=await (await import('./library.js')).createLibrary(scene,light.reflection.siteMaterial,props.carry).catch(e=>console.warn('library',e.message));if (move) trials.push(move); }
  if (nest) { const move=await (await import('./hort.js')).createHort(scene).catch(e=>console.warn('hort',e.message));if (move) trials.push(move); }
  if (nest) { const move=await (await import('./tall-grass.js')).createTallGrass(scene).catch(e=>console.warn('tall grass',e.message));if (move) trials.push(move); }
  if (nest) { const move=(await import('./low-cover.js')).createLowCover(scene,camera);if (move) trials.push(move); }
  if (nest) { const move=await (await import('./pond.js')).createPond(scene).catch(e=>console.warn('pond',e.message));if (move) trials.push(move); }
  if (nest) { const move=await (await import('./ground-skins.js')).createGroundSkins(scene).catch(e=>console.warn('floors',e.message));if (move) trials.push(move); }
  if (nitobe) trials.push(await (await import('./nitobe.js')).createNitobe(scene,camera,trees));
  ground.setOaks(trees.mall.trunks);
  // The houses of the outer map are solid from the first landing on.
  const walls = footprints([...data.buildings,...outside.outlines]);
  outside.listen = walls.add;
  closedBy(walls);
  view = walker(camera,{ground,props,buildings,trees,rooms,shore,outer},walls,open);
  const map = atlas(data,view,walls,go,outside);
  const keepSeason=value=>{const q=new URLSearchParams(location.search);q.set('season',value);history.replaceState(history.state,'','?'+q);};
  const input = controls(view,sound,state,{reseason(value) {keepSeason(value);reloadView(state,view);},keepSeason,go,places,map,changeQuality,changeSky,changeBake,
    display:light.display,changeDisplay,changeEffects:()=>light.configurePost(true),changeLawn:()=>ground.regrow(),menu:pause,fly});
  async function changeDisplay(values) {
    const same=values.shadow===state.shadow;
    Object.assign(state,values);
    scanDirty=true;
    // Another filter can need new shaders for the whole scene. A walk that went
    // on meanwhile stuttered for many seconds on a phone.
    const wait=displayMode(state.aa,true)!==light.display().aa;
    if (wait) show('Anti-aliasing','graphics');
    try {
      if (wait) await pending;
      if (same) light.graphics(state.aa,state.scale,state.pixels);
      else setQuality();
      if (wait) await reveal();
    } catch(error) { fail(error); }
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
  let pending = null, loadedLevels, pendingSince = 0;
  let nextStream=0, probeDue=0, scanDirty=true;
  function warmMaterials() {
    scanDirty=false;
    const point=view.position.clone();
    Promise.all([streamScans(scene,renderer,camera,point),ground.prepareScans(point),trees.mall.prepareBark(point)])
      .catch(error=>{
        console.warn('Retrying textures',error);
        setTimeout(()=>{scanDirty=true;},12000);
      });
  }
  function loadAround(point,yaw=view.yaw) {
    if (loadedLevels!==levels) clearShelves();
    loadedLevels=levels;
    point.yaw=yaw;
    // With ?fast=1 the lawn grows once, after the last change of the ground
    // behind the loading screen, see hold() in terrain-cells.js.
    if (fast && state.busy) ground.hold(true);
    // Lead the next terrain disk along the actual path, including strafing.
    // A map jump instead uses its selected camera heading.
    const dx=point.x-last.x,dz=point.z-last.z,d=Math.hypot(dx,dz);
    point.travelYaw=d>1 && d<24 && !state.busy ? Math.atan2(-dx,-dz) : yaw;
    last.copy(point);
    pendingSince=performance.now();
    pending = loadGroup('nearby',[
      ground.update(point,state.distant),buildings.update(point,state.distant),props.update(point,state.distant),
      trees.prepare(point,state.distant),light.prepare(point,state.distant),
      beds.prepare(point,state.distant,state.lod!=='low'),beaty.update(point),rooms.update(point),
      shore.update(point),outer.update(point),
    ]).then(()=>{
      if (rooms.sync()) view.settle();
      trees.mall.floor(point,ground.sample);
      scanDirty=true;
      light.bind();
      light.invalidate();
    }).finally(()=>{
      pending=null;
      if (fast) return ground.hold(false);
    });
    return pending;
  }
  function show(text,kind) {
    state.busy = true;
    if (kind!=='move') clearShelves();
    walkingStream(false);
    debug.loading(text);
    input.reset();
    if (kind) startLoad(kind,text);
  }
  let insideMuseum=false, insideRoom=false;
  // The lamps of the Beaty museum are set for the exposure of the street.
  const inRoom=()=>view.indoors && !view.museum;
  function museumLocation() {
    if (insideMuseum!==view.museum) {
      insideMuseum=view.museum;
      if (!state.busy) map.locate(insideMuseum ? lightingViews.beaty : lightingViews['beaty-door']);
    }
    if (insideRoom!==inRoom()) {
      insideRoom=inRoom();
      // Whoever walks in from next door still has the neighbour's name.
      const door=insideRoom && !state.busy && roomDoors[rooms.around(view.position)?.code];
      if (door) map.locate(door);
    }
  }
  async function reveal() {
    loadStage('view');
    museumLocation();
    if (failed) return;
    // The near forms of the trees round the place, on phones: six seconds at most.
    for (const move of trials) if (move.settled) await Promise.race([move.settled(camera.position),new Promise(done=>setTimeout(done,6000))]);
    if (failed) return;
    beaty.setSky(state.light);
    rooms.setSky(state.light);
    shore.setSky(state.light);
    outer.setSky(state.light);
    beds.update();
    light.adapt(inRoom(),state.light,undefined,rooms.mood(camera,true),view.museum);
    light.invalidate(true);
    // Only with ?fast=1: every shader of the campus, see gpu-prepare.js.
    if (light.ready) {
      loadStage('prepare')
      await light.ready(props.reflect,state.light)
      if (failed) return
    }
    loadStage('compile')
    await light.compile(props.reflect,state.light)
    if (failed) return
    loadStage('draw');
    debug.sample('Drawing first frame');
    walkingStream(true);
    lastYaw=view.yaw;
    lastPitch=view.pitch;
    turnUntil=scanDue=nextStream=streamPhase=shadowDue=0;
    vegetationDirty=false;
    draw();
    debug.done();
    start=performance.now();
    frames=0;
    $('hud').hidden = false;
    requestAnimationFrame(()=>{
      if (failed) return;
      stopLoad();
      state.busy = false;
      $('loading').classList.add('fade');
      setTimeout(()=>{if (!state.busy && !failed) $('loading').hidden=true;},420);
    });
  }
  async function go(place,initial=false) {
    if (!initial && state.busy) return;
    map.close();
    show(place.name || 'Campus walk',initial?null:'move');
    place=besideHouses(place,data,walls,outside.outlines);
    try {
      await pending;
      await loadAround(new T.Vector3(place.x,0,place.z),place.yaw);
      loadStage('view');
      if (!view.enter(place)) {
        if (initial) throw new Error('No walkable surface at this location');
        await loadAround(view.position.clone());
        input.hint('Choose a nearby path to walk on.');
      } else {
        const index=places.findIndex(p=>p.name===place.name);
        if (index>=0) state.place=index;
        map.locate(place);
      }
      trees.update(camera.position,state.distant);
      await reveal();
    } catch(error) { fail(error); }
  }
  // The free camera and the way back to the ground. Where nobody can stand for 70 m around, back to where the flight began.
  async function fly(on) {
    if (state.busy || film || on===view.free) return;
    if (on) return view.rise();
    // The steps and paving below come with the next request; half a second is all the landing waits for it.
    if (pending) await Promise.race([pending,new Promise(done=>setTimeout(done,500))]);
    if (state.busy || !view.free || view.alight()) return;
    view.free=false;
    await go({...view.left,landing:view.left.y,name:places[state.place]?.name});
  }
  async function changeQuality(high,range=state.range,preset) {
    if (state.busy) return;
    if (preset) {
      savePreferences({...state,...preset});
      saveFeatures(preset.features);
      saveReflection(preset.reflection);
      if (preset.reflection!==state.reflection || needsFeatureReload(preset.features) || mobile && needsFresh(preset)) {
        state.busy=true;
        input.reset();
        reloadView({...state,...preset},view);
        return;
      }
    } else if (high===state.high && state.distant===wide({range,high}) && (range==='endless')===(state.range==='endless')) {
      state.range=range;
      return;
    }
    show(preset?'Graphics preset':high===state.high?'View distance':'Graphics quality','graphics');
    try {
      await pending;
      Object.assign(state,preset??{high,range});
      if (preset) {
        Object.assign(features,preset.features);
        light.bake(state.baked);
      }
      setLod(state);
      setQuality();
      rooms.mirror?.dispose();     // the lower quality would keep its last picture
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
    show('Time of day','time');
    state.light = next;
    try {
      await pending;
      await Promise.all([rooms.prepare(state.light),
        light.setSky(state.light,{x:view.position.x,y:view.position.y,z:view.position.z,yaw:view.yaw},state.distant)]);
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
    show('Preparing walk');
    sound.setEnabled(restoreAudio);
    await pending;
    const oldHigh=state.high,oldDistance=state.distant,oldShadow=state.shadow,oldLight=state.light;
    Object.assign(state,options);
    setLod(state);
    debug.sync();
    if (oldHigh!==state.high || oldDistance!==state.distant || oldShadow!==state.shadow) setQuality();
    else light.graphics(state.aa,state.scale,state.pixels);
    rooms.mirror?.dispose();
    const destination=places[state.place]??places[2];
    if (state.light!==oldLight) await Promise.all([rooms.prepare(state.light),light.setSky(state.light,destination,state.distant)]);
    light.bake(state.baked);
    input.refresh();
    await go(destination,true);
  }
  // The demo film (film.js, loaded only when it is asked for) moves the camera
  // in place of the visitor: its step runs where the walk reads its input.
  let film=null, filmPoint=null, gathering=false;
  const playFilm=play=>failed ? null : play({
    camera,view,state,light,input,map,ground,renderer,traffic,atlasTraffic,walkingStream,
    // What the film's first picture waits for, and its way with the reflection map: see film-ready.js, reflection-maps.js.
    phone:mobile,renderStats,holdPanorama,keepPanorama,panorama:panoramaState,
    lightRange:()=>atlasUniforms.atlasRange.value.y,
    walls:()=>light.reflection.walls?.stats() ?? null,
    get pending() { return pending; },
    take(step) {
      film=step;
      if (step && view.free) {view.free=false;input.showFlight();}
      filmCamera(!!step);
      if (step) return;
      filmPoint=null;
      this.gather(false);
      staying(false);
      ground.lawnFor?.(null);
    },
    // A film that has all of its way ready before it begins (film-stops.js whole). stay: what the
    // walk lets go of is kept until the film leaves, see film-shelf.js. gather: the walk goes on
    // without its own steps, light pages and waiting, and draws only what is new, see gpu-meet.js.
    // area: what a visitor at this point has around him, but for the light and the ground floors.
    // met: how much the last picture had that was new.
    stay() { staying(true); },
    gather(on) {
      gathering=on;
      rush(on);
      light.meet?.(on);
    },
    area(point) {
      const {x,z,yaw}=point, at=Object.assign(new T.Vector3(x,0,z),{yaw,travelYaw:yaw});
      return Promise.all([ground.update(at,state.distant),buildings.update(at,state.distant),props.update(at,state.distant),
        trees.prepare(at,state.distant),beds.prepare(at,state.distant,state.lod!=='low'),shore.update(at),outer.update(at)]);
    },
    // The shaders of the live reflections for all that is there now. The graphics card
    // can take seconds over them: the promise ends when it is through.
    async mirrors() {
      try {
        light.reflection.rehearse?.()
        await renderer.backend?.device?.queue?.onSubmittedWorkDone()
      } catch (error) {console.warn('The reflections of the way',error)}
    },
    met:()=>(light.met?.() ?? 0)+(light.attach?.(camera.position) ?? 0),
    // The film's ways with loading. Tiles of the street that it names stay
    // (props.js keep()); the packed files of what lies along its rail are
    // fetched while its camera is elsewhere (props.js along(), ahead.js);
    // ground around points it names counts as near (terrain-cells.js aim());
    // its flight asks for no walker's rings (film-mode.js flying()).
    keepStreet:(names,fittings,inside,later)=>props.keep(names,fittings,inside,later),
    // The cameras after the next cuts, see next-view.js. Returns the files of the street in their view.
    lookAhead(list) { setLooks(list); return props.inLooks(); },
    // The plants and the beach of a place the film comes to. Nothing of the present picture changes.
    plantsAhead(point) {
      const at=new T.Vector3(point.x,0,point.z);
      return Promise.all([trees.prepare(at,state.distant,true),beds.prepare(at,state.distant,state.lod!=='low',true),mobile ? null : shore.early(at)]);
    },
    ahead:(points,names,side)=>fetchAhead(points && props.along(points,names),side),
    // The names of all files of the street that a visitor on this way would have around him.
    streetAlong:points=>props.names(points),
    aimGround:(points,reach)=>aimGround(points,reach),
    groundAwaited:()=>groundAwaited(),
    aloft(on) { filmCamera(!!film,on); },
    // The ways of a film that goes into houses (film-stops.js). houses: the
    // ground floors that are to be there, by code, all others are let go; null
    // gives the choice back to the walk. loadAt: the point the walk loads
    // around, where that is not where the visitor is taken to be: he counts as
    // indoors where the camera is, and the street is asked for ahead of it.
    inspected:params.has('inspect'),
    houses(codes) {
      filmHouses(codes);
      if (!codes) return;
      const point=(filmPoint ?? view.position).clone();
      Promise.all([beaty.update(point),rooms.update(point)]).then(()=>{ light.bind(); light.invalidate(); })
        .catch(error=>console.warn('Could not load a house of the film. Asked again.',error));
    },
    // A film that names no house: everything near the next part of its way, points {x,y,z}.
    async housesAlong(points) {
      const codes=await rooms.near(points);
      return beaty.near(points) ? ['BETY',...codes] : codes;
    },
    aimHouses(points) {
      buildings.aim(points);
      const at=view.position.clone();
      at.yaw=view.yaw;
      if (points) buildings.update(at,state.distant).then(()=>{ light.bind(); light.invalidate(); }).catch(()=>{});
    },
    houseReady:code=>code==='BETY' ? beaty.ready() : rooms.ready(code),
    houseLoaded:code=>code==='BETY' ? beaty.ready() : rooms.loaded(code),
    tileMesh:name=>props.mesh(name),
    shellMesh:uid=>buildings.shell(uid),
    loadAt(point) { filmPoint=point ? (filmPoint ?? new T.Vector3()).set(point.x,0,point.z) : null; },
    hurryEyes(value) { hurry.value=value; },
    // What was loaded and never drawn is made ready for the card, see gpu-writer.js. Phones have no memory for it.
    readyAhead(on) { light.ahead?.(on && !mobile); },
    // Back to the walk where the film's camera is, or at the listed place
    // nearest to it when nobody can stand there.
    async land(spot) {
      const near=[...places].sort((a,b)=>Math.hypot(a.x-spot.x,a.z-spot.z)-Math.hypot(b.x-spot.x,b.z-spot.z))[0];
      // Without a pitch the camera would look nowhere, and the page stay black.
      let place={pitch:0,...spot,name:Math.hypot(near.x-spot.x,near.z-spot.z)<75 ? near.name : 'Point Grey'};
      map.close();
      show(place.name,'move');
      try {
        await pending;
        await loadAround(new T.Vector3(place.x,0,place.z),place.yaw);
        loadStage('view');
        if (!view.enter(place)) {
          place=near;
          await loadAround(new T.Vector3(place.x,0,place.z),place.yaw);
          if (!view.enter(place)) throw new Error('No walkable surface at this location');
        }
        const index=places.findIndex(p=>p.name===place.name);
        if (index>=0) state.place=index;
        // The film may end in a house: its name, not that of the place nearest to it.
        map.locate((view.museum ? lightingViews.beaty : view.indoors && roomDoors[rooms.around(view.position)?.code]) || place);
        trees.update(camera.position,state.distant);
        await reveal();
        canvas.focus();
      } catch(error) { fail(error); }
    },
    // To the main menu without a walk to resume: the next one begins where the menu says.
    menu(choice) {
      debug.sample();
      debug.timing.reset();
      input.reset();
      state.busy=true;
      restoreAudio=sound.enabled;
      sound.setEnabled(false);
      openMenu({...state,...choice});
    },
  });
  let time=0, frames=0, start=0, swift=false, turnOf=0;
  const stoodAt=camera.position.clone();
  let lastYaw,lastPitch,turnUntil=0,scanDue=0,streamPhase=0,vegetationDirty=false,shadowDue=0,shadowAt=0;
  function draw(dt=0) {
    light.draw(props.reflect,state.light,display=>rooms.reflect(view,display,dt));
  }
  function tick(now) {
    // Render every foreground animation callback, including at rest.
    if (state.busy || failed || document.hidden) return;
    if (state.debug || globalThis.walkLog) debug.timing.begin();
    globalThis.filmClock?.begin();
    const dt = Math.min(.085,(now-time)/1000);
    time=now;
    if (film) film(dt,now);
    else input.step(dt);
    // Detect even a short swipe between two tile scans, including a vertical
    // look. The small tail prevents a trickle of loads between touch events.
    if (mobile) {
      const delta=Math.hypot(view.yaw-lastYaw,view.pitch-lastPitch);
      if (delta>Math.max(.004,.65*dt)) turnUntil=now+140;
      lastYaw=view.yaw;
      lastPitch=view.pitch;
      turningStream(now<turnUntil);
    }
    const turning=now<turnUntil;
    lap('input');
    // Whoever flies fast sees no room: each house on the way took some 50 ms. They come when he slows down.
    if (swift!==!!light.display().rushing) {
      swift=!swift;
      rooms.pass(swift);
      if (!swift) rooms.update(view.position.clone()).catch(fail);
    }
    const {x,z} = view.position, goal = filmPoint ?? view.position;
    light.flying=view.free;
    museumLocation();
    blow(dt);
    laySheet(camera.position);
    sound.update(dt,x,z,view.yaw,view.speed,view.surface,view.indoors,shore.sea(x,z));
    light.adapt(inRoom(),state.light,dt,rooms.mood(camera),view.museum);
    lap('eyes');
    if ($('hud').classList.contains('indoors')!==inRoom()) $('hud').classList.toggle('indoors',inRoom());
    if (!gathering && !pending && (loadedLevels!==levels || Math.hypot(last.x-goal.x,last.z-goal.z)>8))
      loadAround(goal.clone()).catch(fail);
    lap('area');
    if (scanDirty) {
      if (!scanDue) scanDue=now+500;
      if (!turning || now>=scanDue) {
        scanDue=0;
        warmMaterials();
      }
    }
    const fieldChanged=!gathering && light.stream(camera,state.distant);
    lap('light pages');
    if (fieldChanged && !probeDue) probeDue=now+1800;
    // The search for what is in view waits for the area around the visitor.
    // With a film or ?fast=1 it waits a third of a second and then goes on: a
    // request that takes longer than the next eight metres (a ground floor, far
    // shrubs, a slow line) would follow the next at once, and the view would
    // never be searched. Each search already rests while its own part of the
    // request is on its way.
    // In a fast flight the search, the plants and the map of the sun take turns: in one picture together they were a jerk.
    if (swift) turnOf=(turnOf+1)%3;
    if (gathering || (!swift || turnOf===0) && now>=nextStream && (!pending || mended() && now-pendingSince>300)) {
      // Spread the three visibility scans over separate mobile frames.
      // loadAround above still handles immediate path and collision data.
      nextStream=now+(mobile ? 170/3 : 170);
      const facades=(!mobile || streamPhase===0) && buildings.stream(camera,state.distant,turning);
      lap('houses');
      // Not while its own request is open: the ground floors come in with the area.
      // A film that names its houses asks for them by itself, at any time.
      const interior=(!pending || housed()) && rooms.sync();
      if (interior && !housed()) view.settle();
      const exterior=interior || facades;
      lap('rooms');
      const street=(!mobile || streamPhase===1) && props.stream(camera,state.distant,turning);
      lap('tiles');
      const terrain=(!mobile || streamPhase===2) && ground.stream(camera,state.distant,turning);
      if (mobile) streamPhase=(streamPhase+1)%3;
      lap('ground');
      const rootsChanged=terrain && trees.mall.floor(camera.position,ground.sample);
      const beach=shore.stream(camera,state.distant,turning);
      if (outer.stream(camera,state.distant,turning) || beach) {
        light.bind();
        vegetationDirty=true;
      }
      lap('shore');
      if (exterior || street || terrain) {
        light.bind();
        lap('bind');
        // Ground and grass receive shadows. Only new casters change the map.
        // With ?fast=1 a street tile counts only if the map holds some of it.
        // And the map is drawn once for all that arrives within a fifth of a second.
        if (exterior || (fast ? street && props.shaded() : street) || rootsChanged) {
          if (fast) shadowDue ||= now+200;
          else light.invalidate();
        }
        if (!probeDue) probeDue=now+1200;
      }
    }
    // In a film the reflections follow the way, every seven metres.
    if (probeDue && now>=probeDue && !(film && stays())) {
      // Indirect lighting changes reflections without changing sun occlusion.
      light.refreshProbes();
      probeDue=0;
      lap('probes');
    }
    // During a swipe the camera already refreshes the sun map every ~4°.
    // Fold nearby foliage changes into that draw, flushing on release.
    if (!swift || turnOf===1) {
      if (trees.update(camera.position,state.distant)) vegetationDirty=true;
      lap('plants');
      for (const move of trials) if (move(camera.position)) vegetationDirty=true;
      lap('new trees');
    }
    light.sunLater=swift && turnOf!==2;
    if (beds.update()) vegetationDirty=true;
    lap('beds');
    // Each mesh meets the sun once as well.
    if (gathering) light.invalidate();
    if (film && stays()) ground.lawnFor?.(gathering ? null : camera);
    // The map of the sun follows the camera, see gpu-renderer.js. What arrives
    // beside the way waits for that draw, or for a quarter of a second since the last.
    if (light.display().shadowUpdated) shadowAt=now;
    const rushing=light.display().rushing;
    // Trees that changed their form are in the map already. While the visitor walks that waits for the next
    // draw, a metre and a half on.
    const drifts=camera.position.distanceToSquared(stoodAt)>1e-6;
    stoodAt.copy(camera.position);
    const rides=!mobile && drifts && !gathering && !rushing && now-shadowAt<1500;
    const later=(lean || film && stays() || rushing) && !gathering && now-shadowAt<(mobile?600:rushing?120:250);
    if (vegetationDirty && !turning && !later && !rides) {
      light.invalidate();
      vegetationDirty=false;
    }
    if (shadowDue && now>=shadowDue && !later) {
      light.invalidate();
      shadowDue=0;
    }
    map.update();
    lap('map');
    if (state.debug || globalThis.walkLog) debug.timing.beforeDraw();
    globalThis.filmClock?.drawn();
    draw(dt);
    globalThis.filmClock?.end();
    if (vegetationDirty && light.display().shadowUpdated) vegetationDirty=false;
    if (state.debug || globalThis.walkLog) debug.timing.end(light.display().shadowUpdated);
    frames++;
    if (now-start>750) {
      const fps=Math.round(1000*frames/(now-start));
      debug.sample(null,fps);
      start=now; frames=0;
    }
  }
  globalThis.cardMemory=()=>renderer.info.memory.total;
  globalThis.walkLog?.({state,camera,renderer,timing:debug.timing,view,go,places})      // the local server for phones listens here
  if (import.meta.env.DEV || params.has('inspect')) {
    window.campus = {beaty,rooms,shore,outer,props,camera,scene,renderer,state,go,view,places,sound,ground,light,trees,traffic,renderStats,debug};
  }

  await go(first,true);
  if (!failed) await renderer.setAnimationLoop(tick);
  if (params.has('bench') && !failed) import('./bench.js').then(m=>m.bench({scene,renderer,tick,go,state}));
  return Object.assign(restart,{film:playFilm});
}
