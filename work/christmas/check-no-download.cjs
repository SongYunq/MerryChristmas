const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const file = name => fs.readFileSync('MerryChristmas/'+name,'utf8');
const bank = JSON.parse(file('bank.json'));
const questions = JSON.parse(fs.readFileSync('outputs/题目.json','utf8'));
const key=s=>s.normalize('NFC').replace(/\s+/g,'');
const answers=questions.map(q=>bank.find(x=>key(x.question)===key(q.question)).answer);
const popup=file('popup.js'),runner=file('runner.js');
assert.doesNotMatch([popup,runner,file('popup.html'),file('popup.css'),file('manifest.json')].join(''),/download|Blob|createObjectURL|#save|导出|\bexport\b|\.txt\b|\brows\b/);
async function check(haltAt){
 let listener, index=0, downloads=0, selections=questions.map(()=>new Set());
 const visible={getClientRects:()=>[{}],getAttribute:()=>null};
 const bar={get innerText(){return '上一题\n'+(index+1)+' / 50\n下一题'},querySelectorAll:()=>['上一题','下一题'].map((innerText,j)=>({...visible,innerText,click(){index+=j?1:-1}}))};
 const question=()=>questions[index];
 const elem=()=>({style:{},isConnected:true,attachShadow:elem,append(){},setAttribute(){},addEventListener(){},remove(){}});
 const document={hidden:false,addEventListener(){},getElementById(){return null},body:{innerText:'自测',append(){}},createElement(name){if(name==='a') downloads++;return elem()},
 querySelectorAll(s){return s==='ul'?[bar]:[]},
 querySelector(s){if(s==='h2')return {innerText:question().type};
 if(s==='h3')return {innerText:question().number+'、[2分] '+question().question};
 if(s==='ul')return {children:question().options.map((innerText,j)=>({...visible,tagName:'LI',innerText,closest:()=>null,querySelector:()=>null,getAttribute:()=>String(selections[index].has(j)),click(){
  const set=selections[index];if(index<26)set.clear();if(set.has(j))set.delete(j);else set.add(j);
 }}))};return null;}};
 const window={addEventListener(){}};window.top=window;
 const chrome={runtime:{id:'test',onMessage:{addListener(l){listener=l}}}};
 const url='https://exam.yooc.me/group/123/exam/456/take';
 const dispatch=command=>{let result;listener({channel:'yooc-local-209-v1',command,bank},{id:'test'},r=>result=r);return result};
 vm.runInNewContext(runner,{document,window,location:new URL(url),chrome,getComputedStyle:()=>({visibility:'visible'}),setTimeout:f=>setImmediate(f)});
 assert.equal(dispatch('status').mode,'ready');dispatch('start');
 let state;
 for(let i=0;i<2000;i++){
   await new Promise(resolve=>setImmediate(resolve));
   state=dispatch('status');
   if(state.mode==='stopped'||state.mode==='done'||state.mode==='error')break;
   if(haltAt && state.done===haltAt)dispatch('stop');
 }
 assert.equal(state.mode,haltAt?'stopped':'done',state.message);assert.equal(state.done,haltAt||50);
 assert.equal(dispatch('export'),undefined);assert.equal(downloads,0);
 const controls=Object.fromEntries(['#go','#status','#current','#tag','#done','progress'].map(k=>[k,{}]));
 const view={body:{dataset:{}},querySelector:s=>controls[s],createElement(){downloads++;throw Error('unexpected creation')}};
 const ctx={document:view,chrome:{tabs:{query:async()=>[{id:1,url}],sendMessage:async()=>state},runtime:{getURL:x=>x},scripting:{executeScript:async()=>{}}},fetch:async()=>({json:async()=>bank}),clearTimeout};
 vm.runInNewContext(popup,ctx);
 await new Promise(resolve=>setImmediate(resolve));assert.equal(controls.progress.value,state.done);assert.equal(downloads,0);
 console.log(controls['#tag'].textContent, state.done, 'downloads', downloads);
}
(async()=>{await check(0);await check(9)})().catch(e=>{console.error(e);process.exitCode=1});
