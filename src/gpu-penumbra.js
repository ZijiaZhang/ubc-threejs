import { Fn, float, reference, renderGroup, texture, vec2 } from 'three/tsl'

// Three turns five taps of the shadow map by a noise that never moves, which
// leaves every edge dotted. These four lie between the texels, weighted so that
// the hardware's own filter adds up to a smooth tent. It is as wide as the five
// were: the next size up reaches past the bias and draws stripes on the ground.
// Ignacio Castaño, Shadow Mapping Summary, 2013
const tent=part=>{
  const near=part.mul(-2).add(3).toVar(), far=part.mul(2).add(1).toVar()
  return [[near,part.negate().add(2).div(near).sub(1).toVar()],[far,part.div(far).add(1).toVar()]]
}

export const sunFilter=Fn(({depthTexture,shadowCoord,shadow})=>{
  const size=reference('mapSize','vec2',shadow).setGroup(renderGroup)
  const place=shadowCoord.xy.mul(size).add(.5).toVar(), corner=place.floor().sub(.5).toVar(), part=place.fract().toVar()
  const light=float(0).toVar()
  for (const [down,v] of tent(part.y)) for (const [across,u] of tent(part.x)) {
    const uv=corner.add(vec2(u,v)).div(size)
    light.addAssign(texture(depthTexture,uv).compare(shadowCoord.z).mul(across,down))
  }
  return light.div(16)
})
