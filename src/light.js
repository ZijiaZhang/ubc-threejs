import * as T from 'three';
import { SunLight } from 'three/addons/lights/SunLight.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { Atmosphere } from './atmosphere.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { N8AOPass } from 'n8ao';
import { json, unpack } from './assets.js';
import { irradiance } from './irradiance.js';

// Normalize the sky separately from the solar disc. Direct sunlight is
// integrated by the shadowed light, not a second time by the environment.
async function panorama(name, field) {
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
      linear[k] = half(Math.min(22,red*knee*(1+.17*dusk)+.18*blend));
      linear[k+1] = half(Math.min(22,green*knee*(1-.16*dusk)+.195*blend));
      linear[k+2] = half(Math.min(22,blue*knee*(1-.52*dusk)+.145*blend));
      linear[k+3] = one;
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
  const field = irradiance(scene);
  const sun = new SunLight();
  sun.castShadow = true;
  sun.shadow.normalBias = .034;
  sun.shadow.bias = -.000048;
  sun.shadow.radius = 2.6;
  const fill = new T.HemisphereLight(0xb1d7ff,0xf4cda2,.42);
  scene.add(sun, fill);
  scene.fog = new T.Fog(0xc6dae3,48,745);
  const skies = {};
  const lastPos = new T.Vector3(), lastRotation = new T.Quaternion();
  let high = false, composer, atmosphere;
  const floating = renderer.extensions.has('EXT_color_buffer_float');
  const probe = new T.WebGLCubeRenderTarget(256, {
    type:floating ? T.HalfFloatType : T.UnsignedByteType, generateMipmaps:true, minFilter:T.LinearMipmapLinearFilter,
  });
  const cube = new T.CubeCamera(1,275,probe);
  const reflection = {map:{value:null},ready:{value:0}};
  let refreshProbe = true;
  function invalidate(probeToo = false) {
    renderer.shadowMap.needsUpdate = true;
    if (probeToo) {
      refreshProbe = true;
      atmosphere?.reset();
    }
  }
  function resize() {
    const area = innerWidth*innerHeight;
    // Oversample smaller viewports, preserving native pixels at 4K and 32:9.
    const native = high ? Math.min(2.5,Math.max(devicePixelRatio,area>5000000 ? 1 : 1.25)) : 1;
    const scale = Math.min(native,Math.sqrt((high ? 8294400 : 2457600)/area),
      renderer.capabilities.maxTextureSize/Math.max(innerWidth,innerHeight));
    camera.aspect = innerWidth / innerHeight;
    // Avoid a 130-degree horizontal lens stretching both edges of an ultrawide.
    camera.fov = camera.aspect < .9 ? 72 : T.MathUtils.clamp(
      T.MathUtils.radToDeg(2*Math.atan(1.58/camera.aspect)),48,62);
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(scale);
    renderer.setSize(innerWidth,innerHeight,false);
    composer?.setPixelRatio(scale);
    composer?.setSize(innerWidth,innerHeight);
    invalidate();
  }
  return {
    reflection, resize, invalidate, bind:field.bind,
    bake(enabled) {
      field.enabled(enabled);
      invalidate(true);
    },
    prepare:field.update,
    stream:field.stream,
    async setSky(gold,point,distant) {
      const key = gold ? 'gold' : 'sun';
      const gi = field.select(key,point,distant);
      const {texture,angle,altitude,bearing} = await (skies[key] ??= panorama(key,gi));
      await gi;
      sun.position.set(Math.cos(bearing)*Math.cos(altitude),Math.sin(altitude),Math.sin(bearing)*Math.cos(altitude));
      sun.color.set(gold ? 0xffb26a : 0xffe3ba);
      sun.intensity = gold ? 7.6 : 6.6;
      field.setSun(sun);
      fill.intensity = gold ? .46 : .42;
      scene.fog.color.set(gold ? 0xe2c9b3 : 0xb8d1dd);
      scene.environment = scene.background = texture;
      scene.backgroundIntensity = gold ? .66 : .69;
      scene.environmentIntensity = gold ? .17 : .265;
      scene.environmentRotation.y = scene.backgroundRotation.y = angle - bearing;
      renderer.toneMappingExposure = gold ? 1.12 : 1.04;
      invalidate(true);
    },
    quality(value,distant) {
      high = value;
      scene.fog.near = distant ? 48 : 39;
      scene.fog.far = distant ? 745 : 555;
      sun.shadow.camera.far = distant ? 240 : 175;
      renderer.shadowMap.type = high && floating ? T.BasicShadowMap : T.PCFShadowMap;
      if (sun.shadow.map) {
        sun.shadow.map.dispose();
        sun.shadow.map = null;
        scene.traverse(o=>{if(o.material) o.material.needsUpdate=true;});
      }
      const size = Math.min(renderer.capabilities.maxTextureSize/2, high ? (distant ? 5120 : 4096) : 2048);
      sun.shadow.mapSize.set(size,size);
      if (value && floating && !composer) {
        composer = new EffectComposer(renderer);
        const ao = new N8AOPass(scene,camera,innerWidth,innerHeight);
        ao.setQualityMode('Medium');
        Object.assign(ao.configuration, { gammaCorrection:false, halfRes:true, aoRadius:2.2,
          distanceFalloff:1, intensity:2.2, aoSamples:12, denoiseSamples:8 });
        composer.addPass(ao);
        const output = new OutputPass();
        atmosphere = new Atmosphere(camera,sun,ao,output);
        composer.addPass(atmosphere);
        composer.addPass(new UnrealBloomPass(new T.Vector2(innerWidth,innerHeight),.079,.60,1.44));
        composer.addPass(output);
      }
      resize();
      invalidate(true);
    },
    draw() {
      if (lastPos.distanceToSquared(camera.position)>.81 || lastRotation.angleTo(camera.quaternion)>.07) invalidate();
      if (renderer.shadowMap.needsUpdate) {
        lastPos.copy(camera.position);
        lastRotation.copy(camera.quaternion);
      }
      renderer.info.reset();
      if (high && composer) {
        atmosphere.start();
        composer.render();
        camera.updateProjectionMatrix();
      } else renderer.render(scene,camera);
      // Capture local buildings and trees in windows. Never sample the
      // target being written, or change the walking camera's shadow atlas.
      if (high && (refreshProbe || cube.position.distanceToSquared(camera.position)>22*22)) {
        reflection.map.value = null;
        reflection.ready.value = 0;
        cube.position.copy(camera.position);
        cube.update(renderer,scene);
        reflection.map.value = probe.texture;
        reflection.ready.value = 1;
        refreshProbe = false;
      } else if (!high) reflection.ready.value = 0;
    },
  };
}
