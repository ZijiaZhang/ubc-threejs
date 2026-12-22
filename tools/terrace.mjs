// Use the walking sampler on the loaded cells, including the last strip by
// the garden coping. The outer corners of the platform meet round tree wells.
export function sampleTerrace() {
  const {ground,view}=window.campus;
  function granite(u,v) {
    const hit=ground.sample(10.44009164+.88294759*u-.46947156*v,
                           -55.54872128-.46947156*u-.88294759*v);
    if (hit?.kind!==17) throw Error('Missing granite at '+u+', '+v);
    return hit.y;
  }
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
      record(granite(u,v));
    }
  }
  // Both adjacent Stair C tiles are in the initial walking zone here.
  // Check the full exposed lip, including both ends at the round wells.
  for (let i=0;i<=50;i++) for (let j=0;j<=71;j++) {
    const u=-71.5+i/10, v=-49.3+j/10;
    if (Math.abs(granite(u,v)-89.5)>.00001) throw Error('Uneven Stair C landing at '+u+', '+v);
  }
  if (Math.abs(granite(-61,-45)-84.5)>.00001) throw Error('Stair C lower court moved');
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
