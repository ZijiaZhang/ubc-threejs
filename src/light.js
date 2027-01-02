import * as T from 'three';
import { fast } from './fast.js';
import { onceUploaded } from './gpu-release.js';
import { mobile } from './device.js';
import { json, unpack } from './assets.js';
import { twilight } from './night-sky.js';
import { eveningClouds } from './evening-clouds.js';

// Normalize the sky separately from the solar disc. Direct sunlight is
// integrated by the shadowed light, not a second time by the environment.
export async function panorama(name, field) {
  if (name==='night') {
    const {elevation,azimuth}=await field;
    return {texture:twilight(mobile ? 1024 : undefined),altitude:elevation,angle:0,bearing:azimuth};
  }
  // The morning takes the sky of the day, its sun lower and its horizon warm on that side.
  const dawn = name==='dawn', src = './finishes/' + (dawn ? 'sun' : name);
  const [{ w,h,u,v,median },buffer, {elevation,azimuth}] = await Promise.all([
    json(src+'.json'),unpack(src+'.bin'),field,
  ]);
  const bytes = new Uint8Array(buffer);
  // Integrate adjacent samples in linear light on iOS. A single row of
  // sums avoids allocating the full 2048×1024 half-float panorama.
  const stride = mobile ? 2 : 1, width = w/stride, height = h/stride;
  const row = mobile ? new Float32Array(width*3) : null;
  const linear = new Uint16Array(width*height*4);
  const half = T.DataUtils.toHalfFloat;
  const one = half(1);
  // Move the captured solar disc with the baked sun, keeping the horizon
  // and zenith fixed. Interpolate in linear radiance, never in RGBE bytes.
  const ratio = Math.tan(Math.PI*(.5-v))/Math.tan(elevation);
  const gain = Array.from({length:256},(_,e)=>2**(e-128)/(255*median));
  const clouds = name==='gold' && eveningClouds({w,h,bearing:u,sun:elevation,coarse:mobile});
  for (let y=0, k=0; y<h; y++) {
    const blend = T.MathUtils.smoothstep(y/h, .495, .57);
    const a = Math.PI*(.5-(y+.5)/h);
    const sy = a<=0 ? y : Math.max(0,(.5-Math.atan(Math.tan(a)*ratio)/Math.PI)*h-.5);
    const t = sy-Math.floor(sy);
    const dusk = name==='gold' ? (1-T.MathUtils.smoothstep(a,.04,.68))*(1-blend) : 0;
    const early = dawn ? (1-T.MathUtils.smoothstep(a,.0,.95))*(1-blend) : 0;
    for (let x=0; x<w; x++,k+=4) {
      const i = 4*(Math.floor(sy)*w+x), j = Math.min(i+w*4,bytes.length-4);
      const l = gain[bytes[i+3]]*(1-blend)*(1-t), r = gain[bytes[j+3]]*(1-blend)*t;
      const red=bytes[i]*l+bytes[j]*r, green=bytes[i+1]*l+bytes[j+1]*r, blue=bytes[i+2]*l+bytes[j+2]*r;
      // Compress cloud highlights separately so the solar disc is the
      // primary bloom source. Low-angle light loses more blue in haze.
      const knee=1/(1+Math.max(0,green-.9)*(name==='gold' ? .50:.18));
      let R=Math.min(22,red*knee*(1+.34*dusk)+.18*blend);
      let G=Math.min(22,green*knee*(1-.37*dusk)+.195*blend);
      let B=Math.min(22,blue*knee*(1-.74*dusk)+.145*blend);
      if (dawn) {
        // The blue is thinner than at noon, the clouds have the low sun on them, and the haze over the ground is warm towards it.
        const side=.5+.5*Math.cos(2*Math.PI*((x+.5)/w-u)), warm=early*(.35+.65*side*side), grey=.3*R+.55*G+.15*B;
        const white=T.MathUtils.smoothstep(R/Math.max(B,1e-4),.55,.95)*(1-blend), lit=Math.min(1,warm+white*(.30+.30*side)), pale=.20*(1-blend);
        R=(R+(grey-R)*pale)*(1+.30*lit);
        G=(G+(grey-G)*pale)*(1-.035*lit);
        B=(B+(grey-B)*pale)*(1-.46*lit);
      }
      if (clouds && a>.02) {
        const cloud=clouds(x,y);
        R=R*cloud.clear+cloud.red;
        G=G*cloud.clear+cloud.green;
        B=B*cloud.clear+cloud.blue;
      }
      if (row) {
        const p=(x>>1)*3;
        row[p]+=R;
        row[p+1]+=G;
        row[p+2]+=B;
      } else {
        linear[k] = half(R);
        linear[k+1] = half(G);
        linear[k+2] = half(B);
        linear[k+3] = one;
      }
    }
    if (row && (y&1)) {
      for (let p=0, i=(y>>1)*width*4; p<row.length; p+=3,i+=4) {
        linear[i] = half(row[p]*.25);
        linear[i+1] = half(row[p+1]*.25);
        linear[i+2] = half(row[p+2]*.25);
        linear[i+3] = one;
      }
      row.fill(0);
    }
  }
  // Tone compression of the cloud layer can move its brightest pixel off
  // the light axis. Integrate the .53° Blender sun over the HDR texels at
  // the actual bearing and elevation, before conversion to a cubemap.
  if (name==='gold') {
    const cx=w*u-.5, cy=h*(.5-elevation/Math.PI)-.5;
    const dx=2*Math.PI/w*Math.cos(elevation), dy=Math.PI/h;
    const radius=T.MathUtils.degToRad(.265);
    for (let y=Math.floor(cy)-24; y<=cy+24; y++) {
      for (let x=Math.floor(cx)-24; x<=cx+24; x++) {
        const d=Math.hypot((x-cx)*dx,(y-cy)*dy);
        const disc=1-T.MathUtils.smoothstep(d,radius-.55*dy,radius+.55*dy);
        // Keep the full set of subpixel samples across the small solar disc.
        const flux=(18*disc+1.5*Math.exp(-d/.012))/(stride*stride);
        const i=(Math.floor(y/stride)*width+Math.floor(x/stride))*4;
        for (let c=0;c<3;c++) {
          const tint=c===0 ? 1 : c===1 ? .43 : .135;
          linear[i+c]=half(T.DataUtils.fromHalfFloat(linear[i+c])+flux*tint);
        }
      }
    }
  }
  const texture = new T.DataTexture(linear,width,height,T.RGBAFormat,T.HalfFloatType);
  texture.flipY = true;
  texture.mapping = T.EquirectangularReflectionMapping;
  texture.minFilter = texture.magFilter = T.LinearFilter;
  texture.colorSpace = T.LinearSRGBColorSpace;
  // With ?fast=1 the sky is kept on the graphics card alone.
  if (fast) onceUploaded(texture);
  texture.needsUpdate = true;
  return { texture, altitude:elevation, angle:2*Math.PI*(u-.5), bearing:azimuth };
}

// On a phone the sun has casters of its own in a room, see rooms.js. They stand
// on the layer of the sun alone, and a mirrored floor must not show them.
export function floorPass(pass) {
  const {draw}=pass;
  if (mobile) pass.draw=(scene,mirror,shape)=>{
    const casters=[];
    for (const {children} of scene.children) for (const mesh of children) {
      if (mesh.isMesh && mesh.visible && !mesh.layers.isEnabled(0) && mesh.layers.test(mirror.layers)) casters.push(mesh);
    }
    for (const mesh of casters) mesh.visible=false;
    try {draw(scene,mirror,shape);} finally {for (const mesh of casters) mesh.visible=true;}
  };
  return pass;
}
