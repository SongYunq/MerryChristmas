#!/usr/bin/env node
/**
 * 渲染完整 README 浅色 / 深色整页模拟预览图与横幅 4 帧动效核验图：
 *   - previews/full-readme-light.png  (背景 #ffffff)
 *   - previews/full-readme-dark.png   (背景 #0d1117)
 *   - previews/banner-anim-strip.png  (4 帧动效核验)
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
const assetsDir = path.join(repoRoot, 'assets');
const previewDir = path.join(__dirname, 'previews');

async function fileKb(filePath) {
  const stat = await fs.stat(filePath);
  return `${(stat.size / 1024).toFixed(1)} KB`;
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

function pulseGlowBVal(t, dur, delay) {
  const u = phaseProgress(t, dur, delay);
  if (u <= 0.46) return 0.16 + (0.96 - 0.16) * easeInOut(u / 0.46);
  if (u <= 0.78) return 0.96 + (0.48 - 0.96) * easeInOut((u - 0.46) / 0.32);
  return 0.48 + (0.16 - 0.48) * easeInOut((u - 0.78) / 0.22);
}

function injectSvgFrameState(svgText, t) {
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

  let out = svgText.replace(/<style>[\s\S]*?<\/style>/, '');
  const sbOp = pulseVal(t, 5.6, 0, 0.52, 1.0).toFixed(3);
  out = out.replace(/class="star-breath"/g, `opacity="${sbOp}"`);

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

  const dustSpecs = [
    [3.1, -0.4], [3.7, -1.5], [4.3, -2.6], [2.9, -0.9], [4.9, -3.2], [3.9, -1.9],
  ];
  out = out.replace(/class="dust-([0-5])"/g, (_, idx) => {
    const [dur, del] = dustSpecs[+idx];
    return `opacity="${pulseVal(t, dur, del, 0.22, 1.0).toFixed(3)}"`;
  });

  const spSpecs = [
    [3.4, -0.5], [4.7, -1.8], [3.1, -2.2], [4.3, -0.9], [5.1, -3.1], [4.5, -1.4], [3.8, -2.7],
  ];
  out = out.replace(/class="sp-([1-7])"/g, (_, idx) => {
    const [dur, del] = spSpecs[+idx - 1];
    return `opacity="${pulseVal(t, dur, del, 0.24, 1.0).toFixed(3)}"`;
  });

  for (let i = 1; i <= 3; i++) {
    const p = ribbonParams[i];
    if (!p) continue;
    const u = phaseProgress(t, p.swDur, p.swDel);
    const w = u <= 0.5 ? easeInOut(u * 2) : easeInOut((1 - u) * 2);
    const tx = (p.dx0 + (p.dx1 - p.dx0) * w).toFixed(2);
    const ty = (p.dy0 + (p.dy1 - p.dy0) * w).toFixed(2);
    const rot = (p.r0 + (p.r1 - p.r0) * w).toFixed(2);
    const tf = `translate(${tx} ${ty}) rotate(${rot} ${p.cx.toFixed(1)} ${p.cy.toFixed(1)})`;
    out = out.replace(new RegExp(`class="ribbon-wrap ribbon-${i}"([^>]*)>`), `transform="${tf}"$1>`);

    const fu = phaseProgress(t, p.flDur, p.flDel);
    const outOff = (p.outFrom + (p.outTo - p.outFrom) * fu).toFixed(1);
    const inOff = (p.inFrom + (p.inTo - p.inFrom) * fu).toFixed(1);
    out = out.replace(new RegExp(`class="flow-out-${i}"`), `stroke-dasharray="${p.outDash}" stroke-dashoffset="${outOff}"`);
    out = out.replace(new RegExp(`class="flow-in-${i}"`), `stroke-dasharray="${p.inDash}" stroke-dashoffset="${inOff}"`);
  }
  return out;
}

async function renderSvg(fileName, width, height) {
  const raw = await fs.readFile(path.join(assetsDir, fileName));
  return sharp(raw, { density: 144 })
    .resize(width, height, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png()
    .toBuffer();
}

async function buildFullReadmeOnPage(pageTheme) {
  const isLight = pageTheme === 'light';
  const bg = isLight ? '#ffffff' : '#0d1117';
  const border = isLight ? '#d0d7de' : '#30363d';
  const textSub = isLight ? '#57606a' : '#8b949e';

  const bannerKb = await fileKb(path.join(assetsDir, 'tree-gold-banner.svg'));

  const pageW = 980;
  const padX = 32;
  const colW = pageW - padX * 2; // 916px
  const topBarH = 54;
  const bannerTop = topBarH + 22;
  const bannerH = Math.round(colW * (1100 / 1800)); // ~560px
  const dlRowTop = bannerTop + bannerH + 16;
  const dlH = 40;
  const dlW = 326;
  const relW = 156;
  const dlGap = 12;
  const dlLeft = Math.round((pageW - (dlW + dlGap + relW)) / 2);

  const tutTop = dlRowTop + dlH + 16;
  const tutH = Math.round(colW * (798 / 1800)); // ~406px
  const techTop = tutTop + tutH + 16;
  const techH = Math.round(colW * (846 / 1800)); // ~430px

  const resRowTop = techTop + techH + 16;
  const resH = 38;
  const resSpecs = [
    { file: 'badge-bank.svg', w: 198 },
    { file: 'badge-tests.svg', w: 210 },
    { file: 'badge-scripts.svg', w: 206 },
    { file: 'badge-discuss.svg', w: 206 },
  ];
  const resGap = 12;
  const resTotalW = resSpecs.reduce((s, r) => s + r.w, 0) + resGap * (resSpecs.length - 1);
  let resX = Math.round((pageW - resTotalW) / 2);
  const pageH = resRowTop + resH + 38;

  const composites = [
    { input: await renderSvg('tree-gold-banner.svg', colW, bannerH), left: padX, top: bannerTop },
    { input: await renderSvg('badge-download.svg', dlW, dlH), left: dlLeft, top: dlRowTop },
    { input: await renderSvg('badge-releases.svg', relW, dlH), left: dlLeft + dlW + dlGap, top: dlRowTop },
    { input: await renderSvg('tutorial-card.svg', colW, tutH), left: padX, top: tutTop },
    { input: await renderSvg('tech-card.svg', colW, techH), left: padX, top: techTop },
  ];

  for (const spec of resSpecs) {
    composites.push({ input: await renderSvg(spec.file, spec.w, resH), left: resX, top: resRowTop });
    resX += spec.w + resGap;
  }

  const label = isLight
    ? `Simulated GitHub Light (#ffffff) — Full README Preview (banner ${bannerKb})`
    : `Simulated GitHub Dark (#0d1117) — Full README Preview (banner ${bannerKb})`;

  const baseSvg = Buffer.from(`
    <svg xmlns="http://www.w3.org/2000/svg" width="${pageW}" height="${pageH}">
      <rect x="0" y="0" width="${pageW}" height="${pageH}" fill="${bg}"/>
      <rect x="0" y="0" width="${pageW}" height="${topBarH}" fill="${isLight ? '#f6f8fa' : '#010409'}"/>
      <line x1="0" y1="${topBarH}" x2="${pageW}" y2="${topBarH}" stroke="${border}" stroke-width="1"/>
      <text x="${padX}" y="33" font-family="-apple-system, BlinkMacSystemFont, 'SF Pro Text', Helvetica, Arial, sans-serif"
            font-size="14" font-weight="500" fill="${textSub}">${label}</text>
      <text x="${pageW / 2}" y="${pageH - 14}" text-anchor="middle"
            font-family="-apple-system, BlinkMacSystemFont, 'PingFang SC', Helvetica, Arial, sans-serif"
            font-size="12" fill="${textSub}" opacity="0.72">▸ 纯文本版说明与直达链接（方便复制 chrome://extensions/）</text>
    </svg>
  `);

  const outPath = path.join(previewDir, `full-readme-${pageTheme}.png`);
  await sharp(baseSvg).composite(composites).png().toFile(outPath);
  console.log(`[preview] -> ${path.basename(outPath)} (${pageW}x${pageH})`);
}

async function buildBannerAnimStrip() {
  const svgPath = path.join(assetsDir, 'tree-gold-banner.svg');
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
await buildFullReadmeOnPage('light');
await buildFullReadmeOnPage('dark');
await buildBannerAnimStrip();
