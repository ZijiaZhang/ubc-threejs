import { DataArrayTexture } from 'three'
import { buck, piper } from './fountain-jets.js'

// The site material already uses all 16 fragment samplers. Share its repeating foliage sampler, with independent filtering for each layer.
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

