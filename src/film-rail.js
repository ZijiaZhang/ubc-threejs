// Camera rails for the film. No three.js and no page: tools/film-rail-test.mjs
// runs this file in node. A shot is plain data (the film's one take is such a
// shot, film-shots.js) and pose(shot,t) is a pure function of the film time in
// seconds, so every device shows the same picture at the same time and a slow
// one only shows fewer of them.
//
// Frame: web metres, x east, z south, y up. Yaw and pitch are the walk's own
// (camera.rotation.set(pitch,yaw,roll,'YXZ')): yaw 0 looks north (−z).

const clamp=(v,a,b)=>Math.min(b,Math.max(a,v))
const lerp=(a,b,t)=>a+(b-a)*t
const smoother=t=>t*t*t*(t*(6*t-15)+10)          // zero speed and zero acceleration at both ends
const RAD=Math.PI/180

// Centripetal Catmull-Rom through the points: it passes through every key and
// makes no loops between unevenly spaced ones. Ends are mirrored.
function catmull(points) {
  const n=points.length
  if (n===1) return ()=>points[0]
  const at=i=>i<0 ? points[0].map((v,k)=>2*v-points[1][k]) : i>=n ? points[n-1].map((v,k)=>2*v-points[n-2][k]) : points[i]
  const gap=(a,b)=>Math.max(1e-4,Math.sqrt(Math.hypot(...a.map((v,k)=>v-b[k]))))
  return u=>{                                     // u from 0 to n-1
    const i=clamp(Math.floor(u),0,n-2), p0=at(i-1), p1=at(i), p2=at(i+1), p3=at(i+2)
    const t0=0, t1=t0+gap(p0,p1), t2=t1+gap(p1,p2), t3=t2+gap(p2,p3), t=lerp(t1,t2,u-i)
    return p1.map((_,k)=>{
      const a1=lerp(p0[k],p1[k],(t-t0)/(t1-t0)), a2=lerp(p1[k],p2[k],(t-t1)/(t2-t1)), a3=lerp(p2[k],p3[k],(t-t2)/(t3-t2))
      const b1=lerp(a1,a2,(t-t0)/(t2-t0)), b2=lerp(a2,a3,(t-t1)/(t3-t1))
      return lerp(b1,b2,(t-t1)/(t2-t1))
    })
  }
}

// The same curve by distance travelled, so that the speed is set by the easing
// alone and not by where the keys happen to lie.
function byLength(points,steps=64) {
  const curve=catmull(points), n=points.length
  if (n===1) return {length:0,at:()=>points[0],beyond:()=>points[0],mark:()=>0}
  const total=(n-1)*steps, table=new Float64Array(total+1)
  let last=curve(0)
  for (let i=1;i<=total;i++) {
    const p=curve(i/steps)
    table[i]=table[i-1]+Math.hypot(...p.map((v,k)=>v-last[k]))
    last=p
  }
  const length=table[total]
  function at(s) {
    s=clamp(s,0,length)
    let lo=0, hi=total
    while (hi-lo>1) { const mid=(lo+hi)>>1; if (table[mid]<=s) lo=mid; else hi=mid }
    const span=table[hi]-table[lo]
    return curve((lo+(span ? (s-table[lo])/span : 0))/steps)
  }
  // Past the end the line goes straight on, for a camera that looks ahead of itself.
  const end=at(length), before=at(Math.max(0,length-.5)), run=Math.hypot(...end.map((v,k)=>v-before[k])) || 1
  const beyond=s=>s<=length ? at(s) : end.map((v,k)=>v+(v-before[k])/run*(s-length))
  // mark(i): the way from the first key to key i.
  return {length,at,beyond,mark:i=>table[clamp(i,0,n-1)*steps]}
}

// Share of the way after the share u of the time. The camera speeds up over the
// first `a` of the shot, cruises, and slows over the last `b` (0 = the cut falls
// into the motion). Speed and acceleration are continuous.
export function travel(u,a=.3,b=.3) {
  u=clamp(u,0,1)
  const ramp=x=>x*x*x*(1-x/2)                     // integral of smoothstep, 0..1 -> 0..1/2
  const cruise=1-a/2-b/2
  let s
  if (u<a) s=a*ramp(u/a)
  else if (u<=1-b) s=a/2+(u-a)
  else s=a/2+(1-a-b)+b*(.5-ramp((1-u)/b))
  return s/cruise
}

// A value that is set at some seconds of the shot: [[second, value], ...]. It
// rests at each key and changes smoothly between two of them.
export function track(keys,t) {
  if (t<=keys[0][0]) return keys[0][1]
  for (let i=1;i<keys.length;i++) {
    if (t>keys[i][0]) continue
    const [t0,v0]=keys[i-1], [t1,v1]=keys[i]
    return lerp(v0,v1,smoother((t-t0)/(t1-t0)))
  }
  return keys.at(-1)[1]
}
// A target by the second: [[second,[x,y,z]],...], y in the world. It moves on
// one smooth line through all of them, rests where two keys name the same
// point (and before the first and after the last) and passes the others
// without stopping. The way along that line is a cubic that never runs back
// (Fritsch and Carlson), so a look that follows it turns one way only.
function bySecond(keys) {
  const line=byLength(keys.map(key=>key[1])), n=keys.length
  const t=keys.map(key=>key[0]), s=keys.map((_,i)=>line.mark(i)), d=[], m=new Array(n).fill(0)
  for (let i=0;i<n-1;i++) d.push((s[i+1]-s[i])/(t[i+1]-t[i]))
  for (let i=1;i<n-1;i++) if (d[i-1]>0 && d[i]>0) {
    const a=2*(t[i+1]-t[i])+(t[i]-t[i-1]), b=(t[i+1]-t[i])+2*(t[i]-t[i-1])
    m[i]=(a+b)/(a/d[i-1]+b/d[i])
  }
  return second=>{
    if (second<=t[0]) return line.at(0)
    if (second>=t[n-1]) return line.at(line.length)
    let i=0
    while (second>t[i+1]) i++
    const h=t[i+1]-t[i], u=(second-t[i])/h, u2=u*u, u3=u2*u
    return line.at((2*u3-3*u2+1)*s[i]+(u3-2*u2+u)*h*m[i]+(3*u2-2*u3)*s[i+1]+(u3-u2)*h*m[i+1])
  }
}
// Directions by the second: [[second, yaw, pitch, roll],...] in degrees, on one smooth
// line through all of them. Yaw is written without jumps at 180.
function directions(keys) {
  const slope=(i,k)=>i<=0 || i>=keys.length-1 ? 0 : (keys[i+1][k]-keys[i-1][k])/(keys[i+1][0]-keys[i-1][0])
  return second=>{
    let i=0
    while (i<keys.length-2 && second>keys[i+1][0]) i++
    const h=keys[i+1][0]-keys[i][0], u=clamp((second-keys[i][0])/h,0,1), u2=u*u, u3=u2*u
    return [1,2,3].map(k=>(2*u3-3*u2+1)*keys[i][k]+(u3-2*u2+u)*h*slope(i,k)+(3*u2-2*u3)*keys[i+1][k]+(u3-u2)*h*slope(i+1,k))
  }
}
// A number, [from, to] over the whole shot, or keys by the second.
function value(spec,t,u,otherwise) {
  if (spec==null) return otherwise
  if (typeof spec==='number') return spec
  return Array.isArray(spec[0]) ? track(spec,t) : lerp(spec[0],spec[1],smoother(u))
}

// A shot that travels far names its speed by the second: [[second, m/s], ...].
// The way made good is the sum of it, and all speeds are scaled by one factor so
// that the last second ends exactly on the last key of the path.
function bySpeed(keys,seconds,length,step=1/240) {
  const count=Math.ceil(seconds/step), table=new Float64Array(count+1)
  for (let i=1;i<=count;i++) table[i]=table[i-1]+step*(track(keys,(i-1)*step)+track(keys,i*step))/2
  const scale=length/(table[count] || 1)
  return {
    scale,
    way(t) {
      const f=clamp(t,0,seconds)/step, i=Math.min(count-1,Math.floor(f))
      return scale*lerp(table[i],table[i+1],f-i)
    },
    speed:t=>scale*track(keys,clamp(t,0,seconds)),
  }
}

function prepare(shot) {
  if (shot.rail) return shot.rail
  const [a,b]=shot.ease ?? [.3,.3]
  const path=byLength(shot.path), aim=shot.aim ? byLength(shot.aim) : null
  const pace=shot.speed ? bySpeed(shot.speed,shot.seconds,path.length) : null
  const way=pace ? pace.way : t=>travel(t/shot.seconds,a,b)*path.length
  return shot.rail={path,aim,pace,way,gaze:shot.gaze ? bySecond(shot.gaze) : null,look:shot.look ? directions(shot.look) : null}
}

// Small slow drift of a camera on a crane arm. Off unless the shot asks for it.
function drift(t,amount,seed=0) {
  const w=(f,p)=>Math.sin(2*Math.PI*f*t+p+seed)
  return [amount*(.6*w(.13,0)+.4*w(.31,1.7)), amount*(.6*w(.17,2.1)+.4*w(.29,.4))]
}

// t in seconds from the first picture of the shot. base is added to the heights
// of the path: the ground level of a shot whose path is in metres above one
// level, 0 for a path that is in heights of the world already (the take:
// film-shots.js lays it on the ground levels the page reads).
//
// Where the camera looks, in this order:
// - look: in directions that are named by the second.
// - aim: at a target that moves on its own line.
// - ahead: level, toward the point that many metres further along its own way.
//   The climb of the path does not tilt it: a camera that rises looks on.
// - neither: along its own way, climb included.
// - gaze: at targets that are named by the second, in place of the above for
//   the share gazeShare of the way from one direction to the other (1 where
//   it is not given). A long take looks at one thing after another with it and
//   then lets go: the share falls to 0 and the camera looks where it flies.
// turn and tilt (degrees) are added to that.
export function pose(shot,t,base=shot.datum?.y ?? 0,{still=false}={}) {
  const {path,aim,way,gaze,look}=prepare(shot)
  t=clamp(t,0,shot.seconds)
  const u=shot.seconds ? t/shot.seconds : 1, s=way(t)
  const [x,h,z]=path.at(s)
  let yaw, pitch, bank=0
  if (look) [yaw,pitch,bank]=look(t).map(v=>v*RAD)
  else if (aim) {
    // The target moves on its own line with its own gentle easing.
    const [ax,ah,az]=aim.at(smoother(u)*aim.length), dx=ax-x, dy=ah-h, dz=az-z
    yaw=Math.atan2(-dx,-dz)
    pitch=Math.atan2(dy,Math.hypot(dx,dz))
  } else if (shot.ahead) {
    const [ax,,az]=path.beyond(s+shot.ahead)
    yaw=Math.atan2(-(ax-x),-(az-z))
    pitch=0
  } else {
    const e=.25, [nx,nh,nz]=path.at(Math.min(path.length,s+e)), [px,ph,pz]=path.at(Math.max(0,s-e))
    yaw=Math.atan2(-(nx-px),-(nz-pz))
    pitch=Math.atan2(nh-ph,Math.hypot(nx-px,nz-pz))
  }
  const share=gaze ? value(shot.gazeShare,t,u,1) : 0
  if (share>0) {
    const [gx,gy,gz]=gaze(t), dx=gx-x, dz=gz-z, toYaw=Math.atan2(-dx,-dz)
    yaw+=Math.atan2(Math.sin(toYaw-yaw),Math.cos(toYaw-yaw))*share
    pitch+=(Math.atan2(gy-base-h,Math.hypot(dx,dz))-pitch)*share
  }
  yaw+=value(shot.turn,t,u,0)*RAD
  pitch+=value(shot.tilt,t,u,0)*RAD
  if (shot.drift && !still) {
    const [dy,dp]=drift(t,shot.drift*RAD,shot.seed)
    yaw+=dy
    pitch+=dp
  }
  const fov=value(shot.fov,t,u,55), roll=value(shot.roll,t,u,0)*RAD+bank
  return {x,y:base+h,z,yaw,pitch:clamp(pitch,-1.47,1.47),roll,fov,u}
}

// Metres per second at that second, without measuring two poses.
export function speedAt(shot,t) {
  const {pace,way}=prepare(shot), e=1/240
  if (pace) return pace.speed(t)
  const a=clamp(t-e,0,shot.seconds), b=clamp(t+e,0,shot.seconds)
  return b>a ? (way(b)-way(a))/(b-a) : 0
}
export const railLength=shot=>prepare(shot).path.length

// The height a visitor would stand at under the camera, from the level of the
// keys before and behind it (floors, settle() of film-take.js). A film that goes
// into houses needs it: the walk asks the floor under its visitor which room he
// is in and what the floor mirrors.
export function standing(shot,t) {
  const {path,way}=prepare(shot), s=way(clamp(t,0,shot.seconds)), n=shot.floors.length
  let i=0
  while (i<n-2 && path.mark(i+1)<=s) i++
  const a=path.mark(i), b=path.mark(i+1)
  return lerp(shot.floors[i],shot.floors[i+1],b>a ? clamp((s-a)/(b-a),0,1) : 0)
}

// Vertical field of view on an upright screen: keep what the film frames to the
// sides as far as a lens of at most `most` degrees can.
export function uprightFov(fov,aspect,most=78) {
  if (aspect>=1) return fov
  const half=Math.atan(Math.tan(fov*Math.PI/360)*Math.min(16/9/aspect,3))*360/Math.PI
  return Math.max(fov,Math.min(most,half))
}

// What a shot asks of the viewer: fastest speed, acceleration, turn. Used by the
// test and by the author of a new shot.
export function measure(shot,dt=1/120) {
  const out={length:railLength(shot),speed:0,accel:0,climb:0,sink:0,yawRate:0,pitchRate:0,fovRate:0,jump:0}
  let p0=pose(shot,0,0,{still:true}), v0=0
  const wrap=a=>Math.atan2(Math.sin(a),Math.cos(a))
  for (let t=dt;t<=shot.seconds+1e-9;t+=dt) {
    const p=pose(shot,t,0,{still:true}), step=Math.hypot(p.x-p0.x,p.y-p0.y,p.z-p0.z), v=step/dt
    out.speed=Math.max(out.speed,v)
    if (t>2*dt) out.accel=Math.max(out.accel,Math.abs(v-v0)/dt)
    out.climb=Math.max(out.climb,(p.y-p0.y)/dt)
    out.sink=Math.max(out.sink,(p0.y-p.y)/dt)
    out.yawRate=Math.max(out.yawRate,Math.abs(wrap(p.yaw-p0.yaw))/dt/RAD)
    out.pitchRate=Math.max(out.pitchRate,Math.abs(p.pitch-p0.pitch)/dt/RAD)
    out.fovRate=Math.max(out.fovRate,Math.abs(p.fov-p0.fov)/dt)
    out.jump=Math.max(out.jump,step)
    p0=p; v0=v
  }
  return out
}
