import kinds from './joint-kinds.json' with {type:'json'}

// Most stones of the paving are one flat face each that reaches the middle of
// the joints around it (tools/campus/fewer/paving). The joint, the rounded edges
// beside it and their shade are drawn, by gpu-joints.js and by drawnJoint() in
// paver-finish.js. Lengths in joint-kinds.json are millimetres: half the way from
// top to top, width of the rounded edge. bed: about 0 where one looks at the sides
// of a deep joint, 1 where dark ground lies a few millimetres below, less than 0
// for joints filled with light sand. shallow: no sides to look at. unworn: stones
// whose edges have no chips and no dirt. The last number is 1 for a deep joint, and
// 2 more for unworn stones.
export const jointShapes=kinds.map(({half,run,bed,shallow,unworn})=>[half/1000,run/1000,bed,(shallow ? 0 : 1)+(unworn ? 2 : 0)])

// A tile with such stones counts their distances from this far beyond the joint.
export const jointStart=.01

// Weighed against pictures of the modelled joints in sun, sunset and night: what
// the pair [deep joint, dark ground] has of the stone's own colour, and how much of
// the light from around is missing in it and on the rounded edges.
export const joint={
  tone:[[.74,.68,.61],[.5,.42,.3]],
  dark:[.5,.85],
  dim:[-.1,.57],
  // The older drawing path has no shade between modelled stones: hardly any here.
  older:{dark:[.1,.25],dim:[0,.15]},
}
