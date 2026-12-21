import { InterleavedBuffer, InterleavedBufferAttribute, MeshDepthMaterial, MeshDistanceMaterial } from 'three'
import { mobile } from './device.js'
import { gpuMode } from './gpu-mode.js'

// The exporter uses a 1/8192 m grid. Four unsigned shorts hold three
// 20-bit magnitudes, their signs and a marker. An absent fourth component
// means a normal Float32 mesh sharing the same surface material.
function encode(value) {
  const q=value*8192
  return q<0 || Object.is(q,-0) ? 0x100000-q : q
}

let depth, distance
export function packPositions(mesh) {
  // The node renderer does not run the GLSL decoder on either backend.
  // Keep the original Float32 positions before writing through their buffer.
  if (gpuMode) return
  const g=mesh.geometry, position=g.attributes.position, p=position.array
  // Validate the entire packet before writing through its Float32 view.
  // Edited meshes and out-of-range coordinates must stay at source precision.
  for (let i=0;i<p.length;i++) {
    if (Math.abs(p[i])>=128 || !Number.isInteger(p[i]*8192)) return
  }
  const words=new Uint16Array(p.buffer,p.byteOffset,4*position.count)
  for (let i=0,j=0;i<p.length;i+=3,j+=4) {
    // Read all three source values before overwriting the same storage.
    const x=encode(p[i]), y=encode(p[i+1]), z=encode(p[i+2])
    words[j]=x
    words[j+1]=y
    words[j+2]=z
    words[j+3]=0x8000 | (x>>>16) | ((y>>>16)<<5) | ((z>>>16)<<10)
  }
  const data=new InterleavedBuffer(words,4).onUpload(position.onUploadCallback)
  g.setAttribute('position',new InterleavedBufferAttribute(data,3,0))
  g.setAttribute('positionBits',new InterleavedBufferAttribute(data,1,3))
  // The stock shadow shaders also consume 'position' directly.
  if (!depth) {
    depth=new MeshDepthMaterial()
    distance=new MeshDistanceMaterial()
    depth.onBeforeCompile=distance.onBeforeCompile=decodePosition
  }
  mesh.customDepthMaterial=depth
  mesh.customDistanceMaterial=distance
}

export function decodePosition(shader) {
  if (!mobile || gpuMode) return
  shader.vertexShader='attribute highp float positionBits;\n'+shader.vertexShader.replace(
    '#include <begin_vertex>',`
    #include <begin_vertex>
    if (positionBits>=32768.) {
      highp int bits=int(positionBits);
      highp ivec3 top=ivec3(bits,bits>>5,bits>>10);
      highp vec3 magnitude=transformed+vec3(top&15)*65536.;
      transformed=magnitude*mix(vec3(1./8192.),vec3(-1./8192.),notEqual(top&16,ivec3(0)));
    }`)
}
