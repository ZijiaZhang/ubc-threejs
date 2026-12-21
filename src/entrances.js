// Lamp centres in the evaluated Barber west portal and Arrival meshes.
// The pendant also has a concentric sconce shell. Illuminate it only once.
const portal = [
  [52.461,91.154,-58.547], [53.104,91.113,-57.299], [51.786,91.113,-59.779],
  [52.702,90.389,-54.835], [49.518,90.389,-60.823],
  [54.197,87.371,-50.636], [46.873,87.371,-64.410],
];

export function tagEntrances(g) {
  const ink = g.attributes.finish.array, p = g.attributes.position.array;
  for (let i=0, j=0; i<ink.length; i+=4, j+=3) {
    if (ink[i+3]!==0 || ink[i]<168 || ink[i]>174) continue;
    const rgb = (ink[i]<<16)|(ink[i+1]<<8)|ink[i+2];
    // IBLC | Sconce and Arrival | Opal are reserved for entrance lights.
    // Barber | Opal also occurs on other props, so restrict it to the
    // pendant and two downlights, including their full lens envelopes.
    if (rgb===0xAEA086 || rgb===0xA8A291) ink[i+3] |= 64;
    else if (rgb===0xACA697 && p[j+1]>90.8 && p[j+1]<91.5) {
      for (let k=0; k<3; k++) {
        const [x,y,z]=portal[k];
        if ((p[j]-x)**2+(p[j+1]-y)**2+(p[j+2]-z)**2 < .34**2) {
          ink[i+3] |= 64;
          break;
        }
      }
    }
  }
}

// Analytic, unshadowed pools of light. Only nearby pixels under the porch
// evaluate them, with a short throw to keep the floor above dark.
export const entranceLight = /* glsl */ `
  float portalLamp(vec3 d, vec3 n, float strength, float reach, float shade) {
    float r2 = dot(d,d);
    float edge = max(0.,1.-r2/(reach*reach));
    vec3 L = d*inversesqrt(max(.01,r2));
    float beam = mix(1.,smoothstep(.45,.94,L.y),shade);
    return strength*edge*edge*beam*max(0.,dot(L,n))/(.22+r2);
  }
  vec3 entranceSpill(vec3 p, vec3 n) {
    if (any(greaterThan(abs(p-vec3(50.5,88.,-57.5)),vec3(8.5,5.,12.)))) return vec3(0.);
    float flux = 0.;
    ${portal.map(([x,y,z],i) => {
      const profile = i===0 ? '4.,6.,.35' : i<3 ? '3.,5.8,1.' : '1.35,3.8,.12';
      return `flux += portalLamp(vec3(${x},${y},${z})-p,n,${profile});`;
    }).join('\n    ')}
    return vec3(1.,.61,.31)*flux*(1.-smoothstep(91.8,93.,p.y));
  }
`;
