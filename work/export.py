from pathlib import Path
import json,html,re
out=Path('outputs')
data=json.loads(Path('work/questions.txt').read_text())
assert len(data)==len(set(q['question'] for q in data))==50
for n,q in enumerate(data,1):
    assert q['page']==n and q['number']==(n if n<=26 else n-26)
    assert q['type']==('一、单选题' if n<=26 else '二、多选题') and q['points']==2
    assert q['question'] and len(q['options'])==(4 if n<=26 else 5)
    assert all(s.startswith(chr(65+i)+'.') and s[2:].strip() for i,s in enumerate(q['options']))
(out/'题目.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
esc=html.escape
cards=[]
for q in data:
    opts=''.join(f'<li><b>{s[0]}</b><span>{esc(s[2:])}</span></li>' for s in q['options'])
    cards.append(f'''<article data-type="{q['type'][2:]}"><div class="meta">全卷 {q['page']:02}　 /　 {q['type'][2:]} · 第 {q['number']} 题　 ·　{q['points']} 分</div><h2>{esc(q['question'])}</h2><ul>{opts}</ul></article>''')
style="""*{box-sizing:border-box}body{margin:0;color:#152e37;background:#f5f6f3;font:16px/1.75 -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif}main,header,nav>div{max-width:840px;margin:auto;padding:0 20px}header{padding-top:38px;padding-bottom:18px}.meta,small{color:#146e65;font-size:14px;font-weight:600}h1{margin:.15em 0;font-size:clamp(28px,5vw,38px);line-height:1.35}h2,h3{font-size:19px;line-height:1.65;margin:10px 0}p{margin:8px 0}nav{background:#f5f6f3f5;position:sticky;top:0;border-bottom:1px solid #d8e1de}nav>div,.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding-top:12px;padding-bottom:12px}input,button,select{color:inherit;font:inherit;background:white;border:1px solid #b6c9c6;border-radius:8px;padding:7px 12px}input{min-width:132px;flex:1}button{cursor:pointer}button:hover,button.primary{background:#05665e;color:white}button:disabled{opacity:.4;cursor:default}article,section{border:1px solid #dbe5df;background:white;margin:18px 0;padding:clamp(16px,4vw,28px);border-radius:14px}ul{list-style:none;padding:0;margin:12px 0 0}li{display:flex;align-items:baseline;gap:14px;padding:6px 0}li b{color:#107368;font-size:15px}pre{font:14px/1.65 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;padding:16px;border-radius:10px;background:#15353c;color:#e7f6f2}code{color:#066459}summary{cursor:pointer;color:#05665e;font-weight:600}footer{padding:18px 0 45px;color:#51666b}@media print{nav,button,details{display:none}body{background:white;font-size:12pt}article{break-inside:avoid;border:none;border-bottom:1px solid #aaa;padding:12px 0;margin:0}h2{font-size:14pt}article[hidden]{display:none}}"""
def head(title):
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><style>'+style+'</style><body>'
(out/'题目汇总.html').write_text(head('题目汇总 · 50 题')+'''<header><small>离线阅读　/　原卷顺序</small><h1>题目汇总</h1><p>26 道单选题　·　24 道多选题　·　共 100 分</p></header>
<nav><div><input id="query" type="search" aria-label="搜索题干或选项" placeholder="搜索题干或选项"><select id="kind" aria-label="按题型筛选"><option value="">全部题型</option><option>单选题</option><option>多选题</option></select><small id="count" aria-live="polite">50 / 50</small><button onclick="window.print()">打印</button></div></nav><main>
<p hidden id="empty">没有匹配的题目，请更换关键词或题型。</p>'''+''.join(cards)+'''<footer>保留页面原文和选项顺序。未记录已选项或答案。</footer></main>
<script>
const cards=[...document.querySelectorAll('article')],query=document.querySelector('#query'),kind=document.querySelector('#kind');
function filterCards(){
 let total=0;
 for(const card of cards){
   card.hidden=!!((kind.value && kind.value!==card.dataset.type)||!card.textContent.toLowerCase().includes(query.value.trim().toLowerCase()));
   if(!card.hidden) total++;
 }
 document.querySelector('#count').textContent=total+' / 50';
 document.querySelector('#empty').hidden=total>0;
}
query.oninput=kind.onchange=filterCards;
</script></body></html>''')
example="""// 只读取练习区里当前显示的这一题
function readOne() {
  const box = document.querySelector('#demo');
  const title = box.querySelector('h3').innerText;
  const options = [...box.querySelectorAll('ul li')]
    .map(li => li.innerText.trim());
  return {
    page: Number(box.querySelector('output').innerText.split('/')[0]),
    type: box.querySelector('h2').innerText,
    number: parseInt(title, 10),
    points: Number(title.match(/\\[(\\d+)分\\]/)[1]),
    question: title.split('分]')[1].trim(),
    options
  };
}

// 本地练习页同步更新。原网页若异步更新，需要等待目标题号出现。
function collect() {
  show(1);
  const rows = [];
  for (let i = 1; i <= 50; i++) {
    const item = readOne();
    const single = i <= 26;
    if (item.page !== i ||
        item.number !== (single ? i : i - 26) ||
        item.options.length !== (single ? 4 : 5) ||
        !item.question) {
      throw Error('第 ' + i + ' 题未完整显示，已停止');
    }
    rows.push(item);
    // 只点练习区里的下一题，末题不再点击
    if (i < 50) document.querySelector('#demo .next').click();
  }
  return rows;
}"""
(out/'开发者工具演示.html').write_text(head('开发者工具实测与练习')+'''<header><small>Chrome DevTools　/　入门实测</small><h1>翻到下一题，浏览器要重新取数据吗？</h1><p>本次在原网页上观察了 49 次连续翻页。下方练习区使用已导出的本地副本，操作不会影响原网页。</p></header>
<main><section><div class="meta">01　原网页上的观察</div><h2>先看有没有新的网络请求</h2>
<p>在 Mac 上按 ⌘ + ⌥ + I，选择 <strong>Network</strong>。确认左上角正在录制，清空筛选框。先看全部类型，出现大量请求时再用 <strong>Fetch/XHR</strong> 缩小范围。</p>
<p>这次从第 1 题翻到第 50 题，在第 1、2、10、27、50 题检查时，列表都显示 <code>Currently recording network activity</code>，没有出现请求条目。没有可供打开的 Response。</p>
<p><strong>可以推断</strong>，这些翻页用到了浏览器已能访问的数据。原页首次加载时的请求没有被这次录制覆盖，无法确定数据是否一次下发、保存在哪里，或关闭浏览器后是否仍能使用。</p>
<details><summary>上一次为什么卡在半道题？</summary><p>Sources 显示 <code>Paused on subtree modifications</code>。题目区域的 DOM 断点会在文字变化时让脚本暂停。此时新题型和旧题干可能同时显示。调试时可在 Sources → DOM breakpoints 中临时取消对应勾选，再按 F8 继续，等题号与题干一致后再读。</p></details></section>
<section><div class="meta">02　原网页上的提取方法</div><h2>再看页面现在画出了几道题</h2>
<p>DOM 是浏览器当前展示网页内容的结构。检查原页面时，<code>h2</code> 是题型，<code>h3</code> 是题号、分值和题干，第一个 <code>ul</code> 里的 <code>li</code> 是选项，第二个列表包含翻页控件。下面三行分别读取这三项。</p>
<pre>document.querySelector('h2').innerText
document.querySelector('h3').innerText
[...document.querySelector('ul').children].map(li =&gt; li.innerText)</pre>
<p>原页每次只显示一道题。我在浏览器中自动读取当前题，再操作“下一题”，对照全卷页码和组内编号。全卷第 27 题是多选第 1 题，所以用全卷页码区分记录。第 50 题读取后停止。</p></section>
<section><div class="meta">03　离线练习 · 无需登录</div><h2 style="font-size:22px" id="introTitle">亲眼看一次循环怎样收集题目</h2>
<p>点击“运行采集”，脚本会从第一题开始，依次读取下面的练习区。可以在 Network 观察整个过程，也可以直接看下方结果。练习页的数据已写在文件里。</p>
<div class="row"><button id="run" class="primary">运行采集</button><button id="save" disabled>下载练习结果 JSON</button></div>
<div role="status" id="status">尚未运行</div>
<article id="demo"><h2></h2><h3></h3><ul></ul><div class="row"><button class="prev">上一题</button><output></output><button class="next">下一题</button></div></article>
<details id="peek"><summary>查看采集结果示例</summary><pre id="result">运行后显示首题、跨题型处和末题。</pre></details>
<details><summary>查看练习区实际运行的 JavaScript 代码</summary><p>这里的 #demo 和 .next 是本地练习区的标记。原网页的按钮通过显示文字“下一题”定位。下方代码只适用于这份离线文件。</p><pre>'''+esc(example)+'''</pre></details></section><footer>原卷核对结果　·　50 个不同题干　/　224 个选项　/　无答案</footer></main>
<script>
const data='''+json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')+''';
const find=s=>document.querySelector(s);
let current=1, rows=[];
function show(n){
 const q=data[n-1]; if(!q)return;
 current=n;
 find('#demo h2').textContent=q.type;
 find('#demo h3').textContent=q.number+'、['+q.points+'分] '+q.question;
 find('#demo ul').replaceChildren(...q.options.map(v=>{const li=document.createElement('li');li.textContent=v;return li}));
 find('#demo output').textContent=n+' / 50';
 find('.prev').disabled=n===1;
 find('.next').disabled=n===50;
}
find('.prev').onclick=()=>show(current-1);
find('.next').onclick=()=>show(current+1);
show(1);
'''+example+'''
find('#run').onclick=()=>{
 try{
   rows=collect();
   if(JSON.stringify(rows)!==JSON.stringify(data))throw Error('读取内容和本地副本不一致');
   find('#status').textContent='已核对 '+rows.length+' 题，'+rows.reduce((s,q)=>s+q.options.length,0)+' 个选项。所有字段与本地副本一致。';
   find('#result').textContent=JSON.stringify([rows[0],rows[25],rows[26],rows[49]],null,2);
   find('#peek').open=true;
   find('#save').disabled=false;
 }catch(e){find('#status').textContent=e.message;find('#save').disabled=true}
};
find('#save').onclick=()=>{
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(rows,null,2)],{type:'application/json'}));
 a.download='练习结果.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
</script></body></html>'''.replace('<h2 style="font-size:22px" id="introTitle">','<h2>'))
