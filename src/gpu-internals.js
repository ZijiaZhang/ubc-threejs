// From the core that both builds of three.js share, so that this module can be
// read by code of either renderer without loading the other build.
import { REVISION } from 'three'

// Some remedies behind ?fast=1 stand in for functions inside three.js that are
// not part of its public interface. They were written against r187 and read
// line by line against it. With any other revision, or where a name they need is
// gone, the remedy is left out and three.js works the usual way.
export const r187=REVISION==='187'
export const has=(object,...names)=>!!object && names.every(name=>typeof object[name]==='function')
export function usual(what,error) {
  console.warn('?fast=1: '+what+' left out. It was written against the inside of three.js r187 and does not find it in r'+REVISION+'.',error ?? '')
  return false
}
