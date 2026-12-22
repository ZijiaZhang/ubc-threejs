const requested = new URLSearchParams(globalThis.location?.search).get('renderer');
export const autoRenderer = !['original','webgl2','webgpu'].includes(requested);
// Don't open an adapter or load Three.js just to display the menu.
export const engine = autoRenderer
  ? (typeof globalThis.navigator?.gpu?.requestAdapter === 'function' ? 'webgpu' : 'original')
  : requested;
export const gpuMode = engine !== 'original';
export class WebGPUUnavailable extends Error {}
