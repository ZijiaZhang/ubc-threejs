// node sheet.mjs <jobs.json>    jobs: [{bin, out, cells:[{label:[..],at:[first,count]}], columns, size}]   draws sheets of small things
import http from 'node:http';import fs from 'node:fs';import path from 'node:path'
const R=import.meta.dirname,L=JSON.parse(fs.readFileSync(R+'/local.json')),{takeSlot,freeSlot,guard,kill,launch}=await import('file:///'+L.browser)
const jobs=JSON.parse(fs.readFileSync(process.argv[2]))
const server=http.createServer((q,s)=>{try{const u=new URL(q.url,'http://x').pathname
 if(u==='/'){s.setHeader('content-type','text/html');return s.end(fs.readFileSync(R+'/sheet.html'))}
 if(u.startsWith('/nm/')&&!u.includes('..')){s.setHeader('content-type','application/javascript');return s.end(fs.readFileSync(path.join(L.modules,u.slice(4))))}
 s.end(fs.readFileSync(jobs[+u.slice(1)].bin))}catch(e){s.writeHead(500);s.end(String(e))}})
await new Promise(r=>server.listen(0,'127.0.0.1',r))
await takeSlot(400e3,20*60e3);guard();const browser=await launch(1,[],{timeout:40000}),t=Date.now()
try{for(let k=0;k<jobs.length;k++){const p=await browser.newPage();p.on('pageerror',e=>console.log('PAGE',e.message));p.on('console',m=>{if(m.type()==='error')console.log('PAGE',m.text())});await p.goto('http://127.0.0.1:'+server.address().port+'/');await p.waitForFunction(()=>window.ready,null,{timeout:60000})
 const {out,bin,...j}=jobs[k];fs.writeFileSync(out,Buffer.from(await p.evaluate(j=>draw(j),{...j,bin:'/'+k}),'base64'));await p.close();console.log(out,((Date.now()-t)/1000).toFixed(0)+'s')}}
catch(e){console.log('FAILED',e.message.slice(0,500));process.exitCode=1}finally{await Promise.race([browser.close(),new Promise(r=>setTimeout(r,6000))]);kill();freeSlot();process.exit()}
