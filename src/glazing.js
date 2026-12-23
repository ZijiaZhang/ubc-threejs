// Stable partition preserves the consecutive pairs of window triangles used
// by markWindows. Move only index triples, keeping the original vertices,
// bounds, and the full collision mesh (including transparent railings).
// Marks, one per triangle, move along with them.
export function separatePanels(g, colours, limit=g.index.count, ranges, marks) {
  const ids = g.index.array, finish = g.attributes.finish.array;
  const clear = [], tags = [];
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
      if (marks) tags.push(marks[i/3]);
    } else {
      if (write!==i) {
        ids[write]=ids[i];
        ids[write+1]=ids[i+1];
        ids[write+2]=ids[i+2];
        if (marks) marks[write/3]=marks[i/3];
      }
      write+=3;
    }
  }
  ids.set(clear,write);
  marks?.set(tags,write/3);
  return clear.length;
}

// Non-rectangular windows and doors have no sill/head coordinates. Project
// a recessed light through the glass in metres so the pattern stays fixed
// across streaming, ground-floor furniture tiles and distant building LODs.
export const nightGlazing = /* glsl */ `
  vec3 nightGlass(vec3 p, vec3 n, vec3 eye, float distanceM, bool clearPane) {
    float facing = clamp(abs(dot(n,eye)),0.,1.);
    if (clearPane) {
      // A little light in the edges of laminated glass. Both sides still
      // blend over the real geometry, including steps and handrails.
      float rim = pow(1.-facing,3.);
      return mix(vec3(.027,.018,.009),vec3(.052,.059,.066),rim);
    }
    // Diffuse roof lights, sloping panes and the ends of thick sheets.
    float vertical = 1.-smoothstep(.18,.68,abs(n.y));
    vec3 glow = vec3(.044,.032,.020);
    if (vertical>0.) {
      vec3 tangent = normalize(vec3(n.z,0.,-n.x));
      float along = dot(tangent,p);
      float bay = .5+.5*cos(.78*along+.37*p.y+.46*sin(.35*along));
      vec3 tint = mix(vec3(1.,.54,.255),vec3(.85,.81,.72),bay);
      float light = .064+.037*bay;
      if (distanceM<90.) {
        vec2 ray = vec2(dot(tangent,eye),eye.y)/max(.2,facing);
        vec2 wall = vec2(along,p.y) - ray*2.8;
        float curtain = smoothstep(.16,.82,cos((along-.34*ray.x)*1.57));
        float pool = .5+.5*cos(wall.x*1.8+.4*sin(wall.y*1.6));
        float shade = .78+.16*cos((along-.34*ray.x)*24.)*(1.-smoothstep(10.,40.,distanceM));
        float inside = (.047+.105*pool)*(.89+.24*smoothstep(.05,.45,-ray.y));
        light = mix(mix(inside,.056*shade,curtain*.75),light,smoothstep(32.,90.,distanceM));
      }
      glow = mix(glow,tint*light,vertical);
    }
    return glow*mix(.32,1.,smoothstep(.03,.64,facing));
  }
`;

// Move the marked triangles of a shell behind the rest and return how many
// indices stay. Marks are 1 for a pane drawn with its room and 2 for the old
// wall behind it. Vertices keep their order, so the light atlas still fits.
// A shell with clear glass has a draw group for each kind of it. Then the
// glass that stays comes first, and the opaque triangles stay side by side:
// userData.casting holds their start, how many remain, and how many there are.
export function setAside(g, marks) {
  const ids = g.index.array;
  if (ids.length!==3*marks.length) throw Error('The room does not belong to this shell');
  if (g.groups.length>1) {
    const old = ids.slice(), groups = g.groups.map(q=>({...q})), [solid,...glass] = groups;
    let write = 0;
    g.clearGroups();
    const copy = (group,gone)=>{
      const start = write;
      for (let i=group.start; i<group.start+group.count; i+=3) if (!!marks[i/3]===gone) {
        ids.set(old.subarray(i,i+3),write);
        write += 3;
      }
      if (write>start) g.addGroup(start,write-start,group.materialIndex);
    };
    for (const group of glass) copy(group,false);
    const start = write;
    copy(solid,false);
    const kept = write;
    copy(solid,true);
    g.userData.casting = [start,kept-start,write-start];
    for (const group of glass) copy(group,true);
    if (write!==ids.length) throw Error('The draw groups of this shell leave triangles out');
    return kept;
  }
  const aside = [];
  let write = 0;
  for (let i=0; i<marks.length; i++) {
    const [a,b,c] = [ids[3*i],ids[3*i+1],ids[3*i+2]];
    if (marks[i]) {aside.push(a,b,c); continue;}
    ids[write++]=a;
    ids[write++]=b;
    ids[write++]=c;
  }
  ids.set(aside,write);
  return write;
}
