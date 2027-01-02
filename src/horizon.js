import * as T from 'three';

// A distant, illustrative North Shore outside the survey boundary. Bearings
// run clockwise from north. Heights are angular slopes, not campus elevations.
export function ridgelines() {
  const width = 4096;
  const pixels = new Uint8Array(width * 4);
  const hash = n => {
    const v = Math.sin(n * 127.1) * 43758.5453;
    return (v - Math.floor(v)) * 2 - 1;
  };
  function noise(x) {
    const i = Math.floor(x), t = x-i;
    return T.MathUtils.lerp(hash(i),hash(i+1),t*t*(3-2*t));
  }
  function relief(x) {
    let result = 0;
    for (let a=1; a>.022; a*=.56, x*=2.12) result += a*noise(x);
    return result;
  }
  for (let i=0; i<width; ++i) {
    const az = (i+.5)/width*240-135;
    const hill = (center,span) => Math.exp(-(((az-center)/span)**2));
    const mass = .85*hill(-21,21) + hill(15,22) + .8*hill(49,22);
    const west = hill(-64,18);
    const far = .020 + .054*mass + .016*west + .014*relief(az*.21);
    const mid = .010 + .047*mass + .024*west + .012*relief(az*.15+71);
    const near = .003 + .021*mass + .016*west + .008*relief(az*.19+225);
    for (const [k,value] of [far,mid,near].entries()) {
      pixels[4*i+k] = Math.round(255*T.MathUtils.clamp(value/.135,0,1));
    }
    pixels[4*i+3] = Math.round((hash(i)+1)*127.5);
  }
  const bank = new T.DataTexture(pixels,width,1);
  bank.minFilter = bank.magFilter = T.LinearFilter;
  bank.needsUpdate = true;
  return bank;
}


