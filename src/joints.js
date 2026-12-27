import kinds from './joint-kinds.json' with {type:'json'}

// Most stones of the paving are one flat face each that reaches the middle of
// the joints around it (tools/campus/fewer/paving). The joint, the rounded edges
// beside it and their shade are drawn, by gpu-joints.js and by drawnJoint() in
// paver-finish.js. Lengths in joint-kinds.json are millimetres: half the way from
// top to top, width of the rounded edge. bed: the colour in the joint, about 0 where
// one looks at the sides of the stones, 1 where dark ground lies a few millimetres
// below, up to 2 for an open gap, less than 0 for light sand. shade: how little of the sky
// the rounded edges see, less than 0 where they are paler than the top; without such
// edges, how much of the sky gets into the open gap. shallow: no
// sides to look at. unworn: stones whose edges have no chips and no dirt.
// The last number is 1 for a deep joint, 2 more for unworn stones, and the shade
// between .05 and .95.
export const jointShapes=kinds.map(({half,run,bed,shade,shallow,unworn})=>
  [half/1000,run/1000,bed,(shallow ? 0 : 1)+(unworn ? 2 : 0)+(shade+.6)/1.6*.9+.05])

// A tile with such stones counts their distances from this far beyond the joint.
export const jointStart=.01

// Weighed against pictures of the modelled joints in sun, sunset and night: what
// the pair [deep joint, dark ground] has of the stone's own colour, how much of the
// light from around is missing in the joint, there less for each step towards
// straight above, and, by the shade, on the rounded edges.
export const joint={
  tone:[[.74,.68,.61],[.5,.42,.3]],
  dark:[.85,.7],
  dim:[-.2,.57],
  // The older drawing path has no shade between modelled stones: hardly any here.
  older:{dark:[.1,.25],dim:[0,.15]},
}
