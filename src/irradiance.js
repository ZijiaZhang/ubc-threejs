import * as T from 'three';
import { fieldStream, FLAGS } from './field-stream.js';
import { W,H,WIDTH,HEIGHT,COLS,CELLS,BASE,GROUND,WALL,DEPTH,GROUND_WIDTH,GROUND_COLS,BAND_PAGES } from './field-pages.js';
import { patchSun } from './penumbra.js';
import { streetShader } from './street-light.js';
import { solarShader } from './solar-field.js';
import { bakedSkyShader } from './baked-sky.js';
import { bakedLampShader } from './baked-lamps.js';
import { groundDetailShader } from './ground-detail.js';
import { mobile } from './device.js';

const fallback=mobile ? 0 : BASE;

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
  eligible*=fieldWeight(chartIndex);
  if (eligible>.001) {
    vec2 uv = vec2(dot(p.xz,right),p.y)*chartScale+rect.xy;
    int chartPage;
    vec4 zPair = samplePage(fieldCoord(uv,${DEPTH},${COLS},chartPage));
    vec2 z = rect.w<.5 ? zPair.xy : zPair.zw;
    float front = z.x*255.+z.y;
    float error = abs(rect.z-dot(p.xz,outward)-front);
    float weight = eligible*(1.-smoothstep(.085,.32,error));
    vec4 incident = samplePage(fieldCoord(uv,${WALL}+int(rect.w)*${CELLS},${COLS},chartPage));
    access=mix(access,.09+.84*incident.a,weight);
    // Blend the complete radiance term, including height attenuation of
    // the fallback, so the upper storeys retain their own baked light.
    indirect=mix(indirect,.5*incident.rgb*incident.rgb,weight);
  }
`;

// One array sampler holds hemispheres, ground, wall charts and their depths.
export function irradiance(scene, lighting) {
  const materials = new WeakSet();
  const uniforms = {
    ...lighting,
    groundDetailPages:{value:null}, campusField:{value:null}, fieldCoverage:{value:null}, campusGrid:{value:new T.Vector4()}, campusBounce:{value:new T.Color()},
    pavementGrid:{value:new T.Vector4()}, bakeAmount:{value:1},
    chartFrame:{value:new T.Vector4()},chartScale:{value:1},
  };
  if (mobile) uniforms.fieldSlots={value:null};

  const pages=fieldStream(uniforms);
  function attach(m) {
    if (!m || materials.has(m) || !(m.isMeshStandardMaterial || m.isMeshLambertMaterial)) return;
    materials.add(m);
    const compile = m.onBeforeCompile;
    const key = m.customProgramCacheKey();
    const ground = !!m.userData.surfaceLight;
    const wall = m.userData.facadeLight;
    m.customProgramCacheKey = () => key+'-irradiance'+(ground?'-ground':wall?'-wall':'')
      +(uniforms.solarField.value ? '-fixed' : '');
    m.onBeforeCompile = function(shader, renderer) {
      compile.call(this,shader,renderer);
      Object.assign(shader.uniforms,uniforms);
      if (wall) {
        shader.uniforms.elevationRect={value:wall};
        shader.uniforms.chartIndex={value:pages.chart(wall[0])};
      }
      // Match the circular streaming footprint, including at wide screen edges.
      shader.fragmentShader = shader.fragmentShader.replace('#include <fog_fragment>',
        T.ShaderChunk.fog_fragment.replaceAll('vFogDepth', 'length(vViewPosition)'));
      const fixed=!!uniforms.solarField.value;
      const leaf=shader.fragmentShader.includes('vec3 leafT;');
      // The full bake shares the two samplers reserved for cascaded shadows
      // and nearby lamp data. Keep the material BRDF for view-dependent
      // highlights, modulated by the same offline visibility as diffuse.
      if (fixed) {
        const begin=T.ShaderChunk.lights_fragment_begin.replace(
          'getSunLightInfo( sunLight, directLight );',
          'getSunLightInfo( sunLight, directLight ); directLight.color *= fixedVisibility;');
        shader.fragmentShader=shader.fragmentShader.replace('#include <lights_fragment_begin>',`
          vec3 fixedPoint=cameraPosition-(vec4(vViewPosition,0.)*viewMatrix).xyz;
          vec3 fixedNormal=normalize((vec4(normal,0.)*viewMatrix).xyz);
          float fixedVisibility=solarVisibility(fixedPoint,fixedNormal);
          ${begin}
        `);
      }
      const sources=fixed ? '#define FULL_BAKE\n' + solarShader + bakedSkyShader
        + '\nuniform float afterDark; uniform highp sampler2D streets;\n' + bakedLampShader : streetShader;
      shader.fragmentShader = sources + `
        uniform highp sampler2DArray campusField;
        uniform vec4 campusGrid, pavementGrid;
        uniform vec3 campusBounce;
        uniform float bakeAmount;
        uniform vec4 fieldCoverage[${FLAGS}];
        ${mobile ? `uniform vec4 fieldSlots[${BASE/4}];` : ''}
        const vec2 fieldSize=vec2(${WIDTH}.,${HEIGHT}.);
        const vec2 pageSize=vec2(${W}.,${H}.);
        ${ground ? groundDetailShader : ''}
        float fieldWeight(int id) {
          return fieldCoverage[id>>2][id&3];
        }
        vec4 samplePage(vec3 loc) {
          ${mobile ? `
            int id=int(loc.z);
            loc.z=fieldSlots[id>>2][id&3];
          ` : ''}
          return texture(campusField,loc);
        }
        vec3 fieldCoord(vec2 pixel, int firstLayer, int cols, out int tile) {
          vec2 extent=vec2(float(cols)*pageSize.x,fieldSize.y);
          vec2 coord=clamp(pixel,vec2(.5),extent-.5);
          vec2 page=floor(coord/pageSize);
          tile=int(page.x)+int(page.y)*cols;
          return vec3((coord-page*pageSize+1.)/(pageSize+2.),float(firstLayer+tile));
        }
        void sampleField(vec2 uv, out vec4 upper, out vec4 lower) {
          int tile;
          vec3 loc=fieldCoord(uv*fieldSize,0,${COLS},tile);
          float amount=fieldWeight(tile);
          upper=samplePage(loc);
          lower=samplePage(loc+vec3(0.,0.,${CELLS}.));
          if (amount<1.) {
            vec2 low=(clamp(uv*pageSize,vec2(.5),pageSize-.5)+1.)/(pageSize+2.);
            upper=mix(texture(campusField,vec3(low,${fallback}.)),upper,amount);
            lower=mix(texture(campusField,vec3(low,${fallback+1}.)),lower,amount);
          }
        }
        ${wall ? 'uniform vec4 elevationRect[4], chartFrame; uniform float chartScale; uniform int chartIndex;' : ''}
      ` + patchSun(shader.fragmentShader).replace('#include <lights_fragment_end>', `
        #include <lights_fragment_end>
        {
          vec3 p = cameraPosition - (vec4(vViewPosition,0.) * viewMatrix).xyz;
          vec3 n = (vec4(geometryNormal,0.) * viewMatrix).xyz;
          // Bias towards the exterior cell on walls. Offset fades along the
          // horizontal to keep bumpy paving from modulating the lookup.
          vec2 cellUV = (p.xz + n.xz*(1.-abs(n.y))*1.5 - campusGrid.xy)*campusGrid.zw;
          vec4 upper, lower;
          sampleField(cellUV,upper,lower);
          float reach = 1.-smoothstep(2.,17.,p.y-(lower.a*127.5-8.));
          vec2 edge = min(cellUV, 1.-cellUV);
          reach *= bakeAmount*smoothstep(0.,.005,min(edge.x,edge.y));
          float access = mix(1.,.16+.84*upper.a,reach);
          vec3 light = mix(lower.rgb*lower.rgb,upper.rgb*upper.rgb,n.y*.5+.5)*.5;
          ${ground ? `
            vec2 mapMetres=mat2(.88294759,-.46947156,.46947156,.88294759)
              * (p.xz*vec2(1.,-1.)-vec2(10.44009164,55.54872128))+vec2(79.63,0.);
            vec2 coord=(mapMetres-pavementGrid.xy)*pavementGrid.z;
            vec2 extent=vec2(${GROUND_WIDTH}.,fieldSize.y);
            float stride=extent.y-2.;
            vec2 remaining=vec2(extent.x,stride*pavementGrid.w)-coord;
            vec2 margin=min(coord,remaining);
            float blend=smoothstep(0.,44.,min(margin.x,margin.y));
            blend*=1.-smoothstep(.55,2.75,abs(p.y-(lower.a*127.5-8.)));
            if (blend>.001) {
              float band=floor(coord.y/stride);
              int pavementTile;
              int first=int(band)*${BAND_PAGES};
              vec3 st=fieldCoord(vec2(coord.x,1.+coord.y-band*stride),${GROUND}+first,${GROUND_COLS},pavementTile);
              blend*=fieldWeight(${CELLS}+first+pavementTile);
              vec4 texel=samplePage(st);
              texel=localIrradiance(mapMetres-pavementGrid.xy,length(vViewPosition),texel);
              float sky=.08+.92*texel.a;
              access=mix(access,mix(1.,sky,reach),blend);
              light=mix(light,texel.rgb*texel.rgb*.25,blend);
            }
          ` : ''}
          vec3 indirect = light*reach;
          ${wall ? wallLight : ''}
          ${fixed ? `
            reflectedLight.indirectDiffuse = material.diffuseColor*bakedAmbient(n);
            reflectedLight.directDiffuse = material.diffuseColor*bakedDirect(n)*fixedVisibility;
            ${leaf ? `
              reflectedLight.indirectDiffuse += leafT*bakedAmbient(-n);
              reflectedLight.directDiffuse += leafT*bakedDirect(-n)*fixedVisibility;
            ` : ''}
            if (length(vViewPosition)<340.) {
              vec3 electric=vec3(0.);
              if (afterDark>.5 || (abs(p.x-50.5)<9. && abs(p.z+57.5)<12. && solarD.y<.4))
                electric=bakedLampLight(p,n,material.diffuseColor);
              if (afterDark>.5) electric+=bakedLens(p,n);
              reflectedLight.directDiffuse+=electric*(1.-smoothstep(235.,340.,length(vViewPosition)));
            }
          ` : ''}
          reflectedLight.indirectDiffuse *= access;
          reflectedLight.indirectSpecular *= mix(1.,access,.48);
          reflectedLight.indirectDiffuse += material.diffuseColor*campusBounce*indirect;
          ${fixed ? '' : `
          if (afterDark>.5 && length(vViewPosition)<340.) {
            vec3 lens;
            vec3 energy=streetLight(p,n,material.diffuseColor,lens);
            reflectedLight.directDiffuse += (energy+lens)*(1.-smoothstep(235.,340.,length(vViewPosition)));
          }
          `}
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
    select:pages.select,update:pages.update,stream:pages.stream,
    setSun(sun,range=1) {
      uniforms.campusBounce.value.copy(sun.color).multiplyScalar(sun.intensity*range/Math.PI);
    },
    attach,
    bind() {
      scene.traverse(o => {
        if (!o.isMesh) return;
        if (Array.isArray(o.material)) o.material.forEach(attach);
        else attach(o.material);
      });
    },
  };
}
