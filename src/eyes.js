// Lamps are given in lux, and the eye opens up for them indoors.
//
// One unit of irradiance in the scene stands for this many lux. The sun shines
// at 6.6 and 7.6 units; under a clear sky at 32 and 7.5 degrees it gives 90 000
// and 27 000 lux. After dark the lit paths and rooms are balanced by eye.
export const lux={sun:17000,gold:7400}

// The automatic exposure of the street stays between .82 and OPEN. Past that,
// what is already bright gains less than the dim room around it, so a window
// still shows the street, as it does to an adapted eye.
export const OPEN=1.52, KNEE=.045
// What the meters aim for, log average of the frame, on the street and indoors,
// and how far they open for a room that has only its lamps
export const GREY=.128, ROOM=.21, WIDE=64
export const eyeShader=/* glsl */`
  vec3 openEye(vec3 color,float gain) {
    float open=min(gain,${OPEN});
    return color*(open+(gain-open)*${KNEE}/(dot(max(color,vec3(0.)),vec3(.2126,.7152,.0722))+${KNEE}));
  }
`
// Read by the meters: 1 in a room by day, where they may open much further.
// After dark the lamps are set for the exposure of the street.
export const indoors={value:0}

// Without automatic exposure a room still needs a longer one than the street.
const fixed={sun:12,gold:9,night:1}
export const eyes={gain:1}
// The view inside is short. A phone keeps its small shadow map within this many
// metres there, so that the bars of the windows still show on the floor.
export const SHORT=100
export function adaptEyes(inside,key,dt=Infinity) {
  indoors.value=inside && key!=='night' ? 1 : 0
  const target=inside?fixed[key]:1
  eyes.gain=target*(eyes.gain/target)**Math.exp(-dt*(target>eyes.gain?1.1:3.3))
}
