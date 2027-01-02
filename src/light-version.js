import {atlasVersion} from './ios-atlas-cells.js'

// Which bake of the detailed surface light this page shows. The page lists of
// the phones in ios-atlas-cells.js belong to one bake, and their number is the
// one that visitors get: v3 of 2026-12-27 with 15 cm cells, v4 the same after a ground repair.
// "?light-version=3" in the address shows the other one for comparing.
// It then reads the list of the whole campus, on a phone too, where the lists of
// pages in sight are missing: compare on a computer.
const versions=[3,4,5]
const asked=Number(new URLSearchParams(globalThis.location?.search).get('light-version'))
export const lightVersion=versions.includes(asked) ? asked : atlasVersion
export const otherLight=lightVersion!==atlasVersion

// v3 was made for the files as they are now. v2 is older than the thinned and
// joined street tiles: it needs the masks of props/thinned.bin and the
// coordinates that a changed tile names. Neither may touch v3.
export const currentTiles=lightVersion>=3

// A page of v3 covers nine times the area, so most tiles have a single one, and
// a list of the nearest pages means the nearest tiles. A computer keeps 64 of
// them (105 MB instead of 53): half of all places have their light complete to
// about 27 m, where 32 pages reach 8 m and v2 not one. Phones keep their number.
export const pageSlots=lightVersion>=3 ? 64 : 32

// v2 has black light on ground and slabs that lay under other paving when it was
// made. Such surfaces keep the light they have without a page (gpu-field.js and
// irradiance.js: `covered`). Once v3 has proved good, put false for it here.
export const hideCovered=true

// A reload that the page starts itself goes on with the same light.
export function keepLight(query) {
  if (otherLight) query.set('light-version',lightVersion)
  return query
}
