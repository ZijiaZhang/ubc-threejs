// Seven in the morning: the sun stands 15.6 degrees high over the houses in the
// east-north-east. Campus ground, walls and street things have light of their own
// for it (finishes/dawn, and packs beside those of the other times of day). What
// has none, the rooms, the beaches and the town around, keeps the light of day.
import { backup } from './light-files.js'
export const DAWN=[342,15.6]
export const stored=key=>key==='dawn' ? 'sun' : key
// Its files stand in a folder of their own, under the name of the evening.
export const file=(folder,key)=>key==='dawn' ? './finishes/dawn/'+folder+'/gold' : './finishes/'+folder+'/'+key
// The same for what lies with the fine light in the other repository (light-files.js).
export const far=(folder,key)=>backup(key==='dawn' ? 'dawn/'+folder+'/gold' : folder+'/'+key)
export const dawnSun=[1,.70,.40], dawnStrength=7
