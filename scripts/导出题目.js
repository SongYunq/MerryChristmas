// 在优课试卷页的 Edge 或 Chrome 控制台运行。仅操作“上一题”“下一题”。
// 中止方法：在 Console 输入 stopYoocExport() 并回车。已读的题目会另存为部分文件。
(async () => {
  'use strict';
  // 课群号和试卷号可变。记住启动时的网址，避免中途切卷混入其他题目。
  const url = location.origin + location.pathname;
  const total = 50;
  const rows = [];
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  if (window !== window.top)
    throw Error('请将控制台的执行上下文切换到 top。');
  if (location.origin !== 'https://exam.yooc.me' ||
      !/^\/group\/\d+\/exam\/\d+\/take\/?$/.test(location.pathname))
    throw Error('请打开优课试卷答题页，路径应为 /group/课群号/exam/试卷号/take。');
  if ('stopYoocExport' in window) throw Error('已经有采集任务在运行，请勿重复启动。');
  let stopped = false;
  window.stopYoocExport = () => { stopped = true; };

  // 原页的全卷页码和题型内编号不同。第 27 页是多选第 1 题。
  function read() {
    if (stopped) throw Error('已手动停止');
    if (location.origin + location.pathname !== url) throw Error('页面已切换');
    const text = document.body.innerText;
    if (/请完成安全验证|确认交卷|确认提交|考试已结束|登录已失效/.test(text) ||
        document.querySelector('dialog[open], [role="dialog"]:not([aria-hidden="true"])'))
      throw Error('出现弹窗或验证，请先查看页面');
    const match = text.match(/(?:^|\n)\s*(\d+)\s*\/\s*50\s*(?:\n|$)/);
    const page = Number(match?.[1]);
    const type = document.querySelector('h2')?.innerText.trim();
    const h3 = document.querySelector('h3');
    const list = document.querySelector('ul');
    if (!page || page > total || !h3 || !list) return null;
    const title = h3.innerText.trim();
    const options = [...list.children].map(el => el.innerText.trim());
    const single = page <= 26;
    const num = single ? page : page - 26;
    if (type !== (single ? '一、单选题' : '二、多选题') ||
        !title.startsWith(num + '、') || !/\[2分\]\s*\S/.test(title) ||
        options.length !== (single ? 4 : 5) ||
        !options.every((s,i) => s.startsWith('ABCDE'[i] + '.') && s.slice(2).trim()))
      return null;
    if (h3.querySelector('img,canvas') || list.querySelector('img,canvas'))
      throw Error('题目中出现图片，纯文本可能遗漏内容');
    return {page, type, title, options};
  }

  // 连续两次读到相同内容才继续。翻页超时不会再次点击。
  async function waitForPage(expected, old) {
    let last = '';
    const deadline = Date.now() + 10000;
    while (Date.now() < deadline) {
      const q = read();
      if (q && (!expected || q.page === expected) &&
          (!old || (old.title !== q.title && old.options.join('\n') !== q.options.join('\n')))) {
        const key = JSON.stringify(q);
        if (last === key) return q;
        last = key;
      } else last = '';
      await sleep(250);
    }
    throw Error('未能确认' + (expected ? '第 ' + expected + ' 题' : '当前题') +
                '。请检查题号、弹窗和 Sources 是否暂停。');
  }

  async function move(q, step) {
    const target = q.page + step;
    if (target < 1 || target > total || read()?.page !== q.page)
      throw Error('页码发生意外变化');
    const label = step === 1 ? '下一题' : '上一题';
    const buttons = [...document.querySelectorAll('button')].filter(b =>
      b.innerText.trim() === label && b.getClientRects().length &&
      !b.disabled && b.getAttribute('aria-disabled') !== 'true');
    if (buttons.length !== 1) throw Error('找不到唯一可用的“' + label + '”按钮');
    buttons[0].click();
    return waitForPage(target, q);
  }

  function download() {
    const complete = rows.length === total;
    const name = complete ? '题目汇总-50题.txt' : '部分题目-' + rows.length + '题.txt';
    const content = rows.map(q => [
      '全卷第 ' + q.page + ' 题　' + q.type,
      q.title.replace(/\]\s*/, '] '), ...q.options
    ].join('\r\n')).join('\r\n\r\n');
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob(['\uFEFF', content], {type:'text/plain;charset=utf-8'}));
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    console.log('已请求下载 ' + name + '，共 ' + rows.reduce((n,r)=>n+r.options.length,0) + ' 个选项。');
  }

  try {
    let q = await waitForPage();
    console.log('当前第 ' + q.page + ' 题，正在定位第一题。停止命令：stopYoocExport()');
    while (q.page > 1) q = await move(q, -1);
    while (true) {
      if (q.page !== rows.length + 1) throw Error('题号不连续');
      rows.push(q);
      console.log('已采集 ' + q.page + ' / ' + total);
      if (q.page === total) break;
      q = await move(q, 1);
    }
  } catch (error) {
    console.warn('采集停止：' + error.message + '。已采集 ' + rows.length + ' 题。');
  } finally {
    delete window.stopYoocExport;
    if (rows.length) download();
  }
  return rows;
})();
