// Use the walking sampler on the loaded cells, including the last strip by
// the garden coping. The outer corners of the platform meet round tree wells.
export function sampleTerrace() {
  const {ground,view}=window.campus;
  let min=Infinity, max=-Infinity, samples=0;
  function record(y) {
    min=Math.min(min,y);
    max=Math.max(max,y);
    samples++;
  }
  for (let i=0;i<=99;i++) {
    const u=Math.min(-66.64,-76.5+i/10);
    for (let j=0;j<=77;j++) {
      const v=7.5+j/10;
      const hit=ground.sample(10.44009164+.88294759*u-.46947156*v,
                             -55.54872128-.46947156*u-.88294759*v);
      if (hit?.kind!==17) throw Error('Missing granite at '+u+', '+v);
      record(hit.y);
    }
  }
  const start=view.position.clone();
  record(start.y);
  for (let i=0;i<132;i++) {
    view.update(1/60,0,1,true);
    record(view.position.y);
  }
  const distance=view.position.distanceTo(start);
  view.stop();
  return {min,max,samples,distance};
}
