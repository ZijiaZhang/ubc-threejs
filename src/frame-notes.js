// What the page itself did since the last picture, for the debug overlay. The
// places where content arrives read the clock before and after their work and
// add the time to its kind. frame-timing.js takes the sums at the start of each
// picture while the overlay is open; nothing else reads them.
//
// tile, ground, house, light, lawn: milliseconds of script. bytes: unpacked
// files that arrived. made, beside: pipelines asked for in the middle of a
// picture and beside the walk; call: milliseconds inside those calls and in
// the making of shader modules; last: what the last pipeline was for.
// again: loads that failed and wait for another try. twice: pipelines that had
// been made before, counted while the overlay is open (watched).
// ready: with ?fast=1 what was prepared behind the loading screen, see gpu-prepare.js.
export const notes={tile:0,ground:0,house:0,light:0,lawn:0,shade:0,bytes:0,made:0,beside:0,call:0,again:0,twice:0,last:'',watched:false,ready:null}
export const kinds=['tile','ground','house','light','lawn']
// False behind a loading screen: slow pictures there are not the walk's.
export const stay={walking:false}

export function note(kind,since) {
  notes[kind]+=performance.now()-since
}
// For the log of the local server alone (walk-log.js makes `marks`): what the steps of a picture take, each
// from the step before it. Nothing on the site.
export const lap=name=>globalThis.marks?.lap(name)
// Everything of `kinds` together.
export const noted=()=>notes.tile+notes.ground+notes.house+notes.light+notes.lawn
export function clearNotes() {
  notes.tile=notes.ground=notes.house=notes.light=notes.lawn=notes.bytes=notes.made=notes.beside=notes.call=notes.again=notes.twice=0
  notes.last=''
}
