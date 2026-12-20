import * as T from 'three';
import { json, unpack } from './assets.js';
import { patchSun } from './penumbra.js';

// Each building has four elevation charts. Reproject in the same street
// frame as the bake and check distance to the recorded surface. A recessed
// wall behind a balcony must not inherit the light on the railing.
const wallLight = /* glsl */ `
  vec3 flatFace = normalize(vFace);
  if (dot(flatFace,n)<0.) flatFace *= -1.;
  vec2 axes = vec2(dot(flatFace.xz,chartFrame.xy),dot(flatFace.xz,chartFrame.zw));
  bool major = abs(axes.x)>abs(axes.y);
  float side = major ? axes.x : axes.y;
  int index = (major ? 0 : 2)+(side>0. ? 0 : 1);
  vec4 rect = elevationRect[index];
  vec2 right = major ? chartFrame.zw : chartFrame.xy;
  vec2 outward = (major ? chartFrame.xy : chartFrame.zw)*sign(side);
  float eligible = smoothstep(.54,.84,abs(side))*(1.-smoothstep(.32,.52,abs(flatFace.y)));
  eligible *= bakeAmount*(1.-smoothstep(98.,150.,length(vViewPosition)));
  if (eligible>.001) {
    vec2 uv = (vec2(dot(p.xz,right),p.y)*chartScale+rect.xy)/vec2(textureSize(campusField,0).xy);
    vec4 zPair = texture(campusField,vec3(uv,4.+pavementGrid.w));
    vec2 z = rect.w<.5 ? zPair.xy : zPair.zw;
    float front = z.x*255.+z.y;
    float error = abs(rect.z-dot(p.xz,outward)-front);
    float weight = eligible*(1.-smoothstep(.085,.32,error));
    vec4 incident = texture(campusField,vec3(uv,2.+pavementGrid.w+rect.w));
    access=mix(access,.09+.84*incident.a,weight);
    // Blend the complete radiance term, including height attenuation of
    // the fallback, so the upper storeys retain their own baked light.
    indirect=mix(indirect,.5*incident.rgb*incident.rgb,weight);
  }
`;

// One array sampler holds hemispheres, ground, wall charts and their depths.
export function irradiance(scene) {
  const layout = json('./finishes/gi.json');
  const surface = json('./finishes/surface.json');
  const walls = json('./finishes/walls.json');
  const depth = unpack('./finishes/wall-depth.bin');
  const cache = {};
  const materials = new WeakSet();
  const uniforms = {
    campusField:{value:null}, campusGrid:{value:new T.Vector4()}, campusBounce:{value:new T.Color()},
    pavementGrid:{value:new T.Vector4()}, bakeAmount:{value:1},
    chartFrame:{value:new T.Vector4()},chartScale:{value:1},
  };

  async function load(key) {
    const [{origin,width,height,step,lights,bounces}, raw, plan, pavement, atlas, sides, depths] = await Promise.all([
      layout, unpack('./finishes/'+key+'-gi.bin'),surface,unpack('./finishes/'+key+'-ground.bin'),
      walls,unpack('./finishes/'+key+'-wall.bin'),depth
    ]);
    const layer=width*height*4;
    if (raw.byteLength!==2*layer || pavement.byteLength!==layer*plan.tiles ||
        atlas.tiles!==2 || sides.byteLength!==layer*atlas.tiles || depths.byteLength!==layer ||
        [plan,atlas].some(b=>String(b.lights[key])!==String(lights[key]) || b.bounces!==bounces))
      throw Error('光照缓存与场景不匹配');
    // Use one array sampler even on the ground material with 12 texture maps.
    const layers=2+plan.tiles+atlas.tiles+1;
    const bytes = new Uint8Array(layer*layers);
    let offset=0;
    for (const plane of [raw,pavement,sides,depths]) {
      bytes.set(new Uint8Array(plane),offset);
      offset+=plane.byteLength;
    }
    const tex = new T.DataArrayTexture(bytes,width,height,layers);
    tex.minFilter = tex.magFilter = T.LinearFilter;
    tex.needsUpdate = true;
    uniforms.campusGrid.value.set(...origin,1/(step*width),1/(step*height));
    uniforms.pavementGrid.value.set(...plan.origin,1/plan.step,plan.tiles);
    uniforms.chartFrame.value.fromArray(atlas.axes.flat());
    uniforms.chartScale.value=1/atlas.step;
    const [azimuth, elevation] = lights[key].map(T.MathUtils.degToRad);
    return {tex, azimuth, elevation};
  }
  function attach(m) {
    if (!m || materials.has(m) || !(m.isMeshStandardMaterial || m.isMeshLambertMaterial)) return;
    materials.add(m);
    const compile = m.onBeforeCompile;
    const key = m.customProgramCacheKey();
    const ground = !!m.userData.surfaceLight;
    const wall = m.userData.facadeLight;
    m.customProgramCacheKey = () => key+'-irradiance'+(ground?'-ground':wall?'-wall':'');
    m.onBeforeCompile = function(shader, renderer) {
      compile.call(this,shader,renderer);
      Object.assign(shader.uniforms,uniforms);
      if (wall) shader.uniforms.elevationRect={value:wall};
      // Match the circular streaming footprint, including at wide screen edges.
      shader.fragmentShader = shader.fragmentShader.replace('#include <fog_fragment>',
        T.ShaderChunk.fog_fragment.replaceAll('vFogDepth', 'length(vViewPosition)'));
      shader.fragmentShader = `
        uniform highp sampler2DArray campusField;
        uniform vec4 campusGrid, pavementGrid;
        uniform vec3 campusBounce;
        uniform float bakeAmount;
        ${wall ? 'uniform vec4 elevationRect[4], chartFrame; uniform float chartScale;' : ''}
      ` + patchSun(shader.fragmentShader).replace('#include <lights_fragment_end>', `
        #include <lights_fragment_end>
        {
          vec3 p = cameraPosition - (vec4(vViewPosition,0.) * viewMatrix).xyz;
          vec3 n = (vec4(geometryNormal,0.) * viewMatrix).xyz;
          // Bias towards the exterior cell on walls. Offset fades along the
          // horizontal to keep bumpy paving from modulating the lookup.
          vec2 cellUV = (p.xz + n.xz*(1.-abs(n.y))*1.5 - campusGrid.xy)*campusGrid.zw;
          vec4 upper = texture(campusField,vec3(cellUV,0.));
          vec4 lower = texture(campusField,vec3(cellUV,1.));
          float reach = 1.-smoothstep(2.,17.,p.y-(lower.a*127.5-8.));
          vec2 edge = min(cellUV, 1.-cellUV);
          reach *= bakeAmount*smoothstep(0.,.005,min(edge.x,edge.y));
          float access = mix(1.,.16+.84*upper.a,reach);
          vec3 light = mix(lower.rgb*lower.rgb,upper.rgb*upper.rgb,n.y*.5+.5)*.5;
          ${ground ? `
            vec2 mapMetres=mat2(.88294759,-.46947156,.46947156,.88294759)
              * (p.xz*vec2(1.,-1.)-vec2(10.44009164,55.54872128))+vec2(79.63,0.);
            vec2 coord=(mapMetres-pavementGrid.xy)*pavementGrid.z;
            vec2 extent=vec2(textureSize(campusField,0).xy);
            float stride=extent.y-2.;
            vec2 remaining=vec2(extent.x,stride*pavementGrid.w)-coord;
            vec2 margin=min(coord,remaining);
            float blend=smoothstep(0.,44.,min(margin.x,margin.y));
            blend*=1.-smoothstep(.55,2.75,abs(p.y-(lower.a*127.5-8.)));
            if (blend>.001) {
              float band=floor(coord.y/stride);
              vec2 st=vec2(coord.x,1.+coord.y-band*stride)/extent;
              vec4 texel=texture(campusField,vec3(st,2.+band));
              float sky=.08+.92*texel.a;
              access=mix(access,mix(1.,sky,reach),blend);
              light=mix(light,texel.rgb*texel.rgb*.25,blend);
            }
          ` : ''}
          vec3 indirect = light*reach;
          ${wall ? wallLight : ''}
          reflectedLight.indirectDiffuse *= access;
          reflectedLight.indirectSpecular *= mix(1.,access,.48);
          reflectedLight.indirectDiffuse += material.diffuseColor*campusBounce*indirect;
        }
      `).replace('#include <opaque_fragment>', `
        // A degenerate imported vertex normal or UV derivative can yield
        // a non-finite BRDF. Keep it out of all HDR buffers, including
        // the environment probe and the reflected camera.
        if (any(isnan(outgoingLight)) || any(isinf(outgoingLight))) {
          outgoingLight = clamp(diffuseColor.rgb,0.,1.)*.22;
          if (any(isnan(outgoingLight))) outgoingLight = vec3(.06);
        }
        #include <opaque_fragment>
      `);
    };
  }
  return {
    enabled(value) { uniforms.bakeAmount.value=value ? 1 : 0; },
    async select(key) {
      const field = await (cache[key] ??= load(key));
      uniforms.campusField.value = field.tex;
      return field;
    },
    setSun(sun) {
      uniforms.campusBounce.value.copy(sun.color).multiplyScalar(sun.intensity/Math.PI);
    },
    bind() {
      scene.traverse(o => {
        if (!o.isMesh) return;
        if (Array.isArray(o.material)) o.material.forEach(attach);
        else attach(o.material);
      });
    },
  };
}
