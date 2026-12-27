import kinds from './joint-kinds.json' with {type:'json'}

// Most stones of the paving are one flat face each that reaches the middle of
// the joints around it (tools/campus/fewer/paving). The joint, the rounded edges
// beside it and their shade are drawn, by gpu-joints.js and by drawnJoint() in
// paver-finish.js. Lengths in joint-kinds.json are millimetres: half the way from
// top to top, width of the rounded edge. bed: the colour in the joint, about 0 where
// one looks at the sides of the stones, 1 where dark ground lies a few millimetres
// below, up to 2 for a black gap, less than 0 for light sand, which below -1 lies so
// near the top that it sees the sky as well, at -2 all of it. shade: how little of
// the sky the rounded edges see, less than 0 where they are paler than the top.
// shallow: no sides to look at. unworn: edges without chips and dirt.
// The last number is 1 for a deep joint, 2 more for unworn stones, and the shade
// between .05 and .95.
export const jointShapes=kinds.map(({half,run,bed,shade,shallow,unworn})=>
  [half/1000,run/1000,bed,(shallow ? 0 : 1)+(unworn ? 2 : 0)+(shade+.6)/1.6*.9+.05])

// A tile with such stones counts their distances from this far beyond the joint.
export const jointStart=.01

// Weighed against pictures of the modelled joints in sun, sunset and night: what
// the pair [deep joint, dark ground] has of the stone's own colour; how much of the
// light from around is missing in the joint, there less for each step towards
// straight above unless the gap is black; the same on the rounded edges, by the shade;
// how steep these edges are, and the sides below them where one looks at them; how
// much of the sunlight does not find its way into a joint.
export const joint={
  tone:[[.74,.68,.61],[.5,.42,.3]],
  dark:[.9,1],
  dim:[-.3,.57],
  tilt:1.1,
  wall:1.2,
  sunk:.35,
  // The older drawing path has no shade between modelled stones: hardly any here,
  // and the ground in a shallow joint is nearly as light as the stone.
  older:{dark:[.1,.25],dim:[0,.15],shallow:.5},
}
