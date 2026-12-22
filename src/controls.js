import { displayInputs, periods, savePreferences, triangleInput } from './display.js';
import { setTarget } from './detail-budget.js';
import { effects, features, saveEffects, saveFeatures } from './features.js';
import { gpuMode } from './gpu-mode.js';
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
  let look, pad, timer, started=false, quiet=false, notice;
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
    look=pad=null;
    if (document.pointerLockElement===canvas) document.exitPointerLock();
    stick.hidden=true;
    view.stop();
  }
  async function listen() {
    if (quiet || started && sound.ctx?.state==='running') return;
    const ok=await sound.unlock();
    started=ok && !quiet;
    if (started) icon('audio','speaker','关闭声音');
  }
  $('audio').onclick=async()=>{
    quiet=started;
    sound.setEnabled(!quiet);
    if (quiet) {
      started=false;
      icon('audio','silent','开启声音');
    } else {
      await listen();
      if (!started) hint('声音未能开启，请检查浏览器的音频权限');
    }
  };
  function skyIcon() {
    const current=periods[state.light], next=periods[current.next];
    icon('sky',current.icon,('切换到'+next.label+' '+next.time).trim());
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
    } catch {hint('当前窗口不支持全屏');}
  };
  document.addEventListener('fullscreenchange',()=>document.fullscreenElement ?
    icon('full','shrink','退出全屏') : icon('full','expand','全屏'));
  const panel=$('walk-effects');
  panel.hidden=!effects.length;
  for (const name of effects) {
    const button=document.createElement('button');
    button.id='effect-'+name;
    button.textContent=$('feature-'+name).getAttribute('aria-label');
    button.onclick=()=>{
      if (state.busy) return;
      features[name]=state.features[name]=!state.features[name];
      changeEffects();
      // Comparisons also have default-on live switches, saved in off=.
      if (gpuMode) saveFeatures(state.features);
      else saveEffects(state.features);
      syncEffects();
    };
    panel.append(button);
  }
  function syncEffects() {
    if (panel.hidden) return;
    const {effects:active={},effectsSupported}=display();
    $('effect-note').textContent=!effectsSupported?'设备暂不支持':
      !state.features.shadows && gpuMode?'远段阴影和体积光需实时阴影':
      !state.high?'流畅档暂停后期':state.features.post===false?'高级后期已关闭':
      !state.features.shadows?'体积光需实时阴影':state.light==='night'?'夜晚暂停体积光':
      effects.includes('volume') && !state.features.fog?'阴影采样需开启体积光':'点击即时切换';
    for (const name of effects) {
      const button=$('effect-'+name);
      button.classList.toggle('chosen',state.features[name]);
      button.classList.toggle('paused',state.features[name] && !active[name]);
      button.setAttribute('aria-pressed',String(state.features[name]));
    }
  }
  $('options').onclick=()=>{prefs.hidden=!prefs.hidden;syncEffects();};
  $('home').onclick=()=>{prefs.hidden=true;menu();};
  const syncDisplay=displayInputs($('antialias'),$('resolution'),$('render-size'),(aa,scale)=>{
    if (!state.busy) {
      changeDisplay(aa,scale);
      savePreferences(state);
    }
    syncDisplay(state,display());
  });
  const syncTriangles=triangleInput($('triangles'),millions=>{
    if (!state.busy) {
      state.triangleTarget=millions;
      setTarget(millions);
      savePreferences(state);
    }
    syncTriangles(state);
  });
  document.addEventListener('pointerdown',event=>{
    if (!prefs.contains(event.target) && !$('options').contains(event.target)) prefs.hidden=true;
  });
  const settings = prefs.querySelectorAll('.switch button');
  function quality() {
    syncDisplay(state,display());
    syncTriangles(state);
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
    $('bake').textContent=state.baked?'最多 4 次反弹':'已关闭';
    $('bake').classList.toggle('chosen',state.baked);
    $('bake').setAttribute('aria-pressed',String(state.baked));
  }
  bakeLabel();
  $('bake').onclick=()=>{
    if (state.busy) return;
    changeBake(!state.baked);
    bakeLabel();
    hint(state.baked?'间接光已开启':'间接光已关闭');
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
    else {hud.hidden=false;map.open();}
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
      if (code==='KeyE' && !$('museum').hidden) $('museum').click();
      if (code==='KeyH') hud.hidden=!hud.hidden;
      if (code==='KeyF') $('full').click();
      if (code==='KeyP') $('debug').click();
      if (code==='KeyB') $('bake').click();
      if (code==='Escape') {prefs.hidden=true;hud.hidden=false;}
      if (code==='Home') go(places[2]);
      if (/^Digit[1-9]$/.test(code)) go(places[Number(code.slice(-1))-1]);
    }
  });
  window.addEventListener('keyup',event=>keys.delete(event.code));

  const point=e=>({id:e.pointerId,x:e.clientX,y:e.clientY,dx:0,dy:0,moved:false});
  canvas.addEventListener('pointerdown',e=>{
    if (state.busy || map.visible()) return;
    listen(); hideTips();
    canvas.setPointerCapture(e.pointerId);
    if (e.pointerType==='touch' && e.clientX<innerWidth*.42 && !pad) {
      pad=point(e);
      stick.style.left=pad.x+'px';
      stick.style.top=pad.y+'px';
      stick.firstElementChild.style.transform='';
      stick.hidden=false;
    } else if (!look) look=point(e);
  });
  // The canvas uses pointer capture for both thumbs. Don't let a fast
  // swipe start a browser fling that consumes the next tap on the HUD.
  canvas.addEventListener('touchmove',e=>{if (e.cancelable) e.preventDefault();},{passive:false});
  canvas.addEventListener('contextmenu',e=>e.preventDefault());
  canvas.addEventListener('dblclick',async e=>{
    if (!canvas.requestPointerLock || e.pointerType==='touch' || state.busy) return;
    try {
      await canvas.requestPointerLock();
      hint('按 Esc 释放鼠标');
    } catch { hint('可按住鼠标拖动环顾'); }
  });
  document.addEventListener('mousemove',e=>{
    if (document.pointerLockElement!==canvas) return;
    view.yaw-=e.movementX*.002;
    view.pitch=Math.max(-1.47,Math.min(1.47,view.pitch-e.movementY*.002));
  });
  canvas.addEventListener('pointermove',e=>{
    if (document.pointerLockElement===canvas) return;
    if (e.pointerId===look?.id) {
      const dx=e.clientX-look.x,dy=e.clientY-look.y;
      look.moved ||= Math.abs(dx)+Math.abs(dy)>1;
      const radians = (e.pointerType==='touch' ? 2.7 : 2.2)/Math.max(470,innerHeight);
      view.yaw-=dx*radians;
      view.pitch=Math.max(-1.47,Math.min(1.47,view.pitch-dy*radians));
      look.x=e.clientX;look.y=e.clientY;
    }
    if (e.pointerId===pad?.id) {
      const dx=e.clientX-pad.x,dy=e.clientY-pad.y;
      pad.dx=dx/Math.max(40,Math.hypot(dx,dy));
      pad.dy=dy/Math.max(40,Math.hypot(dx,dy));
      pad.moved ||= Math.hypot(dx,dy)>5;
      stick.firstElementChild.style.transform='translate('+pad.dx*31+'px,'+pad.dy*31+'px)';
    }
  });
  canvas.addEventListener('lostpointercapture',e=>{
    if (e.pointerId===look?.id) {
      if (!look.moved) hud.hidden=false;
      look=null;
    }
    if (e.pointerId===pad?.id) {
      if (!pad.moved) hud.hidden=false;
      pad=null;stick.hidden=true;
    }
  });
  const held=(a,b)=>Number(keys.has(a)||keys.has(b));
  return {
    reset,hint,refresh(){quality();skyIcon();bakeLabel();},
    step(dt) {
      const forward=held('KeyW','ArrowUp')-held('KeyS','ArrowDown')-(pad?.dy||0);
      const right=held('KeyD','ArrowRight')-held('KeyA','ArrowLeft')+(pad?.dx||0);
      view.update(dt,right,forward,held('ShiftLeft','ShiftRight'));
    }
  };
}
