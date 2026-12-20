import {BufferAttribute, Float16BufferAttribute, Vector3} from 'three'

// Local atlas UVs. The center column follows the four photographed midribs.
// The final strip contains the petiole and stays on the original triangles.
const rows = [0, .15625, .3125, .5, .6875, .84375, 1]
const ribs = [
  [.42, .40, .48, .483, .492, .5, .5],
  [.56, .57, .47, .527, .559, .5, .5],
  [.41, .40, .53, .570, .512, .5, .5],
  [.57, .58, .51, .511, .512, .5, .5],
]

// Called once on the anchored, full-density geometry shared by the avenue.
export function curveLowLeaves(g) {
  const src = g.attributes.position
  const low = []
  for (let i=0; i<src.count; i+=4) {
    if ((src.getY(i)+src.getY(i+1)+src.getY(i+2)+src.getY(i+3))*.25 < 2.65) low.push(i)
  }

  const old = g.index.array
  const indices = new Uint32Array(old.length + low.length*(6*6-1)*6)
  const count = src.count + low.length*(7*7-4)
  // Accumulate the new normals in floats. Packed Int8 loses the contributions
  // of the small triangles before they can be normalized.
  g.deleteAttribute('normal')
  for (const [name,a] of Object.entries(g.attributes)) {
    const size = count*a.itemSize
    const dst = a.isFloat16BufferAttribute
      ? new Float16BufferAttribute(size,a.itemSize)
      : new BufferAttribute(new a.array.constructor(size),a.itemSize,a.normalized)
    dst.array.set(a.array)
    g.setAttribute(name,dst)
  }
  const {position, uv, color, leafCell} = g.attributes
  const grid = new Uint32Array(49)
  const corners = new Uint32Array(4)
  const point = new Vector3()
  let read=0, write=0, next=src.count
  for (const base of low) {
    const start = base/4*6
    indices.set(old.subarray(read,start),write)
    write += start-read
    read = start+6

    // UE interleaves mirrored UVs, different diagonals and both windings.
    for (let i=base; i<base+4; i++) corners[uv.getX(i)+2*uv.getY(i)] = i
    const [a,b,c] = old.subarray(start,start+3)
    const flip = (uv.getX(b)-uv.getX(a))*(uv.getY(c)-uv.getY(a)) <
                 (uv.getY(b)-uv.getY(a))*(uv.getX(c)-uv.getX(a))
    const diagonal = [a,b,c].includes(corners[0]) && [a,b,c].includes(corners[3])
    const [origin,across,along,warp] = Array.from(corners,i=>new Vector3().fromBufferAttribute(src,i))
    across.sub(origin)
    along.sub(origin)
    warp.sub(origin).sub(across).sub(along)
    const width = across.length(), length = along.length()
    const up = new Vector3().crossVectors(across,along).normalize()
    if (up.y<0) up.negate()
    // Resolve gravity perpendicular to the midrib so vertical blades don't stretch.
    const down = new Vector3(0,-1,0).addScaledVector(along,along.y/(length*length))
    const phase = origin.x*19 + origin.y*37 + origin.z*13
    const rib = ribs[leafCell.getX(base)+2*leafCell.getY(base)]
    for (let j=0; j<=6; j++) {
      const v = rows[j]
      const t = Math.max(0,1-v/rows[5])
      const arch = Math.sin(Math.PI*t)
      const fold = .044 + .013*Math.cos(phase + 5*t)
      const twist = .024*Math.sin(phase + 6*t)
      for (let i=0; i<=6; i++) {
        const k = j*7+i
        const id = grid[k] = k<4 ? base+k : next++
        const x = 2*rows[i]-1
        uv.setXY(id,rows[i]+(1-Math.abs(x))*(rib[j]-.5),v)
        const u = uv.getX(id) // Use the same half-float coordinate as the GPU.
        const d = diagonal ? Math.min(u,v) : Math.max(0,u+v-1)
        point.copy(origin).addScaledVector(across,u).addScaledVector(along,v).addScaledVector(warp,d)
        // Raised central vein, folded lobes, slight torsion and a drooping tip.
        const curl = arch*(.015-fold*Math.abs(x)-.023*x*x+twist*x)
        point.addScaledVector(up,width*(curl-.032*t*t))
             .addScaledVector(down,length*(.078+.018*Math.sin(phase))*t*t)
        position.setXYZ(id,point.x,point.y,point.z)
        color.copyAt(id,color,base)
        leafCell.copyAt(id,leafCell,base)
      }
    }
    function triangle(i,j,k) {
      indices[write++] = grid[i]
      indices[write++] = grid[flip?k:j]
      indices[write++] = grid[flip?j:k]
    }
    for (let j=0; j<6; j++) for (let i=0; i<6; i++) {
      const k = j*7+i
      if (diagonal) {
        triangle(k,k+1,k+8)
        triangle(k,k+8,k+7)
      } else {
        triangle(k,k+1,k+7)
        triangle(k+1,k+8,k+7)
      }
    }
  }
  indices.set(old.subarray(read),write)
  g.setIndex(new BufferAttribute(indices,1))
  g.computeVertexNormals()
  g.boundingBox = g.boundingSphere = null
  return g
}
