// A small z-buffer. Screen x and y are in pixels, s is larger for what is
// nearer and linear on the screen (minus the distance for a parallel view,
// one over it for a camera). Of two faces in one plane the earlier one stays, or
// the later one if tie.later is a small length, see "later" in shell.mjs.
export const tie={later:0}
export function paint(X,Y,S,index,from,to,W,H,depth,ids,offset=0,skip) {
  const {later}=tie
  for (let t=from;t<to;t++) {
    if (skip && skip[t]) continue
    const a=index[3*t], b=index[3*t+1], c=index[3*t+2]
    const ax=X[a], ay=Y[a], bx=X[b], by=Y[b], cx=X[c], cy=Y[c]
    const y0=Math.max(0,Math.ceil(Math.min(ay,by,cy)-.5)), y1=Math.min(H-1,Math.ceil(Math.max(ay,by,cy)-.5)-1)
    if (y0>y1) continue
    const det=(bx-ax)*(cy-ay)-(cx-ax)*(by-ay)
    if (det===0) continue
    const lo=Math.min(ax,bx,cx), hi=Math.max(ax,bx,cx)
    if (hi<=.5 || lo>=W-.5 || Math.ceil(lo-.5)>Math.ceil(hi-.5)-1) continue
    const sa=S[a], sx=((S[b]-sa)*(cy-ay)-(S[c]-sa)*(by-ay))/det, sy=((S[c]-sa)*(bx-ax)-(S[b]-sa)*(cx-ax))/det
    for (let y=y0;y<=y1;y++) {
      const py=y+.5
      let l=Infinity, r=-Infinity
      if ((ay<=py)!==(by<=py)) {const x=ax+(py-ay)*(bx-ax)/(by-ay); if (x<l) l=x; if (x>r) r=x}
      if ((by<=py)!==(cy<=py)) {const x=bx+(py-by)*(cx-bx)/(cy-by); if (x<l) l=x; if (x>r) r=x}
      if ((cy<=py)!==(ay<=py)) {const x=cx+(py-cy)*(ax-cx)/(ay-cy); if (x<l) l=x; if (x>r) r=x}
      const x0=Math.max(0,Math.ceil(l-.5)), x1=Math.min(W-1,Math.ceil(r-.5)-1)
      let k=y*W+x0, s=sa+sx*(x0+.5-ax)+sy*(py-ay)
      for (let x=x0;x<=x1;x++,k++,s+=sx) if (s>depth[k]-later) {
        depth[k]=s
        ids[k]=t+offset
      }
    }
  }
}

// A parallel view from azimuth and height, both in radians, just around the box.
export function parallel(box,azimuth,height,pixel) {
  const ca=Math.cos(azimuth), sa=Math.sin(azimuth), ch=Math.cos(height), sh=Math.sin(height)
  const right=[ca,0,-sa], to=[sa*ch,sh,ca*ch], up=[-sa*sh,ch,-ca*sh]
  let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity
  for (let i=0;i<8;i++) {
    const p=[box[i&1 ? 3 : 0],box[i&2 ? 4 : 1],box[i&4 ? 5 : 2]]
    const x=dot(p,right), y=dot(p,up)
    x0=Math.min(x0,x); x1=Math.max(x1,x); y0=Math.min(y0,y); y1=Math.max(y1,y)
  }
  const W=Math.ceil((x1-x0)/pixel)+6, H=Math.ceil((y1-y0)/pixel)+6
  return {right,up,to,pixel,x0:x0-3*pixel,y1:y1+3*pixel,W,H}
}

export const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]

export function project(view,position,n,out) {
  const {right:[a,b,c],up:[d,e,f],to:[g,h,i],pixel,x0,y1}=view, q=1/pixel
  const [X,Y,S]=out ?? [new Float64Array(n),new Float64Array(n),new Float64Array(n)]
  for (let k=0,j=0;k<n;k++,j+=3) {
    const x=position[j], y=position[j+1], z=position[j+2]
    X[k]=(a*x+b*y+c*z-x0)*q
    Y[k]=(y1-d*x-e*y-f*z)*q
    S[k]=g*x+h*y+i*z
  }
  return [X,Y,S]
}
