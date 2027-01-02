import openings from './open-ground.json' with {type:'json'}
import { openGround } from './cut-ground.js'

export const openingsOf=name=>openings.cells[name] ?? []

// The coarse grid that lies below the cells while a sector is being loaded.
// Its corners are 8 m apart, so it can rise above a floor that lies lower than
// the ground around it.
const base=[...new Set(Object.values(openings.cells).flat().map(q=>JSON.stringify(q)))].map(q=>JSON.parse(q))
export function openBase(xyz,ns,finish,index) {
  const data={xyz,ns,finish,index,paint:0}
  openGround(data,base)
  return data
}
