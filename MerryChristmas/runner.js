// 在用户打开扩展时注入 Chrome 隔离环境。弹窗关闭后仍可用页面内的停止按钮。
(() => {
  'use strict';
  const channel = 'yooc-local-209-v1';
  if (globalThis.__yooc209Loaded) return;
  const check = (ok, text) => { if (!ok) throw Error(text); };
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const clean = s => s.normalize('NFC').replace(/[\s\u200b\ufeff]+/gu,'');
  const letters = 'ABCDE';
  const visible = el => el.getClientRects().length > 0 && getComputedStyle(el).visibility === 'visible';
  const total = 50;
  const route = () => window === window.top && location.origin === 'https://exam.yooc.me' &&
    /^\/group\/\d+\/exam\/\d+\/take\/?$/.test(location.pathname) ? location.pathname : null;
  if (!route()) return;
  let initial = route(), mode = 'ready', message = '', page = 0, cancel = false, done = 0;
  let widget, info, stopButton;
  const active = () => mode === 'running' || mode === 'stopping';
  function status() { return {mode, message, page, done}; }
  function say(next, text) {
    mode = next;
    message = text;
    if (!widget?.isConnected) return;
    info.textContent = text;
    stopButton.textContent = active() ? '停止' : '关闭';
    stopButton.disabled = mode === 'stopping';
  }
  function stop() {
    if (!active()) return;
    cancel = true;
    say('stopping','正在停止，已核对 ' + done + ' 题。');
  }
  function showWidget() {
    widget?.remove();
    widget = document.createElement('div');
    widget.style.cssText = 'all:initial;position:fixed;right:12px;bottom:16%;width:min(290px,88vw);z-index:2147483647';
    const root = widget.attachShadow({mode:'closed'});
    const box = document.createElement('div');
    box.style.cssText = 'display:flex;gap:10px;align-items:center;padding:11px 14px;background:#040406;color:#f2efe7;border:1px solid rgba(230,195,110,0.40);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,0.48);font:13px/1.55 system-ui,"PingFang SC",sans-serif';
    info = document.createElement('span');
    info.style.cssText = 'flex:1;overflow-wrap:anywhere;white-space:pre-wrap;color:#e8e2d5';
    info.setAttribute('role','status');
    stopButton = document.createElement('button');
    stopButton.type = 'button';
    stopButton.style.cssText = 'border:1px solid rgba(230,195,110,0.45);padding:5px 12px;border-radius:8px;background:#111217;color:#e6c36e;font:600 12.5px system-ui,sans-serif;cursor:pointer;white-space:nowrap';
    stopButton.onclick = () => active() ? stop() : widget.remove();
    for (const name of ['pointerdown','pointerup','click','keydown','keyup'])
      root.addEventListener(name, e => e.stopPropagation());
    const star = document.createElement('span');
    star.textContent = '✦';
    star.setAttribute('aria-hidden','true');
    star.style.cssText = 'color:#e6c36e;font:15px/1 system-ui';
    box.append(star,info,stopButton);
    root.append(box);
    document.body.append(widget);
  }
  function guard() {
    check(!cancel, '已停止。之前的选择可能已经保存。');
    check(route() === initial, '已切换试卷，请重新打开插件。');
    check(!document.hidden, '页面已转到后台。回到自测页后可重新启动。');
    check(!active() || widget?.isConnected, '控制条已关闭。');
    check(!document.getElementById('yooc-selftest-txt') && !document.getElementById('yooc-selftest02-txt'),
      '请关闭原来的 TXT 选择面板。');
    check(![...document.querySelectorAll('dialog[open],[role="dialog"],[aria-modal="true"]')].some(visible) &&
      !/请完成安全验证|确认交卷|确定交卷|确认提交|考试已结束|登录已失效/.test(document.body.innerText),
      '遇到弹窗、验证或考试状态变化，请先检查页面。');
  }
  function makeIndex(data) {
    check(Array.isArray(data) && data.length === 209,'题库缺失或损坏。');
    const index = new Map();
    for (const item of data) {
      const key = clean(item.question), opts = item.options.map(clean);
      const selected = [...item.answer].map(c => opts[letters.indexOf(c)]);
      check(key && !index.has(key) && [4,5].includes(opts.length) && opts.every(Boolean) &&
        new Set(opts).size === opts.length && selected.every(Boolean) &&
        new Set(selected).size === selected.length && (opts.length === 4 ? selected.length === 1 : selected.length >= 2),
        '题库有重复或缺失数据，已停止。');
      index.set(key, {opts, selected});
    }
    return index;
  }
  // 匹配不使用页码，不猜测近似题干。只有全部选项一一对应才允许使用该条记录。
  function answer(q, index) {
    const record = index.get(q.key);
    check(record, '第 ' + q.page + ' 题未收录，未对这道题做选择。');
    check(record.opts.length === q.choices.length && new Set(q.choices).size === q.choices.length &&
      q.choices.every(x => record.opts.includes(x)), '第 ' + q.page + ' 题选项与题库不一致，已停止。');
    return q.choices.map((x,i) => record.selected.includes(x) ? letters[i] : '').join('');
  }
  function pager() {
    const bars = [...document.querySelectorAll('ul')].filter(el => {
      const names = [...el.querySelectorAll('button')].filter(visible).map(b=>b.innerText.trim());
      return names.includes('上一题') && names.includes('下一题');
    });
    if (bars.length !== 1) return null;
    const bar = bars[0];
    const hits = [...bar.innerText.matchAll(/(?:^|\n)\s*(\d+)\s*\/\s*50\s*(?=\n|$)/g)];
    const n = Number(hits[0]?.[1]);
    return hits.length === 1 && n >= 1 && n <= total ? {bar,page:n} : null;
  }
  function selected(li) {
    const input = li.querySelector('input[type="checkbox"],input[type="radio"]');
    if (input) return input.checked;
    const flag = li.getAttribute('aria-checked') ?? li.querySelector('[aria-checked]')?.getAttribute('aria-checked');
    if (flag === 'true' || flag === 'false') return flag === 'true';
    // 沿用原自测脚本对优课图标选项的判定。颜色异常时退出，禁止盲点。
    if (!li.querySelector('.icon svg')) return null;
    const rgb = getComputedStyle(li).backgroundColor.match(/^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/);
    if (!rgb) return null;
    const [r,g,b] = rgb.slice(1).map(Number);
    if (r >= 200 && b >= 245 && b-r >= 12 && g > r && g <= b) return true;
    if (r === 255 && g === 255 && b === 255 && !li.matches('.selected,.checked,.active,.is-selected,.is-checked')) return false;
    return null;
  }
  function read() {
    guard();
    const n = pager()?.page, single = n <= 26;
    const type = document.querySelector('h2')?.innerText.trim();
    const title = document.querySelector('h3')?.innerText.trim();
    const parts = title?.match(/^(\d+)、\s*\[2分\]\s*([\s\S]+)$/);
    const nodes = [...(document.querySelector('ul')?.children || [])];
    if (!n || !parts || Number(parts[1]) !== (single ? n : n-26) || type !== (single ? '一、单选题':'二、多选题') ||
        nodes.length !== (single ? 4 : 5)) return null;
    const opts = nodes.map(el=>clean(el.innerText));
    if (!nodes.every((el,i)=>el.tagName === 'LI' && visible(el) && opts[i].startsWith(letters[i]+'.') && opts[i].length>2)) return null;
    const states = nodes.map(selected);
    if (states.includes(null)) return null;
    const chosen = states.map((yes,i)=>yes?letters[i]:'').join('');
    if (single && chosen.length > 1) return null;
    const key = clean(parts[2]), choices = opts.map(x=>x.slice(2));
    return {page:n,nodes,key,choices,chosen,signature:JSON.stringify([n,key,choices])};
  }
  async function stable(n, signature, chosen) {
    let prev;
    for (let i=0;i<40;i++) {
      const q = read();
      if (q && (!n || q.page === n) && (!signature || q.signature === signature) &&
          (chosen === undefined || q.chosen === chosen)) {
        if (prev && prev.signature === q.signature && prev.chosen === q.chosen) return q;
        prev = q;
      } else prev = null;
      await sleep(150);
    }
    throw Error('无法确认' + (n ? '第 '+n+' 题':'当前题') + '的内容或选中状态，已停止，未重复点击。');
  }
  function fresh(q) {
    const now = read();
    check(now && now.signature === q.signature && now.chosen === q.chosen,'题目或选择发生变化，已停止。');
    return now;
  }
  async function move(q, step) {
    fresh(q);
    const dest = q.page + step;
    check(mode === 'running' && dest >= 1 && dest <= total, '已停止翻页。');
    const nav = pager(), label = step === 1 ? '下一题':'上一题';
    check(nav?.page === q.page, '无法核对页码。');
    const buttons = [...nav.bar.querySelectorAll('button')].filter(b => visible(b) &&
      b.innerText.trim() === label && !b.disabled && b.getAttribute('aria-disabled') !== 'true' &&
      !(b.form && b.type === 'submit'));
    check(buttons.length === 1,'没有找到唯一的“'+label+'”按钮。');
    buttons[0].click();
    const next = await stable(dest);
    check(next.key !== q.key, '翻页后题干没有变化。');
    return next;
  }
  async function choose(q, wanted) {
    const single = q.page <= 26;
    const changes = single ? (q.chosen === wanted ? [] : [wanted]) :
      [...wanted].filter(c=>!q.chosen.includes(c)).concat([...q.chosen].filter(c=>!wanted.includes(c)));
    for (const c of changes) {
      const li = fresh(q).nodes[letters.indexOf(c)];
      check(mode === 'running' && li && !li.closest('button,a,form') &&
        !li.querySelector('button,a,input[type="submit"]'),'选项结构异常，已停止。');
      const expected = single ? wanted : [...letters].filter(x => q.chosen.includes(x) !== (x===c)).join('');
      li.click();
      q = await stable(q.page,q.signature,expected);
    }
    check(q.chosen === wanted, '选中状态与题库不一致。');
    return q;
  }
  function inspect() {
    if (active()) return;
    cancel = false;
    if (initial !== route()) {
      done = 0; page = 0; initial = route(); widget?.remove();
    }
    try {
      check(initial,'请打开优课自测页。');
      const q = read();
      check(q,'未识别到完整的 50 题自测页或选中状态。请等待题目显示后重新检查。');
      page = q.page;
      say('ready','已识别自测页。' + (page === 1 ? '将从第 1 题开始选择并核对。' : '将先返回第 1 题，再按题库选择并核对。'));
    } catch (err) { say('error',err.message); }
  }
  async function start(data) {
    try {
      check(route() === initial, '试卷已切换，请重新打开插件。');
      const bank = makeIndex(data);
      cancel = false;
      guard();
      done = 0;
      showWidget();
      say('running','正在检查当前题目…');
      let q = await stable();
      answer(q,bank);
      while (q.page > 1) {
        page = q.page;
        say('running','正在返回首题 · 当前第 ' + page + ' 题');
        q = await move(q,-1);
      }
      const seen = new Set();
      for (let n=1;n<=total;n++) {
        page = q.page;
        check(page === n && !seen.has(q.key),'页码不连续或题干重复，已停止。');
        seen.add(q.key);
        const wanted = answer(q,bank);
        say('running','第 ' + n + ' / 50 题 · ' + (n<=26?'单选':'多选') + '　' + wanted);
        q = await choose(q,wanted);
        await sleep(180);
        fresh(q);
        done = n;
        if (n < total) q = await move(q,1);
      }
      say('done','已核对 50 题的页面选择，未交卷。请自行复核。');
    } catch (err) { say(cancel?'stopped':'error',err.message); }
  }
  document.addEventListener('visibilitychange',()=>{ if (document.hidden) stop(); });
  window.addEventListener('pagehide',stop);
  chrome.runtime.onMessage.addListener((msg,sender,reply) => {
    if (sender.id !== chrome.runtime.id || msg?.channel !== channel) return;
    if (!active() && initial !== route()) inspect();
    switch (msg.command) {
      case 'status': if (mode === 'ready') inspect(); break;
      case 'start': if (mode === 'ready' || mode === 'stopped') void start(msg.bank); break;
      case 'stop': stop(); break;
      case 'reset': if (!active()) { widget?.remove(); inspect(); } break;
      default: return;
    }
    reply(status());
  });
  globalThis.__yooc209Loaded = true;
})();
