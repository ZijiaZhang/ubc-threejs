// The air between the walker and what lies beyond the next two hundred metres.
// Two things were wrong with one fog of one colour. Everything far away turned
// into the same pale grey, also where the sky behind it is dark, and trees looked
// like ghosts. And beside the sea, where that fog begins only at 330 m so that
// woods stay woods, nothing lay between a wood close by and one far off.
//
// Now the colour goes with the direction: bright towards the sun and darker away
// from it, as the sky low over the horizon is. And a thin haze lies over everything
// from 120 m on. Closer than that it would only take the depth out of the shade.
// gpu-air.js holds the same.
import { Vector3 } from 'three'
import { seaHaze } from './far-sea.js'

// haze: the colour of the air, away and toward: by how much it differs with the
// back to the sun and against it, after the sky as light.js draws it 1 to 8
// degrees over the horizon. thin: haze per metre far out.
const LOOK={
  sun:  {haze:0xb8d1dd,away:[1,.84,.95],toward:[1.30,1.14,1.14],thin:.00022},
  gold: {haze:0xeabda1,away:[.74,.67,.58],toward:[1.38,1.06,.68],thin:.0003},
  dawn: {haze:0xd9cfc4,away:[.80,.86,1.06],toward:[1.50,1.17,.82],thin:.00060},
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

const v=c=>`vec3(${c.map(x=>x.toFixed(4))})`
