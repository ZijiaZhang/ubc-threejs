import { demanding, displayInputs, periods, savePreferences } from './display.js';
import { markWalk } from './device.js';
import { lodMenu } from './lod-menu.js';
import { presetMenu } from './graphics-presets.js';
import { setLod } from './lod.js';
import { effects, features, saveEffects, saveFeatures } from './features.js';
import { gpuMode } from './gpu-mode.js';
import { offers } from './destinations.js';
const $ = id => document.getElementById(id);
const icon = (id,symbol,title) => {
  const el = $(id);
  el.querySelector('use').setAttribute('href','#'+symbol);
  el.title = title;
  el.setAttribute('aria-label',title);
};

export function controls(view,sound,state,{go,places,map,changeQuality,changeSky,changeBake,display,changeDisplay,changeEffects,menu}) {
  const canvas=$('world'), hud=$('hud'), prefs=$('preferences'), stick=$('stick');
  const keys=new Set();
  let timer, started=false, quiet=false, notice;
  const hideTips=()=>{clearTimeout(timer);timer=setTimeout(()=>$('guide').classList.add('fade'),2900);};
  const hint=text=>{
    let note=$('note');
    if (!note) {
      note=document.createElement('div');
      note.id='note';note.className='glass';
      hud.append(note);
    }
    note.textContent=text; note.hidden=false;
    clearTimeout(notice);
    notice=setTimeout(()=>{note.hidden=true;},3000);
  };
  function reset() {
    keys.clear();
    pointers.reset();
    if (document.pointerLockElement===canvas) document.exitPointerLock();
    view.stop();
  }
  async function listen() {
    if (quiet || started && sound.ctx?.state==='running') return;
    const ok=await sound.unlock();
    started=ok && !quiet;
    if (started) icon('audio','speaker','Mute sound');
  }
  $('audio').onclick=async()=>{
    quiet=started;
    sound.setEnabled(!quiet);
    if (quiet) {
      started=false;
      icon('audio','silent','Enable sound');
    } else {
      await listen();
      if (!started) hint('Audio unavailable. Check your browser’s sound settings.');
    }
  };
  function skyIcon() {
    const current=periods[state.light], next=periods[current.next];
    icon('sky',current.icon,('Switch to '+next.label+' '+next.time).trim());
  }
  skyIcon();
  $('sky').onclick=async()=>{
    if (state.busy) return;
    await changeSky(periods[state.light].next);
    skyIcon();
    const {label,time}=periods[state.light];
    hint(time ? label+' · '+time : label);
  };
  if (!document.fullscreenEnabled) $('full').hidden=true;
  $('full').onclick=async()=>{
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch {hint('Fullscreen is unavailable in this window.');}
  };
  document.addEventListener('fullscreenchange',()=>document.fullscreenElement ?
    icon('full','shrink','Exit fullscreen') : icon('full','expand','Enter fullscreen'));
  const panel=$('walk-effects');
  panel.hidden=!effects.length;
  for (const name of effects) {
    const button=document.createElement('button');
    button.id='effect-'+name;
    button.textContent=$('feature-'+name).getAttribute('aria-label');
    button.onclick=()=>{
      if (state.busy) return;
      features[name]=state.features[name]=!state.features[name];
      changeEffects()?.then(()=>{
        syncEffects();
        syncDisplay();
      });
      // Comparisons also have default-on live switches, saved in off=.
      if (gpuMode) saveFeatures(state.features);
      else saveEffects(state.features);
      syncEffects();
      syncPreset(state);
    };
    panel.append(button);
  }
  function syncEffects() {
    if (panel.hidden) return;
    const {effects:active={},effectsSupported}=display();
    $('effect-note').textContent=!effectsSupported?'Unavailable on this device.':
      !state.features.shadows && gpuMode?'Distant shadows and light shafts require real-time shadows.':
      !gpuMode && !state.high?'Post-processing is paused in Performance mode.':state.features.post===false?'Advanced post-processing is off.':
      effects.includes('fog') && !state.features.shadows?'Light shafts require real-time shadows.':
      effects.includes('fog') && state.light==='night'?'Light shafts are off at night.':
      effects.includes('volume') && !state.features.fog?'Enable light shafts for volumetric lighting.':'Changes apply immediately.';
    for (const name of effects) {
      const button=$('effect-'+name);
      button.classList.toggle('chosen',state.features[name]);
      button.classList.toggle('paused',state.features[name] && !active[name]);
      button.setAttribute('aria-pressed',String(state.features[name]));
    }
  }
  $('options').onclick=()=>{prefs.hidden=!prefs.hidden;syncEffects();};
  $('home').onclick=()=>{prefs.hidden=true;menu();};
  const inputs={aa:$('antialias'),scale:$('resolution'),pixels:$('pixels'),shadow:$('shadow-size')};
  const showDisplay=displayInputs(inputs,$('render-size'),values=>{
    if (!state.busy) {
      changeDisplay(values).then(syncDisplay);
      savePreferences(state);
    }
    syncDisplay();
    syncPreset(state);
  });
  function syncDisplay() {
    showDisplay(state,display());
    if ($('menu').hidden) markWalk(demanding(state));
  }
  const syncPreset=presetMenu(prefs.querySelector('.preset-row'),async values=>{
    if (state.busy) return;
    prefs.hidden=true;
    markWalk(demanding({...state,...values}));
    await changeQuality(values.high,values.range,values);
    quality();
    bakeLabel();
  });
  const syncLod=lodMenu($('lod'),value=>{
    if (!state.busy) {
      Object.assign(state,value);
      setLod(state);
      savePreferences(state);
    }
    syncLod(state);
    syncDisplay();
    syncPreset(state);
  });
  document.addEventListener('pointerdown',event=>{
    if (!prefs.contains(event.target) && !$('options').contains(event.target)) prefs.hidden=true;
  });
  const settings = prefs.querySelectorAll('.switch:not(.lod-tiers,.lod-reach,.presets) button');
  function quality() {
    syncPreset(state);
    syncDisplay();
    syncLod(state);
    syncEffects();
    for (const button of settings) {
      const active = button.dataset.range ? state.range===button.dataset.range :
        state.high===(button.id==='high');
      button.classList.toggle('chosen',active);
      button.setAttribute('aria-pressed',String(active));
    }
  }
  quality();
  function bakeLabel() {
    $('bake').textContent=state.baked?'Up to 4 bounces':'Off';
    $('bake').classList.toggle('chosen',state.baked);
    $('bake').setAttribute('aria-pressed',String(state.baked));
  }
  bakeLabel();
  $('bake').onclick=()=>{
    if (state.busy) return;
    changeBake(!state.baked);
    bakeLabel();
    syncPreset(state);
    hint(state.baked?'Indirect light on':'Indirect light off');
  };
  for (const button of settings) button.onclick=async()=>{
    prefs.hidden=true;
    if (button.dataset.range) await changeQuality(state.high,button.dataset.range);
    else await changeQuality(button.id==='high');
    savePreferences(state);
    quality();
  };
  $('tips').onclick=()=>{
    prefs.hidden=true;$('guide').classList.remove('fade');hideTips();
  };
  $('hide').onclick=()=>{prefs.hidden=true;hud.hidden=true;};
  function open() {
    if (state.busy) return;
    reset();
    prefs.hidden=true;
    if (map.visible()) map.close();
    else {if (document.pointerLockElement===canvas) document.exitPointerLock();hud.hidden=false;map.open();}
  }
  $('where').onclick=open;
  window.addEventListener('blur',reset);
  document.addEventListener('visibilitychange',reset);
  const movement=['KeyW','KeyS','KeyA','KeyD','ShiftLeft','ShiftRight','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'];
  window.addEventListener('keydown',event=>{
    if (state.busy || event.ctrlKey || event.metaKey || event.altKey) return;
    const code=event.code;
    if (code==='Escape' && !prefs.hidden) {
      prefs.hidden=true;
      $('options').focus();
      return;
    }
    if (event.target.tagName==='SELECT' || event.target.type==='range' && (code.startsWith('Arrow') || code==='Home')) return;
    if (map.visible()) {
      if (code==='KeyM' && document.activeElement!==$('search')) open();
      return;
    }
    if (movement.includes(code)) {
      event.preventDefault();
      keys.add(code);
      if (!event.repeat) {listen();hideTips();}
    } else if (!event.repeat) {
      if (code==='KeyM') open();
      if (code==='KeyH') hud.hidden=!hud.hidden;
      if (code==='KeyF') $('full').click();
      if (code==='KeyP') $('debug').click();
      if (code==='KeyB') $('bake').click();
      if (code==='Escape') {prefs.hidden=true;hud.hidden=false;}
      if (code==='Home') go(places[2]);
      if (/^Digit[1-9]$/.test(code)) go(places[offers(places.map(p=>p.name))[Number(code.slice(-1))-1]]);
    }
  });
  window.addEventListener('keyup',event=>keys.delete(event.code));

  // A click takes the mouse, as in a game: from then on moving it turns the
  // view, until Esc or something that needs the cursor. Dragging works as well.
  async function capture() {
    if (!canvas.requestPointerLock || state.busy || map.visible() || document.pointerLockElement===canvas) return;
    try {
      await canvas.requestPointerLock();
      hint('Move the mouse to look around. Press Esc to release it.');
    } catch { /* Esc a moment ago, or a browser that does not allow it: dragging still turns. */ }
  }
  const pointers=walkPointers(canvas,stick,hud,view,
    ()=>!state.busy && !map.visible(),()=>{listen();hideTips();},capture);
  canvas.addEventListener('contextmenu',e=>e.preventDefault());
  document.addEventListener('mousemove',e=>{
    if (document.pointerLockElement!==canvas) return;
    view.yaw-=e.movementX*.002;
    view.pitch=Math.max(-1.47,Math.min(1.47,view.pitch-e.movementY*.002));
  });
  const held=(a,b)=>Number(keys.has(a)||keys.has(b));
  return {
    reset,hint,listen,refresh(){quality();skyIcon();bakeLabel();},
    step(dt) {
      const pad=pointers.step(dt);
      const forward=held('KeyW','ArrowUp')-held('KeyS','ArrowDown')-(pad?.dy||0);
      const right=held('KeyD','ArrowRight')-held('KeyA','ArrowLeft')+(pad?.dx||0);
      view.update(dt,right,forward,held('ShiftLeft','ShiftRight'));
    }
  };
}

// Keep ownership by pointer ID even if a thumb crosses the centre line.
export function walkPointers(canvas,stick,hud,view,enabled,start,click=()=>{}) {
  let look, pad, yaw=0, pitch=0, turnX=0, turnY=0;
  const knob=stick.firstElementChild;
  const clampPitch=value=>Math.max(-1.47,Math.min(1.47,value));
  function clearTurn() { yaw=pitch=turnX=turnY=0; }
  function reset() {
    const held=[look,pad];
    look=pad=null;
    clearTurn();
    stick.hidden=true;
    for (const p of held) {
      if (p && canvas.hasPointerCapture?.(p.id)) canvas.releasePointerCapture(p.id);
    }
  }
  canvas.addEventListener('pointerdown',e=>{
    if (!enabled()) return;
    const touch=e.pointerType==='touch';
    // A new primary contact starts a fresh sequence even if the browser
    // interrupted the previous one without delivering its final event.
    if (touch && e.isPrimary && (look?.touch || pad)) reset();
    const joystick=touch && !pad && e.clientX<innerWidth*.42;
    if (!joystick && look) return;
    const point={id:e.pointerId,x:e.clientX,y:e.clientY,touch,moved:false,dx:0,dy:0};
    if (joystick) {
      pad=point;
      stick.style.left=pad.x+'px';
      stick.style.top=pad.y+'px';
      knob.style.transform='';
      stick.hidden=false;
    } else {
      look=point;
      if (touch) look.gain=2.7/Math.max(470,innerHeight);
    }
    // A queued down can arrive after the native contact has ended.
    // Window listeners still receive the remaining events if capture fails.
    try { canvas.setPointerCapture(e.pointerId); } catch {}
    start();
  });
  function move(e) {
    if (e.pointerId===look?.id) {
      const dx=e.clientX-look.x, dy=e.clientY-look.y;
      look.moved ||= Math.abs(dx)+Math.abs(dy)>1;
      if (look.touch) {
        turnX-=dx*look.gain;
        turnY-=dy*look.gain;
      } else {
        if (document.pointerLockElement===canvas) return;
        const radians=2.2/Math.max(470,innerHeight);
        view.yaw-=dx*radians;
        view.pitch=clampPitch(view.pitch-dy*radians);
      }
      look.x=e.clientX; look.y=e.clientY;
    } else if (e.pointerId===pad?.id) {
      pad.xNow=e.clientX-pad.x;
      pad.yNow=e.clientY-pad.y;
      pad.moved ||= pad.xNow**2+pad.yNow**2>25;
      pad.dirty=true;
    }
  }
  function end(e) {
    const up=e.type==='pointerup';
    if (e.pointerId===look?.id) {
      // A fast swipe can deliver its last position only on pointerup.
      if (look.touch) {
        if (up) move(e);
        else clearTurn();
      }
      const clicked=up && !look.moved && !look.touch && e.button===0;
      if (up && !look.moved) hud.hidden=false;
      look=null;
      if (clicked) click();
    } else if (e.pointerId===pad?.id) {
      if (up && !pad.moved) hud.hidden=false;
      pad=null;
      stick.hidden=true;
    }
  }
  // #world has touch-action:none. Never block the compositor on touchmove.
  const passive={capture:true,passive:true};
  window.addEventListener('pointermove',move,passive);
  window.addEventListener('pointerup',end,passive);
  window.addEventListener('pointercancel',end,passive);
  canvas.addEventListener('lostpointercapture',end);
  function step(dt) {
    if (pad?.dirty) {
      const radius=Math.max(40,Math.hypot(pad.xNow,pad.yNow));
      pad.dx=pad.xNow/radius;
      pad.dy=pad.yNow/radius;
      knob.style.transform='translate('+pad.dx*31+'px,'+pad.dy*31+'px)';
      pad.dirty=false;
    }
    if (turnX || turnY || yaw || pitch) {
      // Ordinary swipes apply in one frame. Spread a backlog over frames,
      // dropping the unfinished part of an axis when the user reverses it.
      yaw=turnX+(turnX*yaw<0 ? 0 : yaw);
      pitch=clampPitch(view.pitch+turnY+(turnY*pitch<0 ? 0 : pitch))-view.pitch;
      turnX=turnY=0;
      const limit=Math.max(.26,Math.min(.46,dt*10));
      const fraction=Math.min(1,limit/Math.hypot(yaw,pitch));
      view.yaw+=yaw*fraction;
      view.pitch=clampPitch(view.pitch+pitch*fraction);
      yaw*=1-fraction;
      pitch*=1-fraction;
    }
    return pad;
  }
  return {reset,step};
}
