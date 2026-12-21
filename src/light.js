import * as T from 'three';
import { SunLight } from 'three/addons/lights/SunLight.js';
import { postProcessing } from './post.js';
import { displayMode, sizeFor } from './display.js';
import { mobile } from './device.js';
import { json, unpack } from './assets.js';
import { twilight } from './night-sky.js';
import { streetLighting } from './street-light.js';
import { solarBank, solarUniforms } from './solar-field.js';
import { loadBakedLamps } from './baked-lamps.js';
import { irradiance } from './irradiance.js';

// Normalize the sky separately from the solar disc. Direct sunlight is
// integrated by the shadowed light, not a second time by the environment.
async function panorama(name, field) {
  if (name==='night') {
    const {elevation,azimuth}=await field;
    return {texture:twilight(),altitude:elevation,angle:0,bearing:azimuth};
  }
  const src = './finishes/' + name;
  const [{ w,h,u,v,median },buffer, {elevation,azimuth}] = await Promise.all([
    json(src+'.json'),unpack(src+'.bin'),field,
  ]);
  const bytes = new Uint8Array(buffer);
  const linear = new Uint16Array(bytes.length);
  const half = T.DataUtils.toHalfFloat;
  const one = half(1);
  // Move the captured solar disc with the baked sun, keeping the horizon
  // and zenith fixed. Interpolate in linear radiance, never in RGBE bytes.
  const ratio = Math.tan(Math.PI*(.5-v))/Math.tan(elevation);
  const gain = Array.from({length:256},(_,e)=>2**(e-128)/(255*median));
  for (let y=0, k=0; y<h; y++) {
    const blend = T.MathUtils.smoothstep(y/h, .495, .57);
    const a = Math.PI*(.5-(y+.5)/h);
    const sy = a<=0 ? y : Math.max(0,(.5-Math.atan(Math.tan(a)*ratio)/Math.PI)*h-.5);
    const t = sy-Math.floor(sy);
    const dusk = name==='gold' ? (1-T.MathUtils.smoothstep(a,.04,.68))*(1-blend) : 0;
    for (let x=0; x<w; x++,k+=4) {
      const i = 4*(Math.floor(sy)*w+x), j = Math.min(i+w*4,bytes.length-4);
      const l = gain[bytes[i+3]]*(1-blend)*(1-t), r = gain[bytes[j+3]]*(1-blend)*t;
      const red=bytes[i]*l+bytes[j]*r, green=bytes[i+1]*l+bytes[j+1]*r, blue=bytes[i+2]*l+bytes[j+2]*r;
      // Compress cloud highlights separately so the solar disc is the
      // primary bloom source. Low-angle light loses more blue in haze.
      const knee=1/(1+Math.max(0,green-.9)*(name==='gold' ? .50:.18));
      linear[k] = half(Math.min(22,red*knee*(1+.34*dusk)+.18*blend));
      linear[k+1] = half(Math.min(22,green*knee*(1-.37*dusk)+.195*blend));
      linear[k+2] = half(Math.min(22,blue*knee*(1-.74*dusk)+.145*blend));
      linear[k+3] = one;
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
        const flux=18*disc+1.5*Math.exp(-d/.012);
        const i=(y*w+x)*4;
        for (let c=0;c<3;c++) {
          const tint=c===0 ? 1 : c===1 ? .43 : .135;
          linear[i+c]=half(T.DataUtils.fromHalfFloat(linear[i+c])+flux*tint);
        }
      }
    }
  }
  const texture = new T.DataTexture(linear,w,h,T.RGBAFormat,T.HalfFloatType);
  texture.flipY = true;
  texture.mapping = T.EquirectangularReflectionMapping;
  texture.minFilter = texture.magFilter = T.LinearFilter;
  texture.colorSpace = T.LinearSRGBColorSpace;
  texture.needsUpdate = true;
  return { texture, altitude:elevation, angle:2*Math.PI*(u-.5), bearing:azimuth };
}

export function makeRenderer(canvas) {
  const renderer = new T.WebGLRenderer({canvas, powerPreference:'high-performance', antialias:false});
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.type = T.PCFShadowMap;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.info.autoReset = false;
  return renderer;
}

export function daylight(scene, camera, renderer) {
  const lamps = streetLighting(scene);
  const solar=solarUniforms();
  const field = irradiance(scene,{...lamps.uniforms,...solar});
  const sun = new SunLight();
  sun.userData.solar=solar;
  let fixed=null, lampMap=null;
  sun.castShadow = true;
  sun.shadow.normalBias = .034;
  sun.shadow.bias = -.000048;
  sun.shadow.radius = 2.6;
  const fill = new T.HemisphereLight(0xb1d7ff,0xf4cda2,.42);
  scene.add(sun, fill);
  scene.fog = new T.Fog(0xc6dae3,48,745);
  const skies = {};
  let skyTarget;
  const lastPos = new T.Vector3(), lastRotation = new T.Quaternion();
  let high=false, aa='auto', scale='auto', display;
  const gl=renderer.getContext();
  const limit=Math.min(renderer.capabilities.maxTextureSize,gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),
    ...gl.getParameter(gl.MAX_VIEWPORT_DIMS));
  const floating = renderer.extensions.has('EXT_color_buffer_float');
  const post=postProcessing(renderer,scene,camera,sun,floating);
  const probe = new T.WebGLCubeRenderTarget(mobile ? 128 : 256, {
    type:floating ? T.HalfFloatType : T.UnsignedByteType, generateMipmaps:true, minFilter:T.LinearMipmapLinearFilter,
  });
  const cube = new T.CubeCamera(1,275,probe);
  const reflection = {map:{value:null},ready:{value:0},evening:{value:0},night:lamps.uniforms.afterDark};
  let refreshProbe = true, face = 0;
  if (mobile) {
    cube.coordinateSystem = renderer.coordinateSystem;
    cube.updateCoordinateSystem();
  }
  // Keep the same capture point for all six faces. On iOS render one face
  // per spare frame and generate mipmaps only after finishing the cube.
  function captureProbe() {
    const previous = reflection.map.value;
    reflection.map.value = null;
    reflection.ready.value = 0;
    if (!face) {
      cube.position.copy(camera.position);
      refreshProbe = false;
    }
    if (mobile) {
      if (!face) cube.updateMatrixWorld();
      const prior = renderer.getRenderTarget();
      const side = renderer.getActiveCubeFace(), level = renderer.getActiveMipmapLevel();
      try {
        probe.texture.mipmapsAutoUpdate = face === 5;
        renderer.setRenderTarget(probe,face);
        renderer.render(scene,cube.children[face]);
        face = (face + 1) % 6;
      } finally {
        probe.texture.mipmapsAutoUpdate = true;
        renderer.setRenderTarget(prior,side,level);
      }
    } else cube.update(renderer,scene);
    reflection.map.value = face ? previous : probe.texture;
    reflection.ready.value = reflection.map.value ? 1 : 0;
  }
  function invalidate(probeToo = false, resetHistory = probeToo) {
    renderer.shadowMap.needsUpdate = !fixed;
    if (probeToo) refreshProbe = true;
    if (resetHistory) post.reset();
  }
  async function mode(key,point,full) {
    if (full && fixed?.key===key) return;
    // Stage the replacement before changing active uniforms. Failed
    // downloads leave the current camera and illumination untouched.
    let bank=null, map=null;
    if (full) {
      const jobs=await Promise.allSettled([
        solarBank(key,point),key==='sun' ? null : loadBakedLamps(key)
      ]);
      bank=jobs[0].value;
      map=jobs[1].value;
      const failed=jobs.find(r=>r.status==='rejected');
      if (failed) {
        bank?.dispose();
        map?.dispose();
        throw failed.reason;
      }
    }
    try { await lamps.select(key==='night',map); }
    catch (error) { bank?.dispose(); map?.dispose(); throw error; }
    const changed=Boolean(fixed)!==Boolean(full);
    fixed?.dispose();
    lampMap?.dispose();
    fixed=bank;
    lampMap=map;
    if (fixed) {
      for(const [name,value] of Object.entries(fixed.uniforms)) solar[name].value=value;
    } else solar.solarField.value=null;
    if (changed) {
      sun.castShadow=renderer.shadowMap.enabled=!full;
      if(full && sun.shadow.map) {
        sun.shadow.map.dispose();
        sun.shadow.map=null;
      }
      scene.traverse(({material})=>{
        if (Array.isArray(material)) material.forEach(m=>{m.needsUpdate=true;});
        else if (material) material.needsUpdate=true;
      });
    }
    invalidate(true);
  }
  // The high preset also meters scene luminance. Match its dark adaptation
  // on the direct rendering path without lifting the whole daylight curve.
  const nightExposure=()=>high && floating ? 1.72 : 2.34;
  function resize() {
    if (!innerWidth || !innerHeight) return;
    const {width,height,limited}=sizeFor(high,scale,limit);
    camera.aspect = innerWidth / innerHeight;
    // Avoid a 130-degree horizontal lens stretching both edges of an ultrawide.
    camera.fov = camera.aspect < .9 ? 72 : T.MathUtils.clamp(
      T.MathUtils.radToDeg(2*Math.atan(1.58/camera.aspect)),48,62);
    camera.updateProjectionMatrix();
    if (renderer.domElement.width!==width || renderer.domElement.height!==height)
      renderer.setDrawingBufferSize(width,height,1);
    display={aa:displayMode(aa,high,floating),width:gl.drawingBufferWidth,height:gl.drawingBufferHeight,
      limited:limited||gl.drawingBufferWidth<width||gl.drawingBufferHeight<height};
    post.configure(high,display.aa,display.width,display.height);
    invalidate();
  }
  return {
    reflection, resize, invalidate, bind:field.bind, attach:field.attach,
    bake(enabled) {
      field.enabled(enabled);
      invalidate(true);
    },
    mode,
    async prepare(point,distant) {
      await Promise.all([field.update(point,distant),fixed?.prepare(point)]);
    },
    stream(camera,distant) {
      const updated=fixed?.changed();
      return field.stream(camera,distant) || updated;
    },
    async setSky(key,point,distant,full=false) {
      const gold=key==='gold',night=key==='night';
      const gi = field.select(key,point,distant);
      const sky = mobile ? panorama(key,gi) : skies[key] ??= panorama(key,gi);
      const [{texture,angle,altitude,bearing},lighting] = await Promise.all([sky,gi,mode(key,point,full)]);
      sun.position.set(Math.cos(bearing)*Math.cos(altitude),Math.sin(altitude),Math.sin(bearing)*Math.cos(altitude));
      // Match the linear RGB and intensity used for each indirect bake.
      // At night the directional term approximates the brighter western sky.
      sun.userData.night=night;
      if (night) sun.color.setRGB(.38,.60,1);
      else if (gold) sun.color.setRGB(1,.361,.104);
      else sun.color.set(0xffe3ba);
      sun.intensity = night ? .145 : gold ? 7.6 : 6.6;
      field.setSun(sun,lighting.range);
      reflection.evening.value = night ? 1 : gold ? .53 : 0;
      fill.color.set(night ? 0xa2c5ff : 0xb1d7ff);
      fill.groundColor.set(night ? 0x8d8176 : 0xf4cda2);
      fill.intensity = night ? .09 : gold ? .425 : .42;
      scene.fog.color.set(night ? 0x243651 : gold ? 0xeabda1 : 0xb8d1dd);
      // PMREM mip zero is the sharp HDR sky in r187. Sharing it avoids a
      // second 1024² cubemap, and the source panorama can be released.
      if (mobile) {
        skyTarget?.dispose();
        const generator = new T.PMREMGenerator(renderer);
        try { skyTarget = generator.fromEquirectangular(texture); }
        finally { generator.dispose(); texture.dispose(); }
        face = 0;
        reflection.map.value = null;
        reflection.ready.value = 0;
      }
      scene.environment = scene.background = skyTarget?.texture ?? texture;
      scene.backgroundIntensity = night ? .048 : gold ? .59 : .69;
      scene.environmentIntensity = night ? .057 : gold ? .16 : .265;
      scene.environmentRotation.y = scene.backgroundRotation.y = angle - bearing;
      renderer.toneMappingExposure = night ? nightExposure() : gold ? 1.08 : 1.04;
      invalidate(true);
    },
    display:()=>display,
    graphics(mode,resolution) {
      aa=mode;
      scale=resolution;
      resize();
    },
    quality(value,distant,mode=aa,resolution=scale) {
      aa=mode;
      scale=resolution;
      high = value;
      if (sun.userData.night) renderer.toneMappingExposure=nightExposure();
      scene.fog.near = distant ? 48 : 39;
      scene.fog.far = distant ? 745 : 555;
      sun.shadow.camera.far = distant ? 240 : 175;
      const type = high && floating ? T.BasicShadowMap : T.PCFShadowMap;
      // Both cascades share one horizontal color/depth atlas. Reuse it
      // across resizes and range changes when the format and size match.
      const budget = mobile ? (high ? 1536 : 1024) : high ? (distant ? 5120 : 4096) : 2048;
      const size = Math.min(Math.floor(limit/2),budget);
      if (sun.shadow.map && (renderer.shadowMap.type!==type || sun.shadow.mapSize.x!==size)) {
        // WebGLRenderTarget owns the depth texture as well in r187.
        sun.shadow.map.dispose();
        sun.shadow.map = null;
      }
      if (renderer.shadowMap.type!==type) {
        // Switching between comparison and regular depth samplers also
        // changes the shader defines for materials already in the scene.
        scene.traverse(({material})=>{
          if (Array.isArray(material)) material.forEach(m=>{m.needsUpdate=true;});
          else if (material) material.needsUpdate=true;
        });
      }
      renderer.shadowMap.type = type;
      sun.shadow.mapSize.set(size,size);
      if (mobile && !high) {
        face = 0;
        reflection.map.value = null;
        reflection.ready.value = 0;
        probe.dispose();
      }
      resize();
      invalidate(true);
    },
    draw() {
      if (lastPos.distanceToSquared(camera.position)>.81 || lastRotation.angleTo(camera.quaternion)>.07) invalidate();
      const updatingShadows = renderer.shadowMap.needsUpdate;
      if (updatingShadows) {
        lastPos.copy(camera.position);
        lastRotation.copy(camera.quaternion);
      }
      renderer.info.reset();
      post.draw();
      // Capture local buildings and trees in windows. Never sample the
      // target being written, or change the walking camera's shadow atlas.
      if (!high) reflection.ready.value = 0;
      else if (!(mobile && updatingShadows) &&
        (face || refreshProbe || cube.position.distanceToSquared(camera.position)>22*22)) captureProbe();
    },
  };
}
