// Logical WebGL storage only. Driver padding, staging, canvas buffers and
// CPU copies aren't visible here. Install once, before Three's first upload.
const readers=new WeakMap()
const unavailable=()=>null

export function trackMemory(gl) {
  if (!gl || !gl.texStorage3D) return unavailable
  if (readers.has(gl)) return readers.get(gl)

  const bytes={buffers:0,textures:0,renderbuffers:0,total:0,peak:0}
  // Only retain small counters in binding slots. No references to upload
  // sources or GL handles, and no synchronous GL queries in the draw loop.
  const records=new WeakMap()
  function record(object) {
    if (!object) return null
    let entry=records.get(object)
    if (!entry) records.set(object,entry={size:0})
    return entry
  }
  function resize(kind,entry,size) {
    if (!entry || entry.deleted || !Number.isFinite(size) || size<0) return
    const delta=Math.trunc(size)-entry.size
    entry.size+=delta
    bytes[kind]+=delta
    bytes.total+=delta
    bytes.peak=Math.max(bytes.peak,bytes.total)
  }

  const methods={}
  function watch(name,after) {
    const native=gl[name]
    methods[name]=function() {
      const result=native.apply(this,arguments)
      after.apply(null,arguments)
      return result
    }
  }
  for (const type of ['Buffer','Texture','Renderbuffer']) {
    const kind=type.toLowerCase()+'s'
    watch('delete'+type,object=>{
      const entry=records.get(object)
      if (!entry) return
      resize(kind,entry,0)
      entry.deleted=true
      records.delete(object)
    })
  }

  // Element arrays follow the active VAO, other bindings are context-wide.
  const buffers={},defaultVAO={}
  let vao=defaultVAO
  watch('bindVertexArray',object=>{vao=record(object)||defaultVAO})
  watch('deleteVertexArray',object=>{
    if (records.get(object)===vao) vao=defaultVAO
    records.delete(object)
  })
  function bindBuffer(target,object) {
    if (target===gl.ELEMENT_ARRAY_BUFFER) vao.index=record(object)
    else buffers[target]=record(object)
  }
  watch('bindBuffer',bindBuffer)
  watch('bindBufferBase',(target,index,object)=>bindBuffer(target,object))
  watch('bindBufferRange',(target,index,object)=>bindBuffer(target,object))
  watch('bufferData',(target,data,usage,offset=0,length=0)=>{
    const entry=target===gl.ELEMENT_ARRAY_BUFFER ? vao.index : buffers[target]
    const stride=data?.BYTES_PER_ELEMENT||1
    resize('buffers',entry,typeof data==='number' ? data :
      length ? length*stride : (data?.byteLength||0)-offset*stride)
  })

  // Sized formats used by the scene. Treat depth24 and unknowns as 4 bytes.
  const sizes={
    [gl.R8]:1,[gl.STENCIL_INDEX8]:1,[gl.RG8]:2,[gl.R16F]:2,[gl.DEPTH_COMPONENT16]:2,
    [gl.RGB565]:2,[gl.RGBA4]:2,[gl.RGB5_A1]:2,[gl.RGB8]:3,[gl.SRGB8]:3,
    [gl.RGB16F]:6,[gl.RGBA16F]:8,[gl.RG32F]:8,[gl.DEPTH32F_STENCIL8]:8,
    [gl.RGB32F]:12,[gl.RGBA32F]:16
  }
  const channels={[gl.RGBA]:4,[gl.RGB]:3,[gl.RG]:2,[gl.RED]:1}
  function pixelSize(format,type) {
    return channels[format] ? channels[format]*(type===gl.FLOAT?4:type===gl.HALF_FLOAT?2:1) :
      sizes[format]||4
  }
  let renderbuffer
  watch('bindRenderbuffer',(target,object)=>{renderbuffer=record(object)})
  function renderStorage(target,samples,format,w,h) {
    resize('renderbuffers',renderbuffer,w*h*pixelSize(format)*Math.max(1,samples))
  }
  watch('renderbufferStorageMultisample',renderStorage)
  watch('renderbufferStorage',(target,format,w,h)=>renderStorage(target,1,format,w,h))

  const units=[{}]
  let unit=units[0]
  watch('activeTexture',slot=>{unit=units[slot-gl.TEXTURE0]??={}})
  watch('bindTexture',(target,object)=>{unit[target]=record(object)})
  function storage(target,levels,format,w,h,d=1) {
    // ASTC 4x4 (linear and sRGB) allocates a full 16-byte block even for a 1x1 mip.
    const astc=format===0x93b0 || format===0x93d0
    const stride=astc ? 16 : pixelSize(format)
    let size=0
    for (let i=0;i<Math.trunc(levels);i++) {
      size+=(astc ? Math.ceil(w/4)*Math.ceil(h/4) : w*h)*stride*d
      w=Math.max(1,w>>1)
      h=Math.max(1,h>>1)
      if (target===gl.TEXTURE_3D) d=Math.max(1,d>>1)
    }
    resize('textures',unit[target],size*(target===gl.TEXTURE_CUBE_MAP?6:1))
  }
  watch('texStorage2D',storage)
  watch('texStorage3D',storage)

  // Mutable render targets may replace one mip or one cube face at a time.
  function levelSize(entry,side,level,size) {
    const key=side*32+level
    const levels=entry.levels??=new Map()
    resize('textures',entry,entry.size+size-(levels.get(key)||0))
    levels.set(key,size)
  }
  function image(side,level,format,type,w,h,d=1) {
    const entry=unit[side>=gl.TEXTURE_CUBE_MAP_POSITIVE_X && side<=gl.TEXTURE_CUBE_MAP_NEGATIVE_Z ?
      gl.TEXTURE_CUBE_MAP : side]
    if (!entry) return
    const bpp=pixelSize(format,type)
    if (level===0) entry.base={w,h,d,bpp}
    entry.generated=false
    levelSize(entry,side,level,w*h*d*bpp)
  }
  watch('texImage2D',function(side,level,format,w,h,source,external,type) {
    if (arguments.length===6) {
      type=h
      w=source?.videoWidth||source?.naturalWidth||source?.width
      h=source?.videoHeight||source?.naturalHeight||source?.height
    }
    image(side,level,format,type,w,h)
  })
  watch('texImage3D',(side,level,format,w,h,d,border,external,type)=>image(side,level,format,type,w,h,d))
  watch('generateMipmap',target=>{
    const entry=unit[target]
    if (!entry?.base || entry.generated) return
    entry.generated=true
    const cube=target===gl.TEXTURE_CUBE_MAP
    let {w,h,d,bpp}=entry.base
    const levels=Math.floor(Math.log2(Math.max(w,h,target===gl.TEXTURE_3D?d:1)))
    for (let level=1;level<=levels;level++) {
      w=Math.max(1,w>>1)
      h=Math.max(1,h>>1)
      if (target===gl.TEXTURE_3D) d=Math.max(1,d>>1)
      for (let i=0;i<(cube?6:1);i++)
        levelSize(entry,cube?gl.TEXTURE_CUBE_MAP_POSITIVE_X+i:target,level,w*h*d*bpp)
    }
  })

  // Some hosts expose a non-extensible context. Never patch the prototype.
  if (!Object.isExtensible(gl) || Object.keys(methods).some(name=>typeof gl[name]!=='function'))
    return unavailable
  const originals=new Map()
  try {
    for (const [name,value] of Object.entries(methods)) {
      const original=Object.getOwnPropertyDescriptor(gl,name)
      Object.defineProperty(gl,name,{configurable:true,writable:true,value})
      originals.set(name,original)
    }
  } catch {
    for (const [name,original] of originals) {
      if (original) Object.defineProperty(gl,name,original)
      else delete gl[name]
    }
    return unavailable
  }
  const read=()=>({...bytes})
  readers.set(gl,read)
  return read
}
