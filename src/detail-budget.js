import { mobile } from './device.js'
import { gpuMode } from './gpu-mode.js'

// These are soft main-view targets in millions of triangles. Never cut a
// walking surface, shorten the skyline or remove an entire stand of trees.
export const minTarget=mobile?2:4, maxTarget=mobile?10:24
export const defaultTarget=mobile?6:14, targetStep=mobile ? .5 : 1
export function normalizeTarget(value) {
  if (!Number.isFinite(value)) return defaultTarget
  return Math.max(minTarget,Math.min(maxTarget,Math.round(value/targetStep)*targetStep))
}
export let triangleTarget=defaultTarget
// The old mobile distribution is the 4 M anchor. A stable per-preset
// distribution avoids visible LOD oscillation on frames with extra passes.
export let detail=0
export function setTarget(value) {
  triangleTarget=normalizeTarget(value)
  const baseline=mobile?4:14
  detail=gpuMode ? (triangleTarget-baseline)/(triangleTarget<baseline?baseline-minTarget:maxTarget-baseline) : 0
}
