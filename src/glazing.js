// Stable partition preserves the consecutive pairs of window triangles used
// by markWindows. Move only index triples, keeping the original vertices,
// bounds, and the full collision mesh (including transparent railings).
export function separatePanels(g, colours, limit=g.index.count, ranges) {
  const ids = g.index.array, finish = g.attributes.finish.array;
  const clear = [];
  let write = 0;
  for (let i=0; i<ids.length; i+=3) {
    const j = ids[i]*4;
    // Buildings use surveyed swatches. The street furniture exporter sets
    // bit 7 only on free glass, before tinting loses the material identity.
    const panel = colours
      ? i<limit && finish[j+3]===1 && colours.has((finish[j]<<16)|(finish[j+1]<<8)|finish[j+2])
        && (!ranges || ranges.some(([a,b])=>i>=a*3 && i<b*3))
      : finish[j+3]===0x81;
    if (panel) {
      clear.push(ids[i],ids[i+1],ids[i+2]);
    } else {
      if (write!==i) {
        ids[write]=ids[i];
        ids[write+1]=ids[i+1];
        ids[write+2]=ids[i+2];
      }
      write+=3;
    }
  }
  ids.set(clear,write);
  return clear.length;
}
