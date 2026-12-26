// Lamps are given in lux, and the eye opens up for them indoors.
//
// One unit of irradiance in the scene stands for this many lux. The sun shines
// at 6.6 and 7.6 units; under a clear sky at 32 and 7.5 degrees it gives 90 000
// and 27 000 lux. After dark the lit paths and rooms are balanced by eye.
export const lux={sun:17000,gold:7400}

// Up to `all` the eye opens for everything alike. Past that, what is already
// bright gains less than the dim things around it, so a window still shows the
// street, as it does to an adapted eye. The bend lies at KNEE times `all`: the
// sky and a sunlit wall are above it and keep their colour, which the display
// curve would bleach. To an eye that is used to the dark it lies where the white
// walls of a room are, ROOM over the gain, or they would turn grey.
// The sky of the evening is brighter than SKY, and all else but lamps is dimmer.
// The curve would bleach that sky even as it is, so it is dimmed towards `sky` of
// its light. Less light for everything would cost sunlit ground its grain. To an
// eye that is used to the dark nothing is dimmed, or lamps would look like paper.
export const KNEE=.066, ROOM=1, SKY=.5

// The automatic exposure goes by the picture alone, on the street as in a room.
// `dark` counts the stops from MEAN down to the log2 average of the frame. The
// eye makes up for `way` of each, which leaves shade darker than the sun, and
// beyond `from`, where rooms begin, for DEEP of each. It is open by `first` stops
// to begin with, which only shade shows, and it opens by no more than `most`.
// From `sleep` to `wake` it gets used to the dark: it takes the colour of the
// light for white and sees into the shade. Hardly any shade outdoors comes that
// far, or the evening would lose its colour.
// Only the time of day makes a difference, since the numbers of the scene stand
// for another amount of light, see lux. After dark the eye never sees as by day,
// and it is the light of a lit room that it gets used to.
export const MEAN=Math.log2(.128), DEEP=1.18
// The darkest and brightest luminance that count. The sky counts no more than
// sunlit paving, and the middle of what counts, AIM of the height from below,
// lies on the ground ahead. So the exposure hardly changes with the share of sky
// in the picture when one turns, and no meter has to know what is sky.
export const DIM=.0005, BRIGHT=.18, AIM=.35
export const weigh=(x,y)=>Math.exp(-5*((x-.5)**2+(y-AIM)**2))
const vector=(from,most,sleep,wake)=>({x:from,y:most,z:sleep,w:wake})
const pair=(first,way)=>({x:first,y:way}), wide=(all,sky)=>({x:all,y:sky})
// still: the gain of the street where nothing measures the picture
const times={
  sun:  {adapt:vector(2.65,7.8,2.4,4),gives:pair(.35,.6),open:wide(.95,.8),share:.7,still:1.1},
  gold: {adapt:vector(3.2,6.6,3.2,4.6),gives:pair(.9,.5),open:wide(1,.5),share:.5,still:2.7},
  night:{adapt:vector(9,Math.log2(2.2),4,2.8),gives:pair(0,.38),open:wide(1.52,1),share:.42,still:1.36},
}
// The lamps of the Beaty museum are set for an eye of their own.
const museum={adapt:vector(9,Math.log2(1.52),98,99),gives:pair(0,.38),open:wide(1.52,1)}
// share: how much of the colour of the light the eye takes out. Evenings and
// lamps after dark stay warm.
// Light is reddish or bluish. Where red and blue do not go opposite ways, by at
// most LAMP stops of blue for one of red, the colour is that of lawns and trees.
export const LAMP=2.2
export const adaptation={value:times.sun.adapt}, share={value:times.sun.share}
export const makeup={value:times.sun.gives}, opening={value:times.sun.open}
// For a display curve that finds the eye already open, see openEye
export const opened=wide(1,1)

const ease=x=>(x=Math.min(1,Math.max(0,x)))*x*(3-2*x)
export function respond(energy,key) {
  const {adapt:{x:from,y:most,z:sleep,w:wake},gives:{x:first,y:way}}=times[key], dark=MEAN-energy
  return {gain:2**Math.min(most,Math.max(0,first+way*dark+(DEEP-way)*Math.max(0,dark-from))),awake:ease((dark-sleep)/(wake-sleep))}
}

// How fast the eye follows, per second: SLOW, and FOLLOW more for every stop that
// it is off. A turn of the head asks for little and hardly shows, a door for a
// lot. Towards the light it goes twice as fast. The first pictures of a place are
// not complete yet, so during its first second or two the eye makes haste.
export const SLOW=.3, FOLLOW=.5, haste={value:0}
const pace=stops=>(stops<0 ? 2 : 1)*(SLOW+FOLLOW*Math.abs(stops))+haste.value
let since=0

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
// The luminance before openEye, from the one after it. LIFT goes first: what it
// raises would pass for light, and a room would stay darker than with a meter.
export function unopened(lifted,gain,awake,{x:all,y:sky}) {
  const a=TOE*(1+LIFT*awake)-lifted, seen=(Math.sqrt(a*a+4*lifted*TOE)-a)/2
  const bend=KNEE*all, knee=bend+(ROOM/gain-bend)*awake, least=Math.min(gain,all), low=sky+(1-sky)*awake
  let light=0
  // How far it was dimmed depends on the answer. Up to BRIGHT this is close.
  for (let i=0;i<5;i++) {
    const y=seen/(low+(1-low)/(1+(light/SKY)**2)), b=y-gain*knee
    light=(b+Math.sqrt(b*b+4*least*y*knee))/(2*least)
  }
  return light
}

// inside runs from 0 on the street to 1 in a room, for the shade in the corners,
// which the light of a room already holds. The eye does not go by it.
export const inside={value:0}
export const eyes={gain:1,cool:0,awake:0}

// The strength of the glow around bright things, set for an eye that is not open.
// To the wide open one in a room by day, that of a single sunlit table would
// hang over the whole view as a white veil.
export const glow=()=>.079*Math.min(1,opening.value.x/eyes.gain)

// The display curve is made for sunlight and swallows the shade of a room.
// LIFT raises what lies below TOE, and FADE takes back the colour that the
// curve adds to dark wood.
export const LIFT=.5, TOE=.06, FADE=.3
export const eyeShader=/* glsl */`
  // white: what the eye multiplies the light with to see white as white. What is
  // much brighter than the rest of the picture keeps its own colour.
  vec3 openEye(vec3 color,float gain,vec3 white,float awake,vec2 open) {
    const vec3 k=vec3(.2126,.7152,.0722);
    float least=min(gain,open.x), y=dot(max(color,vec3(0.)),k), own=.5*y*gain, sky=y*${(1/SKY).toFixed(3)};
    float knee=mix(${KNEE}*open.x,${ROOM.toFixed(2)}/gain,awake);
    float most=(least+(gain-least)*knee/(y+knee))*mix(mix(open.y,1.,awake),1.,1./(1.+sky*sky)), shade=awake*${TOE}/(y*most+${TOE});
    color*=mix(vec3(1.),white,awake/(1.+own*own))*most*(1.+${LIFT}*shade);
    return mix(color,vec3(dot(color,k)),${FADE}*shade);
  }
  // The reading of the meter: gain, red and blue of the white, awake
  vec3 openEye(vec3 color,vec4 eye,vec2 open) {
    return openEye(color,eye.r,vec3(eye.g,(1.-.2126*eye.g-.0722*eye.b)/.7152,eye.b),eye.a,open);
  }
  vec3 coolWhite(float cool) { return vec3(1.-.42*cool,1.+.08*cool,1.+cool); }
`

// The view inside is short. A phone keeps its small shadow map within this many
// metres there, so that the bars of the windows still show on the floor.
export const SHORT=100
// own: what readRoom() expects here. beaty: that museum keeps an exposure of its own.
export function adaptEyes(within,key,dt=Infinity,own,beaty=false) {
  const time=times[key], elsewhere=dt===Infinity, by=beaty ? museum : time
  adaptation.value=by.adapt
  makeup.value=by.gives
  opening.value=by.open
  share.value=time.share
  since=elsewhere ? 0 : since+dt
  haste.value=12*Math.exp(-2*since)
  const street={gain:beaty && key!=='night' ? 1 : time.still,awake:0}
  // Another place has not been measured yet.
  if (elsewhere) Object.assign(frame,own ?? street)
  const {gain,awake}=beaty ? street : frame.live ? frame : own ?? (within ? eyes : street)
  const cool=own?.cool ?? (within ? eyes.cool : 0), away=Math.exp(-(1.55+haste.value)*dt)
  eyes.cool=cool+(eyes.cool-cool)*away
  eyes.awake=awake+(eyes.awake-awake)*away
  // Even steps in stops
  eyes.gain=gain*(eyes.gain/gain)**Math.exp(-dt*pace(Math.log2(gain/eyes.gain)))
  const goal=Number(within), step=goal+(inside.value-goal)*Math.exp(-2.6*dt)
  inside.value=Math.abs(step-goal)<.002 ? goal : step
}
