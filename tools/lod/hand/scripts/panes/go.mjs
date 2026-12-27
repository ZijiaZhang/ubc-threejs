// node go.mjs [--again] CODE ...   make.mjs rest, the tool, make.mjs join, hand.mjs
import fs from 'node:fs'
import {execFileSync,spawn} from 'node:child_process'
const here=import.meta.dirname, args=process.argv.slice(2), codes=args.filter(a=>a[0]!=='-'), run=(...a)=>execFileSync('node',a,{cwd:here,maxBuffer:1e8}).toString()
if (!args.includes('--again')) await Promise.all([0,1].map(k=>codes.filter((_,i)=>i%2===k)).filter(l=>l.length).map(l=>new Promise(done=>spawn('node',['make.mjs','rest',...l],{cwd:here,stdio:'inherit'}).on('exit',done))))
if (!args.includes('--join')) {
  fs.writeFileSync(here+'/table4.json',JSON.stringify({all:{},buildings:Object.assign({},...codes.map(c=>JSON.parse(fs.readFileSync(here+'/near4/'+c+'.json')).buildings))}))
  console.log(run(import.meta.dirname+'/../../../buildings.mjs','--from','near4','--out','try4','--table','table4.json','--workers','2',...codes))
}
console.log(run('make.mjs','join',...codes))
console.log(run('hand.mjs',...codes))
