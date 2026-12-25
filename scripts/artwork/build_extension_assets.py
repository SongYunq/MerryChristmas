#!/usr/bin/env python3
"""Generate MerryChristmas extension visual assets in obsidian #040406 + chalk #f2efe7 + champagne gold #e6c36e.

Outputs:
  - ../../MerryChristmas/fir.svg      (compact transparent animated dry-brush tree for popup)
  - ./masters/icon-hat-hi.svg         (detailed Santa hat master for 48px & 128px)
  - ./masters/icon-hat-sm.svg         (optically bolded Santa hat master for 16px & 32px)

Reuses scripts/artwork/generate.py dry-brush geometry; stdlib + NumPy only.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
EXT_DIR = REPO_ROOT / "MerryChristmas"
DIST_DIR = SCRIPT_DIR / "masters"

sys.path.insert(0, str(SCRIPT_DIR))
import generate as gen  # noqa: E402


def _build_mini_svg_geometry(
    strokes: list[gen.StrokeSpec],
    *,
    eps_tree: float = 0.78,
    eps_gold: float = 0.62,
) -> dict[float, list[str]]:
    """Compact pure-vector dry-brush SVG paths tuned for small popup display (126x142)."""
    bins = (0.50, 0.74, 0.94)
    grouped: dict[float, list[str]] = {b: [] for b in bins}

    for stroke in strokes:
        rng = np.random.default_rng(stroke.seed + 777)
        bristles = gen.generate_bristles(stroke, mode="vector")
        is_tree = stroke.kind.startswith("tree")
        is_gold_fil = stroke.kind == "gold_filament"
        is_wisp = stroke.kind == "tree_wisp"

        # Thin out excessive minor wisps/bristles so small SVG stays sharp & light (<140 KB)
        if is_wisp:
            bristles = bristles[::2]
        elif is_tree:
            bristles = bristles[::2] if len(bristles) >= 9 else bristles
        elif is_gold_fil:
            bristles = bristles[::1]

        eps = eps_tree if is_tree else (eps_gold if is_gold_fil else 0.55)
        rough_amp = 0.14 if is_tree else 0.10
        cutoff = 0.30 if is_tree else (0.26 if is_gold_fil else 0.24)

        for b_pts, b_w, b_a, op in bristles:
            active = b_a > cutoff
            n = len(active)
            i = 0
            while i < n:
                if not active[i]:
                    i += 1
                    continue
                j = i
                while j < n and active[j]:
                    j += 1
                if j - i >= 4:
                    seg_pts = b_pts[i:j]
                    # Slightly fuller relative bristle width so strokes remain legible at 126x142
                    seg_w = b_w[i:j] * (0.68 + 0.42 * b_a[i:j]) * (1.36 if is_tree else (1.28 if is_gold_fil else 1.18))
                    mean_a = float(np.mean(b_a[i:j])) * op
                    bin_op = min(bins, key=lambda b: abs(b - mean_a))
                    d = gen._ribbon_to_path_d(seg_pts, seg_w, rng, eps=eps, rough_amp=rough_amp)
                    if d:
                        grouped[bin_op].append(d)
                i = j
    return grouped


def _scale_strokes_width(strokes: list[gen.StrokeSpec], width_mul: float) -> list[gen.StrokeSpec]:
    out: list[gen.StrokeSpec] = []
    for s in strokes:
        out.append(
            gen.StrokeSpec(
                kind=s.kind,
                points=s.points.copy(),
                tangents=s.tangents.copy(),
                normals=s.normals.copy(),
                arc=s.arc.copy(),
                total_len=s.total_len,
                base_width=s.base_width * width_mul,
                width_profile=s.width_profile * width_mul,
                pressure_profile=s.pressure_profile.copy(),
                dryness=s.dryness,
                seed=s.seed,
            )
        )
    return out


def build_mini_fir_svg(out_path: Path, seed: int = 20261225) -> None:
    """Create compact transparent animated dry-brush fir.svg for MerryChristmas popup."""
    rng = np.random.default_rng(seed)
    base_strokes: list[gen.StrokeSpec] = []
    base_strokes.extend(gen.build_tree_body(rng))
    base_strokes.extend(gen.build_trunk(rng))
    star_strokes, star_ring = gen.build_star(rng)
    base_strokes.extend(star_strokes)

    gold_rng = np.random.default_rng(seed + 7001)
    gold_strokes = gen.build_gold_filaments(star_ring, gold_rng)

    # Compute tight bounding box across base + gold strokes
    all_pts = np.vstack([s.points for s in base_strokes + gold_strokes])
    min_x, min_y = float(np.min(all_pts[:, 0])), float(np.min(all_pts[:, 1]))
    max_x, max_y = float(np.max(all_pts[:, 0])), float(np.max(all_pts[:, 1]))

    vw, vh = 260, 292
    pad_x, pad_top, pad_bot = 16.0, 18.0, 14.0
    scale = min((vw - 2 * pad_x) / (max_x - min_x), (vh - pad_top - pad_bot) / (max_y - min_y))
    ox = (vw - (max_x - min_x) * scale) * 0.5 - min_x * scale
    oy = pad_top + ((vh - pad_top - pad_bot) - (max_y - min_y) * scale) * 0.5 - min_y * scale

    t_base = _scale_strokes_width(gen.transform_strokes(base_strokes, scale, ox, oy), 1.16)
    t_gold = _scale_strokes_width(gen.transform_strokes(gold_strokes, scale, ox, oy), 1.24)

    white_grouped = _build_mini_svg_geometry(t_base)
    filaments = [s for s in t_gold if s.kind == "gold_filament"]
    star_accents = [s for s in t_gold if s.kind == "gold_star_accent"]
    star_acc_grouped = _build_mini_svg_geometry(star_accents) if star_accents else {}

    star_cx = 500.0 * scale + ox
    star_cy = 174.0 * scale + oy

    # 7 fixed twinkling warm-gold dots placed in negative space & along filaments
    raw_dots = [
        (456, 286, 2.5, 22.0, 0.28),
        (572, 344, 2.2, 19.0, 0.24),
        (366, 408, 2.1, 18.0, 0.22),
        (680, 540, 2.6, 24.0, 0.30),
        (382, 646, 2.3, 20.0, 0.25),
        (696, 822, 2.5, 22.0, 0.28),
        (248, 842, 2.0, 18.0, 0.22),
    ]
    dots = [(x * scale + ox, y * scale + oy, max(1.1, cr * scale * 1.4), hr * scale * 1.15, a) for x, y, cr, hr, a in raw_dots]

    # 3 slender 4-point sparkles around the tree
    raw_sp = [
        (626.0, 122.0, 19.0, math.radians(6.0), 0.94),
        (276.0, 486.0, 15.0, math.radians(-8.0), 0.86),
        (838.0, 846.0, 15.5, math.radians(-5.0), 0.88),
    ]
    sparkles = [(x * scale + ox, y * scale + oy, sz * scale * 1.28, rot, a) for x, y, sz, rot, a in raw_sp]

    # Ribbon sway & flowing shimmer math
    sway_specs = [
        (5.8, -0.8, 1.8, -0.6, 0.75, 4.2, -1.6, 3.8),
        (6.6, -2.4, -2.2, 0.7, -0.95, 4.8, -2.5, 4.2),
        (6.1, -4.1, 1.9, 0.6, 0.70, 4.5, -2.9, 3.4),
    ]
    ribbon_meta: list[dict[str, object]] = []
    for idx, fil in enumerate(filaments):
        sw_dur, sw_del, dx, dy, rot_deg, fl_dur, fl_del, outer_w = sway_specs[idx % len(sway_specs)]
        c_d, arc_len, cx, cy = gen._centerline_path_and_len(fil, eps=0.9)
        period = 1.50 * arc_len
        dash_out = 0.36 * arc_len
        gap_out = period - dash_out
        off_out_0 = 0.43 * arc_len
        off_out_1 = off_out_0 - period
        dash_in = 0.20 * arc_len
        gap_in = period - dash_in
        off_in_0 = 0.35 * arc_len
        off_in_1 = off_in_0 - period
        ribbon_meta.append(
            {
                "idx": idx + 1,
                "grouped": _build_mini_svg_geometry([fil]),
                "c_d": c_d,
                "cx": cx,
                "cy": cy,
                "sw_dur": sw_dur,
                "sw_del": sw_del,
                "dx": dx,
                "dy": dy,
                "rot": rot_deg,
                "fl_dur": fl_dur,
                "fl_del": fl_del,
                "outer_w": outer_w,
                "dash_out": dash_out,
                "gap_out": gap_out,
                "off_out_0": off_out_0,
                "off_out_1": off_out_1,
                "dash_in": dash_in,
                "gap_in": gap_in,
                "off_in_0": off_in_0,
                "off_in_1": off_in_1,
            }
        )

    css = [
        "      @keyframes pulseGlow { 0%,100% { opacity: 0.24; } 50% { opacity: 1.00; } }",
        "      @keyframes pulseStar { 0%,100% { opacity: 0.28; } 50% { opacity: 1.00; } }",
        "      @keyframes starBreath { 0%,100% { opacity: 0.54; } 50% { opacity: 1.00; } }",
        "      .star-breath { animation: starBreath 5.6s ease-in-out infinite; }",
        "      .glow-0 { animation: pulseGlow 2.9s ease-in-out -0.3s infinite; }",
        "      .glow-1 { animation: pulseGlow 3.7s ease-in-out -1.6s infinite; }",
        "      .glow-2 { animation: pulseGlow 4.3s ease-in-out -2.8s infinite; }",
        "      .glow-3 { animation: pulseGlow 3.3s ease-in-out -0.9s infinite; }",
        "      .sp-1 { animation: pulseStar 3.4s ease-in-out -0.5s infinite; }",
        "      .sp-2 { animation: pulseStar 4.7s ease-in-out -1.9s infinite; }",
        "      .sp-3 { animation: pulseStar 3.9s ease-in-out -2.7s infinite; }",
        "      .ribbon-wrap { transform-box: view-box; }",
    ]
    for m in ribbon_meta:
        i = m["idx"]
        dx, dy, rot = float(m["dx"]), float(m["dy"]), float(m["rot"])
        css.append(
            f"      @keyframes ribbonSway{i} {{ "
            f"0%,100% {{ transform: translate({-dx:.1f}px, {-dy:.1f}px) rotate({-rot:.2f}deg); }} "
            f"50% {{ transform: translate({dx:.1f}px, {dy:.1f}px) rotate({rot:.2f}deg); }} }}"
        )
        css.append(
            f"      @keyframes ribbonFlowOut{i} {{ "
            f"from {{ stroke-dashoffset: {m['off_out_0']:.1f}; }} "
            f"to {{ stroke-dashoffset: {m['off_out_1']:.1f}; }} }}"
        )
        css.append(
            f"      @keyframes ribbonFlowIn{i} {{ "
            f"from {{ stroke-dashoffset: {m['off_in_0']:.1f}; }} "
            f"to {{ stroke-dashoffset: {m['off_in_1']:.1f}; }} }}"
        )
        css.append(
            f"      .ribbon-{i} {{ transform-origin: {m['cx']:.1f}px {m['cy']:.1f}px; "
            f"animation: ribbonSway{i} {m['sw_dur']:.1f}s ease-in-out {m['sw_del']:.1f}s infinite; }}"
        )
        css.append(
            f"      .flow-out-{i} {{ stroke-dasharray: {m['dash_out']:.1f} {m['gap_out']:.1f}; "
            f"animation: ribbonFlowOut{i} {m['fl_dur']:.1f}s linear {m['fl_del']:.1f}s infinite; }}"
        )
        css.append(
            f"      .flow-in-{i} {{ stroke-dasharray: {m['dash_in']:.1f} {m['gap_in']:.1f}; "
            f"animation: ribbonFlowIn{i} {m['fl_dur']:.1f}s linear {m['fl_del']:.1f}s infinite; }}"
        )
    css.append(
        "      @media (prefers-reduced-motion: reduce) { "
        ".star-breath, .glow-0, .glow-1, .glow-2, .glow-3, .sp-1, .sp-2, .sp-3, "
        ".ribbon-wrap, .flow-out-1, .flow-out-2, .flow-out-3, .flow-in-1, .flow-in-2, .flow-in-3 "
        "{ animation: none !important; } }"
    )

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" width="{vw}" height="{vh}" fill="none" role="img" aria-label="迷你手绘干刷圣诞树">',
        "  <style><![CDATA[",
        *css,
        "  ]]></style>",
        "  <defs>",
        '    <radialGradient id="starHalo" cx="50%" cy="50%" r="50%">',
        '      <stop offset="0%" stop-color="#ebd083" stop-opacity="0.26"/>',
        '      <stop offset="48%" stop-color="#ebd083" stop-opacity="0.09"/>',
        '      <stop offset="100%" stop-color="#ebd083" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <radialGradient id="dotHalo" cx="50%" cy="50%" r="50%">',
        '      <stop offset="0%" stop-color="#fff3cb" stop-opacity="0.92"/>',
        '      <stop offset="32%" stop-color="#ebd083" stop-opacity="0.34"/>',
        '      <stop offset="100%" stop-color="#ebd083" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <linearGradient id="goldFoil" x1="12%" y1="18%" x2="88%" y2="86%">',
        '      <stop offset="0%" stop-color="#c89f4a"/>',
        '      <stop offset="28%" stop-color="#faeab8"/>',
        '      <stop offset="56%" stop-color="#e1ba60"/>',
        '      <stop offset="82%" stop-color="#faecc0"/>',
        '      <stop offset="100%" stop-color="#c9a14c"/>',
        "    </linearGradient>",
        "  </defs>",
        f'  <circle class="star-breath" cx="{star_cx:.1f}" cy="{star_cy:.1f}" r="{150.0 * scale:.1f}" fill="url(#starHalo)"/>',
        '  <g fill="#f2efe7" stroke="none">',
    ]
    for op in sorted(white_grouped.keys()):
        paths = white_grouped[op]
        if paths:
            lines.append(f'    <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
    lines.append("  </g>")

    if star_acc_grouped:
        lines.append('  <g class="star-breath" fill="url(#goldFoil)" stroke="none">')
        for op in sorted(star_acc_grouped.keys()):
            paths = star_acc_grouped[op]
            if paths:
                lines.append(f'    <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
        lines.append("  </g>")

    for m in ribbon_meta:
        i = m["idx"]
        lines.append(f'  <g class="ribbon-wrap ribbon-{i}">')
        lines.append('    <g fill="url(#goldFoil)" stroke="none">')
        r_grouped = m["grouped"]
        assert isinstance(r_grouped, dict)
        for op in sorted(r_grouped.keys()):
            paths = r_grouped[op]
            if paths:
                lines.append(f'      <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
        lines.append("    </g>")
        lines.append(
            f'    <path class="flow-out-{i}" d="{m["c_d"]}" fill="none" stroke="#f5d989" '
            f'stroke-width="{m["outer_w"]:.1f}" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.38"/>'
        )
        lines.append(
            f'    <path class="flow-in-{i}" d="{m["c_d"]}" fill="none" stroke="#fff6d6" '
            f'stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.90"/>'
        )
        lines.append("  </g>")

    lines.append("  <g>")
    for g_idx, (x, y, cr, hr, alpha) in enumerate(dots):
        lines.append(f'    <g class="glow-{g_idx % 4}">')
        lines.append(f'      <circle cx="{x:.1f}" cy="{y:.1f}" r="{hr:.1f}" fill="url(#dotHalo)" opacity="{min(1.0, alpha * 3.0):.2f}"/>')
        lines.append(f'      <circle cx="{x:.1f}" cy="{y:.1f}" r="{cr:.1f}" fill="#fff3cb" opacity="0.98"/>')
        lines.append("    </g>")
    lines.append("  </g>")

    lines.append("  <g>")
    for s_idx, (sx, sy, sz, rot, alpha) in enumerate(sparkles):
        poly = gen._sparkle_polygon(sx, sy, sz, rot)
        d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in poly) + "Z"
        lines.append(f'    <g class="sp-{s_idx + 1}">')
        lines.append(f'      <circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sz * 1.9:.1f}" fill="url(#dotHalo)" opacity="0.40"/>')
        lines.append(f'      <path d="{d}" fill="#f8e6ad" opacity="{alpha:.2f}"/>')
        lines.append("    </g>")
    lines.append("  </g>")
    lines.append("</svg>")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_santa_hat_svg(out_path: Path, *, small: bool = False) -> None:
    """Design an obsidian-black + champagne-gold + warm-white Santa hat toolbar icon.

    Iconic silhouette: fuller slanted conical body + crisp right-folded tail + plush warm-white brim + pom-pom.
    `small=False` (48px/128px): includes fold shading, subtle dry-brush highlights, and sparkle.
    `small=True`  (16px/32px): optically bolder silhouette, stronger border, larger pom-pom & brim.
    """
    sp_poly = gen._sparkle_polygon(27.0, 30.0, 9.5, math.radians(6.0), pinch=0.20)
    sp_d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in sp_poly) + "Z"

    if small:
        # Optically simplified & bolded for razor clarity at 16x16 and 32x32
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128" fill="none">
  <defs>
    <linearGradient id="bgSm" x1="15%" y1="10%" x2="85%" y2="90%">
      <stop offset="0%" stop-color="#111217"/>
      <stop offset="65%" stop-color="#040406"/>
    </linearGradient>
    <linearGradient id="hatGoldSm" x1="14%" y1="10%" x2="86%" y2="88%">
      <stop offset="0%" stop-color="#fff0be"/>
      <stop offset="48%" stop-color="#e8c365"/>
      <stop offset="100%" stop-color="#bc9038"/>
    </linearGradient>
    <linearGradient id="brimWhiteSm" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fbf8f1"/>
      <stop offset="100%" stop-color="#dcd4c4"/>
    </linearGradient>
    <radialGradient id="pomSm" cx="35%" cy="32%" r="68%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="58%" stop-color="#f2ede2"/>
      <stop offset="100%" stop-color="#cfc6b4"/>
    </radialGradient>
  </defs>
  <rect x="4" y="4" width="120" height="120" rx="28" fill="url(#bgSm)" stroke="#e6c36e" stroke-opacity="0.64" stroke-width="4.2"/>
  <!-- Classic full conical Santa hat body + drooping folded tail (NO horseshoe notch!) -->
  <path d="M23 78 C27 52, 40 24, 57 20 C67 18, 78 26, 89 41 C95 49, 100 57, 102 64 L85 69 C83 62, 79 54, 73 48 C77 58, 81 69, 83 78 Z"
        fill="url(#hatGoldSm)" stroke="#040406" stroke-width="2" stroke-linejoin="round"/>
  <!-- Crisp dark fold crease defining cone vs bent tail -->
  <path d="M68 42 C72 48, 76 56, 79 65"
        stroke="#040406" stroke-width="3.4" stroke-linecap="round" stroke-opacity="0.62"/>
  <!-- Fluffy arched warm-white brim -->
  <path d="M16 86 C16 74, 26 70, 52 70 C77 70, 88 74, 88 86 C88 98, 78 102, 52 102 C26 102, 16 98, 16 86 Z"
        fill="url(#brimWhiteSm)" stroke="#040406" stroke-width="5.2" stroke-linejoin="round"/>
  <!-- Optically enlarged warm-white pom-pom -->
  <circle cx="99" cy="70" r="16.5" fill="url(#pomSm)" stroke="#040406" stroke-width="5.6"/>
</svg>
"""
    else:
        # Detailed printmaking foil-gold edition for 48x48 and 128x128
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128" fill="none">
  <defs>
    <radialGradient id="bgGlow" cx="42%" cy="32%" r="68%">
      <stop offset="0%" stop-color="#15161c"/>
      <stop offset="56%" stop-color="#07070a"/>
      <stop offset="100%" stop-color="#040406"/>
    </radialGradient>
    <radialGradient id="hatAura" cx="56%" cy="48%" r="48%">
      <stop offset="0%" stop-color="#e6c36e" stop-opacity="0.16"/>
      <stop offset="60%" stop-color="#e6c36e" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="#e6c36e" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="hatCone" x1="16%" y1="12%" x2="80%" y2="88%">
      <stop offset="0%" stop-color="#faecc0"/>
      <stop offset="34%" stop-color="#e6c36e"/>
      <stop offset="72%" stop-color="#c99b40"/>
      <stop offset="100%" stop-color="#9e7428"/>
    </linearGradient>
    <linearGradient id="hatTail" x1="18%" y1="10%" x2="90%" y2="92%">
      <stop offset="0%" stop-color="#f5e1a4"/>
      <stop offset="48%" stop-color="#d2a54a"/>
      <stop offset="100%" stop-color="#8f6720"/>
    </linearGradient>
    <linearGradient id="brimWhite" x1="15%" y1="0%" x2="85%" y2="100%">
      <stop offset="0%" stop-color="#faf7f0"/>
      <stop offset="58%" stop-color="#ebe5d9"/>
      <stop offset="100%" stop-color="#cfc7b7"/>
    </linearGradient>
    <radialGradient id="pomGrad" cx="35%" cy="30%" r="68%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="52%" stop-color="#f2ede2"/>
      <stop offset="100%" stop-color="#c9c0ae"/>
    </radialGradient>
    <linearGradient id="rimGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#faeab8" stop-opacity="0.62"/>
      <stop offset="50%" stop-color="#e6c36e" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#c89f4a" stop-opacity="0.48"/>
    </linearGradient>
  </defs>
  <!-- Obsidian rounded squircle base -->
  <rect x="2.5" y="2.5" width="123" height="123" rx="28" fill="url(#bgGlow)" stroke="url(#rimGrad)" stroke-width="2.2"/>
  <circle cx="64" cy="60" r="54" fill="url(#hatAura)"/>

  <!-- Subtle printmaking sparkle & micro gold specks -->
  <path d="{sp_d}" fill="#f8e6ad" opacity="0.92"/>
  <circle cx="42" cy="19" r="1.8" fill="#e6c36e" opacity="0.72"/>
  <circle cx="107" cy="31" r="1.7" fill="#faeab8" opacity="0.68"/>
  <circle cx="108" cy="96" r="1.5" fill="#c89f4a" opacity="0.56"/>

  <!-- Back drooping folded tail (tucks smoothly behind main cone ridge) -->
  <path d="M55 21 C67 17, 79 25, 90 40 C96 49, 100 57, 103 65 L86 70 C83 60, 77 50, 68 42 C63 36, 58 29, 55 21 Z"
        fill="url(#hatTail)"/>
  <!-- Main full conical front body (no deep hollow notch!) -->
  <path d="M24 80 C28 53, 41 25, 57 21 C63 19, 69 25, 74 39 C78 51, 82 65, 84 80 Z"
        fill="url(#hatCone)"/>
  <!-- Sculptural fold shadow where tail bends behind the cone -->
  <path d="M68 33 C73 43, 78 56, 82 70 L88 68 C83 55, 77 44, 69 36 Z"
        fill="#5a3f12" opacity="0.46"/>
  <!-- Soft fabric tuck shadow right above the plush brim -->
  <path d="M26 73 C42 68, 65 68, 82 73 L84 80 L24 80 Z" fill="#5e4314" opacity="0.34"/>

  <!-- Delicate dry-brush sheen strokes echoing the README tree aesthetic -->
  <path d="M35 67 C39 50, 46 34, 56 27"
        stroke="#fff6d6" stroke-width="2.2" stroke-linecap="round" stroke-opacity="0.60"/>
  <path d="M43 65 C46 53, 51 42, 57 36"
        stroke="#fff6d6" stroke-width="1.25" stroke-linecap="round" stroke-opacity="0.40"/>
  <path d="M68 26 C77 29, 85 38, 92 52"
        stroke="#fff6d6" stroke-width="1.3" stroke-linecap="round" stroke-opacity="0.46"/>
  <!-- Soft crease highlight along the folded cone edge -->
  <path d="M62 28 C67 36, 72 48, 76 62"
        stroke="#4f370f" stroke-width="1.4" stroke-linecap="round" stroke-opacity="0.36"/>

  <!-- Plush scalloped warm-white brim -->
  <path d="M18 87 C18 79, 23 74, 30 74 C36 72, 44 71, 53 71 C63 71, 72 72, 78 74 C84 74, 89 79, 89 87 C89 94, 84 99, 76 99 C69 101, 61 101, 53 101 C44 101, 36 101, 29 99 C22 99, 18 94, 18 87 Z"
        fill="url(#brimWhite)" stroke="#040406" stroke-width="3.2" stroke-linejoin="round"/>
  <path d="M24 94 C34 98, 72 98, 82 94"
        stroke="#b5ab98" stroke-width="1.8" stroke-linecap="round" stroke-opacity="0.55"/>

  <!-- Warm-white drooping pom-pom separated cleanly by dark obsidian rim -->
  <circle cx="99" cy="70" r="14.5" fill="url(#pomGrad)" stroke="#040406" stroke-width="4.4"/>
  <path d="M92 63 C94 60, 98 59, 102 60"
        stroke="#ffffff" stroke-width="1.9" stroke-linecap="round" stroke-opacity="0.72"/>
</svg>
"""

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")


def main() -> None:
    fir_path = EXT_DIR / "fir.svg"
    hat_hi_path = DIST_DIR / "icon-hat-hi.svg"
    hat_sm_path = DIST_DIR / "icon-hat-sm.svg"

    build_mini_fir_svg(fir_path)
    build_santa_hat_svg(hat_hi_path, small=False)
    build_santa_hat_svg(hat_sm_path, small=True)

    for p in (fir_path, hat_hi_path, hat_sm_path):
        print(f"[ext-assets] -> {p.relative_to(REPO_ROOT)}: {p.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
