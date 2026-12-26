// three keeps a uniform per object unless told otherwise, compares it for every
// draw call and uploads it once per object as soon as it changes. All of these
// hold one value for a whole picture (the camera's last position, the table of
// light pages, the time of day), so one copy per kind of material is enough.
// Values that differ between objects use onObjectUpdate and `ofObject`.
//
// Only with ?fast=1, see fast.js. Without it these are three's own two
// functions with nothing added: a uniform per object, as before.
import { renderGroup, uniform as single, uniformArray as list } from 'three/tsl'
import { fast } from './fast.js'

// three.js writes the uniforms of a shared group into a shader in the order of
// their nodes' numbers, and makes its own (the camera's) with the first shader
// of the visit. So a material made before that shader had a text of its own,
// and nothing made ready with it fitted the next material of the same kind.
// Ours are numbered behind all of three's, whenever they are made.
let later=1e9
function ours(node) {
  node.id=later++
  return node.setGroup(renderGroup)
}
export const uniform=fast ? (...args)=>ours(single(...args)) : single
export const uniformArray=fast ? (...args)=>ours(list(...args)) : list
// three's own group for a uniform is the one per object.
export const ofObject=single
// A number that differs between the materials of one kind, a height or how clear
// a pane is. Written into the shader it gave each material a shader and a
// pipeline of its own. With ?fast=1 it is a uniform and they share one.
export const given=fast ? single : value=>value
