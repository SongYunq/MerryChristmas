'use strict';
const $ = selector => document.querySelector(selector);
const go = $('#go');
let tabId, bank, timer, mode, busy = false, revision = 0;
const labels = {ready:'已就绪', running:'进行中', stopping:'正在停止', stopped:'已停止',
  error:'请检查', done:'已完成', outside:'未识别'};
function show(state) {
  mode = state.mode;
  document.body.dataset.mode = mode;
  $('#tag').textContent = labels[mode] || '请检查';
  $('#done').textContent = String(state.done || 0);
  $('progress').value = state.done || 0;
  $('#current').textContent = state.page ? '当前第 ' + state.page + ' 题' : '';
  $('#status').textContent = state.message;
  go.textContent = ({running:'立即停止',stopping:'正在停止…',outside:'等待打开自测页',
    done:'已完成核对',stopped:'重新启动',error:'重新检查'})[mode] || '启动自测';
  go.disabled = busy || ['outside','done','stopping'].includes(mode);
}
function communicate(command) {
  return chrome.tabs.sendMessage(tabId, {
    channel:'yooc-local-209-v1', command, bank:command === 'start' ? bank : undefined
  }, {frameId:0});
}
function unavailable(text) {
  clearTimeout(timer);
  show({mode:'outside',message:text});
}
async function update(command='status') {
  const token = ++revision;
  clearTimeout(timer);
  try {
    const state = await communicate(command);
    if (token !== revision) return;
    if (!state?.mode) throw Error('未连接到页面');
    busy = false;
    show(state);
    if (mode === 'running' || mode === 'stopping') timer = setTimeout(() => update(), 350);
  } catch {
    if (token === revision) unavailable('与页面的连接已断开。请检查当前标签页后重新打开插件。');
  }
}
go.onclick = () => {
  if (go.disabled || busy) return;
  busy = true;
  go.disabled = true;
  update(mode === 'running' ? 'stop' : mode === 'error' ? 'reset' : 'start');
};
async function init() {
  const [tab] = await chrome.tabs.query({currentWindow:true,active:true});
  if (!tab?.url || !/^https:\/\/exam\.yooc\.me\/group\/\d+\/exam\/\d+\/take\/?(?:[?#].*)?$/.test(tab.url)) {
    unavailable('请打开优课自测答题页，等题目显示后再点击插件图标。');
    return;
  }
  tabId = tab.id;
  bank = await (await fetch(chrome.runtime.getURL('bank.json'))).json();
  if (bank.length !== 209) return unavailable('内置题库不完整，请重新解压安装包。');
  await chrome.scripting.executeScript({target:{tabId},files:['runner.js']});
  await update();
}
init().catch(() => unavailable('无法加载助手，请检查扩展文件和当前标签页的访问权限。'));
