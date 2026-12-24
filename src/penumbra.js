import { ShaderChunk } from 'three';

// Override just the SunLight sampling inside participating campus materials.
// With a raw depth atlas the same texture supports the blocker search and
// atmospheric scattering. The SunLight projection is orthographic.
const campusFilters = /* glsl */ `
  // Project the geometric normal into the orthographic cascade. Each tap
  // represents a different point on the receiver, especially at sunset.
  // Only compensate uphill. Continuing the plane downhill would cast a
  // fictitious shadow from the next stair onto the riser.
  vec2 receiverSlope(mat3 axes, float depthPerTexel) {
    vec3 n = vSunShadowWorldNormal;
    vec3 local = vec3(dot(n,normalize(axes[0])),dot(n,normalize(axes[1])),dot(n,normalize(axes[2])));
    return -local.xy * sign(local.z) * depthPerTexel / max(abs(local.z),.16);
  }
  #if defined( SHADOWMAP_TYPE_PCF )
  float filteredSun(sampler2DShadow map, mat4 lightMatrix, vec4 surface, float bias) {
    vec3 q = (lightMatrix * surface).xyz;
    if (any(lessThan(q,vec3(0.))) || any(greaterThan(q,vec3(1.)))) return 1.;
    vec2 size = vec2(textureSize(map,0));
    mat3 axes = transpose(mat3(lightMatrix));
    float depthPerTexel = length(axes[2])/(size.y*length(axes[1]));
    vec2 slope = receiverSlope(axes,depthPerTexel);
    vec2 uv = q.xy*size, center = floor(uv-.5)+.5;
    // At the base of a wall one tap may hit the adjoining pavement.
    // Its light-space depth changes much faster than that of the wall.
    float floorSlope = depthPerTexel*normalize(axes[1]).y/max(.2,-normalize(axes[2]).y);
    float total = 0.;
    for (int y=0;y<=1;y++) for (int x=0;x<=1;x++) {
      vec2 tap = center+vec2(float(x),float(y));
      vec2 offset = tap-uv;
      vec2 w = 1.-abs(offset);
      float margin = -.8*depthPerTexel*length(offset);
      float z = q.z+bias+min(min(margin,floorSlope*offset.y),dot(slope,offset));
      total += w.x*w.y * texture(map,vec3(tap/size,z));
    }
    return total;
  }
  #elif defined( SHADOWMAP_TYPE_BASIC )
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
    vec2 slope = receiverSlope(axes,gradient);
    vec2 centerOffset = .5-fract(q.xy/texel);
    if (scale>14.) {
      float sum = 0., hits = 0.;
      float search = clamp(.098*scale,1.5,4.8);
      for(int i=0; i<5; i++) {
        vec2 p = disk * sqrt((float(i)+.5)/5.) * search;
        vec2 tap = centerOffset+floor(p-centerOffset+.5);
        float delta = q.z + min(0.,dot(slope,tap)) - textureLod(map,q.xy + p*texel,0.).r;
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
      vec2 tap = centerOffset+floor(disk*rad-centerOffset+.5);
      visible += step(q.z+min(0.,dot(slope,tap))-gradient*rad*.12,z);
      disk = spin*disk;
    }
    return visible/12.;
  }
  #endif
`;
// The turned taps leave dots along every edge and the four of a phone a
// sawtooth. On a lawn both are lost, on the plain floor of a room they are not.
// The tent of gpu-penumbra.js, spelled out for the raw map, which has no filter.
const roomFilters = /* glsl */ `
  #if defined( SHADOWMAP_TYPE_PCF )
  float filteredSun(sampler2DShadow map, mat4 lightMatrix, vec4 surface, float bias) {
    vec3 q = (lightMatrix * surface).xyz;
    if (any(lessThan(q, vec3(0.))) || any(greaterThan(q, vec3(1.)))) return 1.;
    vec2 size = vec2(textureSize(map,0)), place = q.xy*size+.5, corner = floor(place)-.5, part = fract(place);
    vec2 near = 3.-2.*part, far = 1.+2.*part, a = (corner+(2.-part)/near-1.)/size, b = (corner+part/far+1.)/size;
    float z = q.z+bias;
    return (near.y*(near.x*texture(map,vec3(a,z))+far.x*texture(map,vec3(b.x,a.y,z)))
           +far.y*(near.x*texture(map,vec3(a.x,b.y,z))+far.x*texture(map,vec3(b,z))))/16.;
  }
  #elif defined( SHADOWMAP_TYPE_BASIC )
  float softSun(sampler2D map, mat4 lightMatrix, vec4 surface, float bias) {
    vec3 q = (lightMatrix * surface).xyz;
    if (any(lessThan(q, vec3(0.))) || any(greaterThan(q, vec3(1.)))) return 1.;
    vec2 size = vec2(textureSize(map,0)), place = q.xy*size+.5, part = fract(place);
    vec4 across = vec4(1.,2.,1.,0.)+part.x*vec4(-1.,-1.,1.,1.), down = vec4(1.,2.,1.,0.)+part.y*vec4(-1.,-1.,1.,1.);
    float visible = 0.;
    for (int y=0;y<4;y++) for (int x=0;x<4;x++)
      visible += across[x]*down[y]*step(q.z+bias,textureLod(map,(floor(place)-1.5+vec2(x,y))/size,0.).r);
    return visible/16.;
  }
  #endif
`;

const shadows = filters => ShaderChunk.shadowmap_pars_fragment
  .replace('float getSunShadow(', filters+'\nfloat getSunShadow(')
  .replace(/float cascadeShadow = getShadow\([\s\S]*?\);/, fallback => `
    #if defined( SHADOWMAP_TYPE_BASIC )
      float cascadeShadow = softSun(shadowMap,sunShadowMatrix[cascadeOffset+i],
                                    shadowWorldPosition,sunLightShadow.shadowBias);
    #elif defined( SHADOWMAP_TYPE_PCF )
      float cascadeShadow = filteredSun(shadowMap,sunShadowMatrix[cascadeOffset+i],
                                        shadowWorldPosition,sunLightShadow.shadowBias);
    #else
      ${fallback}
    #endif
  `);

// A room is drawn from both sides. Where the normal of a surface points away
// from the eye, three moves the lookup into the floor instead of off it and
// draws stripes. The GPU renderers turn the normal first, as this does.
const lift='vSunShadowWorldNormal * sunLightShadow.shadowNormalBias';
const campusShadows = shadows(campusFilters), roomShadows = shadows(roomFilters).replace(lift,lift+' * (gl_FrontFacing ? 1. : -1.)');

export function patchSun(source) {
  return source.replace('#include <shadowmap_pars_fragment>',source.includes('roomSkin(') ? roomShadows : campusShadows);
}
