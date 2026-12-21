import * as T from 'three'

// A periodic 64 cm patch. RG stores the tilted, folded blade normal in
// texture space. B is linear shade and pigment, A the amount of new growth.
export function boxwoodMap() {
  const size = 512, mask = size - 1
  const pixels = new Uint8ClampedArray(4 * size * size)
  let seed = 7592743
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    return seed / 4294967296
  }
  for (let i = 0; i < pixels.length; i += 4) {
    pixels[i] = pixels[i+1] = 128
    pixels[i+2] = 30
  }

  function blade(x, y, angle, layer, fresh) {
    const c = Math.cos(angle), s = Math.sin(angle)
    const a = 12 + 10 * random(), b = a * (.38 + .22 * random())
    const bend = .42 * (random() - .5)
    const tilt = .71 * (random() - .5), roll = .49 * (random() - .5)
    const twist = .29 * (random() - .5)
    const fold = .05 + .16 * random()
    const value = 71 + 65 * layer + 63 * random()
    const dx = 1.37 * Math.sqrt(a*a*c*c + b*b*s*s)
    const dy = 1.37 * Math.sqrt(a*a*s*s + b*b*c*c)
    for (let j = Math.ceil(y-dy); j <= y+dy; j++) {
      for (let i = Math.ceil(x-dx); i <= x+dx; i++) {
        // Taper toward the stem and bow the midrib to either side.
        const u = ((i-x)*c + (j-y)*s) / a
        if (u*u > 1.6) continue
        const v = (((j-y)*c - (i-x)*s) / b - bend*u*u) / (1 + .21*u)
        const r = u*u + v*v
        if (r >= 1.6) continue
        const k = 4 * ((j & mask) * size + (i & mask))
        if (r > 1) {
          // Soft contact shadow on the leaves beneath this one.
          pixels[k+2] *= .64 + .6 * (r-1)
          continue
        }

        const side = Math.abs(v)
        const midrib = Math.max(0, 1 - side*b)
        const vein = u * 4.5 - side * (1.6 + side)
        const ribs = Math.max(0, 1 - 6 * Math.abs(vein-Math.round(vein)))
        const fleck = (Math.imul(k, 0x27d4eb2d) >> 27) * .45
        const along = tilt + .35*u + twist*v + fleck*.004
        const across = roll + twist*u + .36*v + (v > 0 ? fold : -fold) + ribs*.045
        pixels[k] = 127.5 + 127.5 * (c*along - s*across)
        pixels[k+1] = 127.5 + 127.5 * (s*along + c*across)
        pixels[k+2] = value * (.9 + .21*u - .10*side)
                     + (55 - 23*u) * midrib + 18*ribs + 26*Math.max(0, 9*r-8) + fleck
        pixels[k+3] = fresh + 32*u
      }
    }
  }

  // Paint lower shoots first. Opposite leaf pairs get progressively
  // younger along each stem. Wrapping writes preserves every edge crossing.
  for (let shoot = 0; shoot < 256; shoot++) {
    const cell = (shoot * 173) & 255
    const angle = random() * Math.PI * 2
    const x = 32 * ((cell & 15) + random()) - 17*Math.cos(angle)
    const y = 32 * ((cell >> 4) + random()) - 17*Math.sin(angle)
    const age = random() ** 2
    for (let pair = 0; pair < 3; pair++) {
      const cx = x + 11*pair*Math.cos(angle), cy = y + 11*pair*Math.sin(angle)
      for (let sign = -1; sign <= 1; sign += 2) {
        const turn = angle + sign * (.95 + .95*random() - .34*pair)
        blade(cx + 14*Math.cos(turn), cy + 14*Math.sin(turn), turn,
          shoot/256, 155*age + 32*pair + 36*random())
      }
    }
  }
  const map = new T.DataTexture(new Uint8Array(pixels.buffer), size, size)
  map.wrapS = map.wrapT = T.RepeatWrapping
  map.generateMipmaps = true
  map.minFilter = T.LinearMipmapLinearFilter
  map.magFilter = T.LinearFilter
  map.anisotropy = 4
  map.needsUpdate = true
  return map
}
