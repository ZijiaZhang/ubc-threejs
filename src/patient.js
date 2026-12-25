// A fetch that does not wait for ever. With a film on the page or ?fast=1 the
// loader asks through this (assets.js load()).
//
// A transfer can hang, as when a phone changes from one network to another:
// the browser keeps it open for minutes, and it held one of the two places a
// walk has. Here it is given up, and retry() in assets.js asks again, after
// 12 s without an answer or 15 s without another piece, if no other transfer
// heard anything in that time either. One that only waits its turn behind the
// others on a slow line is left alone, for a minute at most.
const WAIT={answer:12000,piece:15000,most:60000,look:1000}
// When any of them last heard from the line.
let heardAny=-Infinity
export function patient(url,options,wait=WAIT) {
  const stop=new AbortController()
  let own=performance.now(), limit=wait.answer, timer=setTimeout(check,wait.look)
  function check() {
    const now=performance.now(), silent=now-own
    if (silent>=wait.most || silent>=limit && now-heardAny>=limit) stop.abort()
    else timer=setTimeout(check,wait.look)
  }
  const done=()=>clearTimeout(timer)
  const heard=()=>{
    own=heardAny=performance.now()
    limit=wait.piece
  }
  return fetch(url,{...options,signal:stop.signal}).then(response=>{
    if (response.status!==200 || !response.body) {
      done()
      return response
    }
    heard()
    const body=response.body.pipeThrough(new TransformStream({
      transform(piece,out) {
        heard()
        out.enqueue(piece)
      },
      flush:done,
    }))
    return new Response(body,{status:response.status,statusText:response.statusText,headers:response.headers})
  },error=>{
    done()
    throw error
  })
}
