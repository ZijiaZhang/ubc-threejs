import windowFinishes from './window-finishes.json' with {type:'json'};

// Lamp centres in the evaluated Barber west portal and Arrival meshes.
// The pendant also has a concentric sconce shell. Illuminate it only once.
const portal = [
  [52.461,91.154,-58.547], [53.104,91.113,-57.299], [51.786,91.113,-59.779],
  [50.859,90.389,-53.855], [47.675,90.389,-59.843],
  [54.197,87.371,-50.636], [46.873,87.371,-64.410],
];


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

