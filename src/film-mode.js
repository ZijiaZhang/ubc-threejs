import { fast } from './fast.js'

// Is the demo film on the page? entry.js says so, from the moment a film is
// asked for until the page is the walk's again.
//
// The film is the walk itself with a camera on a rail, and on a slow line the
// walk's order of loading spoilt it: the search for what is in view stood
// still while the area around the visitor was on its way, a transfer that hung
// held one of two places for good, small fittings went before the large tile
// they stand on, and ground whose light page was baked under paving turned
// black while that paving was late. The cures of these are on for as long as a
// film is on the page. On a walk they are on only with ?fast=1 (fast.js),
// where they are compared like the other remedies: each is written as
// `mended() && ...` beside the code it replaces, and without the switch and
// without a film none of them runs.
let on=false
export function filmMode(value) {
  on=!!value
}
export const mended=()=>fast || on

// What main.js says of the camera while the film has it (stage.take, stage.aloft):
// - filmed: the film has the camera, so nobody stands on the ground and no
//   tile that is drawn only has to be fetched again with faces to walk on;
// - flying: it flies, so nobody walks under it either, and the rings a walker
//   gets around his feet (street tiles, near light pages, ground floors) are
//   not asked for. What its camera sees still is.
let camera=false, flight=false
export function filmCamera(has,flies=false) {
  camera=!!has
  flight=camera && !!flies
}
export const filmed=()=>camera, flying=()=>flight
