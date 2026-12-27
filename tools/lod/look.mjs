// What a surface looks like in daylight, roughly, and how far two pictures differ.
const light=[.45,.75,.5].map(x=>x/Math.hypot(.45,.75,.5)), sky=[169,192,216]
export const linear=new Float32Array(256).map((_,i)=>(i/255)**2.2)
export const screen=x=>Math.max(0,Math.min(255,Math.round(255*x**(1/2.2))))
const curve=new Uint8Array(4096).map((_,i)=>{
  const x=i/512, y=x/(x+.6)*1.35
  return Math.min(255,Math.round(255*y**(1/2.2)))
})
const tone=x=>curve[Math.min(4095,Math.round(512*x))]
const step=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a))); return x*x*(3-2*x)}

// r g b linear, the class, the normal towards the eye, as the page turns it, and
// the direction to the eye.
// Two channels go into one number, with room for the sum of nine.
export function shade(r,g,b,kind,x,y,z,to,rg,ba,at) {
  const s=Math.max(0,x*light[0]+y*light[1]+z*light[2]), a=.65+.35*y
  if (kind===1) {
    const f=x*to[0]+y*to[1]+z*to[2], up=2*f*y-to[1], k=step(-.05,.4,up), m=.25+.6*(1-Math.min(1,Math.abs(f)))**3
    rg[at]=tone(r*.6*(1-m)+m*(.13+k*.37)) | tone(g*.6*(1-m)+m*(.14+k*.48))<<16
    ba[at]=tone(b*.6*(1-m)+m*(.13+k*.65)) | 255<<16
  } else {
    rg[at]=tone(r*(.42*a+1.25*s)) | tone(g*(.47*a+1.15*s))<<16
    ba[at]=tone(b*(.55*a+s)) | 255<<16
  }
}

// The first and last pixel of each row that shows anything, with a margin.
export function spans(ids,W,H) {
  const out=new Int32Array(2*H)
  for (let y=0;y<H;y++) {
    let a=y*W, b=a+W-1
    while (a<=b && ids[a]<0) a++
    while (b>=a && ids[b]<0) b--
    out[2*y]=a>b ? 1 : Math.max(1,a-y*W-1)
    out[2*y+1]=a>b ? 0 : Math.min(W-2,b-y*W+1)
  }
  return out
}

// The sum of three by three pixels. rg and ba hold a colour for each id.
const skyRG=sky[0] | sky[1]<<16, skyBA=sky[2]
let across=new Int32Array(0), across2=across
export function soften(ids,rg,ba,W,H,range,outU,outV) {
  if (across.length<W*H) {
    across=new Int32Array(W*H)
    across2=new Int32Array(W*H)
  }
  const u=across, v=across2
  for (let y=0;y<H;y++) {
    let x0=W, x1=0
    for (let q=Math.max(0,y-1);q<=Math.min(H-1,y+1);q++) if (range[2*q]<=range[2*q+1]) {
      x0=Math.min(x0,range[2*q])
      x1=Math.max(x1,range[2*q+1])
    }
    if (x0>x1) continue
    let k=y*W+x0, t=ids[k-1], a=t<0 ? skyRG : rg[t], c=t<0 ? skyBA : ba[t]
    t=ids[k]
    let b=t<0 ? skyRG : rg[t], d=t<0 ? skyBA : ba[t]
    for (let x=x0;x<=x1;x++,k++) {
      t=ids[k+1]
      const e=t<0 ? skyRG : rg[t], f=t<0 ? skyBA : ba[t]
      u[k]=a+b+e
      v[k]=c+d+f
      a=b; b=e; c=d; d=f
    }
  }
  for (let y=1;y<H-1;y++) for (let k=y*W+range[2*y], end=y*W+range[2*y+1];k<=end;k++) {
    outU[k]=u[k-W]+u[k]+u[k+W]
    outV[k]=v[k-W]+v[k]+v[k+W]
  }
}

// Sum of the three differences of the mean colours, and of what is missing.
export const apart=(a,b,c,d)=>(Math.abs((a&65535)-(c&65535))+Math.abs((a>>>16)-(c>>>16))
  +Math.abs((b&65535)-(d&65535))+Math.abs((b>>>16)-(d>>>16)))/9
