import * as T from 'three'

// A twilight sky in linear radiance. The horizon keeps a narrow trace of
// western light. Clouds project onto a high layer and wrap across longitude.
export function twilight() {
  const w=1536,h=w/2,pi=Math.PI
  const pixels=new Uint16Array(w*h*4)
  const half=T.DataUtils.toHalfFloat,one=half(1)
  let seed=20260715
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223)>>>0)/4294967296
  const table=Float32Array.from({length:65536},random)
  const lerp=(a,b,t)=>a+(b-a)*t
  const smooth=t=>t*t*(3-2*t)
  function noise(x,y) {
    const i=Math.floor(x),j=Math.floor(y)
    const u=smooth(x-i),v=smooth(y-j)
    const a=(j&255)*256,b=((j+1)&255)*256,l=i&255,r=(i+1)&255
    return lerp(lerp(table[a+l],table[a+r],u),lerp(table[b+l],table[b+r],u),v)
  }
  const dx=[],dz=[]
  for(let x=0;x<w;x++){
    const az=((x+.5)/w-.5)*2*pi
    dx.push(Math.cos(az))
    dz.push(Math.sin(az))
  }
  for(let y=0,p=0;y<h;y++) {
    const alt=pi*(.5-(y+.5)/h),s=Math.max(0,Math.sin(alt))
    const radius=1.75*Math.cos(alt)/(.084+s)
    const horizon=Math.exp(-s*4.6),low=Math.exp(-s*12)
    const ground=T.MathUtils.smoothstep(-alt,.003,.13)
    for(let x=0;x<w;x++,p+=4) {
      const west=Math.max(0,dx[x])
      const ember=low*west**5
      const u=radius*dx[x]+2,v=radius*dz[x]*2.25+47
      let cloud=0
      if(alt>0) {
        const cover=noise(u,v)*.5+noise(u*2.15,v*2.15)*.25+noise(u*4.4,v*4.4)*.14+
          noise(u*9,v*9)*.07+noise(u*19,v*19)*.04
        cloud=T.MathUtils.smoothstep(cover,.5,.765)*T.MathUtils.smoothstep(s,0,.14)
      }
      // Subtle extinction and a faint warm underside from the city.
      const trans=1-.58*cloud
      const r=(.035+.34*horizon+.27*low+1.52*ember)*trans+cloud*(.18+.26*ember)
      const g=(.103+.63*horizon+.20*low+.40*ember)*trans+cloud*.215
      const b=(.336+1.08*horizon+.39*Math.exp(-((s-.17)**2)/.048))*trans+cloud*.29
      pixels[p]=half(lerp(r,.081,ground))
      pixels[p+1]=half(lerp(g,.075,ground))
      pixels[p+2]=half(lerp(b,.073,ground))
      pixels[p+3]=one
    }
  }
  const texture=new T.DataTexture(pixels,w,h,T.RGBAFormat,T.HalfFloatType)
  texture.flipY=true
  texture.mapping=T.EquirectangularReflectionMapping
  texture.minFilter=texture.magFilter=T.LinearFilter
  texture.colorSpace=T.LinearSRGBColorSpace
  texture.needsUpdate=true
  return texture
}
