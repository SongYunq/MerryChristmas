<p align="center">
  <img src="./assets/tree-gold-banner.svg" width="100%" alt="深色版画金丝动态手绘圣诞树 Merry Christmas">
</p>

<p align="center">
  <a href="https://github.com/SongYunq/MerryChristmas/releases/download/v2.1.0/MerryChristmas-v2.1.0.zip"><img src="./assets/badge-download.svg" height="40" alt="下载 MerryChristmas v2.1.0 (ZIP)"></a>
  &nbsp;&nbsp;
  <a href="https://github.com/SongYunq/MerryChristmas/releases/latest"><img src="./assets/badge-releases.svg" height="40" alt="查看最新版"></a>
</p>

<p align="center">
  <img src="./assets/tutorial-card.svg" width="100%" alt="安装教程与使用方法">
</p>

<p align="center">
  <img src="./assets/tech-card.svg" width="100%" alt="技术实现、制作过程与特别鸣谢">
</p>

<p align="center">
  <a href="./question-bank/%E6%80%BB%E9%A2%98%E5%BA%93.txt"><img src="./assets/badge-bank.svg" height="38" alt="总题库 · 209 题"></a>
  &nbsp;&nbsp;
  <a href="./question-bank/%E8%87%AA%E6%B5%8B%E4%B8%8E%E7%AD%94%E6%A1%88"><img src="./assets/badge-tests.svg" height="38" alt="18 轮自测与答案"></a>
  &nbsp;&nbsp;
  <a href="./scripts"><img src="./assets/badge-scripts.svg" height="38" alt="导出 / 填选脚本"></a>
  &nbsp;&nbsp;
  <a href="https://github.com/SongYunq/MerryChristmas/issues"><img src="./assets/badge-discuss.svg" height="38" alt="欢迎交流 · Issues"></a>
</p>

<details>
<summary>纯文本版说明与直达链接（方便复制 chrome://extensions/）</summary>

<br>

### 安装教程

如果已安装旧版，请先停用旧版，避免两个版本同时运行。

1. **解压安装包。** 把解压后的 `MerryChristmas` 文件夹放在固定位置，安装后请保留它。
2. **开启开发者模式。** 在桌面版 Chrome 的地址栏输入 `chrome://extensions/` 并按回车，打开右上角的「开发者模式」。
3. **加载插件。** 点击「加载已解压的扩展程序」，选中 `MerryChristmas` 文件夹。打开这个文件夹就能看到 `manifest.json`。
4. **固定到工具栏。** 点击 Chrome 工具栏上的拼图图标，再点击 MerryChristmas 旁的图钉。

看到工具栏上出现 MerryChristmas 图标，就安装好了。

**使用方法**　在允许自动操作的自测页面上，等题目加载完成后，点击工具栏中的 MerryChristmas 图标，选择「启动自测」即可。

### 技术实现

- **纯前端 MV3 离线运行**：基于 Chrome Manifest V3（仅 `activeTab` 与 `scripting` 权限），不联网、不抓包、不改接口；点击图标后注入隔离环境脚本 `runner.js`，读取内置本地题库 `bank.json`（209 题：单选 107 / 多选 102）。
- **纯 DOM 精准匹配与稳定采样**：直接读取页面题型、题干、选项与页码，不靠页码盲选、不做近似猜测；仅在题干与全部选项文字一一对应时点选，并连续两次采样 DOM 选中态确认生效后再翻页。
- **多重安全保护**：检测到切卷、切后台、弹窗或安全验证自动停止，Shadow DOM 悬浮条支持随时中止；核对完 50 题后停在末题，绝不点击交卷。

### 制作过程与交流

最初先手写了「导出题目」和「导入 TXT 自动填选」两个浏览器控制台脚本。由于部分题目给的答案比较特殊，连 AI 也难以完全做对，便借这两个脚本实打实跑了 18 轮自测，反复比对统计才整理出标准题库并封装成插件。

本项目纯属个人从零独立制作，未参考其他同类项目；如果你有更好的技术实现思路，非常欢迎一起交流探讨。

- [总题库原文（209 题）](./question-bank/%E6%80%BB%E9%A2%98%E5%BA%93.txt)
- [18 轮自测与答案记录](./question-bank/%E8%87%AA%E6%B5%8B%E4%B8%8E%E7%AD%94%E6%A1%88)
- [早期导出 / 填选脚本](./scripts)
- [Issues 交流与反馈](https://github.com/SongYunq/MerryChristmas/issues)

### 特别鸣谢

感谢原教评助手制作人公开的题库。

---

<sub>顶部圣诞树与流金动效为纯代码原创绘制，喜欢可自取，复用或转载烦请注明来源：<code>SongYunq/MerryChristmas</code>。</sub>

</details>
