const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const code=fs.readFileSync('outputs/导出题目.js','utf8'),qs=JSON.parse(fs.readFileSync('outputs/题目.json'));
async function run(start,stop){
let i=start-1,clock=0,clicks=[],files=[],blob;
const get=()=>qs[i];
const mk=(label,step)=>({innerText:label,getClientRects:()=>[{}],getAttribute:()=>null,click(){assert(step);clicks.push(label);if(i+1!==stop)i+=step;assert(i>=0&&i<50)}});
const document={body:{get innerText(){return '上一题\n'+(i+1)+' / 50\n考试倒计时\n下一题'}},querySelector(s){const q=get();if(s==='h2')return {innerText:q.type};if(s==='h3')return {innerText:q.number+'、[2分] \n'+q.question,querySelector:()=>null};if(s==='ul')return {children:q.options.map(innerText=>({innerText})),querySelector:()=>null};return null},querySelectorAll:s=>[mk('交卷',0),mk('上一题',-1),mk('下一题',1)],createElement:()=>({click(){files.push(this.download)}})};
const window={};window.top=window;
const rows=await vm.runInNewContext(code,{document,window,console:{log(){},warn(){}},location:new URL('https://exam.yooc.me/group/10725069/exam/622051/take'),URL:{createObjectURL:b=>(blob=b,'blob:test'),revokeObjectURL(){}},Blob,Date:{now:()=>clock},setTimeout:(f,t)=>{clock+=t;f()}});
assert.equal(rows.length,stop||50);assert.equal(files.length,1);assert.equal(clicks.length,start-1+(stop||49));assert.equal(files[0],stop?'部分题目-'+stop+'题.txt':'题目汇总-50题.txt');const txt=await blob.text();for(const q of qs.slice(0,rows.length))for(const s of [q.question,...q.options])assert(txt.includes(s));console.log({start,stop,files,clicks:clicks.length});
}
(async()=>{await run(1);await run(32);await run(1,9)})();
