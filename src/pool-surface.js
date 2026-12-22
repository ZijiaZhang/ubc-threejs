import { DataArrayTexture } from 'three'
import { buck, piper } from './fountain-jets.js'

// The live WebGL site material already uses all 16 fragment samplers. Share
// its repeating foliage sampler, with independent filtering for each layer.
export function siteSurfaceMap(leaves) {
  const {width:n,data}=leaves.image
  const bytes=new Uint8Array(data.length*2)
  bytes.set(data)
  const pixels=new Uint8ClampedArray(bytes.buffer,data.length)
  pixels.fill(128)
  const wave=new Float32Array(n)
  for (let i=0;i<n;i++) wave[i]=Math.sin(2*Math.PI*i/n)
  const mask=n-1
  // RG stores the slopes of a periodic wave field. Integer wave vectors
  // preserve both height and slope across the seam of the texture.
  const modes=[]
  for (let i=0;i<26;i++) {
    const a=2.399963*i, k=7+i*1.08
    const x=Math.round(k*Math.cos(a)), y=Math.round(k*Math.sin(a))
    modes.push([x,y,(i*i*79+13*i)&mask,18*x/k,18*y/k])
  }
  const row=new Float32Array(n*2)
  // The shortest mode still has eight samples per period at half size.
  // Interpolate only RG. The splash channels use the full grid.
  for (let y=0;y<n;y+=2) {
    row.fill(0)
    for (const [dx,dy,phase,gx,gy] of modes) {
      for (let x=0,t=dy*y+phase;x<n;x+=2,t+=2*dx) {
        const s=wave[t&mask]
        row[x*2]+=gx*s
        row[x*2+1]+=gy*s
      }
    }
    for (let x=0,j=y*n*4;x<n;x+=2,j+=8) {
      const next=((x+2)&mask)*2
      pixels[j]=128+row[2*x]
      pixels[j+1]=128+row[2*x+1]
      pixels[j+4]=128+.5*(row[2*x]+row[next])
      pixels[j+5]=128+.5*(row[2*x+1]+row[next+1])
    }
  }
  for (let y=1;y<n;y+=2) {
    let j=y*n*4, k=((y+1)&mask)*n*4
    for (let x=0;x<n;x++,j+=4,k+=4) {
      pixels[j]=.5*(pixels[j-4*n]+pixels[k])
      pixels[j+1]=.5*(pixels[j-4*n+1]+pixels[k+1])
    }
  }
  // BA stores the two quadratures of the overlapping nozzle waves. Rotate
  // the phase on the GPU instead of looping over 42 jets for every pixel.
  function emitter(cx,cy,spacing,seed) {
    // Several landing points around each spout break the concentric fronts
    // into short intersecting arcs. The wind field advects them further.
    for (let i=0;i<5;i++) {
      const a=seed+2.4*i, r=(.12+.04*i)/spacing
      splash(cx+r*Math.cos(a),cy+r*Math.sin(a),spacing,seed+i*3.72)
    }
  }
  function splash(cx,cy,spacing,seed) {
    const span=Math.ceil(1.48/spacing)
    const frequency=21+5*Math.sin(seed)
    for (let y=Math.floor(cy)-span;y<=cy+span;y++) for (let x=Math.floor(cx)-span;x<=cx+span;x++) {
      const d=Math.sqrt((x+.5-cx)**2+(y+.5-cy)**2)*spacing
      if (d>=1.48) continue
      const j=(x+y*n)*4
      const w=48*(1-d/1.48)**2
      const phase=Math.round((d*frequency+seed)*n/(2*Math.PI))
      pixels[j+2]+=w*wave[(phase+n/4)&mask]
      pixels[j+3]+=w*wave[phase&mask]
    }
  }
  // Martha Piper Plaza, three incomplete measured arcs. The right-hand
  // strip contains the three outlets at the octagonal Buck Fountain.
  piper.heads.forEach(([x,z],i)=>emitter(160+x/.06,160+z/.06,.06,i*2.37+6.24))
  buck.heads.forEach(([x,z],i)=>emitter(416+(buck.x+x-29.683)/.068,160+(buck.z+z+45.451)/.068,.068,[.4,1.7,3.2][i]))
  const map=new DataArrayTexture(bytes,n,n,2)
  map.wrapS=leaves.wrapS
  map.wrapT=leaves.wrapT
  map.minFilter=leaves.minFilter
  map.magFilter=leaves.magFilter
  map.anisotropy=leaves.anisotropy
  map.generateMipmaps=true
  map.needsUpdate=true
  return map
}

export const poolShader=/* glsl */ `
  vec4 currentAt(vec2 uv,float mip) {
    return textureLod(siteDetail,vec3(uv,1.),mip) - vec4(128./255.);
  }
  // Terraces drain east along the rotated campus axis. The Longhouse
  // spill runs south. Include height in the projection so a vertical
  // sheet moves down the wall rather than stretching one row of texels.
  vec2 spillUv(vec3 p) {
    vec2 run=p.x<0. ? vec2(0.,1.) : vec2(.883,-.469);
    return p.xz-run*(.79*p.y+1.05*seconds);
  }
  // Different headings, scales and speeds keep the surface from moving
  // like one sheet. Filter short crests before they fall below a pixel.
  void poolSurface(vec3 p, bool buck, vec3 eye, inout vec3 tint, out vec2 tilt, out float rough) {
    vec2 plaza=p.xz-vec2(72.3015,228.8995), disc=p.xz-vec2(76.6755,228.3065);
    bool piper=dot(plaza,plaza)<86. && abs(p.y-91.862)<.015;
    bool calm=dot(disc,disc)<2.9 && abs(p.y-91.996)<.015;
    vec2 local=buck ? p.xz-vec2(29.683,-45.451) : plaza;
    float pixel=.00125*dot(eye,eye)/max(abs(eye.y),.14*length(eye));
    float lod=max(0.,log2(max(.001,pixel)*53.));
    // The survey's #496664 steps and #7f99xx cascades have higher
    // linear red than the #375564 channels and #385b58 reflecting pool.
    bool spill=tint.r>.049;
    vec2 waterUv=spill ? spillUv(p) : p.xz;
    vec2 a=currentAt(waterUv*.103+seconds*vec2(-.019,.013),lod).rg;
    vec2 b=currentAt(waterUv.yx*.241+seconds*vec2(.031,.017)+a*.021,lod+1.).gr;
    vec2 c=currentAt(waterUv*.476+seconds*vec2(.025,-.036)+b*.013,lod+2.).rg;
    tilt=a*.093+b*.078+c*.042;
    rough=.152+.055*smoothstep(.009,.06,pixel);
    if (!buck && !piper && !calm) {
      // The survey preserves the local gradient of the small rills.
      // Wind occasionally wrinkles still ponds, channels stay active.
      float flow=spill ? 1. : min(1.,length(vPlane.xz)*11.);
      float gust=smoothstep(.11,.55,length(a+.66*b));
      tilt*=.34+.48*gust+.52*flow;
      rough+=.073*flow-.016;
      tint=tint*(.67+.22*gust)+vec3(.023,.048,.051)*flow*gust;
      return;
    }
    float edge=min(9.1875-length(plaza),length(disc)-1.918);
    if (buck) {
      vec2 d=abs(vec2(dot(local,vec2(.88294759,-.46947156)),dot(local,vec2(.46947156,.88294759))));
      edge=min(min(3.75-d.x,5.85-d.y),dot(vec2(3.75,4.55)-d,vec2(.6306,.7761)));
    }
    if (calm) {
      edge=min(1.661-length(disc),length(disc)-.418);
      tilt*=.20;
      rough=.118;
    } else {
      vec2 at=(buck ? vec2(416.,160.)+local/.068 : vec2(160.)+local/.06)+1.18*a+.63*b;
      float phase=seconds*6.15+.84*a.x+.55*b.y;
      vec2 spin=vec2(cos(phase),sin(phase));
      vec2 d=vec2(.65,0.);
      vec2 dx=currentAt((at+d)/512.,0.).ba-currentAt((at-d)/512.,0.).ba;
      vec2 dz=currentAt((at+d.yx)/512.,0.).ba-currentAt((at-d.yx)/512.,0.).ba;
      tilt+=vec2(dot(dx,spin),dot(dz,spin))*.135*(1.-smoothstep(.026,.105,pixel));
    }
    // Approximate refraction into a shallow lined pool. Keep the grain
    // fixed to the bed and move the light with the changing surface.
    float shoal=1.-smoothstep(.025,1.15,edge);
    vec2 bed=p.xz-eye.xz/max(length(eye),.001)*(.23-.15*shoal)+tilt*.25;
    vec3 stoneBed=textureLod(stone,bed/2.7,lod+1.).rgb/stoneMean;
    float caustic=smoothstep(.18,.57,length(a-b+.54*c));
    vec3 deep=mix(vec3(.014,.062,.076),tint,.24);
    tint=mix(deep,vec3(.074,.148,.12),shoal*.76);
    tint*=mix(vec3(1.),clamp(stoneBed,.45,1.65),.28+.19*shoal);
    tint*=(.89+.31*caustic)*(.55+.45*smoothstep(.0,.15,edge));
  }
`
