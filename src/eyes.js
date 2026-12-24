// Lamps are given in lux, and the eye opens up for them indoors.
//
// One unit of irradiance in the scene stands for this many lux. The sun shines
// at 6.6 and 7.6 units; under a clear sky at 32 and 7.5 degrees it gives 90 000
// and 27 000 lux. After dark the lit paths and rooms are balanced by eye.
export const lux={sun:17000,gold:7400}

// Up to OPEN the eye opens for everything alike. Past that, what is already
// bright gains less than the dim things around it, so a window still shows the
// street, as it does to an adapted eye. To an eye that is used to the dark the
// bend lies where the white walls of a room are, ROOM over the gain, or they
// would turn grey.
export const OPEN=1.52, KNEE=.1, ROOM=1

// The automatic exposure goes by the picture alone, on the street as in a room.
// `dark` counts the stops from MEAN down to the log2 average of the frame. The
// eye makes up for WAY of them, and beyond `from` for MORE of the rest, which
// leaves shade and dim rooms a little darker than the sun. It opens by no more
// than `most` stops. From `sleep` to `wake` it gets used to the dark: it takes
// the colour of the light for white and sees into the shade.
// Only the time of day makes a difference, since the numbers of the scene stand
// for another amount of light, see lux. After dark the eye never sees as by day,
// and it is the light of a lit room that it gets used to.
export const MEAN=Math.log2(.128), WAY=.38, MORE=.77, LEAST=Math.log2(.82)
// The darkest and brightest luminance that count
export const DIM=.0005, BRIGHT=1
const vector=(from,most,sleep,wake)=>({x:from,y:most,z:sleep,w:wake})
const times={
  sun:  {adapt:vector(1.2,7.8,1.5,3.4),share:.7},
  gold: {adapt:vector(1.5,6.6,1.65,3.6),share:.5},
  night:{adapt:vector(9,Math.log2(2.2),4,2.8),share:.42},
}
// The lamps of the Beaty museum are set for the eye of the street.
const museumEye=vector(9,Math.log2(OPEN),98,99)
// share: how much of the colour of the light the eye takes out. Evenings and
// lamps after dark stay warm.
// Light is reddish or bluish. Where red and blue do not go opposite ways, by at
// most LAMP stops of blue for one of red, the colour is that of lawns and trees.
export const LAMP=2.2
export const adaptation={value:times.sun.adapt}, share={value:times.sun.share}

const ease=x=>(x=Math.min(1,Math.max(0,x)))*x*(3-2*x)
export function respond(energy,key,{x:from,y:most,z:sleep,w:wake}=times[key].adapt) {
  const dark=MEAN-energy
  return {gain:2**Math.min(most,Math.max(LEAST,WAY*dark+MORE*Math.max(0,dark-from))),awake:ease((dark-sleep)/(wake-sleep))}
}

// The picture of a room before the visitor has seen it, from its panorama: the
// gain, and how much blue makes its white white, for screens without a meter.
// Every place of the frame comes with its linear colour and how much it counts.
const bright=p=>.2126*p[0]+.7152*p[1]+.0722*p[2]
const cast=[0,0,0]
export function readRoom(places,key) {
  let energy=0, total=0, sum=1e-9
  for (const p of places) total+=p[3]
  for (const p of places) energy+=p[3]/total*Math.log2(Math.min(BRIGHT,Math.max(DIM,bright(p))))
  cast.fill(0)
  const middle=2**-energy
  for (const p of places) {
    const light=Math.max(bright(p),1e-6), x=light*middle, near=2*x/(1+x*x)
    const w=p[3]*(near*Math.min(p[0],p[1],p[2])/Math.max(p[0],p[1],p[2],1e-6))**2
    for (let c=0;c<3;c++) cast[c]+=w*p[c]/light
    sum+=w
  }
  const [red,green,blue]=cast.map(c=>-times[key].share*Math.log2(Math.min(1.8,Math.max(.4,c/sum)))), warm=LAMP*(green-red)
  const ratio=2**Math.min(Math.max(0,warm),Math.max(Math.min(0,warm),blue-green))
  return {...respond(energy,key),cool:Math.max(0,Math.min(1,(ratio-1)/(1-.08*ratio)))}
}

// What a renderer whose shaders have no meter reads from the finished frame, see
// frame-meter.js, which sets live
export const frame={gain:1,awake:0,live:false}
// The luminance before openEye, from the one after it
export function unopened(y,gain,awake) {
  const open=Math.min(gain,OPEN), knee=KNEE+(ROOM/gain-KNEE)*awake, b=y-gain*knee
  return (b+Math.sqrt(b*b+4*open*y*knee))/(2*open)
}

// inside runs from 0 on the street to 1 in a room, for the shade in the corners,
// which the light of a room already holds. The eye does not go by it.
export const inside={value:0}
export const eyes={gain:1,cool:0,awake:0}

// The strength of the glow around bright things, set for the eye of the street.
// To the wide open one in a room by day, that of a single sunlit table would
// hang over the whole view as a white veil.
export const glow=()=>.079*Math.min(1,OPEN/eyes.gain)

// The display curve is made for sunlight and swallows the shade of a room.
// LIFT raises what lies below TOE, and FADE takes back the colour that the
// curve adds to dark wood.
export const LIFT=.5, TOE=.06, FADE=.3
export const eyeShader=/* glsl */`
  // white: what the eye multiplies the light with to see white as white. What is
  // much brighter than the rest of the picture keeps its own colour.
  vec3 openEye(vec3 color,float gain,vec3 white,float awake) {
    const vec3 k=vec3(.2126,.7152,.0722);
    float open=min(gain,${OPEN}), y=dot(max(color,vec3(0.)),k), own=.5*y*gain;
    float knee=mix(${KNEE},${ROOM.toFixed(2)}/gain,awake);
    float most=open+(gain-open)*knee/(y+knee), shade=awake*${TOE}/(y*most+${TOE});
    color*=mix(vec3(1.),white,awake/(1.+own*own))*most*(1.+${LIFT}*shade);
    return mix(color,vec3(dot(color,k)),${FADE}*shade);
  }
  // The reading of the meter: gain, red and blue of the white, awake
  vec3 openEye(vec3 color,vec4 eye) {
    return openEye(color,eye.r,vec3(eye.g,(1.-.2126*eye.g-.0722*eye.b)/.7152,eye.b),eye.a);
  }
  vec3 coolWhite(float cool) { return vec3(1.-.42*cool,1.+.08*cool,1.+cool); }
`

// The view inside is short. A phone keeps its small shadow map within this many
// metres there, so that the bars of the windows still show on the floor.
export const SHORT=100
// own: what readRoom() expects here. museum: Beaty keeps the exposure of the street.
export function adaptEyes(within,key,dt=Infinity,own,museum=false) {
  const time=times[key], elsewhere=dt===Infinity
  adaptation.value=museum ? museumEye : time.adapt
  share.value=time.share
  // Another place has not been measured yet.
  if (elsewhere) Object.assign(frame,own ?? {gain:Math.min(frame.gain,OPEN),awake:0})
  const street={gain:key==='night' ? 1.36 : 1,awake:0}
  const {gain,awake}=museum ? street : frame.live ? frame : own ?? (within ? eyes : street)
  const cool=own?.cool ?? (within ? eyes.cool : 0), away=Math.exp(-1.55*dt)
  eyes.cool=cool+(eyes.cool-cool)*away
  eyes.awake=awake+(eyes.awake-awake)*away
  // The eye takes longer to get used to the dark.
  eyes.gain=gain*(eyes.gain/gain)**Math.exp(-dt*(gain>eyes.gain?1.1:3.3))
  const goal=Number(within), step=goal+(inside.value-goal)*Math.exp(-2.6*dt)
  inside.value=Math.abs(step-goal)<.002 ? goal : step
}
