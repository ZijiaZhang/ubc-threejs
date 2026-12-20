import * as T from 'three';
import { json,unpack,inView } from './assets.js';
import { W,H,WIDTH,HEIGHT,COLS,CELLS,GROUND,BASE,LAYERS,allocate,install,decode } from './field-pages.js';

const root='./finishes/field/';
const home={x:-87.5,z:-70,yaw:-2.6529};
export const FLAGS=26; // 16 hemisphere pairs + 64 ground tiles + 24 facades

function entries({gi,ground,facades}) {
  const out=[];
  for (let i=0;i<CELLS;i++) {
    const dx=gi.step*W,dz=gi.step*H;
    const x=gi.origin[0]+i%COLS*dx,z=gi.origin[1]+Math.floor(i/COLS)*dz;
    out.push({name:'g'+i,page:i,box:[x,z,x+dx,z+dz],near:68,ahead:182});
  }
  // Transform the four page corners back from Main Mall's rotated grid.
  // The two seam rows in every band are real samples in the original bake.
  const a=.88294759,b=.46947156;
  for (let i=0;i<CELLS*ground.tiles;i++) {
    const x0=ground.origin[0]-79.63+i%COLS*W*ground.step;
    const z0=ground.origin[1]+(Math.floor(i/COLS)*H-1-2*Math.floor(i/CELLS))*ground.step;
    const x=x0+W*ground.step/2,z=z0+H*ground.step/2;
    const cx=10.44009164+a*x-b*z,cz=-55.54872128-b*x-a*z;
    const dx=(a*W+b*H)*ground.step/2,dz=(b*W+a*H)*ground.step/2;
    out.push({name:'p'+i,page:GROUND+i,box:[cx-dx,cz-dz,cx+dx,cz+dz],near:43,ahead:95,
      ground:[x0,z0,x0+W*ground.step,z0+H*ground.step]});
  }
  facades.forEach(f=>out.push({...f,near:38,ahead:85}));
  if (out.length>FLAGS*4 || gi.width!==WIDTH || gi.height!==HEIGHT || ground.tiles!==4)
    throw Error('光照分区尺寸错误');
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

function bank(key,meta) {
  const data=allocate(), tex=new T.DataArrayTexture(data,W+2,H+2,LAYERS);
  tex.minFilter=tex.magFilter=T.LinearFilter;
  tex.needsUpdate=true;
  const pages=entries(meta);
  const coverage=new Float32Array(FLAGS*4);
  const fades=new Map();
  let redraw=false,active=0,next=0;

  async function request(e,priority) {
    if (e.loaded) return;
    if (!e.promise) {
      const url=root+key+'-'+e.name+'.bin';
      e.promise=unpack(url,priority).then(buffer=>{
        install(data,e,decode(buffer),i=>tex.addLayerUpdate(i));
        tex.needsUpdate=true;
        e.loaded=true;
        redraw=true;
        if (e.index!=null) {
          if (priority===0) coverage[e.index]=1;
          else fades.set(e.index,performance.now());
        }
      }).finally(()=>{e.promise=null;});
    }
    return e.promise;
  }

  const base={name:'base',page:BASE};
  async function near(point) {
    const camera=Number.isFinite(point.yaw) ? {
      position:point,rotation:{y:point.yaw},projectionMatrix:{elements:[1]},
    } : null;
    const queue=[];
    for (const e of pages) {
      const d=distance(point,e);
      if (d<=e.near || camera && d<=e.ahead && visible(camera,e)) {
        if (!e.loaded) queue.push({d,e});
      }
    }
    queue.sort((a,b)=>a.d-b.d);
    const worker=async()=>{
      while (queue.length) {
        const {e}=queue.shift();
        await request(e,0);
        fades.delete(e.index);
        coverage[e.index]=1;
      }
    };
    await Promise.all([request(base,0),worker(),worker(),worker()]);
  }

  function stream(camera,distant) {
    const now=performance.now();
    for (const [id,time] of fades) {
      coverage[id]=T.MathUtils.smoothstep(now-time,0,310);
      if (coverage[id]>=1) fades.delete(id);
      redraw=true;
    }
    if (now>=next && active<2) {
      let closest=Infinity, target;
      for (const e of pages) {
        if (e.loaded || e.promise || e.retry>now) continue;
        const d=distance(camera.position,e);
        if (d>=closest || d>(e.rects?150:distant?745:555) || !visible(camera,e)) continue;
        closest=d; target=e;
      }
      next=now+(target?100:250);
      if (target) {
        active++;
        request(target,1).catch(error=>{
          target.retry=performance.now()+15000;
          console.warn('保留区域基础光照',error);
        }).finally(()=>active--);
      }
    }
    const changed=redraw;
    redraw=false;
    return changed;
  }

  const [azimuth,elevation]=meta.gi.lights[key].map(T.MathUtils.degToRad);
  return {tex,azimuth,elevation,near,stream,coverage};
}

export function fieldStream(uniforms) {
  const cache={},charts=new Map();
  let current,pending,revision=0;
  const metadata=json(root+'index.json').then(meta=>{
    const {gi,ground,axes,step,facades}=meta;
    uniforms.campusGrid.value.set(...gi.origin,1/(gi.step*WIDTH),1/(gi.step*HEIGHT));
    uniforms.pavementGrid.value.set(...ground.origin,1/ground.step,ground.tiles);
    uniforms.chartFrame.value.fromArray(axes.flat());
    uniforms.chartScale.value=1/step;
    facades.forEach((f,i)=>charts.set(f.tag,80+i));
    return meta;
  });
  return {
    chart(rect) {
      const index=charts.get(rect.toArray().join(','));
      if (index==null) throw Error('建筑光照索引不匹配');
      return index;
    },
    async select(key,point=home) {
      const id=++revision;
      const meta=await metadata;
      const field=cache[key]??=bank(key,meta);
      pending=field;
      await field.near(point);
      if (id===revision) {
        current=field;
        uniforms.campusField.value=field.tex;
        uniforms.fieldCoverage.value=field.coverage;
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
