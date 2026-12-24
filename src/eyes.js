// Lamps are given in lux, and the eye opens up for them indoors.
//
// One unit of irradiance in the scene stands for this many lux. The sun shines
// at 6.6 and 7.6 units; under a clear sky at 32 and 7.5 degrees it gives 90 000
// and 27 000 lux. After dark the lit paths and rooms are balanced by eye.
export const lux={sun:17000,gold:7400}

// The automatic exposure of the street stays between .82 and OPEN. Past that,
// what is already bright gains less than the dim room around it, so a window
// still shows the street, as it does to an adapted eye. In a room the bend lies
// where its own white walls are, ROOM over the gain, or they would turn grey.
export const OPEN=1.52, KNEE=.1, ROOM=1
// How far the meters open for a room that has only its lamps. A lamp of the same
// lux is a smaller number by day than in the evening, see lux, so the eye may open
// as much more, or a room without windows would be darker at noon than at dusk.
const WIDE={sun:220,gold:96,night:96}
export const wide={value:WIDE.sun}
// What the meters go by: the log2 average of the frame that they aim for, how
// much of the way they go, and the darkest and brightest luminance that count.
// In a room by day the sky counts no more than sunlight on its floor, or the
// windows would leave the room dark. After dark the black panes must not open
// the eye.
export const STREET=[Math.log2(.128),.38,.014,1.8]
// Under a porch or behind a building the noon sun leaves nothing but shade in
// view. From where the street gain would reach OPEN, SHADY more stops for every
// stop of dark, up to DEEP. The night stays as it is.
export const SHADY=.7, SHADE=Math.log2(OPEN)/STREET[1]
const DEEP={sun:5,gold:3,night:OPEN}
export const deep={value:DEEP.sun}
const lit=(aim,way,dark,bright)=>({x:Math.log2(aim),y:way,z:dark,w:bright})
// out: aim and way where nothing but the outdoors fills the view, by day those of
// the street. The night behind a window must not open the eye.
// share: how much of the colour of the light the eye takes out. Evenings and
// lamps after dark stay warm. gain and cool serve where there is no meter.
const rooms={
  sun:  {meter:lit(.32,.85,.0005,.5),out:STREET,share:.7,gain:16,cool:.21},
  gold: {meter:lit(.29,.85,.0005,.5),out:STREET,share:.5,gain:16,cool:.16},
  night:{meter:lit(.115,.7,.01,.5),out:[Math.log2(.005),.38],share:.42,gain:1.25,cool:.2},
}

// The goal of the meters in a room of whose view this share is outdoors: a blend
// of both gains in stops
function goalOf(key,open) {
  const {meter:{x,y,z,w},out:[aim,way]}=rooms[key], own=(1-open)*y, street=open*way
  return {x:(own*x+street*aim)/(own+street),y:own+street,z,w:w+(STREET[3]-w)*open}
}

// What the meter of atmosphere.js would read in a room, from its panorama: the
// gain, and how much blue makes its white white, for screens without a meter,
// and for all of them the share of the view that is outdoors. Every place of the
// frame comes with its linear colour, how much it counts, and whether it lies
// outdoors.
const bright=p=>.2126*p[0]+.7152*p[1]+.0722*p[2]
const cast=[0,0,0]
export function readRoom(places,key) {
  const {share}=rooms[key]
  let energy=0, total=0, open=0, sum=1e-9
  for (const p of places) {
    total+=p[3]
    open+=p[3]*p[4]
  }
  open/=total
  const goal=goalOf(key,open)
  for (const p of places) energy+=p[3]/total*Math.log2(Math.min(goal.w,Math.max(goal.z,bright(p))))
  cast.fill(0)
  const middle=2**-energy
  for (const p of places) {
    const light=Math.max(bright(p),1e-6), x=light*middle, near=2*x/(1+x*x)
    const w=p[3]*(near*Math.min(p[0],p[1],p[2])/Math.max(p[0],p[1],p[2],1e-6))**2
    for (let c=0;c<3;c++) cast[c]+=w*p[c]/light
    sum+=w
  }
  // The light outdoors needs no other white.
  const white=c=>Math.min(1.8,Math.max(.4,cast[c]/sum))**(share*(open-1)), ratio=white(2)/white(1)
  return {open,gain:Math.min(WIDE[key],Math.max(.5,2**((goal.x-energy)*goal.y))),cool:Math.max(0,Math.min(1,(ratio-1)/(1-.08*ratio)))}
}

// The gain of the street on a phone, whose shaders have no meter: from the average
// of the frame (street-meter.js, which sets live). It never closes the eye.
export const street={gain:1,live:false}
export function readStreet(energy,key) {
  const dark=STREET[0]-energy
  street.gain=Math.min(DEEP[key],Math.max(1,2**(dark*STREET[1]+SHADY*Math.max(0,dark-SHADE))))
}
// The luminance before openEye, from the one after it
export function unopened(y,gain,inside) {
  const open=Math.min(gain,OPEN), knee=KNEE+(ROOM/gain-KNEE)*inside, b=y-gain*knee
  return (b+Math.sqrt(b*b+4*open*y*knee))/(2*open)
}

// Read by the shaders. inside runs from 0 on the street to 1 in a room, so
// that nothing jumps at the door, and at 0 every line below does nothing.
export const inside={value:0}, meter={value:rooms.sun.meter}, share={value:rooms.sun.share}
export const eyes={gain:1,cool:rooms.sun.cool}

// The strength of the glow around bright things, set for the eye of the street.
// To the wide open one in a room by day, that of a single sunlit table would
// hang over the whole view as a white veil.
export const glow=()=>.079*Math.min(1,OPEN/eyes.gain)

// The display curve is made for sunlight and swallows the shade of a room.
// LIFT raises what lies below TOE, and FADE takes back the colour that the
// curve adds to dark wood.
export const LIFT=.5, TOE=.06, FADE=.3
export const eyeShader=/* glsl */`
  // white: what the eye multiplies the light of a room with to see white as
  // white. Light from outside keeps its own colour.
  vec3 openEye(vec3 color,float gain,vec3 white,float inside) {
    const vec3 k=vec3(.2126,.7152,.0722);
    float open=min(gain,${OPEN}), y=dot(max(color,vec3(0.)),k), own=.5*y*gain;
    float knee=mix(${KNEE},${ROOM.toFixed(2)}/gain,inside);
    float most=open+(gain-open)*knee/(y+knee), shade=inside*${TOE}/(y*most+${TOE});
    color*=mix(vec3(1.),white,inside/(1.+own*own))*most*(1.+${LIFT}*shade);
    return mix(color,vec3(dot(color,k)),${FADE}*shade);
  }
  vec3 coolWhite(float cool) { return vec3(1.-.42*cool,1.+.08*cool,1.+cool); }
`

// The view inside is short. A phone keeps its small shadow map within this many
// metres there, so that the bars of the windows still show on the floor.
export const SHORT=100
// museum: Beaty keeps the light and the exposure it was made with.
export function adaptEyes(within,key,dt=Infinity,own,museum=false) {
  const room=rooms[key], {gain,cool,open=0}=own ?? room, goal=Number(within)
  // At the door the eye keeps what it has until the street is measured.
  if (within && street.live) street.gain=Math.min(DEEP[key],Math.max(1,gain))
  const target=within ? gain : key==='night' || museum ? 1 : street.gain
  meter.value=goalOf(key,open)
  deep.value=museum ? OPEN : DEEP[key]
  wide.value=WIDE[key]
  share.value=room.share
  eyes.cool=cool+(eyes.cool-cool)*Math.exp(-1.55*dt)
  eyes.gain=target*(eyes.gain/target)**Math.exp(-dt*(target>eyes.gain?1.1:3.3))
  const step=goal+(inside.value-goal)*Math.exp(-2.6*dt)
  inside.value=Math.abs(step-goal)<.002 ? goal : step
}
