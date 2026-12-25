// The names a module uses without declaring or importing them, by scope. A
// build does not complain about such a name and the page fails only when the
// line runs; the demo film is not run in a browser here, so its node test
// reads the files instead (tools/film-run-test.mjs).
//   node tools/free-names.mjs src/main.js src/props.js
import fs from 'node:fs'
import {pathToFileURL} from 'node:url'
import {parseAst} from 'rolldown/parseAst'

// What a browser has. A name of the browser's that is missing here is added here.
export const GLOBALS=new Set(`undefined NaN Infinity globalThis window document navigator location history performance console Math JSON Object Array Number String Boolean Symbol BigInt Date RegExp Error TypeError RangeError Promise Map Set WeakMap WeakSet WeakRef Proxy Reflect Intl
 ArrayBuffer SharedArrayBuffer DataView Float32Array Float64Array Int8Array Int16Array Int32Array Uint8Array Uint8ClampedArray Uint16Array Uint32Array BigInt64Array BigUint64Array Float16Array
 setTimeout clearTimeout setInterval clearInterval requestAnimationFrame cancelAnimationFrame requestIdleCallback queueMicrotask structuredClone fetch Response Request Headers AbortController AbortSignal URL URLSearchParams Blob File FileReader
 TransformStream ReadableStream WritableStream DecompressionStream CompressionStream TextDecoder TextEncoder Worker MessageChannel BroadcastChannel Image ImageData ImageBitmap createImageBitmap OffscreenCanvas HTMLCanvasElement HTMLElement Element Node Event CustomEvent
 localStorage sessionStorage indexedDB caches crypto atob btoa isNaN isFinite parseInt parseFloat encodeURIComponent decodeURIComponent alert confirm getComputedStyle matchMedia innerWidth innerHeight devicePixelRatio screen visualViewport
 ResizeObserver IntersectionObserver MutationObserver PerformanceObserver WebAssembly GPUTextureUsage GPUBufferUsage GPUShaderStage GPUMapMode arguments process self addEventListener removeEventListener dispatchEvent scrollTo open close VideoFrame DOMException PointerEvent KeyboardEvent WebGL2RenderingContext WebGLRenderingContext Audio AudioContext FinalizationRegistry escape unescape eval Option`.split(/\s+/))

export function freeNames(source) {
  const ast=parseAst(source,{sourceType:'module',lang:'js'})
  const free=new Set()
  const scopes=[new Set()]
  const declare=(node,scope)=>{
    if (!node) return
    switch (node.type) {
      case 'Identifier': scope.add(node.name); break
      case 'ObjectPattern': for (const p of node.properties) declare(p.type==='RestElement' ? p.argument : p.value,scope); break
      case 'ArrayPattern': for (const e of node.elements) declare(e,scope); break
      case 'AssignmentPattern': declare(node.left,scope); break
      case 'RestElement': declare(node.argument,scope); break
    }
  }
  // hoist declarations of a block or function body into its scope
  const hoist=(body,scope,fn)=>{
    const visit=node=>{
      if (!node || typeof node.type!=='string') return
      switch (node.type) {
        case 'VariableDeclaration':
          if (node.kind==='var' ? fn : true) for (const d of node.declarations) declare(d.id,scope)
          break
        case 'FunctionDeclaration': case 'ClassDeclaration': if (node.id) scope.add(node.id.name); return
        case 'ImportDeclaration': for (const s of node.specifiers) scope.add(s.local.name); return
        case 'ExportNamedDeclaration': case 'ExportDefaultDeclaration': visit(node.declaration); return
      }
    }
    for (const node of body) visit(node)
  }
  // var declarations anywhere inside a function body
  const vars=(node,scope)=>{
    if (!node || typeof node!=='object') return
    if (Array.isArray(node)) { for (const n of node) vars(n,scope); return }
    if (typeof node.type!=='string') return
    if (/Function/.test(node.type)) return
    if (node.type==='VariableDeclaration' && node.kind==='var') for (const d of node.declarations) declare(d.id,scope)
    for (const key in node) if (key!=='type' && node[key] && typeof node[key]==='object') vars(node[key],scope)
  }
  const known=name=>scopes.some(scope=>scope.has(name)) || GLOBALS.has(name)
  const use=node=>{ if (!known(node.name)) free.add(node.name) }
  const pattern=node=>{            // default values and computed keys inside a pattern are expressions
    if (!node) return
    switch (node.type) {
      case 'ObjectPattern': for (const p of node.properties) { if (p.type==='RestElement') pattern(p.argument); else { if (p.computed) walk(p.key); pattern(p.value) } } break
      case 'ArrayPattern': for (const e of node.elements) pattern(e); break
      case 'AssignmentPattern': pattern(node.left); walk(node.right); break
      case 'RestElement': pattern(node.argument); break
      case 'Identifier': break
      default: walk(node)
    }
  }
  const fnScope=node=>{
    const scope=new Set()
    if (node.id && node.type==='FunctionExpression') scope.add(node.id.name)
    for (const p of node.params) declare(p,scope)
    scopes.push(scope)
    for (const p of node.params) pattern(p)
    if (node.body.type==='BlockStatement') {
      hoist(node.body.body,scope,true)
      vars(node.body.body,scope)
      for (const n of node.body.body) walk(n)
    } else walk(node.body)
    scopes.pop()
  }
  const block=(body,extra)=>{
    const scope=new Set()
    extra?.(scope)
    hoist(body,scope,false)
    scopes.push(scope)
    for (const n of body) walk(n)
    scopes.pop()
  }
  function walk(node) {
    if (!node || typeof node!=='object') return
    if (Array.isArray(node)) { for (const n of node) walk(n); return }
    switch (node.type) {
      case 'Identifier': use(node); return
      case 'MemberExpression': walk(node.object); if (node.computed) walk(node.property); return
      case 'Property': if (node.computed) walk(node.key); walk(node.value); return
      case 'PropertyDefinition': case 'MethodDefinition': if (node.computed) walk(node.key); walk(node.value); return
      case 'LabeledStatement': walk(node.body); return
      case 'BreakStatement': case 'ContinueStatement': return
      case 'ImportDeclaration': return
      case 'ExportNamedDeclaration': if (node.declaration) walk(node.declaration); else if (!node.source) for (const s of node.specifiers) use(s.local); return
      case 'ExportAllDeclaration': return
      case 'MetaProperty': return
      case 'VariableDeclaration': for (const d of node.declarations) { pattern(d.id); walk(d.init) } return
      case 'FunctionDeclaration': case 'FunctionExpression': case 'ArrowFunctionExpression': fnScope(node); return
      case 'ClassDeclaration': case 'ClassExpression': {
        const scope=new Set(); if (node.id) scope.add(node.id.name)
        scopes.push(scope); walk(node.superClass); walk(node.body.body); scopes.pop(); return
      }
      case 'BlockStatement': block(node.body); return
      case 'StaticBlock': block(node.body); return
      case 'ForStatement': case 'ForInStatement': case 'ForOfStatement': {
        const scope=new Set(), head=node.init ?? node.left
        if (head?.type==='VariableDeclaration') for (const d of head.declarations) declare(d.id,scope)
        scopes.push(scope)
        walk(head); walk(node.test); walk(node.update); walk(node.right); walk(node.body)
        scopes.pop(); return
      }
      case 'CatchClause': block(node.body.body,scope=>declare(node.param,scope)); return
      case 'SwitchStatement': {
        walk(node.discriminant)
        const scope=new Set()
        for (const c of node.cases) hoist(c.consequent,scope,false)
        scopes.push(scope)
        for (const c of node.cases) { walk(c.test); walk(c.consequent) }
        scopes.pop(); return
      }
      case 'AssignmentExpression': if (node.left.type==='Identifier' || node.left.type==='MemberExpression') walk(node.left); else pattern(node.left); walk(node.right); return
    }
    for (const key in node) if (key!=='type' && key!=='start' && key!=='end' && node[key] && typeof node[key]==='object') walk(node[key])
  }
  hoist(ast.body,scopes[0],true)
  vars(ast.body,scopes[0])
  for (const node of ast.body) walk(node)
  return free
}

if (import.meta.url===pathToFileURL(process.argv[1] ?? '').href) {
  for (const file of process.argv.slice(2)) console.log(file+':',[...freeNames(fs.readFileSync(file,'utf8'))].join(', ') || 'nothing')
}
