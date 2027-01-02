import * as T from 'three';
import { json,unpack,inView } from './assets.js';
import { looks } from './next-view.js';
import { DAWN, far, file } from './dawn.js';
import { lightGone } from './light-files.js';
import { mobile } from './device.js';
import { features } from './features.js';
import { fast } from './fast.js';
import { lightUpload } from './light-upload.js';
import { part } from './arrival.js';
import { note,notes } from './frame-notes.js';
import { W,H,WIDTH,HEIGHT,COLS,CELLS,GROUND,WALL,DEPTH,BASE,PAGE,
  GROUND_COLS,GROUND_BANDS,GROUND_WIDTH,GROUND_PAGES,BAND_PAGES,
  allocate,layersFor,install,decode,wallCache } from './field-pages.js';

import { groundDetail,detailLayers } from './ground-detail.js';
import { flying } from './film-mode.js';
import { rough, sparing, startLook } from './tier.js';

const root='./finishes/field/';
const home={x:-87.5,z:-70,yaw:-2.6529};
const chartsStart=CELLS+GROUND_PAGES;
export const FLAGS=Math.ceil((chartsStart+32)/4);
const revisionTag='?layout=ground16-v1';
// Reserve two low-resolution hemispheres for every camera angle. The other
// layers store exact, full-resolution bake samples, shared across facades.
const MOBILE_LAYERS=sparing(startLook()) ? +(new URLSearchParams(location.search).get('layers') || (rough() ? 16 : 20)) : 32;
// Node materials reserve one layer before the optional fine-ground ring
// for the local receiver chart, leaving the final slots to groundDetail.
export const receiverLayer=mobile ? MOBILE_LAYERS : BASE+2;

function entries({gi,ground,facades}) {
  const out=[];
  for (let i=0;i<CELLS;i++) {
    const dx=gi.step*W,dz=(gi.stepZ??gi.step)*H;
    const x=gi.origin[0]+i%COLS*dx,z=gi.origin[1]+Math.floor(i/COLS)*dz;
    out.push({name:'g'+i,page:i,box:[x,z,x+dx,z+dz],near:68,ahead:182});
  }
  // Transform the four page corners back from Main Mall's rotated grid.
  // The two seam rows in every band are real samples in the original bake.
  const a=.88294759,b=.46947156;
  for (let i=0;i<GROUND_PAGES;i++) {
    const x0=ground.origin[0]-79.63+i%GROUND_COLS*W*ground.step;
    const z0=ground.origin[1]+(Math.floor(i/GROUND_COLS)*H-1-2*Math.floor(i/BAND_PAGES))*ground.step;
    const x=x0+W*ground.step/2,z=z0+H*ground.step/2;
    const cx=10.44009164+a*x-b*z,cz=-55.54872128-b*x-a*z;
    const dx=(a*W+b*H)*ground.step/2,dz=(b*W+a*H)*ground.step/2;
    out.push({name:'p'+i,page:GROUND+i,box:[cx-dx,cz-dz,cx+dx,cz+dz],near:43,ahead:95,
      ground:[x0,z0,x0+W*ground.step,z0+H*ground.step]});
  }
  facades.forEach(f=>out.push({...f,near:38,ahead:85}));
  if (out.length>FLAGS*4 || gi.width!==WIDTH || gi.height!==HEIGHT ||
      ground.tiles!==GROUND_BANDS || ground.width!==GROUND_WIDTH)
    throw Error('Invalid lighting grid dimensions');
  out.forEach((e,i)=>{e.index=i;});
  return out;
}

function distance({x,z},e) {
  let box=e.box;
  if (e.ground) {
    const a=.88294759,b=.46947156;
    x-=10.44009164; z+=55.54872128;
    [x,z]=[a*x-b*z,-b*x-a*z];
    box=e.ground;
  }
  return Math.hypot(Math.max(0,box[0]-x,x-box[2]),Math.max(0,box[1]-z,z-box[3]));
}

// The horizontal clip planes are conservative for both pitch and tall trees.
// Reject boxes wholly behind the eye even when their bounding discs overlap.
function visible(camera,e) {
  if (!inView(camera,...e.box,3)) return false;
  const [x0,z0,x1,z1]=e.box, yaw=camera.rotation.y;
  const x=(x0+x1)*.5-camera.position.x,z=(z0+z1)*.5-camera.position.z;
  const dx=(x1-x0)*.5, dz=(z1-z0)*.5;
  const a=-Math.sin(yaw), b=-Math.cos(yaw), t=1/camera.projectionMatrix.elements[0];
  const outside=(u,v)=>x*u+z*v+dx*Math.abs(u)+dz*Math.abs(v)<-3;
  return !(outside(a,b)||outside(a*t-b,b*t+a)||outside(a*t+b,b*t-a));
}

function mobilePool(pages,data) {
  const slots=new Float32Array(BASE), free=[];
  for (let i=MOBILE_LAYERS-1;i>=2;i--) free.push(i);
  for (const e of pages) e.layers=layersFor(e);

  function slot(id) {
    if (id>=BASE) return id-BASE;
    if (slots[id]) return slots[id];
    const n=free.pop();
    if (n==null) throw Error('No free slots for lighting pages');
    slots[id]=n;
    // Ground and hemisphere packets replace their whole layer. Only wall
    // charts need empty pixels, including the unset depth pair at seams.
    if (data && id>=WALL) data.fill(id>=DEPTH?255:0,n*PAGE,(n+1)*PAGE);
    return n;
  }

  function choose(point,camera,distant,evict) {
    const candidates=[];
    for (const e of pages) {
      e.wanted=false;
      const d=distance(point,e);
      if (d>(e.rects?150:distant?745:555)) continue;
      const front=camera && visible(camera,e);
      if (d>e.near && !front && !e.loaded) continue;
      // Keep a complete disk at the feet, then prioritise visible pages.
      // A small retention bias stops ties flickering across tile borders.
      const rank=d<=e.near ? 0 : front && d<=e.ahead ? 1 : front ? 2 : 3;
      candidates.push({e,score:rank*1000+d-(e.loaded?12:0)});
    }
    candidates.sort((a,b)=>a.score-b.score);
    const live=new Set();
    for (const {e} of candidates) {
      let need=0;
      for (const id of e.layers) if (!live.has(id)) need++;
      if (live.size+need>MOBILE_LAYERS-2) continue;
      e.wanted=true;
      for (const id of e.layers) live.add(id);
    }
    // Always evict whole packets. A depth or colour layer is reusable only
    // when every nearby facade referencing it has left the working set.
    for (const e of pages) if (e.loaded && !e.wanted) evict(e);
    for (let id=0;id<BASE;id++) {
      if (!slots[id] || live.has(id)) continue;
      free.push(slots[id]);
      slots[id]=0;
    }
  }
  return {slots,slot,choose};
}

function bank(key,meta,reuse,scratch,copy,local=false) {
  // Fine ground tiles occupy only the tail of the texture. Omitting it
  // leaves all 16 cm, facade and sky fallback addresses unchanged.
  const extra=(features.groundLight && !rough() ? detailLayers : 0)+Number(local);
  // On a computer the BASE+2 layers that allocate() makes.
  const depth=(mobile ? MOBILE_LAYERS : BASE+2)+extra;
  const data=copy ? null : reuse?.image.data ?? (mobile ? new Uint8Array(PAGE*depth) : allocate(extra));
  const tex=reuse ?? new T.DataArrayTexture(data,W+2,H+2,depth);
  tex.minFilter=tex.magFilter=T.LinearFilter;
  const pages=entries(meta);
  const fine=features.groundLight && !rough() ? groundDetail(key,tex,meta.ground.origin,copy,scratch) : null;
  const pool=mobile ? mobilePool(pages,data) : null;
  // A computer has no pool: its layers stay where the bake put them.
  const walls=copy ? wallCache(scratch,(id,pixels)=>copy(tex,pool ? pool.slot(id) : id,pixels)) : null;
  const dirty=copy ? (layer,pixels)=>copy(tex,layer,pixels) : layer=>tex.addLayerUpdate(layer);
  const coverage=new Float32Array(FLAGS*4);
  const fades=new Map();
  let redraw=false,active=0,next=0,preparing=0,retired=false,lastYaw;
  function evict(e) {
    if (e.rects) walls?.evict(e);
    e.loaded=false;
    fades.delete(e.index);
    coverage[e.index]=0;
    redraw=true;
  }
  function retire() {
    // Do not overlap two large texture allocations during a sky change.
    // Outstanding requests for the old sky may still finish after reuse.
    retired=true;
    fine?.retire();
    walls?.clear();
    tex.clearLayerUpdates();
    return tex;
  }

  async function request(e,priority) {
    if (e.loaded || retired) return;
    if (!e.promise) {
      // The base stays in the site: it is what the eye sees if nothing else comes.
      const url=e===base ? file('field',key)+'-base.bin'+revisionTag : far('field',key)+'-'+e.name+'.bin';
      e.promise=unpack(url,priority).then(buffer=>part('light',()=>{
        if (retired || (pool && e!==base && !e.wanted)) return;
        // Walls retain their own compact source, so only transient pages
        // may decode into the shared upload workspace.
        if (walls && e.rects) walls.add(e,decode(buffer));
        else install(data,e,decode(buffer,scratch),dirty,pool?.slot);
        if (!copy) tex.needsUpdate=true;
        e.loaded=true;
        redraw=true;
        if (e.index!=null) {
          if (priority===0) coverage[e.index]=1;
          else fades.set(e.index,performance.now());
        }
      })).finally(()=>{e.promise=null;});
    }
    return e.promise;
  }

  const base={name:'base',page:BASE};
  async function near(point) {
    const camera=Number.isFinite(point.yaw) ? {
      position:point,rotation:{y:point.yaw},projectionMatrix:{elements:[1]},
    } : null;
    pool?.choose(point,camera,false,evict);
    const queue=[];
    for (const e of pages) {
      if (pool && !e.wanted) continue;
      const d=distance(point,e);
      if (d<=e.near || camera && d<=e.ahead && visible(camera,e)) {
        if (!e.loaded) queue.push({d,e});
      }
    }
    queue.sort((a,b)=>a.d-b.d);
    // The flight of the demo film asks for no walker's ring of pages;
    // stream() brings what its camera sees.
    const aloft=flying();
    if (aloft) queue.length=0;
    const worker=async()=>{
      while (queue.length) {
        const {e}=queue.shift();
        try { await request(e,0); } catch(error) {
          // Go on with the base; stream() asks again.
          e.retry=performance.now()+15000;
          console.warn('The base lighting for this area for now',error);
          continue;
        }
        if (!e.loaded) continue;
        fades.delete(e.index);
        coverage[e.index]=1;
      }
    };
    preparing++;
    try {
      await Promise.all([request(base,0),aloft ? null : fine?.near(point),worker(),worker(),pool?null:worker()]);
    } finally {preparing--;}
  }

  function stream(camera,distant) {
    if (retired) return false;
    const now=performance.now();
    for (const [id,time] of fades) {
      coverage[id]=T.MathUtils.smoothstep(now-time,0,310);
      if (coverage[id]>=1) fades.delete(id);
      redraw=true;
    }
    if (pool && (lastYaw==null || Math.abs(camera.rotation.y-lastYaw)>.10)) {
      // During a fast pan the fallback remains available in all directions.
      lastYaw=camera.rotation.y;
      next=now+160;
    }
    if (now>=next && active<(pool?1:2) && !(pool && preparing) && !lightGone()) {
      pool?.choose(camera.position,camera,distant,evict);
      let closest=Infinity, target;
      for (const e of pages) {
        if (pool && !e.wanted) continue;
        if (e.loaded || e.promise || e.retry>now) continue;
        const d=distance(camera.position,e);
        if (d>=closest || d>(e.rects?150:distant?745:555) || !visible(camera,e)) continue;
        closest=d; target=e;
      }
      // Nothing is missing here: the light of what the film shows after the next cut.
      if (!target && !pool) for (const look of looks) for (const e of pages) {
        if (e.loaded || e.promise || e.retry>now) continue;
        const d=distance(look.position,e);
        if (d>=closest || d>(e.rects?150:distant?745:555) || !visible(look,e)) continue;
        closest=d; target=e;
      }
      next=now+(target?100:250);
      if (target) {
        active++;
        request(target,1).catch(error=>{
          target.retry=performance.now()+15000;
          notes.again++;
          console.warn('Continuing to use the base lighting for this area',error);
        }).finally(()=>active--);
      }
    }
    const changed=fine?.stream(camera.position) || redraw;
    redraw=false;
    return changed;
  }

  const [azimuth,elevation]=(key==='dawn' ? DAWN : meta.gi.lights[key]).map(T.MathUtils.degToRad);
  return {key,tex,detailTable:fine?.table,azimuth,elevation,range:key==='night' ? meta.gi.nightRange??1 : 1,near,stream,coverage,slots:pool?.slots,retire};
}

export function fieldStream(uniforms,renderer) {
  const charts=new Map();
  // Without ?fast=0 no array is kept: each layer goes through a small
  // staging texture, as the surface atlas of a phone already does.
  const copy=!fast ? null : lightUpload(renderer,W+2,H+2);
  // Decoding and layer uploads are synchronous. GI and fine ground can
  // share one two-page workspace even across changes of sky.
  const scratch=mobile || copy ? new Uint8Array(2*PAGE) : undefined;
  let current,pending,revision=0;
  // A page number can refer to a different position after a grid change.
  // Keep the metadata and all tile requests on the same cache revision.
  const metadata=json(root+'index.json'+revisionTag).then(meta=>{
    const {gi,ground,axes,step,facades}=meta;
    uniforms.campusGrid.value.set(...gi.origin,1/(gi.step*WIDTH),1/((gi.stepZ??gi.step)*HEIGHT));
    uniforms.pavementGrid.value.set(...ground.origin,1/ground.step,ground.tiles);
    uniforms.chartFrame.value.fromArray(axes.flat());
    uniforms.chartScale.value=1/step;
    facades.forEach((f,i)=>charts.set(f.tag,chartsStart+i));
    return meta;
  });
  return {
    chart(rect) {
      const index=charts.get(rect.toArray().join(','));
      if (index==null) throw Error('Building lighting index mismatch');
      return index;
    },
    async select(key,point=home) {
      const id=++revision;
      const meta=await metadata;
      const field=pending?.key===key ? pending : bank(key,meta,pending?.retire(),scratch,copy,true);
      pending=field;
      await field.near(point);
      if (id===revision) {
        current=field;
        uniforms.campusField.value=field.tex;
        uniforms.fieldCoverage.value=field.coverage;
        uniforms.groundDetailPages.value=field.detailTable;
        if (mobile) uniforms.fieldSlots.value=field.slots;
      }
      return field;
    },
    async update(point) {
      await metadata;
      await (pending??current)?.near(point);
    },
    stream(camera,distant=true) {
      return current?.stream(camera,distant)??false;
    },
  };
}
