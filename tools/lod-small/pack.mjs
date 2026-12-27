// Puts the small things into the site: their models and places as files of their own, and
// the street tiles without their triangles.
//
//   node tools/lod-small/pack.mjs <models and lists> <folder for the result> [--public <folder>] [--commit <name>]
//
// <models and lists>: models/<kind>.bin, kinds.json, places.json and, if there is one, take.npz, as
// FORMAT.md beside this file describes them; with models that lie on the shared picture sheet/sheet.json, and the packed
// picture is laid beside them by pack-sheet.py. The result is laid over public/:
//
//   props/small/index.json    the kinds: distances, sizes, which levels are where
//   props/small/<kind>.bin    the first two levels, asked for near the first of its things
//   props/small/<kind>.close.bin   one before these, for a hand's breadth away, if the kind has it ("close":1)
//   props/small/far.bin       all other levels
//   props/small/places.bin    where they stand
//   props/thinned.bin         which corners went out of a tile, for its light map (props.js thin)
//   props/...                 the tiles that lost something, and the four tables of the tiles
//
// All other triangles keep their bytes and their order. The tiles are those of the commit (default HEAD); --public has the
// same files where they did not change since, that saves asking git for each. A place whose model is missing is left out and its
// triangles stay. gone.txt in the result lists the tiles that have nothing left: delete them from public/.
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, openSync, readdirSync, readFileSync, readSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { gunzipSync, gzipSync, inflateRawSync } from 'node:zlib'
import { decode, encode } from './../prop-codec.mjs'
import { CUT, FADES, decodeLevels, decodePlaces, encodeLevels, encodePlaces, PAINTS } from '../../src/small-codec.js'

const args=process.argv.slice(2), option=(name,usual)=>{
  const k=args.indexOf('--'+name)
  return k<0 ? usual : args.splice(k,2)[1]
}
const root=new URL('../..',import.meta.url).pathname.replace(/^\/(\w:)/,'$1').replace(/\/$/,'')
const commit=option('commit','HEAD'), data=option('public',root+'/public'), cache=option('cache','D:/UBC/ubc-threejs/test-results/modular/props-cache')
const [from,to]=args
if (!to) throw Error('node tools/lod-small/pack.mjs <models and lists> <folder for the result>')
const read=file=>JSON.parse(readFileSync(join(from,file),'utf8'))
const zip=bytes=>gzipSync(bytes,{level:9})
function put(path,bytes) {
  const file=join(to,path)
  mkdirSync(dirname(file),{recursive:true})
  writeFileSync(file,bytes)
  return bytes.length
}
const megabytes=n=>(n/1e6).toFixed(1)+' MB'

// ---- the published tiles
const git=(...list)=>execFileSync('git',['-C',root,...list],{maxBuffer:1<<30})
const blobs=new Map(git('ls-tree','-r','-l',commit,'public/props').toString().trim().split('\n').map(line=>{
  const [head,path]=line.split('\t'), [,,blob,size]=head.split(/\s+/)
  return [path.slice(7),{blob,size:+size}]
}))
function published(path) {
  const {blob}=blobs.get(path) ?? {}
  if (!blob) throw Error(path+' is not in '+commit)
  if (existsSync(join(data,path))) {
    const bytes=readFileSync(join(data,path))
    if (createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex')===blob) return bytes
  }
  return git('cat-file','blob',blob)
}
const table=path=>JSON.parse(published(path))
function tile(path) {
  const raw=decode(published(path)), [n,m]=new Uint32Array(raw,0,2)
  return {n,m,position:new Float32Array(raw,8,3*n),finish:new Uint8Array(raw,8+12*n,4*n),normal:new Uint8Array(raw,8+16*n,3*n),
    index:new (n<65536 ? Uint16Array : Uint32Array)(raw,8+19*n+n%4,m)}
}
// The layout of a tile, not packed yet.
function record({position,finish,normal,index}) {
  const n=position.length/3, m=index.length, Index=n<65536 ? Uint16Array : Uint32Array, head=8+19*n+n%4
  const out=new ArrayBuffer(Math.ceil((head+m*Index.BYTES_PER_ELEMENT)/4)*4)
  new Uint32Array(out,0,2).set([n,m])
  new Float32Array(out,8,3*n).set(position)
  new Uint8Array(out,8+12*n,4*n).set(finish)
  new Uint8Array(out,8+16*n,3*n).set(normal)
  new Index(out,head,m).set(index)
  return out
}
// The bytes of a tile file before gzip, where encode() ends: for levels that share a file.
const own=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.length), planes=raw=>own(gunzipSync(encode(raw)))

// ---- the lists
// The arrays of a numpy file. Text comes as a list of words.
function npz(file) {
  const b=readFileSync(file), out={}
  let end=b.length-22
  while (b.readUInt32LE(end)!==0x06054b50) end--
  let at=b.readUInt32LE(end+16)
  for (let k=b.readUInt16LE(end+10);k>0;k--) {
    const how=b.readUInt16LE(at+10), length=b.readUInt16LE(at+28), name=b.toString('utf8',at+46,at+46+length).replace(/\.npy$/,'')
    let size=b.readUInt32LE(at+20), start=b.readUInt32LE(at+42)
    start+=30+b.readUInt16LE(start+26)+b.readUInt16LE(start+28)
    const raw=how ? inflateRawSync(b.subarray(start,start+size)) : b.subarray(start,start+size)
    const big=raw[6]>1, head=big ? raw.readUInt32LE(8) : raw.readUInt16LE(8), text=raw.toString('latin1',big ? 12 : 10,(big ? 12 : 10)+head)
    const [,kind]=text.match(/'descr': '[<|=]?(\w+)'/), body=raw.subarray((big ? 12 : 10)+head), bytes=body.buffer.slice(body.byteOffset,body.byteOffset+body.length)
    if (/^U/.test(kind)) {
      const wide=+kind.slice(1), code=new Uint32Array(bytes)
      out[name]=Array.from({length:code.length/wide},(_,i)=>String.fromCodePoint(...code.subarray(i*wide,(i+1)*wide)).replace(/\0+$/,''))
    } else out[name]=new {u1:Uint8Array,u2:Uint16Array,u4:Uint32Array,i1:Int8Array,i2:Int16Array,i4:Int32Array,i8:BigInt64Array,u8:BigUint64Array,f4:Float32Array,f8:Float64Array}[kind](bytes)
    at+=46+length+b.readUInt16LE(at+30)+b.readUInt16LE(at+32)
  }
  return out
}
// The parts of the shared picture that have holes, and those of them that are marks and fade with the distance.
const pierced=existsSync(join(from,'sheet/sheet.json')) ? Object.entries(read('sheet/sheet.json').areas).filter(([,a])=>a.cut).map(([,a])=>a) : []
function placed(uv,all) {
  const out=Uint16Array.from(uv)
  for (let i=0;i<all.length;i+=3) {
    const three=[...all.subarray(i,i+3)], u=three.reduce((sum,k)=>sum+uv[2*k],0)/24, v=three.reduce((sum,k)=>sum+uv[2*k+1],0)/24
    const part=pierced.find(({rect:[x,y,w,h],repeat})=>v>y && v<y+h && (repeat && w>1900 || u%2048>x && u%2048<x+w))
    if (part) for (const k of three) out[2*k+1]=uv[2*k+1]|CUT|(part.fades ? FADES : 0)
  }
  return out
}
function kit(file) {
  const b=readFileSync(file), buffer=b.buffer.slice(b.byteOffset,b.byteOffset+b.length), [magic,count]=new Uint32Array(buffer,0,2), list=[]
  const wide=magic===0x324b4d53
  if (!wide && magic!==0x314b4d53) throw Error(file+' is not a model')
  for (let k=0,at=8;k<count;k++) {
    const [n,m]=new Uint32Array(buffer,at,2)
    at+=8
    const position=Float32Array.from(new Float32Array(buffer,at,3*n),v=>Math.round(v*8192)/8192+0)
    at+=12*n
    // The fourth byte: with which colour of the kind the corner is painted, from 1 on.
    const bytes=new Uint8Array(buffer,at,4*n), normal=new Uint8Array(3*n), coat=new Uint8Array(n)
    for (let i=0;i<n;i++) {
      normal.set(bytes.subarray(4*i,4*i+3),3*i)
      coat[i]=bytes[4*i+3]
    }
    at+=4*n
    const finish=new Uint8Array(buffer,at,4*n)
    at+=4*n
    let uv=wide ? new Uint16Array(buffer,at,2*n) : null
    if (wide) at+=4*n
    const all=new Uint32Array(buffer,at,m), solid=[], clear=[]
    if (uv) uv=uv.some(Boolean) ? placed(uv,all) : null
    at+=4*m
    for (let i=0;i<m;i+=3) (finish[4*all[i]+3]===0x81 ? clear : solid).push(...all.subarray(i,i+3))
    list.push({position,finish,normal,coat,uv,index:solid.concat(clear)})
  }
  return list
}
const PIXEL=[.0011,.0008], FIRST=[[12,45,120],[20,80,200]], CLOSEST=[4,6]
// To which distance each level reaches where kinds.json does not say it: as engine.md has it, the last to where
// the thing is three pixels high or wide, five on a phone.
function distances(kind,levels,size,near) {
  const seen=Math.max(size[1],Math.max(size[0],size[2])*.6)
  return ['phone','desktop'].map((device,d)=>{
    if (kind[device]) {
      if (kind[device].length!==levels || kind[device].some((v,i,a)=>i && v<=a[i-1])) throw Error(kind.id+': '+device+' needs '+levels+' rising distances')
      // A phone lets go of it at five pixels: hundreds of such things stand around a visitor. Not of a part that sits
      // on another thing, there the eye would see it go.
      if (parts.has(kind.id)) return [...kind[device]]
      const list=[...kind[device]], end=list.pop()
      return [...list,d ? end : Math.round(Math.min(end,Math.max(seen/(5*PIXEL[d]),(list.at(-1) ?? 0)*1.3)))]
    }
    const last=Math.round(Math.min([400,600][d],seen/([5,3][d]*PIXEL[d]))), list=[...CLOSEST.slice(d,d+near),...FIRST[d]].slice(0,levels-1)
    return [...list.map((v,i)=>Math.min(v,Math.round(last*(i+1)/(levels+1)))),last]
  })
}

const {places,take=[]}=read('places.json'), parts=new Set(places.filter(p=>p.of!==undefined).map(p=>p.kind))
const kinds=new Map(), far=[], nearFiles=[]
let farBytes=0
// Without kinds.json: models/<kind>.json, one for each. Where both are there, the one beside the model knows better.
const beside=id=>existsSync(join(from,'models',id+'.json')) ? read('models/'+id+'.json') : {}
const described=existsSync(join(from,'kinds.json')) ? read('kinds.json').kinds.map(kind=>{
  const {phone,desktop,walk=kind.walk,shadow=kind.shadow,paint=kind.paint}=beside(kind.id)
  if (paint?.length<kind.paint?.length) console.log('Fewer colours in the model than the places replace:',kind.id)
  return {id:kind.id,phone,desktop,walk,shadow,paint}
}) : readdirSync(join(from,'models')).filter(f=>/^[a-z][a-z0-9-]*\.json$/.test(f)).sort().map(f=>read('models/'+f))
let waiting=0
for (const kind of described) {
  const file=join(from,'models',kind.id+'.bin')
  if (!/^[a-z][a-z0-9-]*$/.test(kind.id)) throw Error('A kind has letters, digits and hyphens only: '+kind.id)
  if (!existsSync(file)) {
    waiting++
    continue
  }
  if ((kind.paint?.length ?? 0)>PAINTS) throw Error(kind.id+' has more than '+PAINTS+' colours')
  const levels=kit(file), near=beside(kind.id).close ? 1 : 0, close=Math.min(2+near,levels.length-1), box=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]
  for (const {position:p} of levels) for (let i=0;i<p.length;i++) {
    box[i%3]=Math.min(box[i%3],p[i])
    box[3+i%3]=Math.max(box[3+i%3],p[i])
  }
  const [phone,desktop]=distances(kind,levels.length,[0,1,2].map(c=>box[3+c]-box[c]),near)
  kinds.set(kind.id,{kind,used:0,levels,row:{id:kind.id,...(near ? {close:near} : {}),...(levels.some(l=>l.uv) ? {sheet:true} : {}),own:close,count:levels.length-close,first:0,reach:[phone,desktop],
    radius:Math.max(...[0,3].flatMap(a=>[2,5].map(b=>Math.hypot(box[a],box[b])))),high:box[4],box:box.map(v=>Math.round(v*1000)/1000),
    walk:Math.min(kind.walk ?? 1+near,levels.length-1),shadow:(kind.shadow ?? [1+near,2+near]).map(l=>Math.min(l,levels.length-1)),
    ...(kind.paint?.length ? {paint:kind.paint} : {}),...(levels.some(({index:q,finish:f})=>f[4*q.at(-1)+3]===0x81) ? {panes:true} : {})}})
}

const columns={kind:[],at:[],turn:[],lean:[],scale:[],paint:[]}, there=places.map(()=>false), lost=new Map()
// `of`: a part put on another thing, a sleeve on a rack. Both come together or not at all: the old rack has its sleeve.
const whole=places.map(p=>kinds.has(p.kind))
places.forEach((p,i)=>{
  if (p.of===undefined) return
  if (!places[p.of] || places[p.of].of!==undefined) throw Error('Place '+i+' of '+p.kind+' belongs to nothing')
  if (!kinds.has(p.kind)) whole[p.of]=false
})
let alone=0
places.forEach((p,i)=>{
  const kind=kinds.get(p.kind)
  if (!kind) return lost.set(p.kind,(lost.get(p.kind) ?? 0)+1)
  if (!whole[p.of ?? i]) return alone++
  there[i]=true
  kind.used++
})
let first=0
const used=[...kinds.values()].filter(k=>k.used)
used.forEach((k,n)=>{
  k.number=n
  const packed=k.levels.map(l=>({record:planes(record(l)),coat:k.row.paint && l.coat,uv:l.uv})), near=k.row.close ?? 0
  nearFiles.push(k.row.own ? put('public/props/small/'+k.row.id+'.bin',zip(encodeLevels(packed.slice(near,k.row.own)))) : 0)
  if (near) nearFiles.push(put('public/props/small/'+k.row.id+'.close.bin',zip(encodeLevels(packed.slice(0,1)))))
  k.row.first=first
  first+=k.row.count
  far.push(...packed.slice(k.row.own))
  k.row.high=Math.round(k.row.high*1000)/1000
  k.row.radius=Math.ceil(k.row.radius*1000)/1000
})
places.forEach((p,i)=>{
  if (!there[i]) return
  const {number,row}=kinds.get(p.kind), up=p.up ?? [0,1,0], l=Math.hypot(...up), size=p.scale ?? [1,1,1]
  if (up[1]/l<.7) throw Error('Place '+i+' leans more than a thing can stand')
  if (![p.x,p.y,p.z,p.yaw].every(Number.isFinite) || size.some(v=>!(v>.05 && v<15.9))) throw Error('Place '+i+' of '+p.kind+' is not whole')
  columns.kind.push(number)
  columns.at.push(...[p.x,p.y,p.z].map(v=>Math.round(v*4096)))
  columns.turn.push(((Math.round(p.yaw/360*65536)%65536)+65536)%65536)
  columns.lean.push(Math.round(up[0]/l*32767),Math.round(up[2]/l*32767))
  columns.scale.push(...size.map(v=>Math.round(v*4096)))
  for (let k=0;k<PAINTS;k++) columns.paint.push(...(p.paint?.[k] ?? row.paint?.[k] ?? [0,0,0]))
})
const list=encodePlaces({n:columns.kind.length,...columns})
decodePlaces(list.buffer)
if (far.length) farBytes=put('public/props/small/far.bin',zip(encodeLevels(far)))
const placeBytes=put('public/props/small/places.bin',zip(list))
put('public/props/small/index.json',Buffer.from(JSON.stringify({kinds:used.map(k=>k.row)})))
if (lost.size) console.log('Left as they are, no model: '+[...lost].map(([kind,n])=>n+' '+kind).join(', '))
if (alone) console.log(alone+' places wait for the model of what they carry or are put on')
if (waiting>lost.size) console.log((waiting-lost.size)+' more kinds have neither a model nor a place')
const read2=used.length && decodeLevels(own(gunzipSync(readFileSync(join(to,'public/props/small/far.bin')))))
console.log(used.length+' kinds, '+columns.kind.length+' places, far levels '+(read2 ? read2.length : 0)+' in '+megabytes(farBytes)+', near ones '+megabytes(nearFiles.reduce((a,b)=>a+b,0))+
  ' (largest '+Math.round(Math.max(0,...nearFiles)/1000)+' kB), list '+Math.round(placeBytes/1000)+' kB')

// ---- what goes out of the tiles
const rows=table('props/index.json'), cells=table('props/cells/index.json'), heights=table('props/cells/heights.json')
const paving=JSON.parse(gunzipSync(published('props/paving.bin')))
const files=[]
{
  let k=0
  for (const row of rows) {
    const key=row.slice(0,3).join('_')
    for (const [n,box] of (cells[key] ?? [row.slice(3,7)]).entries())
      files.push({path:cells[key] ? 'props/cells/'+key+'_'+n+'.bin' : 'props/'+key+'.bin',key,part:cells[key] ? n : -1,row,box,span:row[0]<2 ? k++ : -1})
  }
}
const byPath=new Map(files.map(f=>[f.path,f])), out=new Map(), opened=new Map()
const open=path=>{
  if (!byPath.has(path)) throw Error('The page does not load '+path)
  if (!opened.has(path)) opened.set(path,tile(path))
  return opened.get(path)
}
function mark(path,face) {
  let set=out.get(path)
  if (!set) out.set(path,set=new Set())
  set.add(face)
}
const middle=({position:p,index:q},f,c)=>(p[3*q[3*f]+c]+p[3*q[3*f+1]+c]+p[3*q[3*f+2]+c])/3
const inside=(t,f,b)=>[0,1,2].every(c=>{const v=middle(t,f,c);return v>=b[c] && v<b[c+3]})

let source=null, starts
function original(o) {
  if (!source) {
    source=JSON.parse(readFileSync(join(cache,'site.json'),'utf8'))
    let at=0
    starts=source.objects.map(([,v,c,tinted])=>{const a=at;at+=v*(tinted ? 15 : 12)+c*23;return a})
    source.file=openSync(join(cache,'site.raw'),'r')
  }
  const [name,v,c]=source.objects[o], b=Buffer.alloc(12*(v+c))
  readSync(source.file,b,0,b.length,starts[o])
  return {name,position:new Float32Array(b.buffer,b.byteOffset,3*v),index:new Int32Array(b.buffer,b.byteOffset+12*v,3*c)}
}
// A triangle by its three corners on the grid of the tiles, in whatever order.
const corner=(p,i)=>Math.round(p[3*i]*8192)+','+Math.round(p[3*i+1]*8192)+','+Math.round(p[3*i+2]*8192)
const name=(p,a,b,c)=>[corner(p,a),corner(p,b),corner(p,c)].sort().join(' ')
const known=new Map()
function rule(r,who) {
  if (r.tile) {
    const t=open(r.tile), inks=r.ink && new Set(r.ink.map(c=>c.join()))
    let n=0
    if (r.faces) for (const [a,b] of r.faces) for (let f=a;f<b;f++) {
      if (3*f>=t.m) throw Error(r.tile+' has no triangle '+f)
      mark(r.tile,f)
      n++
    }
    else for (let f=0;3*f<t.m;f++) if (inside(t,f,r.box) && (!inks || inks.has(t.finish.subarray(4*t.index[3*f],4*t.index[3*f]+4).join()))) {
      mark(r.tile,f)
      n++
    }
    if (!n) console.log('Nothing found:',who,JSON.stringify(r).slice(0,150))
    return
  }
  const t=original(r.o), wanted=new Map(), b=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]
  for (let f=0;3*f<t.index.length;f++) {
    if (r.tri && !r.tri.some(([a,z])=>f>=a && f<z) || r.box && !inside(t,f,r.box)) continue
    const [i,j,k]=t.index.subarray(3*f,3*f+3), key=name(t.position,i,j,k)
    wanted.set(key,(wanted.get(key) ?? 0)+1)
    for (const v of [i,j,k]) for (let c=0;c<3;c++) {
      b[c]=Math.min(b[c],t.position[3*v+c])
      b[3+c]=Math.max(b[3+c],t.position[3*v+c])
    }
  }
  const all=[...wanted.values()].reduce((x,y)=>x+y,0)
  let found=0
  for (const file of files) {
    const [l,z,x,q]=file.box
    if (file.row[1]>=900 || l>b[3] || x<b[0] || z>b[5] || q<b[2]) continue
    if (!known.has(file.path)) {
      const t=open(file.path), map=new Map()
      for (let f=0;3*f<t.m;f++) {
        const key=name(t.position,t.index[3*f],t.index[3*f+1],t.index[3*f+2])
        if (map.has(key)) map.get(key).push(f)
        else map.set(key,[f])
      }
      known.set(file.path,map)
    }
    const map=known.get(file.path)
    for (const [key,n] of wanted) for (const f of (map.get(key) ?? []).slice(0,n)) {
      mark(file.path,f)
      found++
    }
  }
  if (found!==all) console.log('Found '+found+' of '+all+' triangles:',who,'o'+r.o,t.name)
}
places.forEach((p,i)=>{if (there[i]) for (const r of p.take ?? []) rule(r,'place '+i+' '+p.kind)})
for (const r of take) rule(r,'take')
// take.npz: for the things. sunk.npz: old things that lie in the ground, where nobody sees them.
for (const file of ['take.npz','sunk.npz']) if (existsSync(join(from,file))) {
  const t=npz(join(from,file)), sets=t.tiles.map(()=>null)
  let kept=0
  for (let k=0;k<t.face.length;k++) {
    const thing=Number(t.thing[k])
    if (thing>=0 && !there[thing]) {kept++;continue}
    const a=Number(t.tile[k])
    sets[a]??=new Set()
    sets[a].add(Number(t.face[k]))
  }
  t.tiles.forEach((path,a)=>{
    if (!sets[a]) return
    if (!byPath.has(path)) throw Error('The page does not load '+path)
    const now=open(path)
    if (t.corners && Number(t.corners[a])!==now.n) throw Error(path+' has '+now.n+' corners, the list was made for '+Number(t.corners[a]))
    for (const f of sets[a]) if (3*f>=now.m) throw Error(path+' has no triangle '+f)
    const set=out.get(path)
    out.set(path,set ? new Set([...set,...sets[a]]) : sets[a])
    // Keep the memory flat: this one is read again below.
    opened.delete(path)
  })
  if (kept) console.log(kept+' triangles stay until their model is there')
}

// ---- the tiles without them
const thinned={}, gone=[], sums={before:0,after:0,triangles:0,taken:0,tiles:0}
const change=new Map()
for (const [path,set] of out) {
  const t=opened.get(path) ?? tile(path), file=byPath.get(path), keep=new Uint8Array(t.n), index=[]
  opened.delete(path)
  for (let f=0;3*f<t.m;f++) if (!set.has(f)) for (let c=0;c<3;c++) {
    const v=t.index[3*f+c]
    keep[v]=1
    index.push(v)
  }
  sums.tiles++
  sums.before+=blobs.get(path).size
  sums.triangles+=t.m/3
  sums.taken+=set.size
  const id=path.replace(/^props\/(cells\/)?/,'').replace('.bin','')
  if (!index.length) {
    delete paving[id]
    if (cells[file.key]?.length>1) {
      // The numbers of the other parts name their files and their light maps, so this one stays,
      // without a size in the table: the page goes past it.
      const [l,z,x,q]=file.box, at=[l+x>>1,0,z+q>>1], packed=encode(record({position:[...at,...at,...at],finish:new Uint8Array(12),normal:[0,127,0,0,127,0,0,127,0],index:[0,1,2]}))
      put('public/'+path,packed)
      sums.empty=(sums.empty ?? 0)+1
      change.set(file,{empty:true,bytes:packed.length,span:0,box:[at[0],at[2],at[0],at[2]]})
    } else {
      gone.push(path)
      change.set(file,null)
    }
    continue
  }
  // Corners in their order, so what is next to one another stays there.
  const number=new Int32Array(t.n), runs=[t.n]
  let n=0
  for (let v=0;v<t.n;v++) {
    if (keep[v]) number[v]=n++
    else if (v && !keep[v-1]) runs[runs.length-1]++
    else runs.push(v,1)
  }
  const position=new Float32Array(3*n), finish=new Uint8Array(4*n), normal=new Uint8Array(3*n), box=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]
  for (let v=0;v<t.n;v++) if (keep[v]) {
    const w=number[v]
    position.set(t.position.subarray(3*v,3*v+3),3*w)
    normal.set(t.normal.subarray(3*v,3*v+3),3*w)
    finish.set(t.finish.subarray(4*v,4*v+4),4*w)
    for (let c=0;c<3;c++) {
      box[c]=Math.min(box[c],t.position[3*v+c])
      box[c+3]=Math.max(box[c+3],t.position[3*v+c])
    }
  }
  if (n<t.n) thinned[id]=runs
  if (paving[id]) {
    // Pairs of how many corners are none and how many are pavers, by the old numbers.
    const [size,...pairs]=paving[id], flag=new Uint8Array(size)
    if (size!==t.n) throw Error('The list of pavers does not fit '+path)
    for (let j=0,v=0;j<pairs.length;j+=2) {
      flag.fill(1,v+pairs[j],v+pairs[j]+pairs[j+1])
      v+=pairs[j]+pairs[j+1]
    }
    const next=[n]
    let since=0, on=0, w=0
    for (let v=0;v<t.n;v++) if (keep[v]) {
      if (flag[v]!==on) {
        next.push(w-since)
        since=w
        on=flag[v]
      }
      w++
    }
    if (on) next.push(w-since)
    if (next.length>1) paving[id]=next
    else delete paving[id]
  }
  const packed=encode(record({position,finish,normal,index:index.map(v=>number[v])}))
  sums.after+=packed.length
  put('public/'+path,packed)
  const [l,z,x,q]=file.box
  change.set(file,{triangles:index.length/3,bytes:packed.length,span:Math.ceil(box[4]-box[1]),
    box:[Math.max(l,Math.floor(box[0])),Math.max(z,Math.floor(box[2])),Math.min(x,Math.ceil(box[3])),Math.min(q,Math.ceil(box[5]))]})
}

// ---- the four tables
const nextRows=[], nextCells={}, nextHeights=[]
let at=0
for (const row of rows) {
  const key=row.slice(0,3).join('_'), mine=[]
  while (at<files.length && files[at].key===key) mine.push(files[at++])
  if (!mine.some(f=>change.has(f))) {
    nextRows.push(row)
    if (cells[key]) nextCells[key]=cells[key]
    for (const f of mine) if (f.span>=0) nextHeights.push(heights[f.span])
    continue
  }
  if (change.get(mine[0])===null || mine.every(f=>change.get(f)?.empty)) {
    // The whole parent is empty.
    for (const f of mine) if (change.get(f)) gone.push(f.path)
    continue
  }
  const boxes=mine.map(f=>[...(change.get(f)?.box ?? f.box.slice(0,4)),...(f.box.length>4 ? [change.get(f)?.bytes ?? f.box[4]] : [])])
  const real=boxes.filter(b=>b[2]>b[0]), taken=mine.reduce((sum,f)=>sum+(out.get(f.path)?.size ?? 0),0)
  nextRows.push([...row.slice(0,3),Math.min(...real.map(b=>b[0])),Math.min(...real.map(b=>b[1])),Math.max(...real.map(b=>b[2])),Math.max(...real.map(b=>b[3])),
    row[7]-taken,cells[key] ? row[8] : change.get(mine[0]).bytes])
  if (cells[key]) nextCells[key]=boxes
  for (const f of mine) if (f.span>=0) nextHeights.push(change.get(f)?.span ?? heights[f.span])
}
const json=value=>Buffer.from(JSON.stringify(value))
put('public/props/index.json',json(nextRows))
put('public/props/cells/index.json',json(nextCells))
put('public/props/cells/heights.json',json(nextHeights))
put('public/props/paving.bin',zip(json(paving)))
const text=JSON.stringify(thinned), version=createHash('sha1').update(text).digest('hex').slice(0,8)
const thinBytes=put('public/props/thinned.bin',zip(Buffer.from('{"version":"'+version+'","tiles":'+text+'}')))
put('gone.txt',Buffer.from(gone.map(p=>'public/'+p+'\n').join('')))
console.log(sums.taken+' of '+sums.triangles+' triangles taken out of '+sums.tiles+' tiles, '+megabytes(sums.before)+' before, '+megabytes(sums.after)+' now, '+gone.length+
  ' tiles gone, '+(sums.empty ?? 0)+' empty. Lists for the light maps '+Math.round(thinBytes/1000)+' kB')
