// The coarse light: what walls and ground show far away and until the fine light
// is there, the prepared reflections, the far shadows of the sun, the light in the
// air and the lists of a phone. It lies beside the fine light, in the repository of
// the light, because the site has no room for it. Each version has its own folder
// there and is never changed once it is published.
//
// The site keeps what nothing can be drawn without: the base of each sky and the
// small indexes. So a page whose light address does not answer goes on with the base.
import { atlasVersion } from './ios-atlas-cells.js'

const host=(atlasVersion>=5 && import.meta.env?.VITE_LIGHT || 'https://raw.githubusercontent.com/ZijiaZhang/ubc-lightmaps/main/').replace(/\/?$/,'/')
const root=host+'v'+atlasVersion+'-backup/'
export const backup=path=>root+path
export const isBackup=url=>url.startsWith(root)

// Shake hands with the other address while the page itself is still loading.
if (/^https?:/.test(host) && globalThis.document) {
  const link=document.createElement('link')
  link.rel='preconnect'
  link.crossOrigin=''
  link.href=host
  document.head.append(link)
}

// No answer for 8 s, no further piece for 15 s, or three failures with nothing
// good between them: the address is taken for dead, and whoever asks is told so at
// once instead of waiting. Half a minute later the next one may try again, after
// that the pauses double up to five minutes.
const ANSWER=8000, PIECE=15000, PAUSE=30000, LONGEST=300000
const under=new Set()
let until=-Infinity, pause=PAUSE, failures=0, heard=-Infinity
export const lightGone=()=>performance.now()<until

function gone() {
  return Object.assign(Error('The address of the light does not answer'),{permanent:true})
}
function failed(at=3) {
  if (lightGone() || ++failures<at) return
  failures=0
  until=performance.now()+pause
  pause=Math.min(LONGEST,2*pause)
  for (const stop of under) stop.abort()
}
export async function fromLight(url,options) {
  if (lightGone()) throw gone()
  const stop=new AbortController()
  let own=performance.now(), limit=ANSWER
  // One that only waits its turn behind the others is left alone, for a minute at most.
  const timer=setInterval(()=>{
    const now=performance.now()
    if (now-own>limit && now-heard>limit) failed(1)
    else if (now-own>60000) stop.abort()
  },500)
  const hear=()=>{own=heard=performance.now()}
  under.add(stop)
  try {
    const response=await fetch(url,{...options,credentials:'omit',signal:stop.signal})
    hear()
    if (!response.ok) {
      if (response.status>=500 || response.status===429) failed()
      return response
    }
    limit=PIECE
    const pieces=[], reader=response.body.getReader()
    for (let piece;!(piece=await reader.read()).done;) {
      hear()
      pieces.push(piece.value)
    }
    failures=0
    pause=PAUSE
    // The host may not say that it is a picture.
    return new Response(new Blob(pieces),{headers:{'Content-Type':url.endsWith('.webp') ? 'image/webp' : 'application/octet-stream'}})
  } catch(error) {
    failed()
    throw lightGone() ? gone() : error
  } finally {
    clearInterval(timer)
    under.delete(stop)
  }
}
