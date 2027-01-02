// Gardens and streets of the homes: lawns between green and
// dry, clover, daisies, fallen leaves, and what lies on the streets, from old
// asphalt with sealed cracks to curbs, slabs and brick drives.
// gpu-outer-paving.js holds the same.
//
// state: sky seen past the new houses, green (or age of asphalt), litter,
// wear of a lawn (or moss on stone). way: metres along and across.

// pitch along and across, half joint, bond, base colour, variation of a stone
export const LOOKS={
  31:[[2.4,9],.0042,0,[.300,.274,.226],.15],
  32:[[1.5,9],.0048,0,[.312,.281,.232],.11],
  34:[[.206,.104],.0027,.5,[.33,.255,.20],.20],
  35:[[3.1,3.4],.0065,0,[.33,.285,.225],.06],
  36:[[.66,.47],.0095,.38,[.185,.197,.200],.24],
  38:[[2.9,2.6],.0055,0,[.345,.330,.298],.07],
}
// Street asphalt in sunlight is neutral grey; the big roads in the woods are a little warmer. TARRY moves
// the map of sealed streets so that Kings Road is one of them and Knox Road is not.
export const ROAD_TINT=[3.15,3.20,3.24], BIG_TINT=[3.30,3.20,2.98], TARRY=[14.7,151]



