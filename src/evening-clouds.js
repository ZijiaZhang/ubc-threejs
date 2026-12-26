// Clouds for the evening sky. The photographed one is a smooth run of colours
// without a single thing in it. Three kinds: feathers of ice high up, combed by
// the wind, a flock of small flat clouds between them, and a few banks far out,
// which the low angle turns into bars over the horizon. All lie on level sheets,
// so they grow smaller and closer towards the horizon as real ones do. In between
// the sky stays as it is, and the ground gets as much light from it as before, within
// one hundredth. Nothing here moves or is random: it is the same sky each time.
const FEATHERS=.76, FLOCK=.62, BANKS=.72, TURN=.45, PERIOD=256
// The way to the sun on such a sheet
const TOWARD=[Math.cos(TURN),-Math.sin(TURN)]
let table
function numbers() {
  let seed=20260926
  return Float32Array.from({length:PERIOD*PERIOD},()=>((seed=Math.imul(seed,1664525)+1013904223)>>>0)/4294967296)
}
const smooth=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)}
function noise(x,y) {
  const i=Math.floor(x), j=Math.floor(y), s=x-i, t=y-j, u=s*s*(3-2*s), v=t*t*(3-2*t)
  const a=(j&255)*PERIOD, b=((j+1)&255)*PERIOD, l=i&255, r=(i+1)&255
  const top=table[a+l]+(table[a+r]-table[a+l])*u, low=table[b+l]+(table[b+r]-table[b+l])*u
  return top+(low-top)*v
}
// Each octave is turned against the one before, or the grid of the numbers shows.
// fine: how many of them a pixel can still show, the rest is their mean.
function layers(x,y,count,fine) {
  let sum=0, all=0, weight=.5
  for (let k=0;k<count;k++) {
    const share=Math.min(1,Math.max(0,fine-k))
    sum+=weight*(share ? .5+(noise(x,y)-.5)*share : .5)
    all+=weight
    weight*=.6
    const turned=1.62*x+1.18*y+17.3
    y=1.62*y-1.18*x+5.9
    x=turned
  }
  return sum/all
}

// Writes into out from `at` on the light of the clouds in one direction and how
// much of the sky behind comes through. altitude and azimuth in radians, the
// latter from the sun. sun: its altitude, texel: size of a pixel in radians.
function clouds(out,at,altitude,azimuth,sun,texel) {
  let red=0, green=0, blue=0, clear=1
  // The whole is turned so that its best part stands over the Main Mall.
  const up=Math.sin(altitude), flat=Math.cos(altitude), east=flat*Math.cos(azimuth-TURN), south=flat*Math.sin(azimuth-TURN)
  const mu=flat*Math.cos(azimuth)*Math.cos(sun)+up*Math.sin(sun), near=(.5+.5*mu)**2, off=Math.acos(Math.min(1,mu))
  const paint=(k,light,r,g,b)=>{
    red+=(r*light-red)*k
    green+=(g*light-green)*k
    blue+=(b*light-blue)*k
    clear*=1-k
  }
  // One unit of a sheet is its height over the ground; the added number keeps the
  // horizon finite. fine: octaves that a pixel can show there.
  const sheet=(floor,size)=>{const far=1/(up+floor);return {x:east*far,y:south*far,fine:Math.log2(1/(texel*far*far*size))+.7}}
  const {x,y,fine}=sheet(.11,3)
  {
    const weather=layers(x*.5+3.1,y*.62+8.4,3,9)
    const u=x*.39+y*.92, v=y*.39-x*.92, bend=noise(u*.9+31,v*.9+7)-.5, wave=noise(u*2.9+3,v*2.3+61)-.5
    const comb=layers(u*.72+bend*.7,v*2.9+bend*1.1+wave*.3,6,fine)
    const cover=smooth(.50,.74,comb*.66+weather*.40)*smooth(.05,.18,altitude)*(1-.5*smooth(.8,1.4,altitude))
    // Bright where they are thin against the sun, dull where they are thick. Thin
    // around the sun itself, whose glow is made without them.
    if (cover>0) paint(FEATHERS*cover*(1-.5*smooth(.35,.08,off)),1-(.12+.20*near)*cover,.86+1.50*near,.62+.80*near,.57+.34*near)
  }
  // Overhead the small ones would be large and plain.
  const place=smooth(.50,.60,layers(x*.42+71,y*.42+19,2,9))*smooth(.08,.20,altitude)*(1-smooth(.40,.62,altitude))*smooth(.15,.45,off)
  if (place>0) {
    const u=x*3.6+noise(x*1.7,y*1.7)*.9, v=y*4.4+noise(x*1.7+9,y*1.7+5)*.9, heap=layers(u,v,4,fine), cover=place*smooth(.47,.66,heap)
    if (cover>0) {
      // The side towards the sun is thinner than what lies behind it, and lit.
      const lit=smooth(-.10,.14,heap-layers(u+.45*TOWARD[0],v+.45*TOWARD[1],4,fine))
      paint(FLOCK*cover,.74+.42*lit-.22*near*(1-lit),.98+1.14*near,.64+.60*near,.59+.24*near)
    }
  }
  if (altitude<.42) {
    const {x:u,y:v,fine}=sheet(.035,.5), shape=layers(u*.36+40,v*.36+12,6,fine)
    const cover=smooth(.55,.66,shape)*smooth(.02,.05,altitude)*(1-smooth(.16,.40,altitude))*smooth(.10,.34,off)
    if (cover>0) {
      const lit=smooth(-.03,.07,shape-layers(u*.36+40+.12*TOWARD[0],v*.36+12+.12*TOWARD[1],6,fine))
      paint(BANKS*cover,.80+.55*lit*(1-.5*cover),.60+.70*near,.38+.24*near,.36+.02*near)
    }
  }
  out[at]=red
  out[at+1]=green
  out[at+2]=blue
  out[at+3]=clear
}

// For a picture of the whole sky of w by h pixels with the sun at the share
// `bearing` of its width. The clouds are computed for every second pixel each way,
// row by row. Returns a function that gives a pixel's {red,green,blue,clear};
// smoothly between those, or with `coarse` the nearest.
export function eveningClouds({w,h,bearing,sun,coarse}) {
  table??=numbers()
  const width=w/2, height=h/2, texel=Math.PI/height, held={red:0,green:0,blue:0,clear:1}
  const rows=[0,1].map(()=>({y:-1,data:new Float32Array(width*4)}))
  function row(y) {
    y=Math.min(height-1,Math.max(0,y))
    const one=rows[y&1]
    if (one.y!==y) {
      one.y=y
      const altitude=Math.PI*(.5-(y+.5)/height)
      for (let x=0;x<width;x++) clouds(one.data,4*x,altitude,2*Math.PI*((x+.5)/width-bearing),sun,texel)
    }
    return one.data
  }
  return (x,y)=>{
    const s=(x-.5)/2, t=(y-.5)/2, l=coarse ? x>>1 : Math.floor(s), k=coarse ? y>>1 : Math.floor(t), u=coarse ? 0 : s-l, v=coarse ? 0 : t-k
    const a=row(k), b=v ? row(k+1) : a, p=4*((l+width)%width), q=4*((l+1)%width)
    const mean=c=>(a[p+c]*(1-u)+a[q+c]*u)*(1-v)+(b[p+c]*(1-u)+b[q+c]*u)*v
    held.red=mean(0)
    held.green=mean(1)
    held.blue=mean(2)
    held.clear=mean(3)
    return held
  }
}
