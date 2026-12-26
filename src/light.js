import * as T from 'three';
import { fast } from './fast.js';
import { onceUploaded } from './gpu-release.js';
import { SunLight } from 'three/addons/lights/SunLight.js';
import { postProcessing } from './post.js';
import { displayMode, shadowSize, sizeFor } from './display.js';
import { mobile } from './device.js';
import { features, bakedReflections } from './features.js';
import { json, unpack } from './assets.js';
import { adaptEyes, eyes, eyeShader, frame, opening, SHORT } from './eyes.js';
import { frameMeter } from './frame-meter.js';
import { twilight } from './night-sky.js';
import { airChunks, breathe, carry } from './air.js';
import { eveningClouds } from './evening-clouds.js';
import { streetLighting } from './street-light.js';
import { reflectionBank } from './reflections.js';
import { mirrorPass } from './room-mirror.js';
import { irradiance } from './irradiance.js';
import { holdCapture, captured } from './capture-budget.js';
import { triangleBudget } from './triangle-budget.js';
import { wallReflections } from './wall-reflections.js';

// Without the meter the eye opens inside the display curve, which every material
// has. Three gives that one uniform, so it carries six numbers here: exposure and
// gain, then the two of `open` in hundredths with nine tenths of another number
// behind the point: how far the eye is used to the dark, and the blue it adds.
// The last one is zero where the meter has opened the eye before.
const curve=T.ShaderChunk.tonemapping_pars_fragment;
T.ShaderChunk.tonemapping_pars_fragment=curve.replaceAll('toneMappingExposure','toneMappingExposure.x')
  .replace('uniform float toneMappingExposure.x;','uniform vec4 toneMappingExposure;\n'+eyeShader+`
    vec3 openRoom(vec3 color) {
      vec4 t=toneMappingExposure;
      return t.w>0. ? openEye(color,t.y,coolWhite(fract(t.w)/.9),fract(t.z)/.9,.01*floor(t.wz)) : color;
    }
  `)
  .replace('color *= toneMappingExposure.x / 0.6;','color = openRoom(color) * toneMappingExposure.x / 0.6;');
Object.assign(T.ShaderChunk,airChunks);

// Normalize the sky separately from the solar disc. Direct sunlight is
// integrated by the shadowed light, not a second time by the environment.
export async function panorama(name, field) {
  if (name==='night') {
    const {elevation,azimuth}=await field;
    return {texture:twilight(mobile ? 1024 : undefined),altitude:elevation,angle:0,bearing:azimuth};
  }
  const src = './finishes/' + name;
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

export function makeRenderer(canvas) {
  const renderer = new T.WebGLRenderer({canvas, powerPreference:'high-performance', antialias:false});
  renderer.shadowMap.enabled = features.shadows;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.type = T.PCFShadowMap;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.info.autoReset = false;
  return renderer;
}

export function daylight(scene, camera, renderer) {
  const lamps = streetLighting(scene);
  const field = irradiance(scene,lamps.uniforms,renderer);
  const sun = new SunLight();
  sun.castShadow = features.shadows;
  sun.shadow.normalBias = .034;
  sun.shadow.bias = -.000048;
  sun.shadow.radius = 2.6;
  const fill = new T.HemisphereLight(0xb1d7ff,0xf4cda2,.42);
  if (mobile) {
    // Include oak shadow proxies as well as normal layer-0 casters.
    sun.shadow.camera.layers.enable(1);
    // Water and glass capture only the architecture, terrain and tree cards.
    sun.layers.enable(2);
    fill.layers.enable(2);
  }
  scene.add(sun, fill);
  scene.fog = new T.Fog(0xc6dae3,48,745);
  carry(scene.fog);
  const skies = {};
  let skyTarget;
  const lastPos = new T.Vector3(), lastRotation = new T.Quaternion();
  let high=false, aa='auto', scale='auto', pixels='auto', display, range=175, indoor=false, whale=false;
  const gl=renderer.getContext();
  const limit=Math.min(renderer.capabilities.maxTextureSize,gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),
    ...gl.getParameter(gl.MAX_VIEWPORT_DIMS));
  const floating = renderer.extensions.has('EXT_color_buffer_float');
  const post=postProcessing(renderer,scene,camera,sun,floating);
  const budget=mobile && triangleBudget(renderer,scene,camera);
  const probes=reflectionBank(renderer,scene,camera,floating);
  const walls=bakedReflections && features.glass ? wallReflections(renderer,camera) : null;
  const liveView=mobile && !bakedReflections ? new T.Quaternion() : null;
  let resumeCapture=0;
  const meter=frameMeter(renderer);
  const reflection = {uniforms:probes.uniforms,evening:{value:0},night:lamps.uniforms.afterDark,walls,
    floor:!bakedReflections && floating ? floorPass(mirrorPass(renderer)) : null};
  function invalidate(probeToo = false, resetHistory = probeToo) {
    renderer.shadowMap.needsUpdate = features.shadows;
    if (probeToo) probes.request();
    if (resetHistory) {
      post.reset();
      meter.reset();
    }
  }
  const rich=()=>high && floating && !mobile && features.post;
  const metering=()=>high && floating && (mobile || features.post) && features.exposure;
  function reach() {
    const near=mobile && indoor;
    sun.shadow.camera.far = near ? SHORT : range;
    // The coarse texels of a phone's map striped sunlit ground. The filter is
    // wider than in gpu-renderer.js, so offset receivers by two texels.
    sun.shadow.normalBias = mobile || sun.shadow.mapSize.x<2048 ? 185/sun.shadow.mapSize.x*(near ? SHORT/175 : 1) : .034;
  }
  function expose() {
    const base=sun.userData.night ? 1.72 : sun.userData.gold ? 1.08 : 1.04;
    const {gain,cool,awake}=eyes, {x:all,y:sky}=opening.value, both=(a,b)=>metering() ? 0 : Math.round(100*a)+.9*b;
    // A number to everyone but the uniform above
    renderer.toneMappingExposure=Object.assign(new Number(base),{x:base,y:gain,z:both(sky,awake),w:both(all,cool)});
  }
  function configurePost() {
    expose();
    const effects=post.configure(high,display.aa,display.width,display.height);
    display.effects=mobile ? effects : {exposure:metering()};
    display.effectsSupported=floating;
  }
  function resize() {
    if (!innerWidth || !innerHeight) return;
    const {width,height,limited}=sizeFor(high,scale,pixels,limit);
    camera.aspect = innerWidth / innerHeight;
    // Avoid a 130-degree horizontal lens stretching both edges of an ultrawide.
    camera.fov = camera.aspect < .9 ? 72 : T.MathUtils.clamp(
      T.MathUtils.radToDeg(2*Math.atan(1.58/camera.aspect)),48,62);
    camera.updateProjectionMatrix();
    if (renderer.domElement.width!==width || renderer.domElement.height!==height)
      renderer.setDrawingBufferSize(width,height,1);
    display={aa:displayMode(aa,high,floating),shadow:sun.shadow.mapSize.x,width:gl.drawingBufferWidth,height:gl.drawingBufferHeight,
      limited:limited||gl.drawingBufferWidth<width||gl.drawingBufferHeight<height};
    configurePost();
    invalidate();
  }
  return {
    reflection, resize, invalidate, configurePost, bind:field.bind, attach:field.attach, toScreen:post.toScreen,
    refreshProbes:probes.request,
    bake(enabled) {
      field.enabled(enabled);
      invalidate(true);
    },
    prepare:field.update,
    stream:field.stream,
    async setSky(key,point,distant) {
      const gold=key==='gold',night=key==='night';
      const gi = field.select(key,point,distant);
      const sky = mobile ? panorama(key,gi) : skies[key] ??= panorama(key,gi);
      const [{texture,angle,altitude,bearing},lighting] = await Promise.all([sky,gi,lamps.select(night)]);
      sun.position.set(Math.cos(bearing)*Math.cos(altitude),Math.sin(altitude),Math.sin(bearing)*Math.cos(altitude));
      // Match the linear RGB and intensity used for each indirect bake.
      // At night the directional term approximates the brighter western sky.
      sun.userData.night=night;
      sun.userData.gold=gold;
      breathe(key,sun.position);
      if (mobile) configurePost();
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
      probes.reset();
      walls?.reset();
      resumeCapture=0;
      if (mobile) {
        // All three mobile skies produce 256² faces. Overwrite the same
        // cubemap and mip chain to avoid overlapping allocations on a swap.
        const generator = new T.PMREMGenerator(renderer);
        try { skyTarget = generator.fromEquirectangular(texture,skyTarget); }
        finally { generator.dispose(); texture.dispose(); }
      }
      scene.environment = scene.background = skyTarget?.texture ?? texture;
      scene.backgroundIntensity = night ? .048 : gold ? .59 : .69;
      scene.environmentIntensity = night ? .057 : gold ? .16 : .265;
      scene.environmentRotation.y = scene.backgroundRotation.y = angle - bearing;
      expose();
      invalidate(true);
    },
    display:()=>display,
    adapt(inside,key,dt,own,museum) {
      frame.live=!metering();
      adaptEyes(inside,key,dt,own,museum);
      whale=museum;
      expose();
      if (mobile && inside!==indoor) {
        indoor=inside;
        reach();
        invalidate();
      }
    },
    graphics(mode,resolution,most=pixels) {
      aa=mode;
      scale=resolution;
      pixels=most;
      resize();
    },
    quality(value,distant,mode=aa,resolution=scale,side='auto',most=pixels) {
      aa=mode;
      scale=resolution;
      pixels=most;
      high = value;
      scene.fog.near = distant ? 48 : 39;
      scene.fog.far = distant ? 745 : 555;
      range = distant ? 240 : 175;
      const type = rich() ? T.BasicShadowMap : T.PCFShadowMap;
      // Both cascades share one horizontal color/depth atlas. Reuse it
      // across resizes and range changes when the format and size match.
      const size = Math.min(Math.floor(limit/2),shadowSize({shadow:side,high,distant},'original'));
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
      reach();
      if (!high) {
        probes.reset(true);
        walls?.reset();
      }
      resize();
      invalidate(true);
    },
    draw(reflect,key,floor) {
      if (features.shadows && (lastPos.distanceToSquared(camera.position)>.81 || lastRotation.angleTo(camera.quaternion)>.07)) invalidate();
      const updatingShadows = renderer.shadowMap.needsUpdate;
      display.shadowUpdated = updatingShadows;
      if (updatingShadows) {
        lastPos.copy(camera.position);
        lastRotation.copy(camera.quaternion);
      }
      // Decide whether shadows are due before scheduling any secondary
      // view. On iOS allow only one expensive capture in the same frame.
      if (bakedReflections && high && (features.glass || features.water)) probes.updateMaps(key,reflection.places);
      if (walls && high && reflection.wallRows) walls.update(key,reflection.wallRows);
      if (walls) display.glassWalls=walls.uniforms.wallCount.value;
      let defer=holdCapture();
      if (liveView) {
        const now=performance.now();
        // Keep mirrors out of the first draw and fast swipes even with
        // WebP and real-time shadows switched off.
        if (!resumeCapture) resumeCapture=now+1200;
        if (liveView.angleTo(camera.quaternion)>.045) resumeCapture=Math.max(resumeCapture,now+170);
        liveView.copy(camera.quaternion);
        defer ||= now<resumeCapture;
      }
      // A wall upload can take a debug checkpoint. Keep the completed
      // frame's counters valid until the first actual render pass starts.
      renderer.info.reset();
      if (mobile) budget.begin();
      const water=reflect?.(camera,high && features.water,key,defer);
      if (water) captured('water');
      display.floorMirror=high && !!floor?.(display);
      const before=renderer.info.render.triangles;
      post.draw();
      const after=renderer.info.render.triangles;
      if (!whale && !metering()) meter.measure(key,renderer.toneMappingExposure.x);
      // Capture local buildings and trees in windows. Never sample the
      // target being written, or change the walking camera's shadow atlas.
      if (!bakedReflections && high && features.glass && !(mobile && water) && probes.update(updatingShadows || defer)) captured('glass');
      if (mobile) display.triangles=budget.finish(after-before);
    },
  };
}
