// Regression: a new editor must not reject a bridge of the same release.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const {version}=JSON.parse(fs.readFileSync('studio-edition.json','utf8'));
const code=fs.readFileSync('studio11_boot.js','utf8');
for(const name of ['studio.html','studio11.html','studio82.js','build-source/launcher81.go']) assert.ok(fs.readFileSync(name,'utf8').includes(version),name+' version mismatch');
async function simulate(editor,bridge,embedded=true){
 const messages=[],nodes=new Map();
 const el=id=>{if(!nodes.has(id))nodes.set(id,{value:'',options:[],style:{},textContent:''});return nodes.get(id)};
 const parent={postMessage:m=>messages.push(m)};
 const window={parent,top:parent,addEventListener(){}};
 const ctx={window,document:{getElementById:el,querySelector:()=>({textContent:'3D STUDIO / '+editor}),body:{classList:{add(){}},dataset:{}}},location:{pathname:embedded?'/3d/embed/':'/3d/',search:embedded?'?version='+editor:'',hash:'#'+('a'.repeat(32))},history:{replaceState(){}},localStorage:{getItem(){return null},setItem(){}},sessionStorage:{getItem(){return null},setItem(){}},URLSearchParams,fetch:async()=>({ok:true,json:async()=>({bridge_version:bridge,ready:false,directory:'test'})})};
 vm.runInNewContext(code,ctx);
 await new Promise(resolve=>setImmediate(resolve));
 return {messages,status:el('status').textContent};
}
(async()=>{
 for(const v of [version,'13.5.7']){
  let r=await simulate(v,v);assert.equal(r.messages[0]?.type,'pd11-ready');
  r=await simulate(v,'12.0.0');assert.equal(r.messages[0]?.type,'pd11-error');assert.ok(r.messages[0].message.includes(v)&&r.messages[0].message.includes('12.0.0'));
  r=await simulate(v,v,false);assert.match(r.status,/Установить 3D/);
 }
 console.log('3D version handshake regression passed');
})().catch(e=>{console.error(e);process.exitCode=1});
