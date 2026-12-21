const requested = new URLSearchParams(globalThis.location?.search).get('renderer');
export const gpuMode = requested === 'webgpu' || requested === 'webgl2';
export const engine = gpuMode ? requested : 'original';
