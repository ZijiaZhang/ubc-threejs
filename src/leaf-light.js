import {ShaderChunk, Vector3} from 'three'

// Direction to the sun or the moon, kept up to date by trees.js.
export const toSun=new Vector3(0,1,0)

// A leaf has a reflective surface and a diffusely transmitting blade. Its
// alpha is geometric coverage only. Both lobes see the same shadowed sun.
// Keep the oak parameters in sync with tools/oak_occluders.py::_optics.
const scattering = /* glsl */ `
  vec3 leafT;
  float leafRoughness;

  // Single-scattering GGX for a nonmetallic wax layer. Smith's correlated
  // visibility softens the highlight as the blade turns edge-on.
  float leafWax(vec3 N, vec3 L, vec3 V, float nl) {
    vec3 H = (L+V)*inversesqrt(max(1e-6,dot(L+V,L+V)));
    float nv = saturate(dot(N,V));
    float nh = saturate(dot(N,H));
    float vh = saturate(dot(V,H));
    float a2 = pow4(leafRoughness);
    float D = RECIPROCAL_PI*a2/pow2(1.+(a2-1.)*nh*nh);
    float G = .5/max(.0001, nl*sqrt(a2+(1.-a2)*nv*nv)+nv*sqrt(a2+(1.-a2)*nl*nl));
    float F = .027+.973*pow4(1.-vh)*(1.-vh);
    // A bump tilting away from the viewer is masked by the sheet.
    return D*G*F*nl*smoothstep(0.,.18,nv);
  }
` + ShaderChunk.lights_lambert_pars_fragment.replace(
  'vec3 irradiance = dotNL * directLight.color;', /* glsl */ `
    float back = max(0., -dot(geometryNormal,directLight.direction));
    float forwardScatter = pow4(saturate(-dot(geometryViewDir,directLight.direction)));
    vec3 through = leafT * (back * RECIPROCAL_PI * (.82+.68*forwardScatter));
    float wax = leafWax(geometryNormal,directLight.direction,geometryViewDir,dotNL);
    reflectedLight.directDiffuse += directLight.color*(through+vec3(wax));
    vec3 irradiance = .973*dotNL*directLight.color;
  `)

export function leafLighting(source, oak) {
  return source
    .replace('#include <lights_lambert_pars_fragment>',scattering)
    .replace('#include <normal_fragment_maps>',oak ? /* glsl */ `
      // RG is the tangent-space slope. B is estimated optical thickness,
      // sampled in the same mip footprint as the cutout. The tangent basis
      // and face sign come from Three's double-sided normal map path.
      vec3 blade = texture2D(normalMap,vMapUv,-.35).rgb;
      vec2 slope = blade.rg*2.-1.;
      normal = normalize(tbn*vec3(slope,sqrt(max(.01,1.-dot(slope,slope)))));
      float thickness = blade.b;
      leafT = min(vec3(.24,.38,.12),diffuseColor.rgb*vec3(.70,.78,.43)
                  *exp2(2.8*(.42-thickness)));
      // The lower side is more matte. Broaden subpixel glints with distance.
      float underside = smoothstep(-.26,.26,-dot(normal,viewMatrix[1].xyz));
      float distantBlade = smoothstep(4.,38.,length(vViewPosition));
      leafRoughness = clamp(.405+.19*thickness+.09*underside+.12*distantBlade,.42,.80);
    ` : /* glsl */ `
      #include <normal_fragment_maps>
      // Other species retain their own atlases. Use pigment as a proxy
      // where no calibrated thickness channel is available.
      float green = diffuseColor.g;
      leafT = min(vec3(.19,.32,.11),diffuseColor.rgb*vec3(.63,.72,.37)
                  *mix(.77,1.14,smoothstep(.02,.28,green)));
      leafRoughness = .57+.10*smoothstep(3.,34.,length(vViewPosition));
    `)
    .replace('#include <lights_fragment_end>', /* glsl */ `
      // Sample sky/ground from the opposite hemisphere before the scene
      // multiplies the diffuse terms by baked visibility.
      #if NUM_HEMI_LIGHTS > 0
        vec3 backside = getHemisphereLightIrradiance(hemisphereLights[0],-geometryNormal);
        reflectedLight.indirectDiffuse += backside*BRDF_Lambert(leafT);
      #endif
      #include <lights_fragment_end>
    `)
}

// The far picture of a crown in the light of `card` in gpu-plants.js. It has one
// side that faces the eye, where a crown has leaves on all sides: the sun comes
// through from behind, and the picture does not lie in its own shadow. `aside` is
// the vertex shader's name for how far a corner stands beside the trunk.
export function crownLighting(shader,open,aside) {
  shader.uniforms.toSun={value:toSun}
  shader.uniforms.crownSky={value:open}
  shader.vertexShader='uniform vec3 toSun; varying vec2 vCrown;\n'+shader.vertexShader
    .replace('#include <shadowmap_vertex>',/* glsl */ `
      #include <shadowmap_vertex>
      vCrown=vec2(uv.x*2.-1.,uv.y);
      #if defined(USE_SHADOWMAP) && NUM_SUN_LIGHT_SHADOWS > 0
        float crownLow=max(.2,length(toSun.xz));
        vSunShadowWorldPosition.xyz+=toSun*(max(0.,-dot(${aside},toSun.xz)/crownLow)+min(2.2,.5*length(${aside})))/crownLow;
      #endif
    `)
  shader.fragmentShader='uniform float crownSky; varying vec2 vCrown;\n'+leafLighting(shader.fragmentShader,false)
    .replace('float back = max(0., -dot(geometryNormal,directLight.direction));','float back = max(0., .25-.75*dot(geometryNormal,directLight.direction));')
    .replace('vec3(wax)','vec3(min(wax,.004))')
    .replace('leafRoughness = .57','leafT = diffuseColor.rgb*vec3(1.06,1.14,.60)*mix(.16,.45,smoothstep(.35,.95,max(abs(vCrown.x),vCrown.y)));\n leafRoughness = .57')
    .replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
      reflectedLight.indirectDiffuse*=crownSky*mix(.58,1.06,smoothstep(.08,.72,vCrown.y));`)
}
