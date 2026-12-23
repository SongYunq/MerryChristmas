// 自测 · 在原网页的开发者工具中运行。只读取自己选择的本地文件。
// 只点选项、上一题及下一题。末题核对后结束，不操作交卷。网站可能自动保存作答。
(() => {
  'use strict';
  // 群组号、试卷号随账号或试卷变化。只匹配答题页，忽略查询串和锚点。
  const route = /^\/group\/(\d+)\/exam\/(\d+)\/take\/?$/;
  function currentExam() {
    if (window !== window.top || location.origin !== 'https://exam.yooc.me') return null;
    const match = route.exec(location.pathname);
    return match ? match[1] + '/' + match[2] : null;
  }
  const initialExam = currentExam();
  const id = 'yooc-selftest-txt';
  const letters = 'ABCDE';
  const clean = s => String(s).normalize('NFKC').replace(/\s+/g, '');
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  function check(ok, message) { if (!ok) throw new Error(message); }
  check(initialExam, '请在优课答题页的顶层运行，路径应为 /group/群组号/exam/试卷号/take。');
  check(!document.getElementById(id) && !document.getElementById('yooc-selftest02-txt'),
        '面板已经打开，请先关闭旧面板。');
  function checkExport() {
    check(typeof window.stopYoocExport !== 'function', '导出脚本正在翻页，请等导出完成或停止导出后再运行。');
  }
  checkExport();

  // TXT 的多选题从 1 重新编号。重复、越界和缺项在任何点击之前报错。
  function parse(text) {
    const results = new Map();
    let group = 0;
    for (const [i, raw] of text.split(/\r\n?|\n/).entries()) {
      const s = clean(raw).toUpperCase();
      if (!s) continue;
      if (/^一[、.]单选题$/.test(s)) { group = 1; continue; }
      if (/^二[、.]多选题$/.test(s)) { group = 2; continue; }
      const m = s.match(/^(单选题|多选题)?(\d+)[.、:）)]([A-E]+)$/);
      const msg = '请检查 TXT 第 ' + (i + 1) + ' 行';
      check(group && m && (!m[1] || m[1] === (group === 1 ? '单选题' : '多选题')), msg);
      const num = Number(m[2]), a = m[3], single = group === 1;
      check(num >= 1 && num <= (single ? 26 : 24), msg + '的编号');
      check((single ? /^[A-D]$/.test(a) : a.length >= 2) && new Set(a).size === a.length, msg + '的字母');
      const p = single ? num : num + 26;
      check(!results.has(p), msg + '，有重复题号');
      results.set(p, [...a].sort().join(''));
    }
    check(results.size === 50, '需要 26 道单选和 24 道多选，实际读到 ' + results.size + ' 道。');
    return results;
  }

  // 如果答案依据旧题单编写，可选入对应的题目.json，按题干和选项原文重新对应。
  function reference(data) {
    const index = new Map();
    check(Array.isArray(data) && data.length === 50, '题目 JSON 应包含 50 道题。');
    data.forEach((r, i) => {
      const key = clean(r.question);
      check(r.page === i+1 && typeof r.question === 'string' && key && !index.has(key) &&
        Array.isArray(r.options) && r.options.length === (i < 26 ? 4 : 5), '题目 JSON 有缺项、重复或顺序错误。');
      const choices = r.options.map((v,j) => {
        const s = clean(v);
        check(s.startsWith(letters[j]+'.') && s.length > 2, '题目 JSON 的选项格式有误。');
        return s.slice(2);
      });
      check(new Set(choices).size === choices.length, '题目 JSON 中存在同名选项。');
      index.set(key, {page:i+1, choices});
    });
    return index;
  }
  function target(q, answers, ref) {
    if (!ref) return answers.get(q.page);
    const old = ref.get(q.key);
    check(old && old.choices.length === q.choices.length, '题干未匹配原始题单，已停止。');
    const order = q.choices.map(v => old.choices.indexOf(v));
    check(!order.includes(-1) && new Set(order).size === order.length, '选项未匹配原始题单，已停止。');
    return order.map((j,i) => answers.get(old.page).includes(letters[j]) ? letters[i] : '').join('');
  }

  let stopped = false, running = false, version = 0, plan = null;
  const visible = el => el.getClientRects().length > 0 && getComputedStyle(el).visibility === 'visible';
  // 只读取与上一题、下一题同处一栏的页码，避免把题干、答题卡或日志里的数字当成页码。
  function pager() {
    const bars = [...document.querySelectorAll('ul')].filter(ul => {
      const labels = [...ul.querySelectorAll('button')].filter(visible).map(b => b.innerText.trim());
      return labels.includes('上一题') && labels.includes('下一题');
    });
    if (bars.length !== 1) return null;
    const bar = bars[0];
    const found = [...bar.innerText.matchAll(/(?:^|\n)\s*(\d+)\s*\/\s*50\s*(?=\n|$)/g)];
    if (found.length !== 1) return null;
    const page = Number(found[0][1]);
    return page >= 1 && page <= 50 ? {bar, page} : null;
  }
  const mountedPage = pager()?.page;
  function guard() {
    checkExport();
    check(!stopped, '已手动停止，之前的选项可能已经保存。');
    check(currentExam() === initialExam && host.isConnected, '试卷已切换或面板已关闭，请核对试卷后重新运行。');
    check(!document.hidden, '页面已切到后台，请回到试卷后重新运行。');
    check(![...document.querySelectorAll('dialog[open],[role="dialog"],[aria-modal="true"]')].some(visible)
      && !/请完成安全验证|确认交卷|确定交卷|确认提交|考试已结束|登录已失效/.test(document.body.innerText),
      '遇到弹窗、验证或考试状态变化，请检查页面。');
  }
  function selected(li) {
    const input = li.querySelector('input[type="checkbox"],input[type="radio"]');
    if (input) return input.checked;
    const flag = li.getAttribute('aria-checked') ?? li.querySelector('[aria-checked]')?.getAttribute('aria-checked');
    if (flag === 'true' || flag === 'false') return flag === 'true';
    // 此页面用带图标的 li 显示选项。白色为未选，浅蓝色为选中。
    if (!li.querySelector('.icon svg')) return null;
    const bg = getComputedStyle(li).backgroundColor.match(/^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/);
    if (!bg) return null;
    const [r,g,b] = bg.slice(1).map(Number);
    if (r >= 200 && b >= 245 && b-r >= 12 && g > r && g <= b) return true;
    if (r === 255 && g === 255 && b === 255 && !li.matches('.selected,.checked,.active,.is-selected,.is-checked')) return false;
    return null;
  }
  function read() {
    guard();
    const page = pager()?.page;
    const type = document.querySelector('h2')?.innerText.trim();
    const title = document.querySelector('h3')?.innerText.trim().match(/^(\d+)、\s*\[2分\]\s*([\s\S]+)$/);
    const nodes = [...(document.querySelector('ul')?.children || [])];
    const single = page <= 26;
    if (!page || page > 50 || !title || Number(title[1]) !== (single ? page : page-26) ||
      type !== (single ? '一、单选题' : '二、多选题') || nodes.length !== (single ? 4 : 5)) return null;
    const opts = nodes.map(n => clean(n.innerText));
    if (!nodes.every((n,i) => n.tagName === 'LI' && visible(n) && opts[i].startsWith(letters[i]+'.') && opts[i].length > 2)) return null;
    const states = nodes.map(selected);
    if (states.includes(null)) return null;
    const chosen = states.map((v,i) => v ? letters[i] : '').join('');
    if (single && chosen.length > 1) return null;
    const key = clean(title[2]), choices = opts.map(s => s.slice(2));
    return {page, key, choices, nodes, chosen, signature:JSON.stringify([page,key,choices])};
  }
  async function stable(page, signature, chosen) {
    let last;
    for (let i=0; i<40; i++) {
      const q = read();
      if (q && (!page || q.page === page) && (!signature || q.signature === signature) &&
          (chosen === undefined || q.chosen === chosen)) {
        if (last && last.signature === q.signature && last.chosen === q.chosen) return q;
        last = q;
      } else last = null;
      await sleep(150);
    }
    throw Error('无法确认' + (page ? '第 ' + page + ' 题' : '当前题') + '的页码或选中状态，请检查页面。没有重试点击。');
  }
  function fresh(q) {
    const now = read();
    check(now && now.signature === q.signature && now.chosen === q.chosen, '题目或选项发生意外变化，已停止。');
    return now;
  }
  async function move(q, step) {
    check(running && !stopped, '未启动或已停止，不能翻页。');
    const dest = q.page + step;
    check((step === -1 || step === 1) && dest >= 1 && dest <= 50, '已到边界。');
    const label = step === 1 ? '下一题' : '上一题';
    fresh(q);
    const nav = pager();
    check(nav?.page === q.page, '翻页栏发生变化，已停止。');
    const buttons = [...nav.bar.querySelectorAll('button')].filter(b =>
      visible(b) && b.innerText.trim() === label && !b.disabled && b.getAttribute('aria-disabled') !== 'true' &&
      !(b.form && b.type === 'submit'));
    check(buttons.length === 1, '无法确认“' + label + '”按钮。');
    buttons[0].click();
    const next = await stable(dest);
    check(next.key !== q.key, '题干还没有切换。');
    return next;
  }
  async function apply(q, wanted) {
    check(running && !stopped, '未启动或已停止，不能选择。');
    const single = q.page <= 26;
    const toggles = single ? (q.chosen === wanted ? [] : [wanted]) :
      [...wanted].filter(c=>!q.chosen.includes(c)).concat([...q.chosen].filter(c=>!wanted.includes(c)));
    for (const letter of toggles) {
      const li = fresh(q).nodes[letters.indexOf(letter)];
      check(li && !li.closest('button,a,form') && !li.querySelector('button,a,input[type="submit"]'), '非预期的选项结构。');
      const expected = single ? wanted : [...letters].filter(c => q.chosen.includes(c) !== (c === letter)).join('');
      li.click();
      q = await stable(q.page, q.signature, expected);
    }
    check(q.chosen === wanted, '选中状态没有与 TXT 一致。');
    return q;
  }

  // 文件选择器放在独立面板里。文件不上传，内容只按文本和 JSON 解析。
  const host = document.createElement('div');
  host.id = id;
  host.style.cssText = 'all:initial;position:fixed;z-index:2147483647;right:10px;bottom:12%;width:min(330px,93vw);';
  const root = host.attachShadow({mode:'closed'});
  root.innerHTML = '<style>section{background:white;color:#19343f;border:1px solid #b9cbd4;box-shadow:0 6px 32px #1233;border-radius:12px;padding:14px;font:14px/1.55 system-ui;max-height:72vh;overflow:auto}label,input[type=file]{display:block;margin:7px 0;width:100%}button{padding:6px 11px;border:1px solid #b9cbd4;border-radius:6px;cursor:pointer;background:white;color:#19343f}button:disabled{opacity:.5;cursor:default}#go{background:#006b62;color:white}p{white-space:pre-wrap;overflow-wrap:anywhere;margin:8px 0;color:#095955}</style>' +
    '<section><strong>自测 · 选完停在第 50 题</strong>' +
    '<label>答案 TXT<input id="txt" type="file" accept=".txt"></label>' +
    '<label>可选 · 答案所依据的题目 JSON<input id="ref" type="file" accept=".json"></label>' +
    '<p id="status" role="status">只选 TXT 时按当前题号填写。若曾换序，请同时选择与答案配套的题目 JSON。</p>' +
    '<label><input type="checkbox" id="ok"> 已核对顺序，允许按文件替换已有选择。网站可能自动保存。</label>' +
    '<button type="button" id="go" disabled>开始</button> <button type="button" id="stop">关闭</button></section>';
  // 让面板中的按键、粘贴和鼠标事件留在面板内，不触发网页冒泡阶段的快捷键。
  for (const name of ['keydown','keyup','keypress','paste','click','pointerdown','pointerup','mousedown','mouseup','change','input']) {
    root.addEventListener(name, event => event.stopPropagation());
  }
  document.body.append(host);
  const get = s => root.querySelector(s);
  const txt=get('#txt'), refFile=get('#ref'), ok=get('#ok'), go=get('#go'), stop=get('#stop'), status=get('#status');
  const say = text => { status.textContent = text; console.log('[自测]',text); };
  console.log('[自测] 面板已打开，' + (mountedPage ? '当前第 ' + mountedPage + ' 题，' : '') + '等待点击开始。');
  async function preview() {
    if (running) return;
    const v = ++version;
    plan = null; stopped = false; ok.checked = false; go.disabled = true;
    try {
      const f = txt.files[0], j = refFile.files[0];
      check(f, '请选择答案 TXT 文件。');
      check(f.size < 100000 && (!j || j.size < 2000000), '文件过大，请检查所选文件。');
      const answers = parse(await f.text());
      const ref = j ? reference(JSON.parse(await j.text())) : null;
      const q = await stable();
      if (v !== version) return;
      const want = target(q,answers,ref);
      plan = {answers,ref,signature:q.signature};
      say('26 道单选 + 24 道多选 · ' + (ref ? '按题干和选项文字匹配' : '按本次题号匹配') +
        '\n当前第 ' + q.page + ' 题拟选 ' + want + '，已选 ' + (q.chosen || '无') +
        '。\n' + (mountedPage && mountedPage !== q.page ? '面板打开时是第 ' + mountedPage + ' 题，启动前页码已变化。\n' : '') +
        (q.page === 1 ? '已在第 1 题，开始后直接填写。' : '开始后将从当前题回到第 1 题，再按文件填写。'));
    } catch(e) { if (v === version) say(e.message); }
    go.disabled = !plan || !ok.checked;
  }
  txt.onchange = refFile.onchange = preview;
  ok.onchange = () => { go.disabled = running || !ok.checked || !plan; };
  stop.onclick = () => {
    if (running) { stopped = true; say('正在停止…'); }
    else { version++; host.remove(); }
  };
  go.onclick = async event => {
    if (!event.isTrusted || go.disabled || running || !plan || !ok.checked) return;
    const {answers,ref,signature} = plan;
    running = true; stopped = false; stop.textContent = '立即停止';
    go.disabled = ok.disabled = txt.disabled = refFile.disabled = true;
    let done = 0;
    try {
      let q = await stable();
      if (q.signature !== signature) {
        plan = null;
        say('预览后题目已改变，尚未点击。请重新选择答案文件并核对当前题。');
        txt.value = '';
        return;
      }
      console.log('[自测] 点击开始时为第 ' + q.page + ' 题。');
      while (q.page > 1) {
        say('返回首题中，当前第 ' + q.page + ' 题');
        q = await move(q,-1);
      }
      const seen = new Set();
      for (let n=1; n<=50; n++) {
        check(q.page === n && !seen.has(q.key), '页码不连续或题干重复。');
        seen.add(q.key);
        const want = target(q, answers, ref);
        say('第 ' + n + ' / 50 题 · 目标 ' + want);
        q = await apply(q, want);
        await sleep(250);
        fresh(q);
        done = n;
        if (n === 50) break;
        q = await move(q,1);
      }
      say('50 题的页面选中状态已核对。已停止，未点击交卷。');
      plan = null;
    } catch(e) {
      plan = null;
      txt.value = '';
      say('已停止，核对完 ' + done + ' 题。' + e.message + ' 请检查当前题，重新选择 TXT 可再次开始。');
    } finally {
      running = false; ok.checked = false; ok.disabled = txt.disabled = refFile.disabled = false;
      go.disabled = true; stop.textContent = '关闭';
    }
  };
})();
