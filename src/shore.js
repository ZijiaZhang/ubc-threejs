// The sea, its beaches, the bare cliffs and the floor of the wood above them.
// Everything is a function of the place on the map, the height over the sea and
// a few zone weights. Four computed reliefs (tools/shore/skins/reliefs.mjs) are
// loaded beside the scans that the ground shader already binds.
//
// Heights: the mean water level of the page is y = 0. The sea is a flat sheet
// at that height (surface kind 19). Its vertices carry the depth of the bed,
// and the shader paints the bed through the water. The beach (kind 9) starts
// at the same line with height 0, so one function covers both sides.
//
// Vertex attribute 'shore', four bytes, normalised:
//   x  on land forest floor, at sea depth of the bed below the sheet / DEPTH
//   y  cobble  z  clay  w  litter (weed, bark and sticks at the tide marks)
// Vertex attribute 'shade', four bytes, normalised, may be missing:
//   x  share of the sun that the ground itself lets through
//   y  .5 flat, less in hollows and at the foot of a bank, more on edges
// A mesh without it is open, deep sea.
export const DEPTH = 4

// Tide marks in metres over the sea. The bands shift by a few centimetres
// along the shore. Vancouver is about at mean sea level in this picture.
export const TIDE = { soaked:.16, damp:.92, wrack:1.42, storm:2.05 }


// ------------------------------------------------------------------- shore --
// Metres and slope gain of the reliefs: sand, stones, litter, bank.
export const RELIEF = { size:[4.2,3,2.4,5], gain:[.62,.34,.55,.62] }

// Colour of the dry sand by place, as albedo. The coast runs from the south to
// the east with a rising sum of its east and north metres.
// The sun of the page is warm, so the stored colour is a little cooler.
const albedo = (hex,k) => [16,8,0].map((b,i) => (((hex>>b&255)/255+.055)/1.055)**2.4*k*[.96,1,1.10][i])
export const SAND = { wreck:albedo(0xa69483,.70), north:albedo(0xb8aa96,.70), banks:albedo(0xafa190,.76), oasis:albedo(0xc9bba5,.72) }

