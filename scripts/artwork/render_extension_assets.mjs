#!/usr/bin/env node
/**
 * 栅格化圣诞帽图标（16 / 32 / 48 / 128 RGBA PNG）并生成高清验收预览图：
 *   - ../MerryChristmas/icon{16,32,48,128}.png
 *   - ./previews/icon-hat-preview.png
 *   - ./previews/popup-fir-preview.png
 */

import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';

const runtimeRoot = '/Users/prina/.cache/codex-runtimes/codex-primary-runtime/dependencies';
const requireFromCodex = createRequire(`${runtimeRoot}/node/package.json`);
const sharpMod = await import(pathToFileURL(requireFromCodex.resolve('sharp')).href);
const sharp = sharpMod.default ?? sharpMod;

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '../..');
const extDir = path.join(repoRoot, 'MerryChristmas');
const distDir = path.join(__dirname, 'masters');
const previewDir = path.join(__dirname, 'previews');

async function renderIconPng(svgBuf, size, outPath) {
  await sharp(svgBuf, { density: 576 })
    .resize(size, size, { kernel: sharp.kernel.lanczos3 })
    .png({ compressionLevel: 9 })
    .toFile(outPath);
  const stat = await fs.stat(outPath);
  console.log(`[icon] -> ${path.basename(outPath)} (${size}x${size}, ${(stat.size / 1024).toFixed(1)} KB)`);
}

async function buildHatPreview() {
  const icon128 = await fs.readFile(path.join(extDir, 'icon128.png'));
  const icon48 = await fs.readFile(path.join(extDir, 'icon48.png'));
  const icon32 = await fs.readFile(path.join(extDir, 'icon32.png'));
  const icon16 = await fs.readFile(path.join(extDir, 'icon16.png'));

  const icon128Up = await sharp(icon128).resize(200, 200, { kernel: sharp.kernel.nearest }).toBuffer();
  const icon32Zoom = await sharp(icon32).resize(64, 64, { kernel: sharp.kernel.nearest }).toBuffer();
  const icon16Zoom = await sharp(icon16).resize(48, 48, { kernel: sharp.kernel.nearest }).toBuffer();

  const W = 980;
  const H = 640;
  const frame = Buffer.from(`
    <svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">
      <rect x="0" y="0" width="${W}" height="${H}" fill="#141418"/>
      <text x="${W / 2}" y="38" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'PingFang SC', 'SF Pro Text', sans-serif"
            font-size="20" font-weight="600" fill="#f2efe7">MerryChristmas 圣诞帽工具栏图标 · 全尺寸与 Chrome 浅/深顶栏验收</text>

      <!-- Top Left: 200px zoom on light -->
      <rect x="44" y="64" width="428" height="270" rx="16" fill="#ffffff"/>
      <text x="258" y="316" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="13" fill="#57606a">浅色背景放大预览（128px 源图）</text>

      <!-- Top Right: 200px zoom on dark -->
      <rect x="508" y="64" width="428" height="270" rx="16" fill="#0d1117" stroke="#30363d" stroke-width="1"/>
      <text x="722" y="316" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="13" fill="#8b949e">深色背景放大预览（128px 源图）</text>

      <!-- Middle Row: actual sizes & pixel zooms -->
      <rect x="44" y="358" width="892" height="122" rx="14" fill="#1d1e24" stroke="#2d2f38" stroke-width="1"/>
      <text x="120" y="464" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="12" fill="#9ea4b0">48×48 实际</text>
      <text x="255" y="464" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="12" fill="#9ea4b0">32×32 实际</text>
      <text x="390" y="464" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="12" fill="#9ea4b0">16×16 实际</text>
      <text x="580" y="464" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="12" fill="#9ea4b0">32px 像素放大 2×</text>
      <text x="765" y="464" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="12" fill="#9ea4b0">16px 像素放大 3×</text>

      <!-- Bottom Left: Simulated Chrome Light Toolbar (#f1f3f4) -->
      <rect x="44" y="508" width="428" height="92" rx="14" fill="#f1f3f4"/>
      <rect x="64" y="534" width="236" height="36" rx="18" fill="#ffffff" stroke="#dadce0" stroke-width="1"/>
      <text x="82" y="557" font-family="-apple-system, sans-serif" font-size="12" fill="#5f6368">exam.yooc.me / take</text>
      <!-- Subtle fake puzzle icon -->
      <rect x="366" y="542" width="18" height="18" rx="4" fill="#5f6368" opacity="0.38"/>
      <circle cx="404" cy="542" r="2" fill="#5f6368" opacity="0.5"/>
      <circle cx="404" cy="551" r="2" fill="#5f6368" opacity="0.5"/>
      <circle cx="404" cy="560" r="2" fill="#5f6368" opacity="0.5"/>
      <text x="258" y="590" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="12" fill="#5f6368">Chrome 浅色工具栏（#f1f3f4）· 24/16px 实感</text>

      <!-- Bottom Right: Simulated Chrome Dark Toolbar (#202124) -->
      <rect x="508" y="508" width="428" height="92" rx="14" fill="#202124" stroke="#3c4043" stroke-width="1"/>
      <rect x="528" y="534" width="236" height="36" rx="18" fill="#292a2d"/>
      <text x="546" y="557" font-family="-apple-system, sans-serif" font-size="12" fill="#9aa0a6">exam.yooc.me / take</text>
      <rect x="830" y="542" width="18" height="18" rx="4" fill="#e8eaed" opacity="0.36"/>
      <circle cx="868" cy="542" r="2" fill="#9aa0a6" opacity="0.65"/>
      <circle cx="868" cy="551" r="2" fill="#9aa0a6" opacity="0.65"/>
      <circle cx="868" cy="560" r="2" fill="#9aa0a6" opacity="0.65"/>
      <text x="722" y="590" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="12" fill="#9aa0a6">Chrome 深色工具栏（#202124）· 24/16px 实感</text>
    </svg>
  `);

  const outPath = path.join(previewDir, 'icon-hat-preview.png');
  await sharp(frame)
    .composite([
      { input: icon128Up, left: 158, top: 88 },
      { input: icon128Up, left: 622, top: 88 },
      { input: icon48, left: 96, top: 388 },
      { input: icon32, left: 239, top: 396 },
      { input: icon16, left: 382, top: 404 },
      { input: icon32Zoom, left: 548, top: 380 },
      { input: icon16Zoom, left: 741, top: 388 },
      // Chrome toolbar realistic 20/16px slots
      { input: await sharp(icon32).resize(22, 22).toBuffer(), left: 326, top: 540 },
      { input: icon16, left: 426, top: 543 },
      { input: await sharp(icon32).resize(22, 22).toBuffer(), left: 790, top: 540 },
      { input: icon16, left: 890, top: 543 },
    ])
    .png()
    .toFile(outPath);

  console.log(`[preview] -> ${path.basename(outPath)}`);
}

function easeInOut(u) {
  return 0.5 - 0.5 * Math.cos(Math.PI * u);
}

function phaseProgress(t, dur, delay = 0) {
  const raw = ((t - delay) % dur + dur) % dur;
  return raw / dur;
}

function pulseVal(t, dur, delay, minOp, maxOp) {
  const u = phaseProgress(t, dur, delay);
  const w = u <= 0.5 ? easeInOut(u * 2) : easeInOut((1 - u) * 2);
  return minOp + (maxOp - minOp) * w;
}

function injectMiniFirState(svgText, t) {
  let out = svgText.replace(/<style>[\s\S]*?<\/style>/, '');
  out = out.replace(/class="star-breath"/g, `opacity="${pulseVal(t, 5.6, 0, 0.54, 1.0).toFixed(3)}"`);
  const gSpecs = [[2.9, -0.3], [3.7, -1.6], [4.3, -2.8], [3.3, -0.9]];
  out = out.replace(/class="glow-([0-3])"/g, (_, i) => `opacity="${pulseVal(t, gSpecs[+i][0], gSpecs[+i][1], 0.24, 1.0).toFixed(3)}"`);
  const sSpecs = [[3.4, -0.5], [4.7, -1.9], [3.9, -2.7]];
  out = out.replace(/class="sp-([1-3])"/g, (_, i) => `opacity="${pulseVal(t, sSpecs[+i - 1][0], sSpecs[+i - 1][1], 0.28, 1.0).toFixed(3)}"`);

  for (let i = 1; i <= 3; i++) {
    const swayRe = new RegExp(`ribbonSway${i}\\s*\\{\\s*0%,100%\\s*\\{\\s*transform:\\s*translate\\((-?[\\d.]+)px,\\s*(-?[\\d.]+)px\\)\\s*rotate\\((-?[\\d.]+)deg\\);\\s*\\}\\s*50%\\s*\\{\\s*transform:\\s*translate\\((-?[\\d.]+)px,\\s*(-?[\\d.]+)px\\)\\s*rotate\\((-?[\\d.]+)deg\\);`);
    const clsRe = new RegExp(`\\.ribbon-${i}\\s*\\{\\s*transform-origin:\\s*(-?[\\d.]+)px\\s+(-?[\\d.]+)px;\\s*animation:\\s*ribbonSway${i}\\s+([\\d.]+)s\\s+ease-in-out\\s+(-?[\\d.]+)s`);
    const outFlowRe = new RegExp(`ribbonFlowOut${i}\\s*\\{\\s*from\\s*\\{\\s*stroke-dashoffset:\\s*(-?[\\d.]+);\\s*\\}\\s*to\\s*\\{\\s*stroke-dashoffset:\\s*(-?[\\d.]+);`);
    const inFlowRe = new RegExp(`ribbonFlowIn${i}\\s*\\{\\s*from\\s*\\{\\s*stroke-dashoffset:\\s*(-?[\\d.]+);\\s*\\}\\s*to\\s*\\{\\s*stroke-dashoffset:\\s*(-?[\\d.]+);`);
    const outClsRe = new RegExp(`\\.flow-out-${i}\\s*\\{\\s*stroke-dasharray:\\s*([\\d.]+)\\s+([\\d.]+);\\s*animation:\\s*ribbonFlowOut${i}\\s+([\\d.]+)s\\s+linear\\s+(-?[\\d.]+)s`);
    const inClsRe = new RegExp(`\\.flow-in-${i}\\s*\\{\\s*stroke-dasharray:\\s*([\\d.]+)\\s+([\\d.]+);\\s*animation:\\s*ribbonFlowIn${i}\\s+([\\d.]+)s\\s+linear\\s+(-?[\\d.]+)s`);
    const sm = svgText.match(swayRe), cm = svgText.match(clsRe);
    const fom = svgText.match(outFlowRe), fim = svgText.match(inFlowRe);
    const ocm = svgText.match(outClsRe), icm = svgText.match(inClsRe);
    if (!sm || !cm || !fom || !fim || !ocm || !icm) continue;
    const u = phaseProgress(t, +cm[3], +cm[4]);
    const w = u <= 0.5 ? easeInOut(u * 2) : easeInOut((1 - u) * 2);
    const tx = (+sm[1] + (+sm[4] - +sm[1]) * w).toFixed(2);
    const ty = (+sm[2] + (+sm[5] - +sm[2]) * w).toFixed(2);
    const rot = (+sm[3] + (+sm[6] - +sm[3]) * w).toFixed(2);
    out = out.replace(new RegExp(`class="ribbon-wrap ribbon-${i}"`), `transform="translate(${tx} ${ty}) rotate(${rot} ${cm[1]} ${cm[2]})"`);
    const fu = phaseProgress(t, +ocm[3], +ocm[4]);
    const outOff = (+fom[1] + (+fom[2] - +fom[1]) * fu).toFixed(1);
    const inOff = (+fim[1] + (+fim[2] - +fim[1]) * fu).toFixed(1);
    out = out.replace(new RegExp(`class="flow-out-${i}"`), `stroke-dasharray="${ocm[1]} ${ocm[2]}" stroke-dashoffset="${outOff}"`);
    out = out.replace(new RegExp(`class="flow-in-${i}"`), `stroke-dasharray="${icm[1]} ${icm[2]}" stroke-dashoffset="${inOff}"`);
  }
  return out;
}

async function buildFirPreview() {
  const firPath = path.join(extDir, 'fir.svg');
  const firText = await fs.readFile(firPath, 'utf-8');
  const firKb = `${((await fs.stat(firPath)).size / 1024).toFixed(1)} KB`;
  const frame0 = await sharp(Buffer.from(injectMiniFirState(firText, 0.0)), { density: 288 })
    .resize(260, 292)
    .png()
    .toBuffer();
  const frame2 = await sharp(Buffer.from(injectMiniFirState(firText, 2.2)), { density: 288 })
    .resize(260, 292)
    .png()
    .toBuffer();
  const realSize = await sharp(Buffer.from(injectMiniFirState(firText, 0.8)), { density: 288 })
    .resize(126, 142)
    .png()
    .toBuffer();

  const W = 820;
  const H = 410;
  const bg = Buffer.from(`
    <svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">
      <rect x="0" y="0" width="${W}" height="${H}" fill="#040406"/>
      <text x="${W / 2}" y="36" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif"
            font-size="18" font-weight="600" fill="#f2efe7">弹窗迷你动态树 fir.svg（${firKb}）· 黑曜石底实感验收</text>
      <rect x="44" y="64" width="260" height="292" rx="14" fill="#040406" stroke="#e6c36e" stroke-opacity="0.22"/>
      <rect x="332" y="64" width="260" height="292" rx="14" fill="#040406" stroke="#e6c36e" stroke-opacity="0.22"/>
      <rect x="626" y="139" width="150" height="166" rx="14" fill="#040406" stroke="#e6c36e" stroke-opacity="0.28"/>
      <text x="174" y="384" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="13" fill="#a29b90">放大 t = 0.0s</text>
      <text x="462" y="384" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="13" fill="#a29b90">放大 t = 2.2s</text>
      <text x="701" y="334" text-anchor="middle" font-family="-apple-system, sans-serif" font-size="12" fill="#a29b90">弹窗实寸 126×142</text>
    </svg>
  `);

  const outPath = path.join(previewDir, 'popup-fir-preview.png');
  await sharp(bg)
    .composite([
      { input: frame0, left: 44, top: 64 },
      { input: frame2, left: 332, top: 64 },
      { input: realSize, left: 638, top: 151 },
    ])
    .png()
    .toFile(outPath);

  console.log(`[preview] -> ${path.basename(outPath)} (fir.svg ${firKb})`);
}

await fs.mkdir(previewDir, { recursive: true });
const hatHi = await fs.readFile(path.join(distDir, 'icon-hat-hi.svg'));
const hatSm = await fs.readFile(path.join(distDir, 'icon-hat-sm.svg'));

await renderIconPng(hatHi, 128, path.join(extDir, 'icon128.png'));
await renderIconPng(hatHi, 48, path.join(extDir, 'icon48.png'));
await renderIconPng(hatSm, 32, path.join(extDir, 'icon32.png'));
await renderIconPng(hatSm, 16, path.join(extDir, 'icon16.png'));

await buildHatPreview();
await buildFirPreview();
