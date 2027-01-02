// How strong the graphics chip is: a card of its own (all near leaves to 110 m) or one that shares the memory of the
// computer, as every Mac does (an M1 Pro needed 186 ms a frame for that and Safari closed the page, 2026-12-30).
// ?power=full or ?power=light decides by hand.
import { mobile } from './device.js'
const asked=new URLSearchParams(globalThis.location?.search ?? '').get('power')
let info={}, most=0
if (!mobile) try { const a=await navigator.gpu?.requestAdapter({powerPreference:'high-performance'});info=a?.info ?? {};most=a?.limits.maxStorageBufferBindingSize ?? 0 } catch {}
// Chips that draw in tiles, as those of phones and of every Mac: a shader that can discard switches off their removal of hidden pixels.
export const tiled=mobile || (new URLSearchParams(globalThis.location?.search ?? '').get('chip')??info.vendor)==='apple'
export const strong=!mobile && (asked ? asked==='full' : /^(lovelace|ampere|turing|blackwell|rdna-[234])/.test(info.architecture ?? '') && /nvidia|amd/.test(info.vendor ?? ''))
// The table of shoots at hand (nitobe.js) is larger than the 128 MB every browser allows unasked.
export const limits=strong && most>=2**28 ? {maxStorageBufferBindingSize:2**28} : {}
