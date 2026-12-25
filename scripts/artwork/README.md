# 视觉资产与扩展图标生成工具（scripts/artwork）

纯代码程序化生成 `MerryChristmas` 仓库展示用的纯黑曜石（`#040406`）× 暖白粉笔（`#f2efe7`）× 香槟金（`#e6c36e`）视觉资产及 Chrome 扩展图标。

## 目录结构

```text
scripts/artwork/
├── generate.py                    # 生成 ../../assets/ 下全部 9 个 README 生产 SVG
├── build_extension_assets.py      # 生成 ../../MerryChristmas/fir.svg 与圣诞帽图标母版
├── render_extension_assets.mjs    # 栅格化圣诞帽图标 16 / 32 / 48 / 128 PNG
├── render_preview.mjs             # 渲染 README 整页浅/深预览图与动效核验图（写入 previews/）
├── preview.html                   # 零依赖本地实时 README 预览页
├── popup-preview.html             # 零依赖本地插件弹窗多状态预览页
└── masters/
    ├── icon-hat-hi.svg            # 圣诞帽大尺寸精雕母版（48 / 128）
    └── icon-hat-sm.svg            # 圣诞帽小尺寸清晰母版（16 / 32）
```

> `previews/` 与可选的 `--with-drafts` 输出目录 `drafts/` 已写入 `.gitignore`，不会污染仓库。

## 常用命令

```bash
# 重新生成 ../../assets/ 下的全部 README 生产 SVG
/Users/prina/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 -B scripts/artwork/generate.py

# 重新渲染 README 整页浅/深预览图（输出到 scripts/artwork/previews/）
/Users/prina/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node scripts/artwork/render_preview.mjs

# 重新生成插件迷你动态树与圣诞帽图标
/Users/prina/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 -B scripts/artwork/build_extension_assets.py
/Users/prina/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node scripts/artwork/render_extension_assets.mjs
```
