# 极简手绘干刷圣诞树（sketch-tree）

纯代码程序化生成的**极简手绘干刷 / 炭笔风格**圣诞树与手写体 `Merry Christmas`，当前主推版本为**纯黑曜石（`#040406`）宽银幕版画金丝动态横幅 + 暗金徽章 + 同款黑底白字教程卡片**：
- **纯黑曜石底色（`#040406`）**：告别原先偏蓝灰的 `#0d1117`，以浓郁纯粹的曜石黑衬托暖白粉笔干刷树与香槟金丝反差。
- **宽银幕动态横幅（`1800 × 1100`，`rx="26"`）**：在根目录 `README.md` 以 `width="100%"` 撑满宽度；主体原比例居中，左右暗空点缀渐隐远景金尘、`4` 颗微金光点与 `2` 颗远景四角星芒（无雪点）。
- **双行同风格手写体与字内流金**：在 `Merry Christmas` 下方新增纯矢量手写体 **`不用劳烦你做形策了!!`**（基于本机 `HanziPen SC` 轮廓追踪转闭环矢量路径，零 `<text>` 与外部字体依赖），并在两行文字笔画内部通过 `<mask>` 裁切叠加强弱呼吸微金与斜向香槟流金扫光。
- **动效规则**：金点、金粉、星芒严格**原地不动、错落呼吸明暗**；`3` 缕香槟金干刷丝带做柔和微风轻摆 + 沿中心线连续滑行的双层鎏金流光（纯 CSS `@keyframes`，无 `<script>`）。
- **配套暗金徽章与黑底白字教程卡片**：全部为本地纯矢量 SVG（不依赖外部 `shields.io`）；教程卡片保留原教程全文，并在根 `README.md` 底部保留默认收起的 `<details>` 纯文本版，方便复制 `chrome://extensions/`。

## 目录结构

```text
sketch-tree/
├── generate.py                    # 干刷/炭笔、版画金丝、横幅、徽章与教程卡片生成器
├── render_preview.mjs             # 整页模拟预览图与 4 帧动效核验图渲染脚本
├── preview.html                   # 零依赖本地实时动画预览页（模拟 960px 浅/深 GitHub 页面）
├── dist/
│   ├── tree-gold-banner.svg       # 主推：纯黑曜石宽银幕动态横幅（356.4 KB）
│   ├── badge-download.svg         # 纯黑暗金下载胶囊徽章（0.9 KB）
│   ├── badge-releases.svg         # 纯黑暗金查看最新版胶囊徽章（0.7 KB）
│   ├── tutorial-card.svg          # 纯黑底白字安装教程矢量卡片（5.0 KB）
│   ├── tree-gold-dark.svg         # 竖版纯黑金丝动态卡片 SVG（393.0 KB）
│   ├── tree-gold-dark.webp        # 竖版静态备份 WebP（140.4 KB）
│   ├── tree-light.webp / .svg     # 透明底单色墨黑版
│   └── tree-dark.webp / .svg      # 透明底单色暖白版
└── previews/
    ├── banner-on-light.png        # 模拟 GitHub 浅色页（#ffffff）整页效果
    ├── banner-on-dark.png         # 模拟 GitHub 深色页（#0d1117）整页效果
    ├── banner-anim-strip.png      # 宽银幕横幅 4 帧动效核验
    ├── gold-anim-strip.png        # 竖版金丝卡片 4 帧动效核验
    ├── gold-compare-on-light.png  # 竖版金丝卡片浅色页对比
    ├── gold-compare-on-dark.png   # 竖版金丝卡片深色页对比
    ├── compare-light.png          # 单色透明版浅色背景对比
    └── compare-dark.png           # 单色透明版深色背景对比
```

## 效果预览

- **浏览器实时 60fps 动效**：直接打开 [preview.html](./preview.html)。
- **浅色页整页效果（`#ffffff`）**：

![浅色页整页预览](./previews/banner-on-light.png)

- **深色页整页效果（`#0d1117`）**：

![深色页整页预览](./previews/banner-on-dark.png)

## 重新生成与调参

```bash
# 重新生成全部资产（可更换 --seed 调整随机笔触起伏）
/Users/prina/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 -B sketch-tree/generate.py --seed 20261225

# 重新渲染全部预览图与动效核验图
/Users/prina/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node sketch-tree/render_preview.mjs
```
