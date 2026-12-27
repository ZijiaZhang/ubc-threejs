// Skins of many small pieces with nothing behind them that could take their
// colour: a screen of stone strips before a band of windows, a roof of tiles on
// battens. They become a few rectangles.
import {frameOf,picture} from './plane.mjs'

const thick=.12, texel=.05, step=2
// What a square metre of such a skin is worth even where it hardly differs from what
// lies behind it, in the shade for example: or else it would have holes there.
const whole=.03

export function panels(s,o,{members,missing}) {
  const {position:p,corners,face,first}=s, planes=[], found=[]
  const buckets=new Map()
  // The large ones first, they have the better normals.
  members.sort((a,b)=>s.size[b]-s.size[a])
  for (const q of members) {
    const t=first[q], n=[face[3*t],face[3*t+1],face[3*t+2]], v=3*corners[3*t], x=[p[v],p[v+1],p[v+2]], at=n[0]*x[0]+n[1]*x[1]+n[2]*x[2]
    const key=n.map(c=>Math.round(3*c)).join()
    let list=buckets.get(key), best
    if (!list) buckets.set(key,list=[])
    for (const plane of list) {
      const d=plane.n[0]*n[0]+plane.n[1]*n[1]+plane.n[2]*n[2], h=plane.n[0]*x[0]+plane.n[1]*x[1]+plane.n[2]*x[2]
      if (d>.985 && Math.abs(h-plane.at)<thick) {best=plane; break}
    }
    if (!best) list.push(best={n,at,sides:[],gain:0,top:at}), planes.push(best)
    best.sides.push(q)
    best.gain+=missing[q]
  }
  for (const plane of planes) {
    if (plane.gain<6*o.least || plane.sides.length<4) continue
    const frame=frameOf(plane.n), {right,up,n}=frame, own=new Uint8Array(s.sides)
    let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity,top=-Infinity,low=Infinity
    for (const q of plane.sides) {
      own[q]=1
      for (const t of s.of(q)) for (let k=0;k<3;k++) {
        const v=3*corners[3*t+k], x=p[v]*right[0]+p[v+1]*right[1]+p[v+2]*right[2], y=p[v]*up[0]+p[v+1]*up[1]+p[v+2]*up[2], h=p[v]*n[0]+p[v+1]*n[1]+p[v+2]*n[2]
        x0=Math.min(x0,x); x1=Math.max(x1,x); y0=Math.min(y0,y); y1=Math.max(y1,y); top=Math.max(top,h); low=Math.min(low,h)
      }
    }
    if ((x1-x0)*(y1-y0)<.2) continue
    const fine=Math.max(texel,Math.sqrt((x1-x0)*(y1-y0)/2e5))
    const {ids,W,H}=picture(s,frame,low,[x0,y0,x1,y1],fine,top-low+.02,.02,t=>own[s.side[t]])
    // Close the joints: a gap of two points with something on both sides.
    const mask=new Uint8Array(W*H)
    for (let k=0;k<mask.length;k++) mask[k]=ids[k]>=0 ? 1 : 0
    const fill=(k,d)=>{if (!mask[k] && ids[k-d]>=0 && (ids[k+d]>=0 || ids[k+2*d]>=0)) {mask[k]=2; if (ids[k+d]<0) mask[k+d]=2}}
    for (let y=0;y<H;y++) for (let x=1;x<W-2;x++) fill(y*W+x,1)
    for (let y=1;y<H-2;y++) for (let x=0;x<W;x++) fill(y*W+x,W)
    const points=new Map()
    for (const t of ids) if (t>=0) points.set(s.side[t],(points.get(s.side[t]) ?? 0)+1)
    // Cells of 10 cm, full where most of their points are. A screen of tiles with open
    // joints is one skin too: there the half metre around has to be covered for the most part.
    const cw=Math.ceil(W/step), ch=Math.ceil(H/step), full=new Uint8Array(cw*ch), share=new Float32Array(cw*ch), worth=new Float64Array(cw*ch)
    for (let y=0;y<ch;y++) for (let x=0;x<cw;x++) {
      let solid=0, seen=0, all=0, gain=0
      for (let j=step*y;j<Math.min(H,step*y+step);j++) for (let i=step*x;i<Math.min(W,step*x+step);i++) {
        const t=ids[j*W+i]
        all++
        if (mask[j*W+i]) solid++
        if (t>=0) {seen++; gain+=missing[s.side[t]]/points.get(s.side[t])+whole*fine*fine}
      }
      share[y*cw+x]=solid/all
      worth[y*cw+x]=gain
    }
    for (let y=0;y<ch;y++) for (let x=0;x<cw;x++) {
      const own=share[y*cw+x]
      let sum=0, all=0
      if (own>.1 && own<=.5) for (let j=Math.max(0,y-2);j<=Math.min(ch-1,y+2);j++) for (let i=Math.max(0,x-2);i<=Math.min(cw-1,x+2);i++) {sum+=share[j*cw+i]; all++}
      full[y*cw+x]=own>.5 || sum>.55*all && all ? 1 : 0
    }
    for (let round=0;round<300;round++) {
      // The rectangle worth most, with the heights of full cells in each row.
      const tall=new Int32Array(cw+1), sums=new Float64Array((cw+1)*(ch+1))
      for (let y=0;y<ch;y++) for (let x=0,row=0;x<cw;x++) {
        row+=worth[y*cw+x]
        sums[(y+1)*(cw+1)+x+1]=sums[y*(cw+1)+x+1]+row
      }
      let best=0, rect
      for (let y=0;y<ch;y++) {
        const stack=[]
        for (let x=0;x<=cw;x++) {
          tall[x]=x<cw && full[y*cw+x] ? tall[x]+1 : 0
          let left=x
          while (stack.length && stack.at(-1)[0]>=tall[x]) {
            const [h,from]=stack.pop()
            left=from
            if (!h) continue
            const a=from, b=y+1-h, c=x, d=y+1, w=cw+1, gain=sums[d*w+c]-sums[b*w+c]-sums[d*w+a]+sums[b*w+a]
            if (gain>best) {best=gain; rect=[a,b,c,d]}
          }
          stack.push([tall[x],left])
        }
      }
      if (!rect || best<3*o.least) break
      const [a,b,c,d]=rect
      let seen=0, all=0
      for (let y=b;y<d;y++) for (let x=a;x<c;x++) {full[y*cw+x]=0; worth[y*cw+x]=0}
      const heights=[]
      for (let j=step*b;j<Math.min(H,step*d);j++) for (let i=step*a;i<Math.min(W,step*c);i++) {
        all++
        const t=ids[j*W+i]
        if (t<0) continue
        seen++
        if (seen%7===0) heights.push(t)
      }
      if (seen<.5*all) continue
      // Low among them: on a phone the far version shades the near one.
      const levels=heights.map(t=>{const v=3*corners[3*t]; return p[v]*n[0]+p[v+1]*n[1]+p[v+2]*n[2]}).sort((a,b)=>a-b)
      const q=[x0+step*a*fine,y0+step*b*fine,Math.min(x1,x0+step*c*fine),Math.min(y1,y0+step*d*fine)]
      found.push({frame,at:levels[Math.floor(levels.length*.15)] ?? plane.at,rect:q})
    }
  }
  return found
}
