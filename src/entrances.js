import windowFinishes from './window-finishes.json' with {type:'json'};

// Lamp centres in the evaluated Barber west portal and Arrival meshes.
// The pendant also has a concentric sconce shell. Illuminate it only once.
const portal = [
  [52.461,91.154,-58.547], [53.104,91.113,-57.299], [51.786,91.113,-59.779],
  [52.702,90.389,-54.835], [49.518,90.389,-60.823],
  [54.197,87.371,-50.636], [46.873,87.371,-64.410],
];

// The glass doors in the west vestibule are behind the pendant, between
// two stone jambs. The side balustrades are glass too, but face the street.
export const vestibuleLight = /* glsl */ `
  vec3 barberLobby(vec3 p, vec3 toEye) {
    vec3 local = p - vec3(${portal[0].join(',')});
    vec2 inward = vec2(.882948,-.469472);
    float depth = dot(local.xz,inward);
    vec2 jamb = vec2(-inward.y,inward.x);
    float u = dot(local.xz,jamb);
    if (abs(u)>1.86 || depth<.12 || depth>.72 || local.y < -3.16 || local.y>.67)
      return vec3(0.);

    // Project the line of sight into the hall. The ceiling spots, side
    // walls and lower timber panels move at different rates as we pass.
    float facing = max(.12,-dot(toEye.xz,inward));
    vec2 ray = -vec2(dot(toEye.xz,jamb),toEye.y)/facing;
    float side = (2.45-sign(ray.x)*u)/max(.02,abs(ray.x));
    float ceiling = (.64-local.y)/max(.015,ray.y);
    float d = max(0.,min(5.-depth,min(side,ceiling)));
    vec2 hit = vec2(u,local.y)+d*ray;
    float lights = smoothstep(.54,.62,hit.y);
    float downlight = length(vec2(abs(hit.x)-1.26,depth+d-2.8));
    float plaster = .12 + .14*smoothstep(-2.25,-1.9,hit.y);
    float recess = 1.-.68*(1.-smoothstep(1.05,1.18,abs(hit.x)))*
                    (1.-smoothstep(-.44,-.32,hit.y));
    float pool = exp2(-.8*downlight*downlight);
    float lamp = lights*(1.-smoothstep(.095,.16,downlight));
    return vec3(1.,.63,.31)*smoothstep(.08,.62,facing)*
           (plaster*recess + .12*pool + lights*(.11+.38*pool) + .98*lamp);
  }
`;

// A few street meshes borrow a glazing swatch for bikes, lamp posts,
// paving joints, planting and frames. Bit 6 on class 1 skips window light
// while retaining the authored daytime material and collision class.
const hardware = new Set(windowFinishes.hardware.map(hex=>parseInt(hex,16)));
export function tagEntrances(g) {
  const ink = g.attributes.finish.array, p = g.attributes.position.array;
  let hasPanels = false;
  for (let i=0, j=0; i<ink.length; i+=4, j+=3) {
    if (ink[i+3]===0x81) hasPanels = true;
    if (ink[i+3]===1 && hardware.has((ink[i]<<16)|(ink[i+1]<<8)|ink[i+2])) ink[i+3] |= 64;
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
  return hasPanels;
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
    #ifdef FULL_BAKE
      return vec3(0.);
    #endif
    if (any(greaterThan(abs(p-vec3(50.5,88.,-57.5)),vec3(8.5,5.,12.)))) return vec3(0.);
    float flux = 0.;
    ${portal.map(([x,y,z],i) => {
      const profile = i===0 ? '4.,6.,.35' : i<3 ? '3.,5.8,1.' : '1.35,3.8,.12';
      return `flux += portalLamp(vec3(${x},${y},${z})-p,n,${profile});`;
    }).join('\n    ')}
    return vec3(1.,.61,.31)*flux*(1.-smoothstep(91.8,93.,p.y));
  }
`;
