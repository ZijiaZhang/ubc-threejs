// Layer 1 of solarField, RG8 with linear filtering. Each tile stores a
// single linear channel as high and low bytes. Decoding is affine, so the
// hardware interpolates the original value even across byte boundaries.
export const bakedSkyShader = /* glsl */ `
  vec2 bakedSkyPixel(vec3 n) {
    vec2 p = n.xz / max(1e-8, dot(abs(n), vec3(1.)));
    if (n.y < 0.) p = (1.-abs(p.yx))*mix(vec2(-1.),vec2(1.),step(vec2(0.),p));
    // Endpoint samples coincide on either side of each octahedral seam.
    return clamp(p*63.5+64., vec2(.5), vec2(127.5));
  }
  vec3 bakedSkyRGB(vec2 pixel, float range) {
    vec3 uv = vec3(pixel/512., 1.);
    vec2 weights = vec2(256.,1.) * (range/257.);
    return vec3(
      dot(textureLod(solarField,uv,0.).rg, weights),
      dot(textureLod(solarField,uv+vec3(.25,0.,0.),0.).rg, weights),
      dot(textureLod(solarField,uv+vec3(.50,0.,0.),0.).rg, weights)
    );
  }
  vec3 bakedAmbient(vec3 worldNormal) {
    return bakedSkyRGB(bakedSkyPixel(worldNormal), 1.);
  }
  vec3 bakedDirect(vec3 worldNormal) {
    return bakedSkyRGB(bakedSkyPixel(worldNormal)+vec2(0.,128.), 2.5);
  }
`
