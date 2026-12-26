// The air between the walker and what lies beyond the next two hundred metres.
// Two things were wrong with one fog of one colour. Everything far away turned
// into the same pale grey, also where the sky behind it is dark, and trees looked
// like ghosts. And beside the sea, where that fog begins only at 330 m so that
// woods stay woods, nothing lay between a wood close by and one far off.
//
// Now the colour goes with the direction: bright towards the sun and darker away
// from it, as the sky low over the horizon is. And a thin haze lies over everything
// from 120 m on. Closer than that it would only take the depth out of the shade.
// gpu-air.js holds the same for the node renderers.
import { Color, Vector3 } from 'three'
import { seaHaze } from './far-sea.js'

// haze: the colour of the air, away and toward: by how much it differs with the
// back to the sun and against it, after the sky as light.js draws it 1 to 8
// degrees over the horizon. thin: haze per metre far out.
const LOOK={
  sun:  {haze:0xb8d1dd,away:[1,.84,.95],toward:[1.30,1.14,1.14],thin:.00022},
  gold: {haze:0xeabda1,away:[.74,.67,.58],toward:[1.38,1.06,.68],thin:.0003},
  night:{haze:0x243651,away:[1,1,1],toward:[1,1,1],thin:.00015},
}
// Up to CLEAR metres there is no haze. From there it grows softly: after another
// EVEN metres each metre adds three quarters of `thin`, in the end all of it.
export const CLEAR=120, EVEN=200

// What the shaders read. sun: towards it.
export const air={sun:new Vector3(0,1,0),away:new Vector3(1,1,1),toward:new Vector3(1,1,1),thin:0}
// For the original renderer: three gives a fog two numbers, and each carries the
// rest of a vec4 here. To everyone else they are still numbers.
const pack=()=>({x:0,y:0,z:0,w:0,valueOf(){return this.x}}), near=pack(), far=pack()
export function carry(fog) {
  near.x=fog.near
  far.x=fog.far
  Object.defineProperties(fog,{near:{get:()=>near,set(v){near.x=+v}},far:{get:()=>far,set(v){far.x=+v}}})
}
export function breathe(light,sun) {
  const {haze,away,toward,thin}=LOOK[light] ?? LOOK.sun
  seaHaze.setHex(haze)
  air.sun.copy(sun).normalize()
  air.away.set(...away)
  air.toward.set(...toward)
  air.thin=thin
  near.y=air.sun.x; near.z=air.sun.y; near.w=air.sun.z
  far.y=thin; far.z=Object.keys(LOOK).indexOf(light)
}

const v=c=>`vec3(${c.map(x=>x.toFixed(4))})`, by=f=>{const [a,b,c]=Object.values(LOOK).map(l=>v(f(l)));return `(key<.5 ? ${a} : key<1.5 ? ${b} : ${c})`}
// ray: from the eye, in its own axes
export const airShader=/* glsl */`
  vec3 airTint(vec3 ray,vec3 sun,float key) {
    float side=.5+.5*dot(normalize(ray),mat3(viewMatrix)*sun);
    return mix(${by(l=>l.away)},${by(l=>l.toward)},side*side*side);
  }
  vec3 airHaze(vec3 ray,vec3 sun,float key) { return ${by(l=>new Color(l.haze).toArray())}*airTint(ray,sun,key); }
`
// three's three pieces of fog text with all of it in place of one colour.
export const airChunks={
  fog_pars_vertex:'#ifdef USE_FOG\n varying vec3 vAirRay;\n#endif',
  fog_vertex:'#ifdef USE_FOG\n vAirRay=mvPosition.xyz;\n#endif',
  fog_pars_fragment:/* glsl */`
    #ifdef USE_FOG
      uniform vec3 fogColor;
      uniform vec4 fogNear, fogFar;
      varying vec3 vAirRay;
      ${airShader}
      // Without effects a material writes display colours, and three hands out
      // fogColor as one. A power of a product is the product of the powers.
      vec3 airShown(vec3 color) { return linearToOutputTexel(vec4(color,1.)).rgb; }
      // The colour of the haze in the direction of this pixel
      vec3 airHaze() { return airShown(airHaze(vAirRay,fogNear.yzw,fogFar.z)); }
      // cover: how much of the fog at the end of the campus counts
      vec3 throughAir(vec3 color,float depth,float cover) {
        float d=max(length(vAirRay)-${CLEAR}.,0.);
        color=mix(color,fogColor*airShown(airTint(vAirRay,fogNear.yzw,fogFar.z)),cover*smoothstep(fogNear.x,fogFar.x,depth));
        return mix(airHaze(),color,exp(-fogFar.y*d*d/(d+${EVEN}.)));
      }
    #endif
  `,
  fog_fragment:'#ifdef USE_FOG\n gl_FragColor.rgb=throughAir(gl_FragColor.rgb,-vAirRay.z,1.);\n#endif',
}
