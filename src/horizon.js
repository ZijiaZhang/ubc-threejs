import * as T from 'three';
import { shoreOn } from './shore-files.js';
import { farShore } from './far-shore.js';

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

const settlement = /* glsl */ `
      // A few discontinuous rows of tiny North Shore lights. Use angular
      // coverage so that the lights soften on a low-resolution display.
      vec3 settlement(float t, float h, float blur, float density, float seed) {
        float x = t*990.+seed;
        float i = floor(x);
        vec3 r = fract(vec3(i)*vec3(.1031,.1030,.0973));
        r += dot(r,r.yzx+33.33);
        r = fract((r.xxy+r.yzz)*r.zyx);
        float radius = clamp(.15+90.*blur,.24,.48);
        float core = abs(fract(x)-.5+(r.x-.5)*(.96-2.*radius));
        float dx = (1.-smoothstep(.0,radius,core))*.30/radius;
        float dy = (h+(r.y-.5)*.0022)/blur;
        float coverage = dx*exp2(-1.25*dy*dy)*min(1.,.0011/blur);
        vec3 lamp = mix(vec3(1.,.52,.20),vec3(.64,.76,1.),smoothstep(.63,.93,r.x));
        return lamp*coverage*(.14+.42*r.y)*step(r.z,density);
      }
`;

// ?shore=off keeps these ridges and the painted sea below them.
export function createHorizon(scene) {
  if (shoreOn) return farShore(scene,settlement);
  const material = new T.ShaderMaterial({
    // Composite the sky edge after opaque surfaces. A regular transparent
    // material would trigger two extra full-screen buffers in N8AO.
    side:T.BackSide, depthWrite:false, blending:T.CustomBlending,
    blendSrc:T.SrcAlphaFactor, blendDst:T.OneMinusSrcAlphaFactor, blendSrcAlpha:T.OneFactor,
    uniforms: {
      profile:{value:ridgelines()}, dusk:{value:0}, night:{value:0}, tide:{value:0},
      haze:{value:scene.fog.color}, observer:{value:new T.Vector3()},
    },
    vertexShader:`
      varying vec3 ray;
      void main(){
        ray = vec3(position.x,position.y*.205-.065,position.z);
        gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * ray,1.);
        // Same far depth as the HDR background. Every campus surface wins.
        gl_Position.z = gl_Position.w;
      }`,
    fragmentShader:`
      varying vec3 ray;
      uniform vec3 haze, observer;
      uniform float dusk, night, tide;
      uniform sampler2D profile;

      ${settlement}
      void main(){
        vec2 direction = normalize(ray.xz);
        float elevation = ray.y / length(ray.xz);
        float az = atan(direction.x,-direction.y);
        float u = (az + radians(135.))/radians(240.);
        float span = smoothstep(.018,.24,u)*(1.-smoothstep(.79,.99,u));
        float lateral = dot(observer.xz,vec2(-direction.y,direction.x));
        float h = max(observer.y,0.);
        float blur = max(.00065,fwidth(elevation));
        float shore = -h/10500.;
        float t = u+lateral/76000.;
        float alpha = span;
        vec3 col;
        if(elevation < shore) {
          // Continue the surveyed ocean between the last tiles and the
          // opposite shore. Match the scene fog at the streaming boundary.
          float surf = .50+.50*smoothstep(.0,.09,shore-elevation);
          float wake = texture2D(profile,vec2(.13+u*.16-elevation*.72+tide,.5)).a;
          float ripple = texture2D(profile,vec2(.63+u*.09+elevation*3.6+.0013*wake-tide,.5)).a;
          vec3 water = mix(vec3(.205,.337,.46),vec3(.39,.368,.343),dusk);
          if (night>0.) water = vec3(.006,.012,.024);
          col = mix(water*(.935+.083*ripple+.047*wake),haze,surf);
          alpha *= 1.-smoothstep(.15,.264,-elevation);
        } else {
          vec3 crest = texture2D(profile,vec2(t,.5)).rgb*.135;
          crest -= h/vec3(28000.,19000.,12200.);
          vec3 visible = smoothstep(vec3(-blur),vec3(blur),crest-elevation);
          alpha *= max(max(visible.x,visible.y),visible.z);
          float slope = (crest.y-elevation)*.092;
          vec4 detail = texture2D(profile,vec2(t+slope,.5));
          vec4 flank = texture2D(profile,vec2(t+slope-.003,.5));
          vec4 gully = texture2D(profile,vec2(t+slope+.001,.5));
          float relief = mix(detail.g-flank.g, detail.b-flank.b, visible.z);
          float shade = .5+clamp(relief*7.,-.45,.45)
                        + .09*(detail.a-.5) + .04*(gully.a-.5);
          vec3 far = mix(vec3(.38,.56,.78),vec3(.64,.562,.547),dusk);
          vec3 mid = mix(vec3(.18,.304,.438),vec3(.349,.305,.318),dusk);
          vec3 near = mix(vec3(.088,.176,.24),vec3(.189,.179,.184),dusk);
          if (night>0.) {
            far = vec3(.011,.021,.046);
            mid = vec3(.006,.012,.026);
            near = vec3(.003,.007,.015);
          }
          col = mix(mix(far,mid,visible.y),near,visible.z);
          col *= .80+.40*shade;
          col = mix(col,haze,.48*(1.-smoothstep(shore,.025,elevation)));
        }
        if (night>0. && abs(elevation-shore)<.041) {
          // Gaps between neighbourhoods follow the relief, with the
          // brightest ribbon at the waterline, below the forested slopes.
          vec3 ridge = texture2D(profile,vec2(t,.5)).rgb;
          float city = smoothstep(.35,.51,t)*(1.-smoothstep(.72,.81,t));
          float district = city*smoothstep(.045,.22,ridge.z);
          float rise = elevation-shore;
          float band = min(.017,.058*ridge.z);
          float glow = exp2(-abs(rise-.004)*148.)*district;
          col += vec3(.026,.014,.005)*glow;
          if (rise>=0.) {
            col += settlement(t,rise-.002,blur,district*.7,0.);
            col += settlement(t,rise-band,blur,district*.53,37.37);
            col += settlement(t,rise-band*1.65,blur,district*.21,119.68);
          } else {
            float ripple = texture2D(profile,vec2(t+rise*.81+tide,.5)).a;
            col += settlement(t,0.,blur,district*.7,0.)*
                   (.06+.20*ripple)*exp2(rise*225.);
          }
        }
        gl_FragColor = vec4(col,alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  });
  const geometry = new T.CylinderGeometry(1,1,2,72,1,true,Math.PI*75/180,Math.PI*240/180);
  const horizon = new T.Mesh(geometry,material);
  horizon.name = 'North Shore • distant relief';
  horizon.frustumCulled = false;
  horizon.renderOrder = 1000;
  scene.add(horizon);
  return {
    update(position,light) {
      material.uniforms.tide.value = Math.sin(performance.now()*.00055)*.0013;
      material.uniforms.observer.value.copy(position);
      material.uniforms.dusk.value = light==='gold' ? 1 : 0;
      material.uniforms.night.value = light==='night' ? 1 : 0;
    }
  };
}
