import { mobile } from './device.js'

// Every visitor may choose the small pictures of phones or the full ones of
// computers. Only the automatic choice depends on the device. Read once per
// page: the start menu reloads when this choice changes.
export const textureSizes=['auto','small','full']
export function textureChoice(params) {
  let saved
  try {saved=JSON.parse(localStorage.getItem('ubc-walk.display.v1'))} catch {}
  const value=params.get('textures')??saved?.textures
  return textureSizes.includes(value) ? value : 'auto'
}
export const loadedTextures=textureChoice(new URLSearchParams(globalThis.location?.search))
export const smallTextures=loadedTextures==='auto' ? mobile : loadedTextures==='small'
