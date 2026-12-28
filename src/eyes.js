// Lamps are given in lux, and the eye opens up for them indoors.
//
// One unit of irradiance in the scene stands for this many lux. The sun shines
// at 6.6 and 7.6 units; under a clear sky at 32 and 7.5 degrees it gives 90 000
// and 27 000 lux. After dark the lit paths and rooms are balanced by eye.
export const lux={sun:17000,gold:7400}

// The automatic exposure works like that of Unreal Engine 5: one gain for the whole
// picture, which leaves the ratio of light and dark as it is. A histogram of the
// log2 luminance tells how bright the picture is. Only what lies between the
// darkest and the brightest tenth counts, so neither a lamp nor a black gap moves
// it. It goes by the picture alone, on the street as in a room.
export const GREY=Math.log2(.18)
export const BINS=64, LOW=-14, SPAN=18, LEAST=.1, MOST=.9
// Where the meter looks: PLACES points that fill the frame evenly, each STEP on
// from the last. The middle counts more, AIM is its height from below.
export const PLACES=480, STEP=[.7548776662,.5698402910], AIM=.35, FALL=4
export const weigh=(x,y)=>Math.exp(-FALL*((x-.5)**2+(y-AIM)**2))
export const places=Array.from({length:PLACES},(_,i)=>{
  const x=(.5+i*STEP[0])%1, y=(.5+i*STEP[1])%1
  return [x,y,weigh(x,y)]
})
const bins=new Float64Array(BINS)
export function average(lights,weights) {
  let total=0, below=0, sum=0
  bins.fill(0)
  for (let i=0;i<lights.length;i++) {
    if (!(lights[i]>=0)) continue
    // Shared between two bins, or the reading would move in steps
    const at=Math.min(BINS-1.001,Math.max(0,(Math.log2(Math.max(lights[i],1e-6))-LOW)*BINS/SPAN-.5)), k=Math.floor(at)
    bins[k]+=weights[i]*(k+1-at)
    bins[k+1]+=weights[i]*(at-k)
    total+=weights[i]
  }
  if (!total) return GREY
  for (let k=0;k<BINS;k++) {
    const above=below+bins[k]
    sum+=Math.max(0,Math.min(above,MOST*total)-Math.max(below,LEAST*total))*(k+.5)
    below=above
  }
  return LOW+SPAN/BINS*sum/((MOST-LEAST)*total)
}

// The compensation curve. `dark` counts the stops from middle grey down to that
// average. The eye makes up for `way` of each, which leaves shade darker than the
// sun and an evening darker than noon, and beyond `from`, where rooms begin, for
// `more` on top. A room by day ends up darker than the street, but all of it shows.
// The gain stays between `least` and `most` stops.
// From `sleep` to `wake` the eye gets used to the dark and takes the colour of the
// light for white. Hardly any shade outdoors comes that far, or the evening would
// lose its colour.
const curve=(first,way,from,more)=>({x:first,y:way,z:from,w:more})
const bounds=(least,most,sleep,wake)=>({x:least,y:most,z:sleep,w:wake})
const day=curve(.15,.45,3,.62)
// The numbers of the scene stand for another amount of light at each time of day,
// see lux. After dark the eye never sees as by day, and it is the light of a lit
// room that it gets used to.
// still: the gain of the street where nothing measures the picture
// calm: up to this gain the glow grows with the picture, see glow
const times={
  sun:  {curve:day,bounds:bounds(0,5.9,4,5.2),calm:.95,share:.7,still:1.2},
  gold: {curve:day,bounds:bounds(0,5.9,4.6,5.8),calm:1,share:.5,still:2.2},
  night:{curve:curve(.1,.4,99,0),bounds:bounds(0,1.2,4.6,3.4),calm:1.52,share:.42,still:1.36},
}
// The lamps of the Beaty museum are set for an eye of their own.
const museum={curve:curve(-.19,.38,99,0),bounds:bounds(0,Math.log2(1.52),98,99),calm:1.52}
// share: how much of the colour of the light the eye takes out. Evenings and
// lamps after dark stay warm.
// Light is reddish or bluish. Where red and blue do not go opposite ways, by at
// most LAMP stops of blue for one of red, the colour is that of lawns and trees.
export const LAMP=2.2
export const compensation={value:times.sun.curve}, limits={value:times.sun.bounds}
export const share={value:times.sun.share}, calm={value:times.sun.calm}

const ease=x=>(x=Math.min(1,Math.max(0,x)))*x*(3-2*x)
export function respond(energy,key,{curve:{x:first,y:way,z:from,w:more},bounds:{x:least,y:most,z:sleep,w:wake}}=times[key]) {
  const dark=GREY-energy
  return {gain:2**Math.min(most,Math.max(least,first+way*dark+more*Math.max(0,dark-from))),awake:ease((dark-sleep)/(wake-sleep))}
}

// How fast the eye follows, in stops per second. To the dark it opens at half the
// speed at which it closes to the light. Within NEAR stops of the goal it slows
// down, so a turn of the head hardly shows. The first pictures of a place are not
// complete yet, so during its first second or two the eye makes haste.
// hurry: a film that goes in at a door has its next picture two seconds later and
// sets this for that long (film-stops.js). A walk never does.
export const OPENS=1.2, CLOSES=2.4, NEAR=1.5, haste={value:0}, hurry={value:0}
const pace=stops=>(stops<0 ? CLOSES : OPENS)/Math.max(NEAR,Math.abs(stops))+haste.value
let since=0

// The picture of a room before the visitor has seen it, from its panorama: the
// gain, and how much blue makes its white white, for screens without a meter.
// Every place of the frame comes with its linear colour and how much it counts.
const bright=p=>.2126*p[0]+.7152*p[1]+.0722*p[2]
const cast=[0,0,0]
export function readRoom(places,key) {
  const energy=average(places.map(bright),places.map(p=>p[3]))
  let sum=1e-9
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
// Only what is far brighter than a sunlit wall gets less than the rest: the sky of
// the evening and a window seen from inside, where the display curve has little but
// white left. Above HELD, as the picture shows it, GIVE of each stop is taken back.
export const HELD=1, GIVE=.5
export const held=y=>(1+(y/HELD)**4)**(-GIVE/4)
// The luminance before openEye, from the one after it
export function unopened(seen,gain) {
  let y=seen
  for (let i=0;i<14;i++) y=seen/held(y)
  return y/gain
}

// inside runs from 0 on the street to 1 in a room, for the shade in the corners,
// which the light of a room already holds. The eye does not go by it.
export const inside={value:0}
export const eyes={gain:1,cool:0,awake:0}

// The strength of the glow around bright things, set for an eye that is not open.
// To the wide open one in a room by day, that of a single sunlit table would
// hang over the whole view as a white veil.
export const glow=()=>.079*Math.min(1,calm.value/eyes.gain)

export const eyeShader=/* glsl */`
  // white: what the eye multiplies the light with to see white as white. What is
  // much brighter than the rest of the picture keeps its own colour.
  vec3 openEye(vec3 color,float gain,vec3 white,float awake) {
    float y=gain*dot(max(color,vec3(0.)),vec3(.2126,.7152,.0722)), own=.5*y, far=y/${HELD.toFixed(3)};
    return color*mix(vec3(1.),white,awake/(1.+own*own))*gain*pow(1.+far*far*far*far,${-GIVE/4});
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
// own: what readRoom() expects here. beaty: that museum keeps an exposure of its own.
export function adaptEyes(within,key,dt=Infinity,own,beaty=false) {
  const time=times[key], elsewhere=dt===Infinity, by=beaty ? museum : time
  compensation.value=by.curve
  limits.value=by.bounds
  calm.value=by.calm
  share.value=time.share
  since=elsewhere ? 0 : since+dt
  haste.value=Math.max(hurry.value,12*Math.exp(-2*since))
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
