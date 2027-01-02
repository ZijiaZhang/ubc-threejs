// The shade of the trees moves with the wind, though the picture of the sun's shadows stands still: drawing all trees into it anew at
// every step costs far too much. Instead a point in the shade asks where the twig that shades it would be without wind, and looks there.
// For that it must know how high over the foot of its tree that twig hangs. A sheet round the visitor says so, a number for every metre:
// 0 where no tree throws its shade, so the shade of a house keeps still. At the foot of a trunk nothing moves.
import { StorageBufferAttribute, Vector4 } from 'three/webgpu'
import { Fn, If, cameraPosition, float, int, mix, smoothstep, storage, vec2, vec3, vec4 } from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { toSun } from './leaf-light.js'
import { mobile } from './device.js'
import { air, crownShift } from './wind.js'

const N=192, HALF=N/2, STEP=10, LONG=70, MARGIN=1.6
export const shadeMoves=!mobile && new URLSearchParams(globalThis.location?.search ?? '').get('treeshade')!=='0'
const heights=new Float32Array(N*N), kinds=[]
const place=uniform(new Vector4(0,0,0,0)), sun=uniform(toSun)      // x and z of the first corner, the level the sheet lies at, 1 when it holds
let attribute=null, table=null, last=null
export function shadeOf(known) {
  if (shadeMoves) for (const {plants,form} of known) if (form[0]>2.5) kinds.push({plants,tall:form[0],wide:form[1]})
  last=null
}
const moved=({x,y,z})=>!last || Math.hypot(x-last.x,z-last.z)>STEP || Math.abs(y-last.y)>12 || last.sx!==toSun.x || last.sz!==toSun.z
// Called with every picture; works only after ten metres of way or when the sun has changed.
export function laySheet(at) {
  if (!shadeMoves || !attribute || !kinds.length || !moved(at)) return
  last={x:at.x,y:at.y,z:at.z,sx:toSun.x,sz:toSun.z}
  if (toSun.y<.08) {place.value.w=0;return}
  const x0=Math.round(at.x)-HALF, z0=Math.round(at.z)-HALF, level=at.y, flat=Math.hypot(toSun.x,toSun.z), cot=flat/toSun.y, ax=flat?-toSun.x/flat:1, az=flat?-toSun.z/flat:0
  heights.fill(0)
  for (const {plants,tall,wide} of kinds) for (const {row} of plants) {
    const high=Math.min(tall*row[3],60), r=wide*Math.hypot(row[4],row[5])+MARGIN, reach=Math.min(high*cot,LONG)+r
    // Where the foot lies on the sheet, looked at along the sun.
    const X=row[0]-x0+ax*cot*(row[1]-level), Z=row[2]-z0+az*cot*(row[1]-level)
    if (X<-reach || Z<-reach || X>N+reach || Z>N+reach) continue
    const ex=ax*(reach-r), ez=az*(reach-r), low=high*.22
    const i0=Math.max(0,Math.ceil(Math.min(X,X+ex)-r)), i1=Math.min(N-1,Math.floor(Math.max(X,X+ex)+r)), j0=Math.max(0,Math.ceil(Math.min(Z,Z+ez)-r)), j1=Math.min(N-1,Math.floor(Math.max(Z,Z+ez)+r))
    for (let j=j0;j<=j1;j++) for (let i=i0;i<=i1;i++) {
      const dx=i-X, dz=j-Z, u=dx*ax+dz*az, v=dx*-az+dz*ax, w2=r*r-v*v
      if (w2<=0) continue
      const w=Math.sqrt(w2), a=Math.max(low,(u-w)/cot), b=Math.min(high,(u+w)/cot)
      const h=b>a ? (a+b)/2 : Math.abs(v)<1.5 && u>0 && u/cot<low ? u/cot : 0, k=j*N+i
      if (h>heights[k]) heights[k]=h
    }
  }
  place.value.set(x0,z0,level,1)
  attribute.needsUpdate=true
}
// The point of the resting picture that holds the shade of `at` now.
export const restingShade=Fn(([at])=>{
  attribute??=new StorageBufferAttribute(heights,1)
  table??=storage(attribute,'float',N*N).toReadOnly()
  const out=vec3(at).toVar(), slant=sun.xz.div(sun.y.max(.08))
  If(place.w.mul(air.y).greaterThan(.001),()=>{
    const q=at.xz.sub(slant.mul(at.y.sub(place.z))).sub(place.xy).toVar(), low=q.floor().toVar(), part=q.sub(low)
    If(low.x.greaterThanEqual(0).and(low.y.greaterThanEqual(0)).and(low.x.lessThan(N-1)).and(low.y.lessThan(N-1)),()=>{
      const k=int(low.y).mul(N).add(int(low.x)).toVar(), tap=n=>table.element(k.add(n))
      const high=mix(mix(tap(0),tap(1),part.x),mix(tap(N),tap(N+1),part.x),part.y).toVar()
      If(high.greaterThan(.05),()=>{
        // The same swing as the crown's, with an even change from place to place in place of the noise: no picture is free here.
        const hard=at.x.mul(.061).add(at.z.mul(.037)).sub(air.z.mul(.23)).sin().mul(.45).add(at.x.mul(.023).sub(at.z.mul(.071)).add(air.z.mul(.11)).sin().mul(.3)).add(1.05)
        const here=vec4(.86,.51,hard,at.x.mul(.11).add(at.z.mul(.17))), twig=vec3(at.x.add(slant.x.mul(high)),high,at.z.add(slant.y.mul(high)))
        out.xz.subAssign(crownShift(twig,high,here).mul(smoothstep(60,90,cameraPosition.xz.sub(at.xz).length()).oneMinus()))
      })
    })
  })
  return out
})
