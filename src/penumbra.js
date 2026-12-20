import { ShaderChunk } from 'three';

// Override just the SunLight sampling inside participating campus materials.
// With a raw depth atlas the same texture supports the blocker search and
// atmospheric scattering. The SunLight projection is orthographic.
const blockerFilter = /* glsl */ `
  float softSun(sampler2D map, mat4 lightMatrix, vec4 surface, float bias) {
    vec3 q = (lightMatrix * surface).xyz;
    if (any(lessThan(q, vec3(0.))) || any(greaterThan(q, vec3(1.)))) return 1.;
    vec2 texel = 1. / vec2(textureSize(map,0));
    float angle = 6.283185 * fract(52.982 * fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))));
    vec2 disk = vec2(cos(angle),sin(angle));
    mat2 spin = mat2(-.737369,.67549,-.67549,-.737369);
    q.z += bias;
    // Scale by the actual width and depth of this cascade to keep the
    // penumbra in metres regardless of FOV, map resolution or split.
    mat3 axes = transpose(mat3(lightMatrix));
    float scale = length(axes[1])/texel.y;
    float depthScale = length(axes[2]);
    float filterRadius = .92;
    float gradient = depthScale/scale;
    if (scale>14.) {
      float sum = 0., hits = 0.;
      float search = clamp(.098*scale,1.5,4.8);
      for(int i=0; i<5; i++) {
        vec2 p = disk * sqrt((float(i)+.5)/5.) * search;
        float delta = q.z - textureLod(map,q.xy + p*texel,0.).r;
        if (delta > gradient*(search+1.)) { sum += delta; hits += 1.; }
        disk = spin*disk;
      }
      float distanceToCaster = sum / (max(hits,1.) * depthScale);
      filterRadius = clamp(.75+.006*distanceToCaster*scale,.92,5.);
    }
    float visible = 0.;
    for (int j=0;j<12;j++) {
      float rad = filterRadius*sqrt((float(j)+.5)/12.);
      float z = textureLod(map,q.xy+disk*rad*texel,0.).r;
      visible += step(q.z-gradient*rad*.48,z);
      disk = spin*disk;
    }
    return visible/12.;
  }
`;

const shadows = ShaderChunk.shadowmap_pars_fragment
  .replace('float getSunShadow(', '#if defined( SHADOWMAP_TYPE_BASIC )\n'+blockerFilter+'\n#endif\nfloat getSunShadow(')
  .replace(/float cascadeShadow = getShadow\([\s\S]*?\);/, fallback => `
    #if defined( SHADOWMAP_TYPE_BASIC )
      float cascadeShadow = softSun(shadowMap,sunShadowMatrix[cascadeOffset+i],
                                    shadowWorldPosition,sunLightShadow.shadowBias);
    #else
      ${fallback}
    #endif
  `);

export function patchSun(source) {
  return source.replace('#include <shadowmap_pars_fragment>',shadows);
}
