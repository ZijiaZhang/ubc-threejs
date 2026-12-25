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

export const uniform=fast ? (...args)=>single(...args).setGroup(renderGroup) : single
export const uniformArray=fast ? (...args)=>list(...args).setGroup(renderGroup) : list
// three's own group for a uniform is the one per object.
export const ofObject=single
