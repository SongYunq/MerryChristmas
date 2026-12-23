#!/usr/bin/env node
/**
 * 渲染 GitHub 浅色 / 深色背景下的 WebP 与 SVG 并排对比预览图
 * 输出：
 *   previews/compare-light.png  (背景 #ffffff)
 *   previews/compare-dark.png   (背景 #0d1117)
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
const distDir = path.join(__dirname, 'dist');
const previewDir = path.join(__dirname, 'previews');

const PANEL_W = 600;
const PANEL_H = 816;
const PAD_X = 48;
const PAD_TOP = 84;
const PAD_BOTTOM = 44;
const GAP = 40;
const TOTAL_W = PAD_X * 2 + PANEL_W * 2 + GAP;
const TOTAL_H = PAD_TOP + PANEL_H + PAD_BOTTOM;

async function fileKb(filePath) {
  const stat = await fs.stat(filePath);
  return `${(stat.size / 1024).toFixed(1)} KB`;
}

async function buildComparison(mode) {
  const isLight = mode === 'light';
  const bg = isLight ? '#ffffff' : '#0d1117';
  const cardBg = isLight ? '#fafbfc' : '#0d1117';
  const border = isLight ? '#d0d7de' : '#30363d';
  const textMain = isLight ? '#1f2328' : '#e6edf3';
  const textSub = isLight ? '#57606a' : '#8b949e';

  const webpPath = path.join(distDir, `tree-${mode}.webp`);
  const svgPath = path.join(distDir, `tree-${mode}.svg`);

  const webpKb = await fileKb(webpPath);
  const svgKb = await fileKb(svgPath);

  const webpBuf = await sharp(webpPath)
    .resize(PANEL_W, PANEL_H, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png()
    .toBuffer();

  const svgRaw = await fs.readFile(svgPath);
  const svgBuf = await sharp(svgRaw, { density: 144 })
    .resize(PANEL_W, PANEL_H, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png()
    .toBuffer();

  const labelLeftX = PAD_X + PANEL_W / 2;
  const labelRightX = PAD_X + PANEL_W + GAP + PANEL_W / 2;
  const titleText = isLight
    ? 'GitHub Light (#ffffff) — WebP vs SVG Comparison'
    : 'GitHub Dark (#0d1117) — WebP vs SVG Comparison';

  const frameSvg = Buffer.from(`
    <svg xmlns="http://www.w3.org/2000/svg" width="${TOTAL_W}" height="${TOTAL_H}">
      <rect x="0" y="0" width="${TOTAL_W}" height="${TOTAL_H}" fill="${bg}"/>
      <text x="${TOTAL_W / 2}" y="38" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="22" font-weight="600" fill="${textMain}">${titleText}</text>
      <text x="${labelLeftX}" y="68" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="15" fill="${textSub}">Transparent WebP  (${webpKb})</text>
      <text x="${labelRightX}" y="68" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="15" fill="${textSub}">Pure Vector SVG  (${svgKb})</text>
      <rect x="${PAD_X}" y="${PAD_TOP}" width="${PANEL_W}" height="${PANEL_H}" rx="12"
            fill="${cardBg}" stroke="${border}" stroke-width="1.5"/>
      <rect x="${PAD_X + PANEL_W + GAP}" y="${PAD_TOP}" width="${PANEL_W}" height="${PANEL_H}" rx="12"
            fill="${cardBg}" stroke="${border}" stroke-width="1.5"/>
    </svg>
  `);

  const outPath = path.join(previewDir, `compare-${mode}.png`);
  await sharp(frameSvg)
    .composite([
      { input: webpBuf, left: PAD_X, top: PAD_TOP },
      { input: svgBuf, left: PAD_X + PANEL_W + GAP, top: PAD_TOP },
    ])
    .png()
    .toFile(outPath);

  console.log(`[preview] -> ${path.basename(outPath)} (WebP ${webpKb} | SVG ${svgKb})`);
}

async function buildGoldComparison(pageTheme) {
  const isLightPage = pageTheme === 'light';
  const bg = isLightPage ? '#ffffff' : '#0d1117';
  const textMain = isLightPage ? '#1f2328' : '#e6edf3';
  const textSub = isLightPage ? '#57606a' : '#8b949e';

  const webpPath = path.join(distDir, 'tree-gold-dark.webp');
  const svgPath = path.join(distDir, 'tree-gold-dark.svg');
  const webpKb = await fileKb(webpPath);
  const svgKb = await fileKb(svgPath);

  const webpBuf = await sharp(webpPath)
    .resize(PANEL_W, PANEL_H, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png()
    .toBuffer();

  const svgRaw = await fs.readFile(svgPath);
  const svgBuf = await sharp(svgRaw, { density: 144 })
    .resize(PANEL_W, PANEL_H, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png()
    .toBuffer();

  const labelLeftX = PAD_X + PANEL_W / 2;
  const labelRightX = PAD_X + PANEL_W + GAP + PANEL_W / 2;
  const titleText = isLightPage
    ? 'Gold Foil Dark Card on GitHub Light (#ffffff)'
    : 'Gold Foil Dark Card on GitHub Dark (#0d1117)';

  const frameSvg = Buffer.from(`
    <svg xmlns="http://www.w3.org/2000/svg" width="${TOTAL_W}" height="${TOTAL_H}">
      <rect x="0" y="0" width="${TOTAL_W}" height="${TOTAL_H}" fill="${bg}"/>
      <text x="${TOTAL_W / 2}" y="38" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="22" font-weight="600" fill="${textMain}">${titleText}</text>
      <text x="${labelLeftX}" y="68" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="15" fill="${textSub}">WebP Card  (${webpKb})</text>
      <text x="${labelRightX}" y="68" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="15" fill="${textSub}">Pure Vector SVG Card  (${svgKb})</text>
    </svg>
  `);

  const outPath = path.join(previewDir, `gold-compare-on-${pageTheme}.png`);
  await sharp(frameSvg)
    .composite([
      { input: webpBuf, left: PAD_X, top: PAD_TOP },
      { input: svgBuf, left: PAD_X + PANEL_W + GAP, top: PAD_TOP },
    ])
    .png()
    .toFile(outPath);

  console.log(`[preview] -> ${path.basename(outPath)} (WebP ${webpKb} | SVG ${svgKb})`);
}

function easeInOut(u) {
  // Approximation of CSS ease-in-out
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

function pulseGlowBVal(t, dur, delay) {
  const u = phaseProgress(t, dur, delay);
  if (u <= 0.46) return 0.16 + (0.96 - 0.16) * easeInOut(u / 0.46);
  if (u <= 0.78) return 0.96 + (0.48 - 0.96) * easeInOut((u - 0.46) / 0.32);
  return 0.48 + (0.16 - 0.48) * easeInOut((u - 0.78) / 0.22);
}

function injectSvgFrameState(svgText, t) {
  // Parse ribbon keyframes from the SVG's own embedded CSS so preview matches 100%
  const ribbonParams = {};
  for (let i = 1; i <= 3; i++) {
    const swayRe = new RegExp(
      `ribbonSway${i}\\s*\\{\\s*0%,100%\\s*\\{\\s*transform:\\s*translate\\((-?[\\d.]+)px,\\s*(-?[\\d.]+)px\\)\\s*rotate\\((-?[\\d.]+)deg\\);\\s*\\}\\s*50%\\s*\\{\\s*transform:\\s*translate\\((-?[\\d.]+)px,\\s*(-?[\\d.]+)px\\)\\s*rotate\\((-?[\\d.]+)deg\\);`
    );
    const clsRe = new RegExp(
      `\\.ribbon-${i}\\s*\\{\\s*transform-origin:\\s*(-?[\\d.]+)px\\s+(-?[\\d.]+)px;\\s*animation:\\s*ribbonSway${i}\\s+([\\d.]+)s\\s+ease-in-out\\s+(-?[\\d.]+)s`
    );
    const outFlowRe = new RegExp(
      `ribbonFlowOut${i}\\s*\\{\\s*from\\s*\\{\\s*stroke-dashoffset:\\s*(-?[\\d.]+);\\s*\\}\\s*to\\s*\\{\\s*stroke-dashoffset:\\s*(-?[\\d.]+);`
    );
    const inFlowRe = new RegExp(
      `ribbonFlowIn${i}\\s*\\{\\s*from\\s*\\{\\s*stroke-dashoffset:\\s*(-?[\\d.]+);\\s*\\}\\s*to\\s*\\{\\s*stroke-dashoffset:\\s*(-?[\\d.]+);`
    );
    const outClsRe = new RegExp(
      `\\.flow-out-${i}\\s*\\{\\s*stroke-dasharray:\\s*([\\d.]+)\\s+([\\d.]+);\\s*animation:\\s*ribbonFlowOut${i}\\s+([\\d.]+)s\\s+linear\\s+(-?[\\d.]+)s`
    );
    const inClsRe = new RegExp(
      `\\.flow-in-${i}\\s*\\{\\s*stroke-dasharray:\\s*([\\d.]+)\\s+([\\d.]+);\\s*animation:\\s*ribbonFlowIn${i}\\s+([\\d.]+)s\\s+linear\\s+(-?[\\d.]+)s`
    );
    const sm = svgText.match(swayRe);
    const cm = svgText.match(clsRe);
    const fom = svgText.match(outFlowRe);
    const fim = svgText.match(inFlowRe);
    const ocm = svgText.match(outClsRe);
    const icm = svgText.match(inClsRe);
    if (sm && cm && fom && fim && ocm && icm) {
      ribbonParams[i] = {
        dx0: +sm[1], dy0: +sm[2], r0: +sm[3], dx1: +sm[4], dy1: +sm[5], r1: +sm[6],
        cx: +cm[1], cy: +cm[2], swDur: +cm[3], swDel: +cm[4],
        outFrom: +fom[1], outTo: +fom[2], outDash: `${ocm[1]} ${ocm[2]}`, flDur: +ocm[3], flDel: +ocm[4],
        inFrom: +fim[1], inTo: +fim[2], inDash: `${icm[1]} ${icm[2]}`,
      };
    }
  }

  // Parse text-gold sweep keyframes before removing <style>
  const sweepMatch = svgText.match(
    /@keyframes\s+textGoldSweep\s*\{\s*0%\s*\{\s*transform:\s*translate\((-?[\d.]+)px,\s*0px\);\s*\}\s*100%\s*\{\s*transform:\s*translate\((-?[\d.]+)px,\s*0px\);/
  );
  const sweepClsMatch = svgText.match(
    /\.text-gold-sweep\s*\{[^}]*animation:\s*textGoldSweep\s+([\d.]+)s\s+ease-in-out\s+(-?[\d.]+)s/
  );

  let out = svgText;
  // Remove <style> so librsvg uses our exact inline static frame attributes
  out = out.replace(/<style>[\s\S]*?<\/style>/, '');

  // Dual-line text internal gold glow breath + sweep
  const tbOp = pulseVal(t, 5.2, -1.4, 0.36, 1.0).toFixed(3);
  out = out.replace(/class="text-gold-breath"/g, `opacity="${tbOp}"`);
  if (sweepMatch && sweepClsMatch) {
    const sx0 = +sweepMatch[1];
    const sx1 = +sweepMatch[2];
    const sdur = +sweepClsMatch[1];
    const sdel = +sweepClsMatch[2];
    const su = easeInOut(phaseProgress(t, sdur, sdel));
    const stx = (sx0 + (sx1 - sx0) * su).toFixed(1);
    out = out.replace(/class="text-gold-sweep"/g, `transform="translate(${stx} 0)"`);
  }

  // Star breath
  const sbOp = pulseVal(t, 5.6, 0, 0.52, 1.0).toFixed(3);
  out = out.replace(/class="star-breath"/g, `opacity="${sbOp}"`);

  // Glow dots (preserve individual animation-delay)
  const glowSpecs = {
    'glow-a': ['A', 2.9], 'glow-b': ['B', 3.1], 'glow-c': ['A', 3.9],
    'glow-d': ['B', 4.2], 'glow-e': ['A', 4.5], 'glow-f': ['B', 5.1],
  };
  out = out.replace(/class="(glow-[a-f])"\s+style="animation-delay:(-?[\d.]+)s"/g, (_, cls, delStr) => {
    const [kind, dur] = glowSpecs[cls];
    const del = parseFloat(delStr);
    const op = kind === 'A' ? pulseVal(t, dur, del, 0.22, 1.0) : pulseGlowBVal(t, dur, del);
    return `opacity="${op.toFixed(3)}"`;
  });

  // Dust buckets
  const dustSpecs = [
    [3.1, -0.4], [3.7, -1.5], [4.3, -2.6], [2.9, -0.9], [4.9, -3.2], [3.9, -1.9],
  ];
  out = out.replace(/class="dust-([0-5])"/g, (_, idx) => {
    const [dur, del] = dustSpecs[+idx];
    return `opacity="${pulseVal(t, dur, del, 0.22, 1.0).toFixed(3)}"`;
  });

  // Sparkles (supports 5 card sparkles + 2 far-field banner sparkles)
  const spSpecs = [
    [3.4, -0.5], [4.7, -1.8], [3.1, -2.2], [4.3, -0.9], [5.1, -3.1], [4.5, -1.4], [3.8, -2.7],
  ];
  out = out.replace(/class="sp-([1-7])"/g, (_, idx) => {
    const [dur, del] = spSpecs[+idx - 1];
    return `opacity="${pulseVal(t, dur, del, 0.24, 1.0).toFixed(3)}"`;
  });

  // Ribbons: sway transform + dual-layer stroke-dashoffset flow
  for (let i = 1; i <= 3; i++) {
    const p = ribbonParams[i];
    if (!p) continue;
    const u = phaseProgress(t, p.swDur, p.swDel);
    const w = u <= 0.5 ? easeInOut(u * 2) : easeInOut((1 - u) * 2);
    const tx = (p.dx0 + (p.dx1 - p.dx0) * w).toFixed(2);
    const ty = (p.dy0 + (p.dy1 - p.dy0) * w).toFixed(2);
    const rot = (p.r0 + (p.r1 - p.r0) * w).toFixed(2);
    const tf = `translate(${tx} ${ty}) rotate(${rot} ${p.cx.toFixed(1)} ${p.cy.toFixed(1)})`;
    out = out.replace(
      new RegExp(`class="ribbon-wrap ribbon-${i}"([^>]*)>`),
      `transform="${tf}"$1>`
    );

    const fu = phaseProgress(t, p.flDur, p.flDel);
    const outOff = (p.outFrom + (p.outTo - p.outFrom) * fu).toFixed(1);
    const inOff = (p.inFrom + (p.inTo - p.inFrom) * fu).toFixed(1);
    out = out.replace(
      new RegExp(`class="flow-out-${i}"`),
      `stroke-dasharray="${p.outDash}" stroke-dashoffset="${outOff}"`
    );
    out = out.replace(
      new RegExp(`class="flow-in-${i}"`),
      `stroke-dasharray="${p.inDash}" stroke-dashoffset="${inOff}"`
    );
  }
  return out;
}

async function buildGoldAnimStrip() {
  const svgPath = path.join(distDir, 'tree-gold-dark.svg');
  const svgText = await fs.readFile(svgPath, 'utf-8');
  const svgKb = await fileKb(svgPath);
  const times = [0.0, 1.4, 2.8, 4.2];

  const fw = 340;
  const fh = 462;
  const gap = 22;
  const px = 32;
  const pt = 84;
  const pb = 32;
  const tw = px * 2 + fw * times.length + gap * (times.length - 1);
  const th = pt + fh + pb;

  const frames = [];
  const labels = [];
  for (let i = 0; i < times.length; i++) {
    const t = times[i];
    const frameSvg = injectSvgFrameState(svgText, t);
    const buf = await sharp(Buffer.from(frameSvg), { density: 144 })
      .resize(fw, fh, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
      .png()
      .toBuffer();
    const left = px + i * (fw + gap);
    frames.push({ input: buf, left, top: pt });
    labels.push(
      `<text x="${left + fw / 2}" y="68" text-anchor="middle" ` +
      `font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif" ` +
      `font-size="14" fill="#8b949e">t = ${t.toFixed(1)}s</text>`
    );
  }

  const baseSvg = Buffer.from(`
    <svg xmlns="http://www.w3.org/2000/svg" width="${tw}" height="${th}">
      <rect x="0" y="0" width="${tw}" height="${th}" fill="#0d1117"/>
      <text x="${tw / 2}" y="38" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="20" font-weight="600" fill="#e6edf3">Animated SVG Verification Strip (${svgKb}) — Fixed Twinkling Dots + Swaying &amp; Flowing Ribbons</text>
      ${labels.join('\n      ')}
    </svg>
  `);

  const outPath = path.join(previewDir, 'gold-anim-strip.png');
  await sharp(baseSvg).composite(frames).png().toFile(outPath);
  console.log(`[preview] -> ${path.basename(outPath)} (${times.length} frames, SVG ${svgKb})`);
}

async function buildBannerOnPage(pageTheme) {
  const isLight = pageTheme === 'light';
  const bg = isLight ? '#ffffff' : '#0d1117';
  const border = isLight ? '#d0d7de' : '#30363d';
  const textSub = isLight ? '#57606a' : '#8b949e';

  const bannerPath = path.join(distDir, 'tree-gold-banner.svg');
  const dlPath = path.join(distDir, 'badge-download.svg');
  const relPath = path.join(distDir, 'badge-releases.svg');
  const tutPath = path.join(distDir, 'tutorial-card.svg');
  const bannerKb = await fileKb(bannerPath);

  const pageW = 980;
  const padX = 32;
  const colW = pageW - padX * 2; // 916px simulated GitHub README column
  const bannerH = Math.round(colW * (1100 / 1800)); // ~560px
  const topBarH = 54;
  const bannerTop = topBarH + 22;
  const badgeTop = bannerTop + bannerH + 16;
  const badgeH = 40;
  const dlW = 326;
  const relW = 156;
  const badgeGap = 12;
  const badgesLeft = Math.round((pageW - (dlW + badgeGap + relW)) / 2);
  const tutTop = badgeTop + badgeH + 16;
  const tutH = Math.round(colW * (798 / 1800)); // ~406px
  const pageH = tutTop + tutH + 34;

  const bannerRaw = await fs.readFile(bannerPath);
  const bannerBuf = await sharp(bannerRaw, { density: 144 })
    .resize(colW, bannerH, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png()
    .toBuffer();

  const dlRaw = await fs.readFile(dlPath);
  const dlBuf = await sharp(dlRaw, { density: 144 })
    .resize(dlW, badgeH)
    .png()
    .toBuffer();

  const relRaw = await fs.readFile(relPath);
  const relBuf = await sharp(relRaw, { density: 144 })
    .resize(relW, badgeH)
    .png()
    .toBuffer();

  const tutRaw = await fs.readFile(tutPath);
  const tutBuf = await sharp(tutRaw, { density: 144 })
    .resize(colW, tutH, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png()
    .toBuffer();

  const label = isLight
    ? `Simulated GitHub Light (#ffffff) — Obsidian #040406 Banner + Badges + Dark Tutorial Card (${bannerKb})`
    : `Simulated GitHub Dark (#0d1117) — Obsidian #040406 Banner + Badges + Dark Tutorial Card (${bannerKb})`;

  const baseSvg = Buffer.from(`
    <svg xmlns="http://www.w3.org/2000/svg" width="${pageW}" height="${pageH}">
      <rect x="0" y="0" width="${pageW}" height="${pageH}" fill="${bg}"/>
      <rect x="0" y="0" width="${pageW}" height="${topBarH}" fill="${isLight ? '#f6f8fa' : '#010409'}"/>
      <line x1="0" y1="${topBarH}" x2="${pageW}" y2="${topBarH}" stroke="${border}" stroke-width="1"/>
      <text x="${padX}" y="33" font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="14" font-weight="500" fill="${textSub}">${label}</text>
      <text x="${pageW / 2}" y="${pageH - 12}" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'PingFang SC', Helvetica, Arial, sans-serif"
            font-size="12" fill="${textSub}" opacity="0.72">▸ 纯文本版安装步骤（方便复制 chrome://extensions/）</text>
    </svg>
  `);

  const outPath = path.join(previewDir, `banner-on-${pageTheme}.png`);
  await sharp(baseSvg)
    .composite([
      { input: bannerBuf, left: padX, top: bannerTop },
      { input: dlBuf, left: badgesLeft, top: badgeTop },
      { input: relBuf, left: badgesLeft + dlW + badgeGap, top: badgeTop },
      { input: tutBuf, left: padX, top: tutTop },
    ])
    .png()
    .toFile(outPath);

  console.log(`[preview] -> ${path.basename(outPath)} (${pageW}x${pageH}, banner ${bannerKb})`);
}

async function buildBannerAnimStrip() {
  const svgPath = path.join(distDir, 'tree-gold-banner.svg');
  const svgText = await fs.readFile(svgPath, 'utf-8');
  const svgKb = await fileKb(svgPath);
  const times = [0.0, 1.4, 2.8, 4.2];

  const fw = 440;
  const fh = Math.round(fw * (1100 / 1800));
  const gap = 18;
  const px = 28;
  const pt = 80;
  const pb = 28;
  const tw = px * 2 + fw * 2 + gap;
  const th = pt + fh * 2 + gap + 36 + pb;

  const frames = [];
  const labels = [];
  for (let i = 0; i < times.length; i++) {
    const t = times[i];
    const col = i % 2;
    const row = Math.floor(i / 2);
    const frameSvg = injectSvgFrameState(svgText, t);
    const buf = await sharp(Buffer.from(frameSvg), { density: 144 })
      .resize(fw, fh, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
      .png()
      .toBuffer();
    const left = px + col * (fw + gap);
    const top = pt + row * (fh + gap + 22);
    frames.push({ input: buf, left, top });
    labels.push(
      `<text x="${left + fw / 2}" y="${top - 8}" text-anchor="middle" ` +
      `font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif" ` +
      `font-size="13" fill="#8b949e">t = ${t.toFixed(1)}s</text>`
    );
  }

  const baseSvg = Buffer.from(`
    <svg xmlns="http://www.w3.org/2000/svg" width="${tw}" height="${th}">
      <rect x="0" y="0" width="${tw}" height="${th}" fill="#0d1117"/>
      <text x="${tw / 2}" y="38" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="18" font-weight="600" fill="#e6edf3">Widescreen Animated Banner (${svgKb}) — 2×2 Verification Grid</text>
      ${labels.join('\n      ')}
    </svg>
  `);

  const outPath = path.join(previewDir, 'banner-anim-strip.png');
  await sharp(baseSvg).composite(frames).png().toFile(outPath);
  console.log(`[preview] -> ${path.basename(outPath)} (4 frames, SVG ${svgKb})`);
}

await fs.mkdir(previewDir, { recursive: true });
await buildComparison('light');
await buildComparison('dark');
await buildGoldComparison('light');
await buildGoldComparison('dark');
await buildGoldAnimStrip();
await buildBannerOnPage('light');
await buildBannerOnPage('dark');
await buildBannerAnimStrip();
