import { inside } from './walk.js';
import { lightingViews } from './lighting-views.js';
import { suggested } from './destinations.js';

const $ = id=>document.getElementById(id);
const distance = (a,b)=>Math.hypot(a.x-b.x,a.z-b.z);

function drawMap(ctx,data,scale,cx,cz) {
  const {width:w,height:h}=ctx.canvas;
  ctx.fillStyle='#cae0ca';
  ctx.fillRect(0,0,w,h);
  ctx.save();
  ctx.translate(w/2-scale*cx,h/2-scale*cz);
  ctx.scale(scale,scale);
  ctx.lineJoin=ctx.lineCap='round';
  const draw=(lines,color,stroke)=>{
    ctx.beginPath();
    for (const line of lines) {
      ctx.moveTo(...line[0]);
      for (let i=1;i<line.length;i++) ctx.lineTo(...line[i]);
    }
    ctx.strokeStyle=color;
    ctx.lineWidth=stroke;
    ctx.stroke();
  };
  draw(data.roads,'#a6b9ae',11);
  draw(data.roads,'#fffdf7',9);
  draw(data.paths,'#fffdf4',2.9);
  ctx.fillStyle='#799598';ctx.strokeStyle='#5d797c';ctx.lineWidth=.9;
  for (const b of data.buildings) {
    ctx.beginPath();
    for (const ring of b.polygons) {
      ctx.moveTo(...ring[0]);
      for (let i=1;i<ring.length;i++) ctx.lineTo(...ring[i]);
      ctx.closePath();
    }
    ctx.fill('evenodd');
    ctx.stroke();
  }
  ctx.restore();
}
function mark(ctx,x,y,yaw,size) {
  ctx.save();
  ctx.translate(x,y);
  ctx.rotate(-yaw);
  ctx.scale(size,size);
  ctx.beginPath();
  ctx.moveTo(0,-1.12);ctx.lineTo(.72,.8);ctx.lineTo(0,.53);ctx.lineTo(-.72,.8);ctx.closePath();
  ctx.fillStyle='#086ca7';ctx.strokeStyle='#fff';ctx.lineWidth=.16;ctx.lineJoin='round';
  ctx.shadowColor='#0e435590';ctx.shadowBlur=5;
  ctx.fill();ctx.stroke();ctx.restore();
}

export function atlas(data,view,walls,go) {
  const dialog=$('atlas'), plan=$('plan'), mini=$('mini'), search=$('search');
  const {buildings,places:allPlaces,paths}=data;
  const places=allPlaces.filter(p=>suggested(p.name));
  let chosen,hover,current,transform,drawn;
  let mx=Infinity,mz=Infinity,heading=Infinity;
  const miniMap=document.createElement('canvas');
  miniMap.width=miniMap.height=760;
  const m=mini.getContext('2d');
  const detail=miniMap.getContext('2d');

  function locate(place) {
    chosen=place;
    $('name').textContent=place.name;
    $('local').textContent=place.zh || place.code;
  }
  function update() {
    const {x,z}=view.position;
    if (Math.hypot(mx-x,mz-z)>85) {
      mx=x;mz=z;
      drawMap(detail,data,2.2,x,z);
      drawn=null;
    }
    if (drawn && Math.abs(view.yaw-heading)<.004 && distance(drawn,view.position)<.2) return;
    heading=view.yaw;
    drawn={x,z};
    m.drawImage(miniMap,220+(x-mx)*2.2,220+(z-mz)*2.2,320,320,0,0,320,320);
    mark(m,160,160,heading,32);
    m.fillStyle='#173f49';m.beginPath();m.arc(160,32,21,0,Math.PI*2);m.fill();
    m.fillStyle='#fff';m.font='bold 23px Segoe UI';m.textAlign='center';m.fillText('N',160,40);
    if (chosen && distance(chosen,view.position)>90) {
      const near = [...places,...buildings].sort((a,b)=>distance(a,drawn)-distance(b,drawn))[0];
      if (distance(near,drawn)<75) locate(near);
      else if (chosen.name!=='Point Grey') locate({name:'Point Grey',zh:'温哥华校区',x,z});
    }
  }
  const toScreen=({x,z})=>[transform.ox+x*transform.s,transform.oz+z*transform.s];
  const back=document.createElement('canvas');
  function redraw() {
    if (!dialog.open) return;
    const w=plan.width=back.width=plan.clientWidth*2;
    const h=plan.height=back.height=plan.clientHeight*2;
    const s=Math.min(w/2320,h/2780);
    transform={s,ox:w/2-520*s,oz:h/2-740*s};
    drawMap(back.getContext('2d'),data,s,520,740);
    drawPins();
  }
  function drawPins() {
    const ctx=plan.getContext('2d');
    ctx.drawImage(back,0,0);
    for (const p of places) {
      const [x,y]=toScreen(p);
      ctx.fillStyle='#195b60';ctx.strokeStyle='#fff';ctx.lineWidth=3;
      ctx.beginPath();ctx.arc(x,y,10,0,Math.PI*2);ctx.fill();ctx.stroke();
    }
    mark(ctx,...toScreen(view.position),view.yaw,22);
    const focus=hover || current || chosen;
    if (!focus) return;
    const [x,y]=toScreen(focus);
    ctx.fillStyle='#db6939';ctx.beginPath();ctx.arc(x,y,12,0,Math.PI*2);ctx.fill();ctx.stroke();
    ctx.font='600 26px Segoe UI, Microsoft YaHei';
    const name=focus.zh || focus.name;
    const w=Math.min(plan.width-16,ctx.measureText(name).width+40);
    const left=Math.max(8,Math.min(plan.width-w-8,x-w/2));
    const top=y<85 ? y+22 : y-73;
    ctx.fillStyle='#153e48';ctx.beginPath();ctx.roundRect(left,top,w,52,14);ctx.fill();
    ctx.textAlign='center';ctx.fillStyle='#fff';ctx.fillText(name,left+w/2,top+35,w-24);
  }
  function nearest(x,z) {
    let closest, best=Infinity;
    for (const p of places) {
      const d=Math.hypot(p.x-x,p.z-z);
      if (d<best) {best=d;closest=p;}
    }
    return best*transform.s<22 ? closest : undefined;
  }
  function at(e) {
    return {x:(e.offsetX*2-transform.ox)/transform.s,z:(e.offsetY*2-transform.oz)/transform.s};
  }
  plan.onpointermove=e=>{
    const {x,z}=at(e);
    const p=nearest(x,z);
    if (p!==hover) {hover=p;drawPins();}
  };
  plan.onclick=e=>{
    const {x,z}=at(e);
    const p=nearest(x,z);
    if (p) return go(p);
    const target=walls(x,z) && buildings.find(b=>inside(b.polygons,x,z,0));
    if (target) return visit(target);
    go({x,z,name:'Point Grey',zh:'温哥华校区',yaw:view.yaw,pitch:.03});
  };
  // Pick a point on a mapped walkway, facing the requested building.
  function visit(p) {
    if (!p.code) return go(p);
    // Use the measured public approach when a building has a curated view.
    const approach = {IBLC:3,KLIB:4,CHAN:6,MOA:7,NITO:8,NEST:9,BOOK:10,
      TRAN:11,BETY:12,MAR3:13,ORCH:14,ACOM:15,STAD:16,BOT1:17,CLCK:20};
    if (allPlaces[approach[p.code]]) {
      const {x,z,yaw,pitch} = allPlaces[approach[p.code]];
      return go({...p,x,z,yaw,pitch});
    }
    let best=Infinity, point;
    for (const line of paths) for (const [x,z] of line) {
      const d=Math.hypot(p.x-x,p.z-z);
      if (d>200 || d>=best || d<12 || walls(x,z,1)) continue;
      if (inside(p.polygons,x,z,7)) continue;
      point={x,z};
      best=d;
    }
    if (!point) point={x:p.x,z:p.z+20};
    go({...p,...point,yaw:Math.atan2(point.x-p.x,point.z-p.z),pitch:.14});
  }
  function results() {
    const list=$('destinations');
    list.replaceChildren();
    let q=search.value.toLowerCase().trim();
    if (q==='ikb') q='iblc';
    // Keep the default list of starts compact. The exhibits are searchable.
    const matches=q ? [...places,lightingViews.beaty,lightingViews['beaty-gallery'],...buildings].filter(p=>
      [p.zh,p.code,p.name].some(s=>s?.toLowerCase().includes(q))) : places;
    current=matches[0];
    if (!matches.length) list.textContent='没有匹配的地点';
    for (const p of matches) {
      const b=document.createElement('button');
      b.innerHTML='<svg><use href="#pin"/></svg><span></span>';
      b.querySelector('span').textContent=p.zh || p.code;
      const label=document.createElement('small');
      label.textContent=p.name;
      b.lastElementChild.append(label);
      if (p.name===chosen.name) b.classList.add('current');
      b.onmouseenter=b.onfocus=()=>{hover=p;drawPins();};
      b.onclick=()=>visit(p);
      list.appendChild(b);
    }
    list.scrollTop=0;
    if (transform) drawPins();
  }
  $('close-map').onclick=()=>dialog.close();
  search.oninput=()=>{hover=null;results();};
  search.onkeydown=e=>{if (e.key==='Enter' && !e.isComposing && current) visit(current);};
  window.addEventListener('resize',redraw);
  return {update,locate,visible:()=>dialog.open,close:()=>dialog.close(),open(){
    dialog.showModal();search.value='';hover=null;results();current=chosen;redraw();
  }};
}
