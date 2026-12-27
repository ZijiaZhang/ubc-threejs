// Buildings for Blender and back, for far versions that somebody makes by hand.
//
//   node tools/lod/glb.mjs FRAS near.glb                      the near version
//   node tools/lod/glb.mjs FRAS far.glb --built <folder>      the far version of a folder
//        --from <folder>   the published site data, public/ unless told otherwise
//   node tools/lod/glb.mjs small hand/FRAS.glb                as hand/FRAS.bin for the repository
//
// Export from Blender as glTF binary with "+Y up", normals and materials, and
// name the file in tools/lod/buildings.json: "FRAS": {"hand": "hand/FRAS.glb"}.
// A material is called after its class, "brick 6c584d": plaster, glass, metal,
// roof, masonry, timber, granite or brick. "clear" behind it makes a pane one
// sees through, "group 1" and so on one of the groups that "glazing" in the index
// has for some buildings. Leave these words as the export wrote them. The base
// colour counts, times the vertex colours if there are any.
import {existsSync,readFileSync,writeFileSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {brotliCompressSync,brotliDecompressSync,constants} from 'node:zlib'
import {linear,screen} from './look.mjs'
import {decode,encode,open,openFar} from './mesh.mjs'

const classes=['plaster','glass','metal','roof','masonry','timber','granite','brick']
const width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16}, types={5120:Int8Array,5121:Uint8Array,5122:Int16Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array}

// The same lists that shell.mjs makes, one corner after another.
export function readHand(file) {
  if (file.endsWith('.bin') && existsSync(file.slice(0,-3)+'glb')) file=file.slice(0,-3)+'glb'
  return file.endsWith('.bin') ? readSmall(file) : readGlb(file)
}

// The form of the far versions themselves with the draw group in the class,
// packed with Brotli, which is a fifth smaller than what a browser gets.
function readSmall(file) {
  const {position,normal,finish,index}=decode(brotliDecompressSync(readFileSync(file))), out={corners:[...index],position:[...position],normal:[...normal],finish:[...finish],source:[],clear:[],from:[]}
  for (let i=3;i<finish.length;i+=4) {
    out.finish[i]=finish[i]&15
    out.from.push(out.finish[i]===1 ? i>>2 : -1)
  }
  for (let i=0;i<index.length;i+=3) {
    const tag=finish[4*index[i]+3]
    out.source.push((tag&15)===1 ? -2 : -1)
    out.clear.push(tag>>4)
  }
  return out
}

function writeSmall(file,{corners,position,normal,finish,from,clear}) {
  const seen=new Map(), p=[], n=[], f=[]
  const index=corners.map((i,k)=>{
    const tag=finish[4*i+3]|clear[k/3|0]<<4, fine=finish[4*i+3]===1 ? 1024 : 128, q=[0,1,2].map(c=>Math.round(position[3*i+c]*fine)/fine)
    const key=[...q,normal[3*i],normal[3*i+1],normal[3*i+2],finish[4*i],finish[4*i+1],finish[4*i+2],tag,from[i]].join()
    let j=seen.get(key)
    if (j===undefined) {
      seen.set(key,j=seen.size)
      p.push(...q)
      n.push(normal[3*i],normal[3*i+1],normal[3*i+2])
      f.push(finish[4*i],finish[4*i+1],finish[4*i+2],tag)
    }
    return j
  })
  const raw=encode({position:new Float32Array(p),normal:new Int8Array(n),finish:new Uint8Array(f),index:p.length/3<65536 ? Uint16Array.from(index) : Uint32Array.from(index)})
  const data=brotliCompressSync(raw,{params:{[constants.BROTLI_PARAM_LGWIN]:24,[constants.BROTLI_PARAM_SIZE_HINT]:raw.length}})
  writeFileSync(file,data)
  return data.length
}

function readGlb(file) {
  const data=readFileSync(file)
  if (data.readUInt32LE(0)!==0x46546c67) throw Error(file+' is not a GLB file')
  const size=data.readUInt32LE(12), scene=JSON.parse(data.subarray(20,20+size).toString()), bin=data.subarray(28+size)
  const read=i=>{
    const a=scene.accessors[i], v=scene.bufferViews[a.bufferView], Type=types[a.componentType], n=width[a.type], step=v.byteStride || n*Type.BYTES_PER_ELEMENT
    const out=new Float64Array(a.count*n), at=(v.byteOffset ?? 0)+(a.byteOffset ?? 0), view=new DataView(bin.buffer,bin.byteOffset,bin.length), most=Type===Float32Array ? 1 : a.normalized ? 2**(8*Type.BYTES_PER_ELEMENT-(Type===Int8Array || Type===Int16Array ? 1 : 0))-1 : 1
    const get={5120:'getInt8',5121:'getUint8',5122:'getInt16',5123:'getUint16',5125:'getUint32',5126:'getFloat32'}[a.componentType]
    for (let k=0;k<a.count;k++) for (let c=0;c<n;c++) out[k*n+c]=view[get](at+k*step+c*Type.BYTES_PER_ELEMENT,true)/most
    return {values:out,n}
  }
  const out={corners:[],position:[],normal:[],finish:[],source:[],clear:[],from:[]}
  const times=(a,b)=>Array.from({length:16},(_,i)=>[0,1,2,3].reduce((t,k)=>t+a[k*4+i%4]*b[(i>>2)*4+k],0))
  const own=({matrix,translation:[x,y,z]=[0,0,0],rotation:[a,b,c,d]=[0,0,0,1],scale:[u,v,w]=[1,1,1]})=>matrix ?? [
    (1-2*(b*b+c*c))*u,2*(a*b+c*d)*u,2*(a*c-b*d)*u,0, 2*(a*b-c*d)*v,(1-2*(a*a+c*c))*v,2*(b*c+a*d)*v,0,
    2*(a*c+b*d)*w,2*(b*c-a*d)*w,(1-2*(a*a+b*b))*w,0, x,y,z,1]
  function visit(i,above) {
    const node=scene.nodes[i], m=times(above,own(node))
    for (const part of node.mesh===undefined ? [] : scene.meshes[node.mesh].primitives) {
      if ((part.mode ?? 4)!==4) continue
      const p=read(part.attributes.POSITION).values, n=part.attributes.NORMAL!==undefined && read(part.attributes.NORMAL).values
      const c=part.attributes.COLOR_0!==undefined && read(part.attributes.COLOR_0), index=part.indices!==undefined ? read(part.indices).values : p.map((_,k)=>k).subarray(0,p.length/3)
      const look=scene.materials?.[part.material] ?? {}, name=(look.name ?? '').toLowerCase(), base=look.pbrMetallicRoughness?.baseColorFactor ?? [1,1,1,1]
      const kind=classes.findIndex(k=>name.includes(k)), clear=name.includes('clear') ? 1 : +(/group (\d+)/.exec(name)?.[1] ?? -1)+1
      for (let t=0;t+2<index.length;t+=3) {
        const points=[0,1,2].map(k=>{const v=3*index[t+k]; return [0,1,2].map(q=>m[q]*p[v]+m[4+q]*p[v+1]+m[8+q]*p[v+2]+m[12+q])})
        const u=[0,1,2].map(k=>points[1][k]-points[0][k]), w=[0,1,2].map(k=>points[2][k]-points[0][k]), flat=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]]
        for (let k=0;k<3;k++) {
          const v=index[t+k], q=n ? [0,1,2].map(i=>m[i]*n[3*v]+m[4+i]*n[3*v+1]+m[8+i]*n[3*v+2]) : flat, l=Math.hypot(...q) || 1
          out.corners.push(out.position.length/3)
          out.position.push(...points[k])
          out.normal.push(...q.map(x=>Math.round(127*x/l)))
          out.finish.push(...[0,1,2].map(i=>screen(base[i]*(c ? c.values[c.n*v+i] : 1))),Math.max(0,kind))
          // Corners that Blender split stay split.
          out.from.push(kind===1 ? v : -1)
        }
        // Panes keep their place to the millimetre, for the rooms behind them.
        out.source.push(kind===1 ? -2 : -1)
        out.clear.push(clear)
      }
    }
    for (const c of node.children ?? []) visit(c,m)
  }
  for (const i of scene.scenes[scene.scene ?? 0].nodes) visit(i,[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1])
  return out
}

export function writeHand(file,{position,normal,finish,index},name,clear=()=>0) {
  const groups=new Map()
  for (let t=0;t<index.length/3;t++) {
    const v=4*index[3*t], kind=finish[v+3]>15 ? 1 : finish[v+3]>7 ? 4 : finish[v+3], key=classes[kind]+' '+[0,1,2].map(k=>finish[v+k].toString(16).padStart(2,'0')).join('')+['',' clear'].concat(clear(t)>1 ? ' group '+(clear(t)-1) : [])[Math.min(2,clear(t))]
    if (!groups.has(key)) groups.set(key,{ink:[0,1,2].map(k=>linear[finish[v+k]]),kind,list:[]})
    groups.get(key).list.push(t)
  }
  const parts=[], views=[], accessors=[], materials=[], primitives=[]
  let size=0
  const add=(array,type,part,range)=>{
    const bytes=Buffer.from(array.buffer,array.byteOffset,array.byteLength)
    views.push({buffer:0,byteOffset:size,byteLength:bytes.length})
    accessors.push({bufferView:views.length-1,componentType:part,count:array.length/width[type],type,...range})
    parts.push(bytes)
    size+=bytes.length
    return accessors.length-1
  }
  for (const [key,{ink,kind,list}] of groups) {
    const to=new Map(), p=[], n=[], ids=[]
    for (const t of list) for (let k=0;k<3;k++) {
      const v=index[3*t+k]
      if (!to.has(v)) {
        const l=Math.hypot(normal[3*v],normal[3*v+1],normal[3*v+2]) || 1
        to.set(v,to.size)
        p.push(position[3*v],position[3*v+1],position[3*v+2])
        n.push(normal[3*v]/l,normal[3*v+1]/l,normal[3*v+2]/l)
      }
      ids.push(to.get(v))
    }
    const range=f=>[0,1,2].map(c=>p.reduce((m,x,i)=>i%3===c ? f(m,x) : m,f(Infinity,-Infinity)===Infinity ? -Infinity : Infinity))
    materials.push({name:key,doubleSided:true,pbrMetallicRoughness:{baseColorFactor:[...ink,1],metallicFactor:kind===2 ? .5 : 0,roughnessFactor:kind===1 ? .1 : .8}})
    primitives.push({material:materials.length-1,indices:add(Uint32Array.from(ids),'SCALAR',5125),
      attributes:{POSITION:add(Float32Array.from(p),'VEC3',5126,{min:range(Math.min),max:range(Math.max)}),NORMAL:add(Float32Array.from(n),'VEC3',5126)}})
  }
  let text=JSON.stringify({asset:{version:'2.0',generator:'tools/lod/glb.mjs'},scene:0,scenes:[{nodes:[0]}],nodes:[{name,mesh:0}],meshes:[{name,primitives}],materials,accessors,bufferViews:views,buffers:[{byteLength:size}]})
  text+=' '.repeat((4-Buffer.byteLength(text)%4)%4)
  const head=Buffer.alloc(20), middle=Buffer.alloc(8), json=Buffer.from(text)
  head.writeUInt32LE(0x46546c67,0)
  head.writeUInt32LE(2,4)
  head.writeUInt32LE(28+json.length+size,8)
  head.writeUInt32LE(json.length,12)
  head.write('JSON',16)
  middle.writeUInt32LE(size,0)
  middle.write('BIN\0',4)
  writeFileSync(file,Buffer.concat([head,json,middle,...parts]))
}

if (process.argv[1]===import.meta.filename) {
  const args=process.argv.slice(2), options={from:'public'}, plain=[]
  while (args.length) {
    const a=args.shift()
    if (a.startsWith('--')) options[a.slice(2)]=args.shift()
    else plain.push(a)
  }
  const [code,file]=plain
  if (code==='small') {
    for (const file of plain.slice(1)) console.log(file.replace(/glb$/,'bin'),writeSmall(file.replace(/glb$/,'bin'),readGlb(file)),'bytes')
    process.exit(0)
  }
  const {marked}=await import('./glass.mjs'), from=resolve(options.from,'buildings')
  const rows=JSON.parse(readFileSync(join(options.built ?? from,'index.json'),'utf8')), row=rows.find(r=>r.code===code || r.uid===code)
  if (!row || !file) throw Error('node tools/lod/glb.mjs <code> <file.glb> [--built <folder>]')
  const mesh=options.built ? openFar(resolve(options.built)+'/',JSON.parse(readFileSync(join(options.built,'horizon/index.json'),'utf8'))[row.uid]) : open(join(from,row.uid+'.bin'))
  const clear=marked(row,mesh,options.built ? 1 : 0)
  writeHand(file,mesh,row.code,t=>clear[t])
  console.log(row.code,mesh.count/3,'triangles in',file)
}
