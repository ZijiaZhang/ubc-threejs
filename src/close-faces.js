// Faces taken over by the shore collapse to a point. Their numbers stay, so
// that the light charts of the other faces still fit. ranges: [from,to,...] of
// source face numbers, ascending. Comes right after openGround.
export function closeFaces(data,ranges) {
  const {index,sources}=data, half=ranges.length/2
  const out=index.slice(), order=new Uint32Array(index.length/3)
  for (let t=0;t<order.length;t++) {
    const source=order[t]=sources ? sources[t] : t
    let a=0, b=half
    while (a<b) {
      const m=(a+b)>>1
      if (ranges[2*m+1]<=source) a=m+1
      else b=m
    }
    if (a<half && ranges[2*a]<=source) out[3*t+1]=out[3*t+2]=out[3*t]
  }
  data.index=out
  data.sources=order
}
