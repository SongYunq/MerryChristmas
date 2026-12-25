#!/usr/bin/env python3
"""Procedural dry-brush / charcoal Christmas tree & handwriting generator.

Generates transparent-background static assets for GitHub README:
  - dist/tree-light.webp  (ink #141416 for light backgrounds)
  - dist/tree-dark.webp   (chalk #f2efe7 for dark backgrounds)
  - dist/tree-light.svg   (pure vector dry-brush, ink #141416)
  - dist/tree-dark.svg    (pure vector dry-brush, chalk #f2efe7)

Uses only Python stdlib, NumPy, and Pillow (no extra installs).
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image

# Virtual canvas dimensions (balanced vertical ratio 1000:1360 with Chinese subtitle)
CANVAS_W = 1000
CANVAS_H = 1360
SUPERSAMPLE = 2

SUBTITLE_TEXT = "不用劳烦你做形策了!!"
HANZIPEN_FONT_PATH = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/a3c69464b629577766c23bcdb12ffbfe3759b923.asset/AssetData/Hanzipen.ttc"

COLOR_LIGHT_RGB = (20, 20, 22)     # #141416 rich charcoal ink
COLOR_DARK_RGB = (242, 239, 231)   # #f2efe7 warm chalk white
COLOR_LIGHT_HEX = "#141416"
COLOR_DARK_HEX = "#f2efe7"

# Obsidian deep black card & champagne-foil gold palette
CARD_BG_RGB = (4, 4, 6)            # #040406 deep obsidian black
CARD_BG_HEX = "#040406"
CARD_GLOW_RGB = (11, 12, 16)       # #0b0c10 ultra-subtle center lift
CARD_RADIUS = 28

GOLD_DARK_RGB = (200, 159, 74)     # #c89f4a antique gold shadow
GOLD_MID_RGB = (230, 195, 110)     # #e6c36e champagne gold midtone
GOLD_LIGHT_RGB = (248, 230, 173)   # #f8e6ad pale champagne highlight
GOLD_HALO_RGB = (235, 208, 131)    # #ebd083 warm subtle glow
GOLD_HALO_HEX = "#ebd083"


@dataclass
class StrokeSpec:
    kind: str  # 'star', 'tree_tip', 'tree_main', 'tree_wisp', 'tree_accent', 'tree_flick', 'trunk', 'letter'
    points: np.ndarray  # (N, 2) resampled along arc length
    tangents: np.ndarray  # (N, 2)
    normals: np.ndarray  # (N, 2)
    arc: np.ndarray  # (N,) cumulative arc length
    total_len: float
    base_width: float
    width_profile: np.ndarray  # (N,) per-sample target stroke width
    pressure_profile: np.ndarray  # (N,) 0..1 ink intensity factor
    dryness: float  # 0..1 higher = more feibai breakup
    seed: int


def catmull_rom_chain(
    ctrl: Sequence[tuple[float, float]],
    samples_per_seg: int = 24,
    alpha: float = 0.5,
) -> np.ndarray:
    """Evaluate a centripetal Catmull-Rom spline through control points."""
    pts = np.asarray(ctrl, dtype=np.float64)
    if len(pts) < 2:
        return pts
    if len(pts) == 2:
        t = np.linspace(0.0, 1.0, samples_per_seg + 1)[:, None]
        return pts[0] * (1.0 - t) + pts[1] * t

    p0 = 2.0 * pts[0] - pts[1]
    pn = 2.0 * pts[-1] - pts[-2]
    ext = np.vstack([p0, pts, pn])

    out: list[np.ndarray] = []
    for i in range(1, len(ext) - 2):
        a, b, c, d = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]

        def tj(ti: float, pi: np.ndarray, pj: np.ndarray) -> float:
            dist = float(np.linalg.norm(pj - pi))
            return ti + max(dist, 1e-4) ** alpha

        t0 = 0.0
        t1 = tj(t0, a, b)
        t2 = tj(t1, b, c)
        t3 = tj(t2, c, d)

        ts = np.linspace(t1, t2, samples_per_seg, endpoint=(i == len(ext) - 3))
        for t in ts:
            a1 = (t1 - t) / (t1 - t0) * a + (t - t0) / (t1 - t0) * b
            a2 = (t2 - t) / (t2 - t1) * b + (t - t1) / (t2 - t1) * c
            a3 = (t3 - t) / (t3 - t2) * c + (t - t2) / (t3 - t2) * d
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            p = (t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2
            out.append(p)
    return np.asarray(out, dtype=np.float64)


def resample_polyline(pts: np.ndarray, step: float = 1.4) -> tuple[np.ndarray, np.ndarray]:
    """Resample polyline to uniform arc-length spacing."""
    if len(pts) < 2:
        return pts.copy(), np.zeros(len(pts), dtype=np.float64)
    seg = np.diff(pts, axis=0)
    lens = np.hypot(seg[:, 0], seg[:, 1])
    keep = np.concatenate([[True], lens > 1e-5])
    pts = pts[keep]
    seg = np.diff(pts, axis=0)
    lens = np.hypot(seg[:, 0], seg[:, 1])
    cum = np.concatenate([[0.0], np.cumsum(lens)])
    total = float(cum[-1])
    if total < 1e-4:
        return pts[:1].copy(), np.zeros(1, dtype=np.float64)
    n = max(4, int(round(total / step)) + 1)
    s = np.linspace(0.0, total, n)
    xs = np.interp(s, cum, pts[:, 0])
    ys = np.interp(s, cum, pts[:, 1])
    return np.column_stack([xs, ys]), s


def compute_frames(pts: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return unit tangents, unit normals, and unsigned curvature estimate."""
    n = len(pts)
    if n < 2:
        t = np.tile(np.array([1.0, 0.0]), (n, 1))
        nr = np.tile(np.array([0.0, 1.0]), (n, 1))
        return t, nr, np.zeros(n)

    diff = np.empty_like(pts)
    diff[1:-1] = pts[2:] - pts[:-2]
    diff[0] = pts[1] - pts[0]
    diff[-1] = pts[-1] - pts[-2]
    norms = np.hypot(diff[:, 0], diff[:, 1])
    norms = np.where(norms < 1e-6, 1.0, norms)
    tang = diff / norms[:, None]
    norm = np.column_stack([-tang[:, 1], tang[:, 0]])

    kappa = np.zeros(n, dtype=np.float64)
    if n >= 3:
        d1 = tang[2:] - tang[:-2]
        kappa[1:-1] = np.hypot(d1[:, 0], d1[:, 1]) * 0.5
        kappa[0] = kappa[1]
        kappa[-1] = kappa[-2]
    return tang, norm, kappa


def smooth_noise_1d(
    arc: np.ndarray,
    wavelength: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Smooth cosine-interpolated 1D noise roughly in [-1, 1]."""
    total = float(arc[-1]) if len(arc) else 0.0
    if total <= 1e-4:
        return np.zeros_like(arc)
    n_knots = max(4, int(math.ceil(total / max(wavelength, 2.0))) + 3)
    knot_x = np.linspace(0.0, total, n_knots)
    knot_y = rng.uniform(-1.0, 1.0, size=n_knots)
    idx = np.searchsorted(knot_x, arc, side="right") - 1
    idx = np.clip(idx, 0, n_knots - 2)
    u = (arc - knot_x[idx]) / np.maximum(knot_x[idx + 1] - knot_x[idx], 1e-6)
    blend = 0.5 - 0.5 * np.cos(np.pi * np.clip(u, 0.0, 1.0))
    return knot_y[idx] * (1.0 - blend) + knot_y[idx + 1] * blend


def fbm_1d(
    arc: np.ndarray,
    base_wave: float,
    rng: np.random.Generator,
    octaves: tuple[tuple[float, float], ...] = ((1.0, 0.52), (0.40, 0.31), (0.15, 0.17)),
) -> np.ndarray:
    out = np.zeros_like(arc)
    for scale, weight in octaves:
        out += weight * smooth_noise_1d(arc, base_wave * scale, rng)
    return out


def make_stroke(
    raw_ctrl: Sequence[tuple[float, float]],
    kind: str,
    base_width: float,
    dryness: float,
    rng: np.random.Generator,
    step: float = 1.4,
    taper_start: float = 0.08,
    taper_end: float = 0.10,
    is_spline: bool = True,
    jitter_amp: float = 0.9,
) -> StrokeSpec:
    if is_spline:
        dense = catmull_rom_chain(raw_ctrl, samples_per_seg=22, alpha=0.5)
    else:
        dense = np.asarray(raw_ctrl, dtype=np.float64)

    pts, arc = resample_polyline(dense, step=step)
    total = float(arc[-1]) if len(arc) else 1.0
    tang, norm, kappa = compute_frames(pts)

    if jitter_amp > 0.0 and len(pts) > 4:
        wobble = fbm_1d(arc, max(24.0, total * 0.14), rng) * jitter_amp
        u = arc / max(total, 1e-4)
        env = np.clip(np.minimum(u / 0.06, (1.0 - u) / 0.06), 0.18, 1.0)
        pts = pts + norm * (wobble * env)[:, None]
        pts, arc = resample_polyline(pts, step=step)
        total = float(arc[-1]) if len(arc) else 1.0
        tang, norm, kappa = compute_frames(pts)

    u = arc / max(total, 1e-4)

    def ramp(x: np.ndarray, edge: float, p: float = 0.72) -> np.ndarray:
        if edge <= 1e-5:
            return np.ones_like(x)
        return np.clip(x / edge, 0.0, 1.0) ** p

    end_env = ramp(u, taper_start, 0.65) * ramp(1.0 - u, taper_end, 0.80)
    end_env = np.maximum(end_env, 0.06)

    if kind in ("tree_main", "tree_wisp", "tree_accent", "tree_tip"):
        curv_smooth = np.convolve(kappa, np.ones(9) / 9.0, mode="same")
        curv_factor = np.clip(1.0 - curv_smooth * 7.8, 0.30, 1.0)
        horiz = np.abs(tang[:, 0])
        dir_factor = 0.54 + 0.50 * horiz
        breath = 1.0 + 0.25 * fbm_1d(arc, max(58.0, total * 0.12), rng)
        width_prof = base_width * end_env * curv_factor * dir_factor * breath
        pressure_prof = np.clip(
            (0.76 + 0.26 * horiz) * (0.52 + 0.48 * end_env) * np.clip(curv_factor + 0.28, 0.58, 1.0),
            0.25,
            1.0,
        )
    elif kind == "tree_flick":
        # Outward tapering dry pine-twig exit flick: firm root -> sharp flying tip
        flick_env = (1.0 - u) ** 0.82 * np.clip(u / 0.12, 0.25, 1.0)
        breath = 1.0 + 0.18 * fbm_1d(arc, max(20.0, total * 0.35), rng)
        width_prof = base_width * flick_env * breath
        pressure_prof = np.clip(0.92 * ((1.0 - u) ** 0.55) + 0.12, 0.20, 1.0)
    elif kind == "letter":
        vert = np.abs(tang[:, 1])
        down_bonus = np.where(tang[:, 1] > 0, 0.16, -0.05)
        dir_factor = np.clip(0.76 + 0.28 * vert + down_bonus, 0.64, 1.20)
        breath = 1.0 + 0.12 * fbm_1d(arc, max(24.0, total * 0.25), rng)
        width_prof = base_width * (0.36 + 0.64 * end_env) * dir_factor * breath
        pressure_prof = np.clip((0.84 + 0.18 * vert) * (0.62 + 0.38 * end_env), 0.42, 1.0)
    elif kind == "star":
        breath = 1.0 + 0.16 * fbm_1d(arc, max(30.0, total * 0.28), rng)
        width_prof = base_width * (0.38 + 0.62 * end_env) * breath
        pressure_prof = np.clip(0.76 + 0.24 * end_env, 0.45, 1.0)
    elif kind == "trunk":
        breath = 1.0 + 0.20 * fbm_1d(arc, max(16.0, total * 0.4), rng)
        # Lush dark anchor under the skirt, frayed dry tips at the bottom
        top_bias = 1.18 - 0.50 * u
        width_prof = base_width * (0.42 + 0.58 * end_env) * top_bias * breath
        pressure_prof = np.clip((1.0 - 0.42 * u) * (0.72 + 0.28 * end_env), 0.32, 1.0)
    elif kind == "gold_filament":
        # Graceful printmaking foil-gold ribbon: airy curves, crisp flying dry tapers
        curv_smooth = np.convolve(kappa, np.ones(9) / 9.0, mode="same")
        curv_factor = np.clip(1.0 - curv_smooth * 7.2, 0.38, 1.0)
        breath = 1.0 + 0.22 * fbm_1d(arc, max(54.0, total * 0.16), rng)
        width_prof = base_width * end_env * curv_factor * breath
        pressure_prof = np.clip((0.78 + 0.22 * end_env) * np.clip(curv_factor + 0.30, 0.62, 1.0), 0.28, 1.0)
    elif kind == "gold_star_accent":
        breath = 1.0 + 0.15 * fbm_1d(arc, max(24.0, total * 0.35), rng)
        width_prof = base_width * (0.32 + 0.68 * end_env) * breath
        pressure_prof = np.clip(0.72 + 0.28 * end_env, 0.40, 1.0)
    else:
        width_prof = base_width * end_env
        pressure_prof = end_env

    width_prof = np.clip(width_prof, 0.85, base_width * 1.48)

    return StrokeSpec(
        kind=kind,
        points=pts,
        tangents=tang,
        normals=norm,
        arc=arc,
        total_len=total,
        base_width=base_width,
        width_profile=width_prof,
        pressure_profile=pressure_prof,
        dryness=dryness,
        seed=int(rng.integers(0, 2**31 - 1)),
    )


# ---------------------------------------------------------------------------
# Artwork Composition: Star, Tree Body, Short Trunk, Handwritten Lettering
# ---------------------------------------------------------------------------

def build_star(rng: np.random.Generator) -> tuple[list[StrokeSpec], list[tuple[float, float]]]:
    """Slender, slightly tilted, hand-drawn hollow five-pointed star straddling apex."""
    cx, cy = 500.0, 174.0
    r_outer = 96.5  # ~7% larger for stronger crown presence
    r_inner = 38.5  # slender elegant ratio ~0.399
    tilt = math.radians(-1.6)

    outer_pts: list[tuple[float, float]] = []
    inner_pts: list[tuple[float, float]] = []
    for k in range(5):
        ao = -math.pi / 2.0 + tilt + k * (2.0 * math.pi / 5.0)
        ai = ao + math.pi / 5.0
        ro = r_outer * rng.uniform(0.96, 1.04)
        if k == 0:
            ro *= 1.07  # tall expressive apex
        if k == 2:
            ro *= 1.02
        ri = r_inner * rng.uniform(0.94, 1.06)
        ox = cx + ro * math.cos(ao) + rng.uniform(-2.6, 2.6)
        oy = cy + ro * math.sin(ao) + rng.uniform(-2.2, 2.2)
        ix = cx + ri * math.cos(ai) + rng.uniform(-2.2, 2.2)
        iy = cy + ri * math.sin(ai) + rng.uniform(-1.8, 1.8)
        outer_pts.append((ox, oy))
        inner_pts.append((ix, iy))

    ring: list[tuple[float, float]] = []
    for k in range(5):
        ring.append(outer_pts[k])
        ring.append(inner_pts[k])

    strokes: list[StrokeSpec] = []

    def nudge_ext(p1: tuple[float, float], p2: tuple[float, float], d: float) -> tuple[float, float]:
        vx, vy = p1[0] - p2[0], p1[1] - p2[1]
        ln = math.hypot(vx, vy) or 1.0
        return (p1[0] + vx / ln * d, p1[1] + vy / ln * d)

    for k in range(5):
        p_a = ring[(2 * k) % 10]
        p_mid = ring[(2 * k + 1) % 10]
        p_b = ring[(2 * k + 2) % 10]

        a_ext = nudge_ext(p_a, p_mid, rng.uniform(1.8, 4.8))
        b_ext = nudge_ext(p_b, p_mid, rng.uniform(1.8, 4.8))
        m1 = (
            (a_ext[0] + p_mid[0]) * 0.5 + rng.uniform(-1.4, 1.4),
            (a_ext[1] + p_mid[1]) * 0.5 + rng.uniform(-1.4, 1.4),
        )
        m2 = (
            (p_mid[0] + b_ext[0]) * 0.5 + rng.uniform(-1.4, 1.4),
            (p_mid[1] + b_ext[1]) * 0.5 + rng.uniform(-1.4, 1.4),
        )
        strokes.append(
            make_stroke(
                [a_ext, m1, p_mid],
                kind="star",
                base_width=rng.uniform(7.2, 9.2),
                dryness=rng.uniform(0.30, 0.42),
                rng=rng,
                taper_start=0.14,
                taper_end=0.14,
                jitter_amp=0.6,
            )
        )
        strokes.append(
            make_stroke(
                [p_mid, m2, b_ext],
                kind="star",
                base_width=rng.uniform(7.0, 9.0),
                dryness=rng.uniform(0.32, 0.44),
                rng=rng,
                taper_start=0.12,
                taper_end=0.16,
                jitter_amp=0.6,
            )
        )

    # Light doubled charcoal ghost pass
    dx, dy = rng.uniform(2.0, 3.2), rng.uniform(-1.4, 2.0)
    for k in range(5):
        p_a = ring[(2 * k) % 10]
        p_mid = ring[(2 * k + 1) % 10]
        p_b = ring[(2 * k + 2) % 10]
        pts = [
            (p_a[0] + dx + rng.uniform(-1.8, 1.8), p_a[1] + dy + rng.uniform(-1.8, 1.8)),
            (p_mid[0] + dx * 0.6 + rng.uniform(-1.4, 1.4), p_mid[1] + dy * 0.6 + rng.uniform(-1.4, 1.4)),
            (p_b[0] - dx * 0.4 + rng.uniform(-1.8, 1.8), p_b[1] - dy * 0.4 + rng.uniform(-1.8, 1.8)),
        ]
        strokes.append(
            make_stroke(
                pts,
                kind="star",
                base_width=rng.uniform(3.4, 4.6),
                dryness=rng.uniform(0.56, 0.70),
                rng=rng,
                taper_start=0.18,
                taper_end=0.18,
                jitter_amp=0.8,
            )
        )
    return strokes, ring


def build_tree_body(rng: np.random.Generator) -> list[StrokeSpec]:
    """Expressive, airy, layered back-and-forth charcoal dry-brush tree.

    Refined composition:
    - Seamless dense apex emerging straight from inside the star's lower valley
    - Slimmer, sharper dry-brush ribbons with diagonal criss-cross tension
    - Distinct open negative space (~45-50%) between layers
    - Outward tapering dry pine-twig flicks breaking up smooth coiled loops
    - Bottom-left playful flick hook + bottom-right sweeping dry exit tail
    """
    strokes: list[StrokeSpec] = []

    def j(x: float, y: float, sx: float = 6.5, sy: float = 4.2) -> tuple[float, float]:
        return (x + rng.uniform(-sx, sx), y + rng.uniform(-sy, sy))

    # 1. Seamless tight apex nestling straight into the star's bottom V-notch (y ≈ 216..328)
    apex_paths = [
        [j(502, 214, 2, 2), j(492, 240, 3, 2), j(474, 270, 4, 3), j(448, 304, 5, 3), j(418, 330, 5, 3)],
        [j(498, 216, 2, 2), j(510, 242, 3, 2), j(526, 272, 4, 3), j(554, 302, 5, 3), j(582, 330, 5, 3)],
        [j(514, 224, 3, 2), j(490, 250, 3, 2), j(464, 278, 4, 3), j(518, 266, 4, 3), j(548, 286, 4, 3)],
        [j(482, 248, 3, 2), j(518, 252, 3, 2), j(470, 294, 4, 3), j(540, 292, 4, 3)],
        [j(458, 298, 4, 3), j(504, 286, 4, 3), j(562, 312, 5, 3)],
    ]
    for p in apex_paths:
        strokes.append(
            make_stroke(
                p,
                kind="tree_tip",
                base_width=rng.uniform(10.5, 14.2),
                dryness=rng.uniform(0.32, 0.44),
                rng=rng,
                taper_start=0.14,
                taper_end=0.16,
                jitter_amp=0.75,
            )
        )

    # 2. Primary expressive sweeping ribbons (slimmer 13.5..18.5px, lively cross angles)
    # Ribbon A: upper crown flowing directly out of apex (y ≈ 286..450)
    ribbon_a = [
        j(550, 286, 5, 3),
        j(488, 308, 6, 4),
        j(416, 344, 7, 4),
        j(382, 372, 7, 4),
        j(438, 354, 7, 4),
        j(518, 338, 7, 4),
        j(592, 368, 8, 4),
        j(626, 404, 7, 4),
        j(576, 412, 7, 4),
        j(492, 396, 8, 5),
        j(404, 418, 8, 5),
        j(358, 450, 7, 4),
        j(406, 458, 7, 4),
    ]
    strokes.append(
        make_stroke(
            ribbon_a,
            kind="tree_main",
            base_width=rng.uniform(14.0, 16.8),
            dryness=rng.uniform(0.34, 0.44),
            rng=rng,
            taper_start=0.06,
            taper_end=0.08,
            jitter_amp=1.05,
        )
    )

    # Ribbon B: upper-middle crisp diagonal zig-arch (y ≈ 316..584)
    ribbon_b = [
        j(442, 316, 5, 3),
        j(520, 322, 6, 4),
        j(600, 358, 8, 4),
        j(646, 402, 7, 4),
        j(590, 424, 7, 4),
        j(488, 440, 8, 4),
        j(388, 474, 8, 5),
        j(330, 512, 8, 5),
        j(372, 520, 7, 4),
        j(462, 486, 8, 4),
        j(560, 462, 8, 4),
        j(674, 484, 8, 5),
        j(706, 512, 8, 4),
        j(656, 534, 7, 4),
        j(540, 528, 8, 5),
        j(432, 554, 8, 5),
        j(336, 592, 8, 5),
    ]
    strokes.append(
        make_stroke(
            ribbon_b,
            kind="tree_main",
            base_width=rng.uniform(15.2, 18.2),
            dryness=rng.uniform(0.36, 0.46),
            rng=rng,
            taper_start=0.06,
            taper_end=0.07,
            jitter_amp=1.15,
        )
    )

    # Ribbon C: mid-body wide criss-cross sweeps (y ≈ 508..748)
    ribbon_c = [
        j(634, 512, 8, 4),
        j(524, 496, 8, 4),
        j(402, 536, 8, 5),
        j(312, 590, 8, 5),
        j(296, 618, 7, 4),
        j(358, 610, 7, 4),
        j(474, 568, 8, 4),
        j(596, 546, 8, 4),
        j(708, 588, 9, 5),
        j(752, 624, 8, 4),
        j(714, 642, 7, 4),
        j(594, 616, 8, 4),
        j(464, 632, 8, 4),
        j(336, 678, 8, 5),
        j(264, 714, 8, 5),
        j(312, 728, 7, 4),
        j(440, 680, 8, 4),
        j(586, 648, 8, 4),
        j(704, 668, 8, 4),
    ]
    strokes.append(
        make_stroke(
            ribbon_c,
            kind="tree_main",
            base_width=rng.uniform(15.8, 18.8),
            dryness=rng.uniform(0.37, 0.47),
            rng=rng,
            taper_start=0.05,
            taper_end=0.07,
            jitter_amp=1.2,
        )
    )

    # Ribbon D: lush wide skirt + bottom-left playful flick hook (y ≈ 662..876)
    ribbon_d = [
        j(756, 668, 8, 4),
        j(672, 662, 8, 4),
        j(524, 690, 8, 4),
        j(382, 734, 8, 5),
        j(248, 778, 8, 5),
        j(206, 800, 7, 4),
        j(254, 808, 7, 4),
        j(390, 768, 8, 4),
        j(552, 738, 8, 4),
        j(690, 752, 8, 4),
        j(784, 796, 8, 4),
        j(800, 826, 7, 4),
        j(738, 838, 7, 4),
        j(588, 810, 8, 4),
        j(420, 820, 8, 4),
        j(276, 848, 8, 4),
        j(194, 868, 7, 4),
        j(174, 860, 4, 3),   # playful bottom-left upward flick hook
        j(166, 836, 4, 3),
    ]
    strokes.append(
        make_stroke(
            ribbon_d,
            kind="tree_main",
            base_width=rng.uniform(15.5, 18.6),
            dryness=rng.uniform(0.38, 0.48),
            rng=rng,
            taper_start=0.05,
            taper_end=0.11,
            jitter_amp=1.18,
        )
    )

    # Ribbon E: grounding bottom sweeps finishing in sweeping right tapering tail
    ribbon_e = [
        j(206, 866, 6, 4),
        j(316, 842, 8, 4),
        j(468, 826, 8, 4),
        j(622, 832, 8, 4),
        j(738, 854, 7, 4),
        j(752, 872, 6, 4),
        j(668, 882, 8, 4),
        j(518, 864, 8, 4),
        j(354, 874, 8, 4),
        j(244, 896, 8, 4),
        j(294, 904, 7, 4),
        j(446, 886, 8, 4),
        j(600, 880, 8, 4),
        j(728, 896, 8, 4),
        j(800, 918, 7, 4),
        j(840, 932, 6, 4),   # crisp sweeping bottom-right tail
    ]
    strokes.append(
        make_stroke(
            ribbon_e,
            kind="tree_main",
            base_width=rng.uniform(14.2, 17.2),
            dryness=rng.uniform(0.40, 0.50),
            rng=rng,
            taper_start=0.06,
            taper_end=0.16,
            jitter_amp=1.1,
        )
    )

    # 3. Bold angled diagonal criss-cross accent sweeps (creates energetic hand-sketched grid)
    extra_bold = [
        # Upper-right to mid-left diagonal slash
        [j(656, 434, 7, 4), j(548, 412, 8, 4), j(434, 428, 8, 4), j(344, 474, 8, 4)],
        # Upper-left to mid-right sweeping cross
        [j(346, 540, 7, 4), j(456, 504, 8, 4), j(584, 518, 8, 4), j(708, 566, 7, 4)],
        # Strong lower-mid arch across waist
        [j(288, 646, 8, 4), j(424, 594, 8, 4), j(576, 586, 8, 4), j(730, 640, 8, 4)],
        # Diagonal center crossing rhythm (right -> left)
        [j(668, 550, 7, 4), j(542, 542, 8, 4), j(416, 582, 8, 4), j(308, 638, 7, 4)],
        # Lower-mid punchy cross (left -> right)
        [j(264, 750, 7, 4), j(398, 714, 8, 4), j(560, 710, 8, 4), j(698, 732, 7, 4)],
        # Crisp diagonal lower skirt slash (right -> left)
        [j(760, 774, 7, 4), j(610, 750, 8, 4), j(448, 768, 8, 4), j(282, 816, 7, 4)],
        # Grounding base anchor slash
        [j(228, 818, 7, 4), j(390, 788, 8, 4), j(564, 786, 8, 4), j(732, 818, 7, 4)],
        # Bottom left-to-right brisk sweep tying into trunk
        [j(268, 888, 6, 3), j(406, 862, 7, 3), j(558, 864, 7, 3), j(710, 886, 6, 3)],
    ]
    for p in extra_bold:
        strokes.append(
            make_stroke(
                p,
                kind="tree_accent",
                base_width=rng.uniform(11.2, 15.2),
                dryness=rng.uniform(0.40, 0.52),
                rng=rng,
                taper_start=0.09,
                taper_end=0.12,
                jitter_amp=1.08,
            )
        )

    # 4. Outward tapering dry pine-twig flicks (breaks up coiled-spring loops!)
    flicks = [
        # Left upper-mid sharp outward twig flick
        [j(438, 360, 4, 3), j(388, 378, 5, 3), j(338, 398, 5, 3)],
        # Right upper sharp outward twig flick
        [j(574, 376, 4, 3), j(628, 396, 5, 3), j(680, 420, 5, 3)],
        # Left mid brisk flick
        [j(396, 488, 4, 3), j(334, 514, 5, 3), j(276, 542, 5, 3)],
        # Right mid brisk flick
        [j(646, 518, 4, 3), j(716, 548, 5, 3), j(768, 578, 5, 3)],
        # Left lower sweeping dry tip
        [j(328, 666, 4, 3), j(256, 694, 5, 3), j(198, 720, 5, 3)],
        # Right lower sweeping dry tip
        [j(698, 704, 4, 3), j(768, 738, 5, 3), j(828, 774, 5, 3)],
    ]
    for p in flicks:
        strokes.append(
            make_stroke(
                p,
                kind="tree_flick",
                base_width=rng.uniform(9.5, 13.0),
                dryness=rng.uniform(0.44, 0.56),
                rng=rng,
                taper_start=0.04,
                taper_end=0.0,
                jitter_amp=0.95,
            )
        )

    # 5. Delicate secondary wispy dry-brush loops peeking slightly outside the cone
    wisps = [
        [j(468, 326, 6, 3), j(382, 368, 7, 4), j(340, 418, 7, 4), j(394, 412, 6, 3), j(508, 368, 7, 4)],
        [j(536, 356, 6, 3), j(634, 404, 7, 4), j(674, 444, 7, 4), j(614, 460, 6, 3), j(496, 428, 7, 4)],
        [j(388, 550, 6, 4), j(286, 604, 7, 4), j(258, 650, 7, 4), j(328, 654, 6, 3), j(466, 610, 7, 4)],
        [j(610, 660, 7, 4), j(762, 710, 7, 4), j(816, 758, 7, 4), j(760, 788, 6, 4), j(622, 766, 7, 4)],
        [j(640, 854, 7, 3), j(776, 872, 7, 4), j(844, 906, 7, 3), j(810, 938, 6, 3), j(728, 928, 6, 3)],
        [j(404, 862, 7, 3), j(262, 886, 7, 4), j(218, 914, 6, 3), j(308, 920, 6, 3), j(454, 900, 6, 3)],
        [j(244, 748, 6, 4), j(380, 698, 7, 4), j(538, 656, 7, 4), j(686, 628, 7, 4)],
        [j(438, 446, 6, 3), j(334, 506, 7, 4), j(306, 554, 6, 3), j(372, 560, 6, 3)],
        [j(674, 550, 6, 3), j(762, 604, 7, 4), j(780, 644, 6, 3), j(712, 648, 6, 3)],
    ]
    for p in wisps:
        strokes.append(
            make_stroke(
                p,
                kind="tree_wisp",
                base_width=rng.uniform(5.6, 8.8),
                dryness=rng.uniform(0.54, 0.68),
                rng=rng,
                taper_start=0.14,
                taper_end=0.18,
                jitter_amp=1.35,
            )
        )

    return strokes


def build_trunk(rng: np.random.Generator) -> list[StrokeSpec]:
    """Compact, understated, dark-rooted short trunk tucked beneath the skirt."""
    strokes: list[StrokeSpec] = []
    n_strokes = 6
    top_xs = np.linspace(477.0, 523.0, n_strokes)
    bot_xs = np.linspace(482.0, 518.0, n_strokes)  # subtly narrower at bottom
    for idx in range(n_strokes):
        tx = float(top_xs[idx]) + rng.uniform(-1.5, 1.5)
        bx = float(bot_xs[idx]) + rng.uniform(-2.0, 2.0)
        top_y = 900.0 + rng.uniform(-4.0, 4.0)
        center_drop = 1.0 - abs(idx - (n_strokes - 1) / 2.0) / (n_strokes * 0.65)
        bot_y = 948.0 + 12.0 * center_drop + rng.uniform(-7.0, 7.0)
        mid_x = (tx + bx) * 0.5 + rng.uniform(-1.6, 1.6)
        mid_y = (top_y + bot_y) * 0.5
        strokes.append(
            make_stroke(
                [(tx, top_y), (mid_x, mid_y), (bx, bot_y)],
                kind="trunk",
                base_width=rng.uniform(7.2, 10.6),
                dryness=rng.uniform(0.28, 0.42),
                rng=rng,
                taper_start=0.05,
                taper_end=0.22,
                jitter_amp=0.55,
            )
        )
    return strokes


# ---------------------------------------------------------------------------
# Hand-lettered "Merry Christmas" (pure custom centerlines, NO system fonts!)
# ---------------------------------------------------------------------------

def _letter_definitions() -> list[tuple[str, float, list[list[tuple[float, float]]]]]:
    """Slim, relaxed, expressive handwritten letter centerlines.

    Baseline y = 0, x-height ≈ -58, cap/ascender ≈ -108..-118, descender ≈ +72.
    """
    return [
        # --- "Merry" ---
        ("M", 88.0, [
            [(4, 2), (10, -56), (14, -108)],
            [(14, -108), (30, -68), (44, -29)],
            [(44, -29), (60, -68), (76, -106)],
            [(76, -106), (78, -52), (80, 3)],
        ]),
        ("e", 52.0, [
            [(9, -29), (30, -31), (45, -39), (41, -55), (26, -59), (11, -46), (7, -23), (15, -3), (36, 2), (48, -6)],
        ]),
        ("r1", 40.0, [
            [(8, -56), (9, -28), (10, 1)],
            [(9, -41), (16, -53), (28, -59), (38, -51)],
        ]),
        ("r2", 40.0, [
            [(8, -55), (7, -26), (8, 2)],
            [(8, -42), (15, -54), (27, -59), (37, -50)],
        ]),
        ("y", 50.0, [
            [(6, -56), (9, -28), (16, -6), (29, -3), (39, -22), (43, -55)],
            # Smooth sweeping downward-left tapered tail (no awkward upturned hook)
            [(43, -55), (38, -10), (26, 36), (11, 68), (1, 74)],
        ]),
        (" ", 34.0, []),  # tighter balanced word space
        # --- "Christmas" ---
        ("C", 68.0, [
            [(61, -93), (47, -108), (27, -104), (12, -81), (7, -46), (13, -14), (30, 2), (52, 0), (65, -13)],
        ]),
        ("h", 56.0, [
            [(8, -116), (10, -58), (12, 1)],
            [(11, -38), (19, -52), (33, -59), (44, -48), (47, -24), (49, 2)],
        ]),
        ("r3", 40.0, [
            [(8, -56), (9, -27), (8, 1)],
            [(9, -41), (17, -53), (28, -58), (38, -49)],
        ]),
        ("i", 24.0, [
            [(12, -55), (12, -26), (13, 1)],
            [(11.5, -80.0), (13.0, -76.5)],  # crisp compact ink dot
        ]),
        ("s1", 46.0, [
            [(40, -52), (27, -60), (12, -53), (9, -40), (22, -29), (37, -20), (41, -7), (29, 3), (13, 1), (6, -7)],
        ]),
        ("t", 40.0, [
            [(18, -100), (17, -54), (18, -15), (24, 1), (36, -4)],
            [(2, -56), (19, -58), (39, -59)],
        ]),
        ("m", 72.0, [
            [(7, -55), (8, -26), (9, 1)],
            [(8, -38), (15, -52), (26, -58), (35, -45), (36, -20), (36, 1)],
            [(36, -38), (43, -52), (55, -58), (64, -45), (65, -20), (66, 2)],
        ]),
        ("a", 53.0, [
            [(41, -49), (29, -58), (14, -52), (7, -33), (10, -10), (22, 1), (36, -6), (42, -26)],
            [(42, -55), (42, -26), (44, -4), (50, 3)],
        ]),
        ("s2", 49.0, [
            # Flowing tail flick on final 's'
            [(42, -51), (29, -59), (14, -52), (10, -39), (23, -29), (39, -19), (44, -6), (32, 3), (15, 2), (4, -3)],
        ]),
    ]


def build_lettering(rng: np.random.Generator) -> list[StrokeSpec]:
    defs = _letter_definitions()
    scale = 1.03
    tracking = 3.8
    raw_width = sum(adv for _, adv, _ in defs) + tracking * (len(defs) - 1)
    total_w = raw_width * scale
    cursor_x = (CANVAS_W - total_w) * 0.5 + 3.0
    baseline_y = 1114.0

    strokes: list[StrokeSpec] = []
    for idx, (ch, adv, segs) in enumerate(defs):
        if ch == " ":
            cursor_x += (adv + tracking) * scale
            continue
        dy = math.sin(idx * 0.65) * 3.4 + rng.uniform(-2.0, 2.0)
        slant = rng.uniform(0.03, 0.08)
        local_scale_y = scale * rng.uniform(0.97, 1.03)

        for s_idx, seg in enumerate(segs):
            pts: list[tuple[float, float]] = []
            for lx, ly in seg:
                sx = cursor_x + (lx + (-ly) * slant) * scale + rng.uniform(-0.7, 0.7)
                sy = baseline_y + dy + ly * local_scale_y + rng.uniform(-0.7, 0.7)
                pts.append((sx, sy))

            is_dot = (ch == "i" and s_idx == 1)
            is_crossbar = (ch == "t" and s_idx == 1)
            is_y_tail = (ch == "y" and s_idx == 1)
            bw = rng.uniform(9.4, 10.6) if is_dot else (rng.uniform(7.2, 8.4) if is_crossbar else rng.uniform(8.8, 10.4))
            if ch in ("M", "C"):
                bw *= 1.12

            strokes.append(
                make_stroke(
                    pts,
                    kind="letter",
                    base_width=bw,
                    dryness=0.10 if is_dot else rng.uniform(0.24, 0.35),
                    rng=rng,
                    step=1.1,
                    taper_start=0.22 if is_dot else 0.09,
                    taper_end=0.22 if is_dot else (0.34 if is_y_tail else 0.14),
                    jitter_amp=0.08 if is_dot else 0.42,
                )
            )
        cursor_x += (adv + tracking) * scale
    return strokes


# ---------------------------------------------------------------------------
# Bristle Decomposition (Shared for WebP and SVG)
# ---------------------------------------------------------------------------

def _bristle_params(stroke: StrokeSpec, mode: str) -> tuple[int, float, float, float]:
    """Return (num_bristles, spread_factor, base_bristle_frac, opacity_scale)."""
    k = stroke.kind
    if mode == "raster":
        if k == "tree_main":
            return (15, 1.08, 0.092, 0.90)
        if k == "tree_accent":
            return (12, 1.08, 0.094, 0.86)
        if k == "tree_tip":
            return (11, 0.98, 0.115, 0.92)
        if k == "tree_flick":
            return (9, 1.08, 0.108, 0.88)
        if k == "tree_wisp":
            return (6, 1.14, 0.125, 0.72)
        if k == "trunk":
            return (9, 0.98, 0.140, 0.92)
        if k == "star":
            return (8, 0.96, 0.165, 0.92)
        if k == "letter":
            return (8, 0.86, 0.195, 0.94)
        if k == "gold_filament":
            return (11, 1.04, 0.132, 0.94)
        if k == "gold_star_accent":
            return (6, 0.92, 0.210, 0.90)
    else:  # vector SVG — crisper thinner bristles so sharp white feibai grooves shine through!
        if k == "tree_main":
            return (11, 1.06, 0.155, 0.92)
        if k == "tree_accent":
            return (9, 1.06, 0.155, 0.88)
        if k == "tree_tip":
            return (8, 0.96, 0.185, 0.94)
        if k == "tree_flick":
            return (7, 1.06, 0.17, 0.88)
        if k == "tree_wisp":
            return (5, 1.12, 0.19, 0.72)
        if k == "trunk":
            return (6, 0.96, 0.25, 0.96)
        if k == "star":
            return (5, 0.94, 0.27, 0.94)
        if k == "letter":
            return (5, 0.84, 0.31, 0.96)
        if k == "gold_filament":
            return (7, 1.04, 0.195, 0.95)
        if k == "gold_star_accent":
            return (4, 0.92, 0.285, 0.92)
    return (8, 0.96, 0.18, 0.85)


def generate_bristles(
    stroke: StrokeSpec,
    mode: str,
) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, float]]:
    """Return list of (pts, width_arr, alpha_arr, base_opacity) bristles."""
    rng = np.random.default_rng(stroke.seed + (101 if mode == "vector" else 7))
    n_bristles, spread, bw_frac, op_scale = _bristle_params(stroke, mode)
    n_pts = len(stroke.points)
    if n_pts < 2:
        return []

    arc = stroke.arc
    total = stroke.total_len
    w_prof = stroke.width_profile
    p_prof = stroke.pressure_profile
    pts0 = stroke.points
    nrm = stroke.normals

    macro_dry = fbm_1d(arc, max(42.0, total * 0.22), rng)

    bristles: list[tuple[np.ndarray, np.ndarray, np.ndarray, float]] = []
    lin = np.linspace(-1.0, 1.0, n_bristles) if n_bristles > 1 else np.array([0.0])
    pos_dist = np.sign(lin) * (np.abs(lin) ** 0.88)

    # Alternate stronger/drier tracks across adjacent bristles for crisp feibai striping
    for b_i, base_pos in enumerate(pos_dist):
        is_edge = abs(base_pos) > 0.72
        jitter_pos = base_pos + rng.uniform(-0.07, 0.07)
        drift = fbm_1d(arc, max(32.0, total * 0.16), rng) * (0.14 if not is_edge else 0.22)
        u = arc / max(total, 1e-4)
        tail_splay = 1.0 + 0.34 * (u ** 2.6) * stroke.dryness
        offset = (jitter_pos + drift) * 0.5 * spread * w_prof * tail_splay
        b_pts = pts0 + nrm * offset[:, None]

        wave = 24.0 if stroke.kind.startswith("tree") else 18.0
        ink_noise = fbm_1d(
            arc,
            wave * rng.uniform(0.75, 1.45),
            rng,
            octaves=((1.0, 0.48), (0.38, 0.34), (0.14, 0.18)),
        )
        # Deliberate stripe contrast between rich bristles and dry grooves
        is_dry_groove = (stroke.kind.startswith("tree") or stroke.kind == "gold_filament") and (b_i % 3 == 1) and not is_edge
        center_bonus = 0.28 * (1.0 - min(abs(base_pos), 1.0) ** 1.35)
        groove_penalty = -0.22 if is_dry_groove else 0.0
        raw_load = 0.76 + center_bonus + groove_penalty + 0.32 * macro_dry * 0.38 + 0.54 * ink_noise

        if stroke.kind.startswith("tree") or stroke.kind == "gold_filament":
            thresh = stroke.dryness * (0.70 if not is_edge else 0.92) + rng.uniform(-0.06, 0.12)
            ramp_div = 0.24
        else:
            thresh = stroke.dryness * (0.62 if not is_edge else 0.86) + rng.uniform(-0.08, 0.12)
            ramp_div = 0.25

        alpha = np.clip((raw_load - thresh) / ramp_div, 0.0, 1.0) * p_prof

        b_thick_mul = rng.uniform(0.68, 1.28) * (0.72 if is_edge else 1.0)
        b_width = w_prof * bw_frac * b_thick_mul
        b_width = np.maximum(b_width * (0.40 + 0.60 * alpha), 0.35)

        if mode == "raster":
            b_width = np.maximum(b_width, 0.55)
            # Rich saturated ink on primary tracks, wispy translucency on dry ones
            base_op = op_scale * (0.68 if is_dry_groove else rng.uniform(0.86, 1.12))
        else:
            b_width = np.maximum(b_width, 0.50)
            base_op = op_scale * (0.66 if is_dry_groove else rng.uniform(0.80, 1.08))

        bristles.append((b_pts, b_width, alpha, float(np.clip(base_op, 0.25, 0.98))))

    # Subtle detached dry flyaway hairs outside main tree sweeps
    if stroke.kind in ("tree_main", "tree_accent") and mode == "raster":
        for _ in range(2):
            side = rng.choice([-1.0, 1.0])
            off = side * 0.5 * w_prof * rng.uniform(0.95, 1.32)
            drift = fbm_1d(arc, max(28.0, total * 0.18), rng) * 3.8
            b_pts = pts0 + nrm * (off + drift)[:, None]
            ink_noise = fbm_1d(arc, 20.0, rng)
            alpha = np.clip((ink_noise - 0.14) / 0.30, 0.0, 1.0) * p_prof * 0.85
            b_width = np.maximum(w_prof * 0.075 * rng.uniform(0.7, 1.2), 0.5)
            bristles.append((b_pts, b_width, alpha, 0.62))

    return bristles


# ---------------------------------------------------------------------------
# High-Res Charcoal Raster Renderer (WebP)
# ---------------------------------------------------------------------------

def _stamp_bristle_aa(
    canvas: np.ndarray,
    pts: np.ndarray,
    widths: np.ndarray,
    alphas: np.ndarray,
    opacity: float,
    scale: float,
) -> None:
    """Stamp an anti-aliased crisp charcoal bristle onto a float32 [0,1] buffer."""
    h, w = canvas.shape
    px = pts[:, 0] * scale
    py = pts[:, 1] * scale
    pw = widths * scale
    pa = alphas * opacity

    if len(px) < 2:
        return
    dx = np.diff(px)
    dy = np.diff(py)
    seglen = np.hypot(dx, dy)

    for i in range(len(px) - 1):
        a0, a1 = float(pa[i]), float(pa[i + 1])
        if a0 < 0.015 and a1 < 0.015:
            continue
        length = float(seglen[i])
        w0, w1 = float(pw[i]), float(pw[i + 1])
        avg_r = max(0.55, 0.25 * (w0 + w1))
        step_px = max(0.8, avg_r * 0.52)
        n_steps = max(1, int(math.ceil(length / step_px)))

        x0, y0 = float(px[i]), float(py[i])
        x1, y1 = float(px[i + 1]), float(py[i + 1])
        for s in range(n_steps):
            t = s / n_steps
            cx = x0 + (x1 - x0) * t
            cy = y0 + (y1 - y0) * t
            r = max(0.55, 0.5 * (w0 + (w1 - w0) * t))
            val = a0 + (a1 - a0) * t
            if val < 0.015:
                continue

            pad = r + 1.0
            ix0 = max(0, int(math.floor(cx - pad)))
            ix1 = min(w, int(math.ceil(cx + pad)) + 1)
            iy0 = max(0, int(math.floor(cy - pad)))
            iy1 = min(h, int(math.ceil(cy + pad)) + 1)
            if ix0 >= ix1 or iy0 >= iy1:
                continue

            yy, xx = np.ogrid[iy0:iy1, ix0:ix1]
            dist = np.hypot(xx - cx, yy - cy)
            # Crisp charcoal core with subtle soft shoulder
            cov = np.clip((r + 0.58 - dist) / 0.95, 0.0, 1.0)
            stamp = cov * val
            roi = canvas[iy0:iy1, ix0:ix1]
            np.maximum(roi, stamp, out=roi)


def _generate_paper_tooth(h: int, w: int, seed: int) -> np.ndarray:
    """Create multi-scale subtle charcoal/frosted-glass grain mask in [0, 1]."""
    rng = np.random.default_rng(seed)
    fine = rng.normal(0.5, 0.22, size=(h, w)).astype(np.float32)
    mh, mw = max(2, h // 4), max(2, w // 4)
    med_low = rng.normal(0.5, 0.26, size=(mh, mw)).astype(np.float32)
    med = np.asarray(
        Image.fromarray(np.clip(med_low * 255.0, 0, 255).astype(np.uint8), mode="L").resize(
            (w, h), resample=Image.Resampling.BILINEAR
        ),
        dtype=np.float32,
    ) / 255.0
    ch, cw = max(2, h // 14), max(2, w // 14)
    coarse_low = rng.normal(0.5, 0.25, size=(ch, cw)).astype(np.float32)
    coarse = np.asarray(
        Image.fromarray(np.clip(coarse_low * 255.0, 0, 255).astype(np.uint8), mode="L").resize(
            (w, h), resample=Image.Resampling.BICUBIC
        ),
        dtype=np.float32,
    ) / 255.0

    tooth = 0.45 * fine + 0.35 * med + 0.20 * coarse
    return np.clip(tooth, 0.0, 1.0)


def render_raster_alpha(strokes: list[StrokeSpec], seed: int) -> np.ndarray:
    """Render all strokes into a rich, crisp 1000x1260 float32->uint8 alpha map."""
    hi_w = CANVAS_W * SUPERSAMPLE
    hi_h = CANVAS_H * SUPERSAMPLE
    acc = np.zeros((hi_h, hi_w), dtype=np.float32)
    stroke_buf = np.zeros((hi_h, hi_w), dtype=np.float32)
    bristle_buf = np.zeros((hi_h, hi_w), dtype=np.float32)

    for stroke in strokes:
        bristles = generate_bristles(stroke, mode="raster")
        if not bristles:
            continue

        all_min = np.min(stroke.points, axis=0) - stroke.base_width * 1.9 - 14.0
        all_max = np.max(stroke.points, axis=0) + stroke.base_width * 1.9 + 14.0
        bx0 = max(0, int(math.floor(all_min[0] * SUPERSAMPLE)))
        by0 = max(0, int(math.floor(all_min[1] * SUPERSAMPLE)))
        bx1 = min(hi_w, int(math.ceil(all_max[0] * SUPERSAMPLE)))
        by1 = min(hi_h, int(math.ceil(all_max[1] * SUPERSAMPLE)))
        if bx0 >= bx1 or by0 >= by1:
            continue

        stroke_roi = stroke_buf[by0:by1, bx0:bx1]
        stroke_roi.fill(0.0)
        b_roi = bristle_buf[by0:by1, bx0:bx1]
        origin = np.array([bx0 / SUPERSAMPLE, by0 / SUPERSAMPLE])

        for b_pts, b_w, b_a, op in bristles:
            b_roi.fill(0.0)
            _stamp_bristle_aa(b_roi, b_pts - origin, b_w, b_a, op, float(SUPERSAMPLE))
            # Soft bristle merge keeps crisp white dry channels while overlapping strands deepen naturally
            stroke_roi[:] = 1.0 - (1.0 - stroke_roi) * (1.0 - b_roi * 0.86)

        acc_roi = acc[by0:by1, bx0:bx1]
        acc_roi[:] = 1.0 - (1.0 - acc_roi) * (1.0 - stroke_roi)

    # Multi-scale charcoal tooth: bites edges & midtones firmly while preserving dense cores
    tooth = _generate_paper_tooth(hi_h, hi_w, seed=seed + 999)
    erosion_strength = 0.56 * np.power(np.clip(1.0 - acc, 0.0, 1.0), 1.45) + 0.04
    grain_factor = np.clip(0.90 + (tooth - 0.5) * 2.0 * erosion_strength, 0.0, 1.0)
    pits = np.where((acc < 0.78) & (tooth < 0.28), (tooth / 0.28) ** 1.55, 1.0).astype(np.float32)
    alpha_hi = np.clip(acc * grain_factor * pits, 0.0, 1.0)

    # Gentle S-curve keeps dark bristle cores crisp without filling in dry feibai grooves
    t = np.clip(alpha_hi * 1.04, 0.0, 1.0)
    s_curve = t * t * (3.0 - 2.0 * t)
    alpha_hi = np.clip(0.55 * alpha_hi + 0.45 * s_curve, 0.0, 1.0)

    # Very restrained stray charcoal powder specks clinging tightly around existing strokes
    rng = np.random.default_rng(seed + 4242)
    speck_field = rng.random((hi_h, hi_w), dtype=np.float32)
    halo = np.asarray(
        Image.fromarray((acc * 255.0).astype(np.uint8), mode="L")
        .resize((hi_w // 4, hi_h // 4), Image.Resampling.BILINEAR)
        .resize((hi_w, hi_h), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    dust = ((halo > 0.05) & (acc < 0.14) & (speck_field > 0.9965)).astype(np.float32)
    dust_alpha = dust * rng.uniform(0.24, 0.58, size=(hi_h, hi_w)).astype(np.float32)
    alpha_hi = np.clip(np.maximum(alpha_hi, dust_alpha), 0.0, 1.0)

    alpha_img = Image.fromarray(np.clip(alpha_hi * 255.0, 0, 255).astype(np.uint8), mode="L")
    alpha_img = alpha_img.resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS)
    return np.asarray(alpha_img, dtype=np.uint8)


def save_webp(alpha_u8: np.ndarray, rgb: tuple[int, int, int], out_path: Path) -> None:
    rgba = np.empty((alpha_u8.shape[0], alpha_u8.shape[1], 4), dtype=np.uint8)
    rgba[..., 0] = rgb[0]
    rgba[..., 1] = rgb[1]
    rgba[..., 2] = rgb[2]
    rgba[..., 3] = alpha_u8
    img = Image.fromarray(rgba, mode="RGBA")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="WEBP", quality=92, method=6, alpha_quality=96)


# ---------------------------------------------------------------------------
# Pure Vector Dry-Brush SVG Renderer
# ---------------------------------------------------------------------------

def _rdp_simplify(pts: np.ndarray, eps: float) -> np.ndarray:
    """Iterative Ramer-Douglas-Peucker polyline simplification."""
    n = len(pts)
    if n <= 2:
        return pts
    keep = np.zeros(n, dtype=bool)
    keep[0] = True
    keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i0, i1 = stack.pop()
        if i1 - i0 <= 1:
            continue
        p0, p1 = pts[i0], pts[i1]
        v = p1 - p0
        vlen = float(np.hypot(v[0], v[1]))
        seg = pts[i0 + 1 : i1]
        if vlen < 1e-6:
            d = np.hypot(seg[:, 0] - p0[0], seg[:, 1] - p0[1])
        else:
            d = np.abs(v[0] * (p0[1] - seg[:, 1]) - v[1] * (p0[0] - seg[:, 0])) / vlen
        idx_rel = int(np.argmax(d))
        if float(d[idx_rel]) > eps:
            split = i0 + 1 + idx_rel
            keep[split] = True
            stack.append((i0, split))
            stack.append((split, i1))
    return pts[keep]


def _ribbon_to_path_d(
    pts: np.ndarray,
    widths: np.ndarray,
    rng: np.random.Generator,
    eps: float = 0.52,
    rough_amp: float = 0.36,
) -> str | None:
    """Convert a continuous bristle run into a tapered variable-width SVG path."""
    if len(pts) < 2:
        return None
    _, norm, _ = compute_frames(pts)
    n = len(pts)
    tip_env = np.ones(n, dtype=np.float64)
    fade_n = min(4, max(1, n // 3))
    ramp = np.linspace(0.16, 1.0, fade_n)
    tip_env[:fade_n] = np.minimum(tip_env[:fade_n], ramp)
    tip_env[-fade_n:] = np.minimum(tip_env[-fade_n:], ramp[::-1])

    half_w = 0.5 * widths * tip_env
    rough_l = rng.uniform(-rough_amp, rough_amp, size=n)
    rough_r = rng.uniform(-rough_amp, rough_amp, size=n)
    left = pts + norm * np.maximum(half_w + rough_l, 0.08)[:, None]
    right = pts - norm * np.maximum(half_w + rough_r, 0.08)[:, None]

    left_s = _rdp_simplify(left, eps=eps)
    right_s = _rdp_simplify(right[::-1], eps=eps)
    poly = np.vstack([left_s, right_s])
    if len(poly) < 3:
        return None

    parts = [f"M{poly[0, 0]:.1f},{poly[0, 1]:.1f}"]
    for p in poly[1:]:
        parts.append(f"L{p[0]:.1f},{p[1]:.1f}")
    parts.append("Z")
    return "".join(parts)


def build_svg_geometry(strokes: list[StrokeSpec]) -> dict[float, list[str]]:
    """Build opacity-grouped pure vector SVG paths with crisp feibai grooves."""
    bins = (0.45, 0.68, 0.85, 0.96)
    grouped: dict[float, list[str]] = {b: [] for b in bins}

    for stroke in strokes:
        rng = np.random.default_rng(stroke.seed + 777)
        bristles = generate_bristles(stroke, mode="vector")
        is_tree = stroke.kind.startswith("tree")
        is_gold_fil = stroke.kind == "gold_filament"
        eps = 0.58 if is_tree else (0.52 if is_gold_fil else 0.40)
        rough_amp = 0.38 if is_tree else (0.34 if is_gold_fil else 0.24)
        cutoff = 0.30 if is_tree else (0.28 if is_gold_fil else 0.24)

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
                if j - i >= 3:
                    seg_pts = b_pts[i:j]
                    # Keep tree & gold filament bristles crisp & un-inflated so dry feibai grooves stay open!
                    seg_w = b_w[i:j] * (0.58 + 0.42 * b_a[i:j])
                    if not (is_tree or is_gold_fil):
                        seg_w = seg_w * 1.12
                    mean_a = float(np.mean(b_a[i:j])) * op
                    bin_op = min(bins, key=lambda b: abs(b - mean_a))
                    d = _ribbon_to_path_d(seg_pts, seg_w, rng, eps=eps, rough_amp=rough_amp)
                    if d:
                        grouped[bin_op].append(d)
                i = j
    return grouped


def write_svg(
    grouped_paths: dict[float, list[str]],
    color_hex: str,
    out_path: Path,
    subtitle_d: str = "",
) -> None:
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS_W} {CANVAS_H}" '
        f'width="{CANVAS_W}" height="{CANVAS_H}" role="img" '
        f'aria-label="手绘干刷圣诞树 Merry Christmas {SUBTITLE_TEXT}">',
        f"  <title>Merry Christmas - {SUBTITLE_TEXT}</title>",
        f'  <g fill="{color_hex}" stroke="none">',
    ]
    for op in sorted(grouped_paths.keys()):
        paths = grouped_paths[op]
        if not paths:
            continue
        joined = "".join(paths)
        lines.append(f'    <path fill-opacity="{op:.2f}" d="{joined}"/>')
    if subtitle_d:
        lines.append(f'    <path fill-rule="evenodd" fill-opacity="0.95" d="{subtitle_d}"/>')
    lines.append("  </g>")
    lines.append("</svg>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Chinese Subtitle Vector Tracer (HanziPen SC -> pure closed SVG paths)
# ---------------------------------------------------------------------------

def _marching_squares_loops(field: np.ndarray, level: float = 0.35, min_area: float = 18.0) -> list[np.ndarray]:
    """Trace exact 16-case closed contour loops from a 2D float32 field using canonical edge keys."""
    padded = np.pad(field, pad_width=2, mode="constant", constant_values=0.0)
    b = (padded >= level).astype(np.uint8)

    adj: dict[tuple[str, int, int], list[tuple[str, int, int]]] = {}
    edge_pts: dict[tuple[str, int, int], tuple[float, float]] = {}

    def get_edge_pt(orientation: str, r: int, c: int) -> tuple[float, float]:
        key = (orientation, r, c)
        pt = edge_pts.get(key)
        if pt is not None:
            return pt
        if orientation == "H":
            v0 = float(padded[r, c])
            v1 = float(padded[r, c + 1])
            t = 0.5 if abs(v1 - v0) < 1e-6 else float(np.clip((level - v0) / (v1 - v0), 0.0, 1.0))
            pt = (c + t - 2.0, r - 2.0)
        else:
            v0 = float(padded[r, c])
            v1 = float(padded[r + 1, c])
            t = 0.5 if abs(v1 - v0) < 1e-6 else float(np.clip((level - v0) / (v1 - v0), 0.0, 1.0))
            pt = (c - 2.0, r + t - 2.0)
        edge_pts[key] = pt
        return pt

    def add_seg(k1: tuple[str, int, int], k2: tuple[str, int, int]) -> None:
        if k1 == k2:
            return
        get_edge_pt(*k1)
        get_edge_pt(*k2)
        adj.setdefault(k1, []).append(k2)

    tl = b[:-1, :-1]
    tr = b[:-1, 1:]
    br = b[1:, 1:]
    bl = b[1:, :-1]
    codes = (tl << 3) | (tr << 2) | (br << 1) | bl
    rs, cs = np.nonzero((codes != 0) & (codes != 15))

    for r_i, c_i in zip(rs.tolist(), cs.tolist()):
        code = int(codes[r_i, c_i])
        e0 = ("H", r_i, c_i)      # top
        e1 = ("V", r_i, c_i + 1)  # right
        e2 = ("H", r_i + 1, c_i)  # bottom
        e3 = ("V", r_i, c_i)      # left

        if code == 1:
            add_seg(e3, e2)
        elif code == 2:
            add_seg(e2, e1)
        elif code == 3:
            add_seg(e3, e1)
        elif code == 4:
            add_seg(e1, e0)
        elif code == 5:
            avg = 0.25 * (float(padded[r_i, c_i]) + float(padded[r_i, c_i + 1]) + float(padded[r_i + 1, c_i + 1]) + float(padded[r_i + 1, c_i]))
            if avg >= level:
                add_seg(e3, e0)
                add_seg(e1, e2)
            else:
                add_seg(e3, e2)
                add_seg(e1, e0)
        elif code == 6:
            add_seg(e2, e0)
        elif code == 7:
            add_seg(e3, e0)
        elif code == 8:
            add_seg(e0, e3)
        elif code == 9:
            add_seg(e0, e2)
        elif code == 10:
            avg = 0.25 * (float(padded[r_i, c_i]) + float(padded[r_i, c_i + 1]) + float(padded[r_i + 1, c_i + 1]) + float(padded[r_i + 1, c_i]))
            if avg >= level:
                add_seg(e0, e1)
                add_seg(e2, e3)
            else:
                add_seg(e0, e3)
                add_seg(e2, e1)
        elif code == 11:
            add_seg(e0, e1)
        elif code == 12:
            add_seg(e1, e3)
        elif code == 13:
            add_seg(e1, e2)
        elif code == 14:
            add_seg(e2, e3)

    loops: list[np.ndarray] = []
    for start_key in list(adj.keys()):
        while adj.get(start_key):
            ring_keys = [start_key]
            cur = adj[start_key].pop()
            if not adj[start_key]:
                del adj[start_key]
            safety = 0
            while cur != start_key and safety < 20000:
                ring_keys.append(cur)
                nxt_list = adj.get(cur)
                if not nxt_list:
                    break
                nxt = nxt_list.pop()
                if not nxt_list:
                    del adj[cur]
                cur = nxt
                safety += 1
            if cur == start_key and len(ring_keys) >= 4:
                poly = np.asarray([edge_pts[k] for k in ring_keys], dtype=np.float64)
                area = 0.5 * float(np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1]))
                if abs(area) >= min_area:
                    loops.append(poly)
    return loops


def _simplify_closed_loop(poly: np.ndarray, eps: float) -> np.ndarray:
    """Simplify a closed polygon by splitting at the vertex farthest from vertex 0."""
    if len(poly) <= 6:
        return poly
    d2 = np.sum((poly - poly[0]) ** 2, axis=1)
    far = int(np.argmax(d2))
    if far <= 1 or far >= len(poly) - 1:
        return _rdp_simplify(poly, eps=eps)
    h1 = _rdp_simplify(poly[: far + 1], eps=eps)
    h2 = _rdp_simplify(np.vstack([poly[far:], poly[:1]]), eps=eps)
    return np.vstack([h1[:-1], h2[:-1]])


def build_chinese_subtitle_loops(
    text: str,
    rng: np.random.Generator,
    center_x: float = 500.0,
    center_y: float = 1256.0,
    font_size: int = 248,
    target_scale: float = 0.258,
) -> list[np.ndarray]:
    """Render HanziPen SC per character and trace crisp pure-vector closed loops with chalk tooth."""
    from PIL import ImageDraw, ImageFilter, ImageFont

    font = ImageFont.truetype(HANZIPEN_FONT_PATH, font_size, index=0)
    char_items: list[tuple[str, float, np.ndarray, float]] = []

    for idx, ch in enumerate(text):
        adv = float(font.getlength(ch))
        if ch == "!":
            adv *= 0.80
        elif idx < len(text) - 1 and text[idx + 1] == "!":
            adv *= 0.94
        else:
            adv *= 0.96

        pad = 36
        cw = max(64, int(math.ceil(adv + pad * 2.4)))
        ch_h = int(math.ceil(font_size * 1.45 + pad * 2))
        img = Image.new("L", (cw, ch_h), 0)
        draw = ImageDraw.Draw(img)
        draw.text((pad, pad), ch, font=font, fill=255)
        # Subtle thickening so slim HanziPen SC harmonizes with chalk Merry Christmas weight
        img = img.filter(ImageFilter.GaussianBlur(radius=1.05))
        arr = np.clip(np.asarray(img, dtype=np.float32) / 255.0 * 1.32, 0.0, 1.0)
        char_items.append((ch, adv, arr, float(pad)))

    total_adv = sum(it[1] for it in char_items)
    y_mins, y_maxs = [], []
    for _, _, arr, pad in char_items:
        ys = np.nonzero(arr >= 0.34)[0]
        if len(ys):
            y_mins.append(float(ys.min()) - pad)
            y_maxs.append(float(ys.max()) - pad)
    mid_y_local = 0.5 * (min(y_mins) + max(y_maxs)) if y_mins else font_size * 0.55

    cursor = -0.5 * total_adv
    all_loops: list[np.ndarray] = []
    for idx, (ch, adv, arr, pad) in enumerate(char_items):
        raw_loops = _marching_squares_loops(arr, level=0.35, min_area=18.0)
        dy = math.sin(idx * 0.85) * 2.1 + float(rng.uniform(-1.3, 1.3))
        ang = math.radians(float(rng.uniform(-1.5, 1.5)) if ch != "!" else float(rng.uniform(2.5, 6.0)))
        ca, sa = math.cos(ang), math.sin(ang)
        cx_local = adv * 0.5
        cy_local = mid_y_local

        for lp in raw_loops:
            simp = _simplify_closed_loop(lp, eps=1.35)
            if len(simp) < 3:
                continue
            lx = simp[:, 0] - pad
            ly = simp[:, 1] - pad
            rx = cx_local + (lx - cx_local) * ca - (ly - cy_local) * sa
            ry = cy_local + (lx - cx_local) * sa + (ly - cy_local) * ca
            vx = center_x + (cursor + rx) * target_scale
            vy = center_y + dy + (ry - cy_local) * target_scale
            pts = np.column_stack([vx, vy])
            if len(pts) >= 5:
                _, norm, _ = compute_frames(pts)
                tooth = rng.uniform(-0.18, 0.18, size=len(pts))
                pts = pts + norm * tooth[:, None]
            all_loops.append(pts)
        cursor += adv
    return all_loops


def loops_to_path_d(loops: Sequence[np.ndarray]) -> str:
    parts: list[str] = []
    for lp in loops:
        if len(lp) < 3:
            continue
        segs = [f"M{lp[0, 0]:.1f},{lp[0, 1]:.1f}"]
        for p in lp[1:]:
            segs.append(f"L{p[0]:.1f},{p[1]:.1f}")
        segs.append("Z")
        parts.append("".join(segs))
    return "".join(parts)


def transform_loops(loops: Sequence[np.ndarray], scale: float, ox: float, oy: float) -> list[np.ndarray]:
    shift = np.array([ox, oy], dtype=np.float64)
    return [lp * scale + shift for lp in loops]


def rasterize_loops_hi_alpha(loops: Sequence[np.ndarray], seed: int) -> np.ndarray:
    """Rasterize closed loops at 2x supersampling with even-odd parity and light chalk grain."""
    from PIL import ImageDraw, ImageFilter

    hi_w = CANVAS_W * SUPERSAMPLE
    hi_h = CANVAS_H * SUPERSAMPLE
    acc = np.zeros((hi_h, hi_w), dtype=np.uint8)
    for lp in loops:
        if len(lp) < 3:
            continue
        tmp = Image.new("L", (hi_w, hi_h), 0)
        dr = ImageDraw.Draw(tmp)
        pts = [(float(p[0] * SUPERSAMPLE), float(p[1] * SUPERSAMPLE)) for p in lp]
        dr.polygon(pts, fill=1)
        acc ^= np.asarray(tmp, dtype=np.uint8)

    alpha_soft = np.asarray(
        Image.fromarray((acc * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.55)),
        dtype=np.float32,
    ) / 255.0
    tooth = _generate_paper_tooth(hi_h, hi_w, seed=seed + 5511)
    grain = np.clip(0.92 + (tooth - 0.5) * 0.24, 0.72, 1.0)
    return np.clip(alpha_soft * grain * 0.96, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Printmaking Foil-Gold Edition: Rounded #0d1117 Card + Gold Filaments + Dust
# ---------------------------------------------------------------------------

def build_gold_filaments(
    star_ring: Sequence[tuple[float, float]],
    rng: np.random.Generator,
) -> list[StrokeSpec]:
    """Build 3 airy champagne-gold dry-brush filaments + delicate star accents."""
    strokes: list[StrokeSpec] = []

    def j(x: float, y: float, sx: float = 5.0, sy: float = 3.5) -> tuple[float, float]:
        return (x + rng.uniform(-sx, sx), y + rng.uniform(-sy, sy))

    # 1. Upper crown whispering gold filament (y ≈ 238..466)
    upper_gold = [
        j(538, 240, 4, 3),
        j(492, 278, 5, 3),
        j(432, 326, 6, 4),
        j(392, 366, 6, 4),
        j(446, 380, 6, 4),
        j(530, 368, 6, 4),
        j(604, 412, 6, 4),
        j(656, 466, 6, 4),
    ]
    strokes.append(
        make_stroke(
            upper_gold,
            kind="gold_filament",
            base_width=rng.uniform(9.0, 11.2),
            dryness=rng.uniform(0.41, 0.47),
            rng=rng,
            taper_start=0.14,
            taper_end=0.22,
            jitter_amp=0.95,
        )
    )

    # 2. Primary sweeping S-curve gold filament weaving through heart of tree (y ≈ 444..746)
    mid_gold = [
        j(348, 462, 6, 4),
        j(424, 444, 6, 4),
        j(530, 476, 6, 4),
        j(644, 524, 6, 4),
        j(720, 574, 6, 4),
        j(666, 610, 6, 4),
        j(542, 594, 6, 4),
        j(414, 622, 6, 4),
        j(316, 682, 6, 4),
        j(240, 744, 6, 4),
    ]
    strokes.append(
        make_stroke(
            mid_gold,
            kind="gold_filament",
            base_width=rng.uniform(10.6, 13.0),
            dryness=rng.uniform(0.38, 0.44),
            rng=rng,
            taper_start=0.10,
            taper_end=0.20,
            jitter_amp=1.0,
        )
    )

    # 3. Lower skirt trailing gold filament echoing bottom-right dry tail (y ≈ 782..934)
    lower_gold = [
        j(300, 816, 6, 3),
        j(438, 784, 6, 3),
        j(588, 796, 6, 3),
        j(716, 838, 6, 3),
        j(798, 892, 6, 3),
        j(856, 932, 5, 3),
    ]
    strokes.append(
        make_stroke(
            lower_gold,
            kind="gold_filament",
            base_width=rng.uniform(8.4, 10.8),
            dryness=rng.uniform(0.43, 0.49),
            rng=rng,
            taper_start=0.12,
            taper_end=0.24,
            jitter_amp=0.9,
        )
    )

    # 4. Subtle offset champagne-gold whisper accents tracing 3 edges of the actual star ring
    if len(star_ring) == 10:
        for k in (0, 1, 3):  # apex-right, upper-right, lower-left for poised asymmetry
            p_a = star_ring[(2 * k) % 10]
            p_m = star_ring[(2 * k + 1) % 10]
            p_b = star_ring[(2 * k + 2) % 10]
            ox = rng.uniform(2.2, 3.6) * (1.0 if k != 3 else -1.0)
            oy = rng.uniform(-2.6, 1.8)
            seg_pts = [
                (p_a[0] + ox, p_a[1] + oy),
                (p_m[0] + ox * 0.7, p_m[1] + oy * 0.7),
                (p_b[0] + ox * 0.4, p_b[1] + oy * 0.4),
            ]
            strokes.append(
                make_stroke(
                    seg_pts,
                    kind="gold_star_accent",
                    base_width=rng.uniform(3.9, 5.0),
                    dryness=rng.uniform(0.45, 0.53),
                    rng=rng,
                    taper_start=0.20,
                    taper_end=0.22,
                    jitter_amp=0.55,
                )
            )
    return strokes


def build_gold_dust(
    gold_strokes: list[StrokeSpec],
    rng: np.random.Generator,
) -> tuple[
    list[tuple[float, float, float, float, float]],  # dust: (x, y, rx, ry, alpha)
    list[tuple[float, float, float, float, float]],  # glow_dots: (x, y, core_r, halo_r, alpha)
    list[tuple[float, float, float, float, float]],  # sparkles: (x, y, size, rot_rad, alpha)
]:
    """Generate champagne-gold leaf flecks, soft luminous dots, and slender 4-point sparkles.

    Strictly NO white snow dots, and strictly kept above y=975 so 'Merry Christmas' stays crisp.
    """
    filament_pts = np.vstack([s.points for s in gold_strokes if s.kind == "gold_filament"])

    dust: list[tuple[float, float, float, float, float]] = []
    # ~48 fine gold-leaf flecks drifting closely along the 3 gold filaments
    for _ in range(48):
        idx = int(rng.integers(0, len(filament_pts)))
        bx, by = float(filament_pts[idx, 0]), float(filament_pts[idx, 1])
        x = bx + float(rng.normal(0.0, 28.0))
        y = by + float(rng.normal(0.0, 22.0))
        if y > 965.0 or y < 60.0 or x < 65.0 or x > 935.0:
            continue
        r = float(rng.uniform(1.35, 3.05))
        aspect = float(rng.uniform(0.76, 1.32))
        alpha = float(rng.uniform(0.56, 0.96))
        dust.append((x, y, r, r * aspect, alpha))

    # ~18 delicate flecks floating gracefully around the hollow star
    for _ in range(18):
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        dist = float(rng.uniform(44.0, 146.0))
        x = 500.0 + math.cos(ang) * dist
        y = 176.0 + math.sin(ang) * dist * 0.86
        if y < 48.0 or y > 325.0:
            continue
        r = float(rng.uniform(1.25, 2.85))
        aspect = float(rng.uniform(0.78, 1.28))
        alpha = float(rng.uniform(0.46, 0.92))
        dust.append((x, y, r, r * aspect, alpha))

    # ~20 atmospheric flecks drifting lightly in outer midnight flanks around the cone
    for _ in range(20):
        y = float(rng.uniform(250.0, 935.0))
        t = (y - 250.0) / 690.0
        cone_hw = 75.0 + 315.0 * t
        side = -1.0 if rng.random() < 0.5 else 1.0
        x = 500.0 + side * float(rng.uniform(cone_hw * 0.72, cone_hw + 82.0))
        if x < 62.0 or x > 938.0 or y > 962.0:
            continue
        r = float(rng.uniform(1.20, 2.60))
        alpha = float(rng.uniform(0.38, 0.82))
        dust.append((x, y, r, r * float(rng.uniform(0.8, 1.25)), alpha))

    # 15 soft luminous champagne-gold glow dots placed intentionally in dark windows & along gold
    glow_coords = [
        (454, 286), (576, 344), (376, 392), (650, 424),
        (338, 468), (508, 468), (682, 540), (748, 594),
        (540, 588), (382, 646), (266, 738), (470, 774),
        (696, 822), (812, 892), (242, 846),
    ]
    glow_dots: list[tuple[float, float, float, float, float]] = []
    for gx, gy in glow_coords:
        x = gx + float(rng.uniform(-9.0, 9.0))
        y = gy + float(rng.uniform(-8.0, 8.0))
        core_r = float(rng.uniform(2.1, 3.3))
        halo_r = float(rng.uniform(20.0, 34.0))
        alpha = float(rng.uniform(0.22, 0.34))
        glow_dots.append((x, y, core_r, halo_r, alpha))

    # 5 slender tapered hand-drawn 4-point sparkles poised asymmetrically in midnight space
    sparkles = [
        (618.0, 120.0, 16.5, math.radians(6.0), 0.92),   # poised upper-right of star
        (366.0, 212.0, 10.5, math.radians(-10.0), 0.72), # delicate accent left of star
        (284.0, 486.0, 13.5, math.radians(-7.0), 0.84),  # left mid breathing room
        (768.0, 462.0, 12.0, math.radians(9.0), 0.80),   # right upper-mid negative space
        (868.0, 862.0, 14.0, math.radians(-5.0), 0.86),  # near bottom-right sweeping tail
    ]
    return dust, glow_dots, sparkles


def _sparkle_polygon(cx: float, cy: float, size: float, rot: float, pinch: float = 0.14) -> np.ndarray:
    """Slender concave 4-point star sparkle polygon."""
    pts: list[tuple[float, float]] = []
    c, s = math.cos(rot), math.sin(rot)
    for k in range(8):
        ang = k * math.pi / 4.0
        r = size if (k % 2 == 0) else (size * pinch)
        # Slightly elongate vertical axis for graceful printmaking star glint
        lx = r * math.cos(ang) * (0.86 if k in (0, 4) else 1.0)
        ly = r * math.sin(ang) * (1.16 if k in (2, 6) else 1.0)
        pts.append((cx + lx * c - ly * s, cy + lx * s + ly * c))
    return np.asarray(pts, dtype=np.float64)


def _add_radial_glow(
    canvas_rgb: np.ndarray,
    cx: float,
    cy: float,
    radius: float,
    color_rgb: tuple[int, int, int],
    peak_alpha: float,
    scale: float,
) -> None:
    """Screen/alpha blend a soft smooth radial glow onto float32 RGB [0, 255] canvas."""
    h, w, _ = canvas_rgb.shape
    scx, scy, sr = cx * scale, cy * scale, radius * scale
    x0 = max(0, int(math.floor(scx - sr)))
    x1 = min(w, int(math.ceil(scx + sr)) + 1)
    y0 = max(0, int(math.floor(scy - sr)))
    y1 = min(h, int(math.ceil(scy + sr)) + 1)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.ogrid[y0:y1, x0:x1]
    d = np.hypot(xx - scx, yy - scy) / max(sr, 1e-4)
    # Soft cubic-gaussian falloff guaranteed zero at d >= 1.0
    fall = np.clip(1.0 - d, 0.0, 1.0)
    a = (fall ** 2.35) * peak_alpha
    col = np.asarray(color_rgb, dtype=np.float32)
    roi = canvas_rgb[y0:y1, x0:x1]
    roi[:] = roi * (1.0 - a[..., None]) + col * a[..., None]


def _render_strokes_hi_alpha(strokes: list[StrokeSpec], seed: int, dust_specks: bool = True) -> np.ndarray:
    """Render strokes into a 2x supersampled float32 alpha array in [0, 1]."""
    hi_w = CANVAS_W * SUPERSAMPLE
    hi_h = CANVAS_H * SUPERSAMPLE
    acc = np.zeros((hi_h, hi_w), dtype=np.float32)
    stroke_buf = np.zeros((hi_h, hi_w), dtype=np.float32)
    bristle_buf = np.zeros((hi_h, hi_w), dtype=np.float32)

    for stroke in strokes:
        bristles = generate_bristles(stroke, mode="raster")
        if not bristles:
            continue

        all_min = np.min(stroke.points, axis=0) - stroke.base_width * 1.9 - 14.0
        all_max = np.max(stroke.points, axis=0) + stroke.base_width * 1.9 + 14.0
        bx0 = max(0, int(math.floor(all_min[0] * SUPERSAMPLE)))
        by0 = max(0, int(math.floor(all_min[1] * SUPERSAMPLE)))
        bx1 = min(hi_w, int(math.ceil(all_max[0] * SUPERSAMPLE)))
        by1 = min(hi_h, int(math.ceil(all_max[1] * SUPERSAMPLE)))
        if bx0 >= bx1 or by0 >= by1:
            continue

        stroke_roi = stroke_buf[by0:by1, bx0:bx1]
        stroke_roi.fill(0.0)
        b_roi = bristle_buf[by0:by1, bx0:bx1]
        origin = np.array([bx0 / SUPERSAMPLE, by0 / SUPERSAMPLE])

        for b_pts, b_w, b_a, op in bristles:
            b_roi.fill(0.0)
            _stamp_bristle_aa(b_roi, b_pts - origin, b_w, b_a, op, float(SUPERSAMPLE))
            stroke_roi[:] = 1.0 - (1.0 - stroke_roi) * (1.0 - b_roi * 0.86)

        acc_roi = acc[by0:by1, bx0:bx1]
        acc_roi[:] = 1.0 - (1.0 - acc_roi) * (1.0 - stroke_roi)

    tooth = _generate_paper_tooth(hi_h, hi_w, seed=seed + 999)
    erosion_strength = 0.56 * np.power(np.clip(1.0 - acc, 0.0, 1.0), 1.45) + 0.04
    grain_factor = np.clip(0.90 + (tooth - 0.5) * 2.0 * erosion_strength, 0.0, 1.0)
    pits = np.where((acc < 0.78) & (tooth < 0.28), (tooth / 0.28) ** 1.55, 1.0).astype(np.float32)
    alpha_hi = np.clip(acc * grain_factor * pits, 0.0, 1.0)

    t = np.clip(alpha_hi * 1.04, 0.0, 1.0)
    s_curve = t * t * (3.0 - 2.0 * t)
    alpha_hi = np.clip(0.55 * alpha_hi + 0.45 * s_curve, 0.0, 1.0)

    if dust_specks:
        rng = np.random.default_rng(seed + 4242)
        speck_field = rng.random((hi_h, hi_w), dtype=np.float32)
        halo = np.asarray(
            Image.fromarray((acc * 255.0).astype(np.uint8), mode="L")
            .resize((hi_w // 4, hi_h // 4), Image.Resampling.BILINEAR)
            .resize((hi_w, hi_h), Image.Resampling.BILINEAR),
            dtype=np.float32,
        ) / 255.0
        dust = ((halo > 0.05) & (acc < 0.14) & (speck_field > 0.9965)).astype(np.float32)
        dust_alpha = dust * rng.uniform(0.24, 0.58, size=(hi_h, hi_w)).astype(np.float32)
        alpha_hi = np.clip(np.maximum(alpha_hi, dust_alpha), 0.0, 1.0)

    return alpha_hi


def _rounded_rect_mask_hi(w: int, h: int, radius: float) -> np.ndarray:
    """Analytical anti-aliased rounded rectangle mask in [0, 1]."""
    yy, xx = np.ogrid[0:h, 0:w]
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    hx, hy = w * 0.5 - radius, h * 0.5 - radius
    dx = np.maximum(np.abs(xx - cx) - hx, 0.0)
    dy = np.maximum(np.abs(yy - cy) - hy, 0.0)
    dist = np.hypot(dx, dy) - radius
    return np.clip(0.5 - dist, 0.0, 1.0).astype(np.float32)


def render_gold_dark_webp(
    tree_alpha_hi: np.ndarray,
    text_alpha_hi: np.ndarray,
    gold_strokes: list[StrokeSpec],
    dust: list[tuple[float, float, float, float, float]],
    glow_dots: list[tuple[float, float, float, float, float]],
    sparkles: list[tuple[float, float, float, float, float]],
    seed: int,
    out_path: Path,
) -> None:
    """Composite the obsidian rounded card with chalk tree, gilded dual-line text, foil gold, dust & sparkles."""
    from PIL import ImageDraw

    hi_w = CANVAS_W * SUPERSAMPLE
    hi_h = CANVAS_H * SUPERSAMPLE
    sc = float(SUPERSAMPLE)

    # 1. Exact #040406 card base + ultra-subtle center lift fading strictly to 0 by r=0.62
    base_rgb = np.asarray(CARD_BG_RGB, dtype=np.float32)
    lift_rgb = np.asarray(CARD_GLOW_RGB, dtype=np.float32)
    canvas = np.empty((hi_h, hi_w, 3), dtype=np.float32)
    canvas[..., 0] = base_rgb[0]
    canvas[..., 1] = base_rgb[1]
    canvas[..., 2] = base_rgb[2]

    yy = (np.arange(hi_h, dtype=np.float32)[:, None] - 540.0 * sc) / (CANVAS_H * 0.62 * sc)
    xx = (np.arange(hi_w, dtype=np.float32)[None, :] - 500.0 * sc) / (CANVAS_W * 0.62 * sc)
    r2 = xx * xx + yy * yy
    lift = np.clip(1.0 - np.sqrt(r2), 0.0, 1.0) ** 2.2
    canvas += (lift_rgb - base_rgb) * lift[..., None]

    # 2. Star radial soft champagne-gold halo (wider, ring-free fade behind white star)
    _add_radial_glow(canvas, 500.0, 174.0, 152.0, GOLD_HALO_RGB, 0.175, sc)

    # 3. Render gold strokes alpha at 2x supersampling
    gold_alpha = _render_strokes_hi_alpha(gold_strokes, seed=seed + 31415, dust_specks=False)

    # Subtle warm-gold under-glow beneath gold dry-brush filaments
    glow_low = Image.fromarray(np.clip(gold_alpha * 255.0, 0, 255).astype(np.uint8), mode="L")
    glow_blur = glow_low.resize((hi_w // 8, hi_h // 8), Image.Resampling.BILINEAR)
    from PIL import ImageFilter
    glow_blur = glow_blur.filter(ImageFilter.GaussianBlur(radius=2.6))
    gold_halo = np.asarray(glow_blur.resize((hi_w, hi_h), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
    halo_a = np.clip(gold_halo * 0.24, 0.0, 0.12)
    halo_col = np.asarray(GOLD_HALO_RGB, dtype=np.float32)
    canvas = canvas * (1.0 - halo_a[..., None]) + halo_col * halo_a[..., None]

    # 4a. Warm chalk-white tree, star, and trunk
    chalk_col = np.asarray(COLOR_DARK_RGB, dtype=np.float32)
    canvas = canvas * (1.0 - tree_alpha_hi[..., None]) + chalk_col * tree_alpha_hi[..., None]

    # 4b. Dual-line text with internal warm champagne-gold metallic sheen
    gx = np.arange(hi_w, dtype=np.float32)[None, :] / float(hi_w)
    gy = np.arange(hi_h, dtype=np.float32)[:, None] / float(hi_h)
    txt_band = np.exp(-((gx * 0.96 + (gy - 0.86) * 0.28 - 0.50) ** 2) / 0.030)
    txt_tint = np.clip(0.24 + 0.54 * txt_band, 0.0, 0.82)[..., None]
    text_rgb = chalk_col * (1.0 - txt_tint) + np.asarray((250, 232, 174), dtype=np.float32) * txt_tint
    canvas = canvas * (1.0 - text_alpha_hi[..., None]) + text_rgb * text_alpha_hi[..., None]

    # 5. Metallic foil-gold filaments & star edge accents with oblique foil sheen wave
    phase = (gx * 0.85 + gy * 0.55) * 4.4 * math.pi
    sheen = 0.5 + 0.5 * np.sin(phase)
    # Add secondary soft diagonal glint band
    band = np.exp(-((gx * 0.9 + gy * 0.45 - 0.72) ** 2) / 0.022)
    sh = np.clip(sheen * 0.72 + band * 0.48, 0.0, 1.0)

    c_dark = np.asarray(GOLD_DARK_RGB, dtype=np.float32)
    c_mid = np.asarray(GOLD_MID_RGB, dtype=np.float32)
    c_hi = np.asarray(GOLD_LIGHT_RGB, dtype=np.float32)
    # Piecewise blend: dark -> mid -> light highlight
    t1 = np.clip(sh * 2.0, 0.0, 1.0)[..., None]
    t2 = np.clip((sh - 0.5) * 2.0, 0.0, 1.0)[..., None]
    gold_rgb = np.where(sh[..., None] < 0.5, c_dark * (1.0 - t1) + c_mid * t1, c_mid * (1.0 - t2) + c_hi * t2)

    ga = np.clip(gold_alpha * 1.04, 0.0, 0.96)[..., None]
    canvas = canvas * (1.0 - ga) + gold_rgb * ga

    # 6. Soft luminous champagne-gold glow dots
    for x, y, core_r, halo_r, alpha in glow_dots:
        _add_radial_glow(canvas, x, y, halo_r, GOLD_HALO_RGB, alpha, sc)
        _add_radial_glow(canvas, x, y, core_r * 2.5, (255, 243, 203), min(0.98, alpha * 3.8), sc)

    # 7. Crisp fine gold-leaf dust specks + slender 4-point sparkles
    overlay = Image.new("RGBA", (hi_w, hi_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rng_col = np.random.default_rng(seed + 8888)
    for x, y, rx, ry, alpha in dust:
        mix = float(rng_col.uniform(0.0, 1.0))
        if mix < 0.35:
            rgb = GOLD_DARK_RGB
        elif mix < 0.78:
            rgb = GOLD_MID_RGB
        else:
            rgb = GOLD_LIGHT_RGB
        a_u8 = int(np.clip(alpha * 255.0, 0, 255))
        draw.ellipse(
            [(x - rx) * sc, (y - ry) * sc, (x + rx) * sc, (y + ry) * sc],
            fill=(rgb[0], rgb[1], rgb[2], a_u8),
        )

    for sx, sy, size, rot, alpha in sparkles:
        poly = _sparkle_polygon(sx, sy, size, rot) * sc
        a_u8 = int(np.clip(alpha * 255.0, 0, 255))
        draw.polygon([(float(p[0]), float(p[1])) for p in poly], fill=(*GOLD_LIGHT_RGB, a_u8))
        # Subtle glow right behind each 4-point sparkle
        _add_radial_glow(canvas, sx, sy, size * 1.9, GOLD_HALO_RGB, 0.22, sc)

    ov_arr = np.asarray(overlay, dtype=np.float32)
    oa = ov_arr[..., 3:4] / 255.0
    canvas = canvas * (1.0 - oa) + ov_arr[..., :3] * oa

    # Gentle triangular dither (±0.35 LSB) eliminates 8-bit vignette banding
    rng_d = np.random.default_rng(seed + 9090)
    dither = (rng_d.random((hi_h, hi_w, 1), dtype=np.float32) - rng_d.random((hi_h, hi_w, 1), dtype=np.float32)) * 0.45
    rgb_u8 = np.clip(canvas + dither, 0.0, 255.0).astype(np.uint8)

    # Anti-aliased rounded rectangle alpha mask (corners strictly alpha=0!)
    card_mask = _rounded_rect_mask_hi(hi_w, hi_h, CARD_RADIUS * sc)
    alpha_u8 = np.clip(card_mask * 255.0, 0, 255).astype(np.uint8)

    rgba_hi = np.dstack([rgb_u8, alpha_u8])
    img = Image.fromarray(rgba_hi, mode="RGBA").resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="WEBP", quality=92, method=6, alpha_quality=96)


def _polyline_length(pts: np.ndarray) -> float:
    if len(pts) < 2:
        return 0.0
    seg = np.diff(pts, axis=0)
    return float(np.sum(np.hypot(seg[:, 0], seg[:, 1])))


def _centerline_path_and_len(stroke: StrokeSpec, eps: float = 1.4) -> tuple[str, float, float, float]:
    """Return (svg_d, exact_arc_len, center_x, center_y) for an RDP-simplified stroke centerline."""
    simp = _rdp_simplify(stroke.points, eps=eps)
    d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in simp)
    arc_len = _polyline_length(simp)
    cx = float(0.5 * (np.min(simp[:, 0]) + np.max(simp[:, 0])))
    cy = float(0.5 * (np.min(simp[:, 1]) + np.max(simp[:, 1])))
    return d, arc_len, cx, cy


def _build_text_gold_parts(
    letter_grouped: dict[float, list[str]],
    sub_loops: Sequence[np.ndarray],
    scale: float,
    ox: float,
    oy: float,
) -> tuple[list[str], list[str], list[str]]:
    """Return (css_lines, defs_lines, layer_lines) for gilded dual-line text with masked sweep."""
    tx0 = ox + 100.0 * scale
    tx1 = ox + 900.0 * scale
    ty0 = oy + 985.0 * scale
    ty1 = oy + 1318.0 * scale
    tw = tx1 - tx0
    th = ty1 - ty0
    sweep_w = 240.0 * scale
    slant = 44.0 * scale
    sw_from = tx0 - sweep_w * 0.65
    sw_to = tx1 + sweep_w * 0.65

    sub_d = loops_to_path_d(sub_loops)
    sub_off_d = loops_to_path_d(transform_loops(sub_loops, 1.0, 0.9 * scale, 0.6 * scale))

    css_lines = [
        "      /* 两行文字内部：常驻呼吸微金 + 斜向流金扫光 */",
        "      @keyframes textGoldBreath { 0%,100% { opacity: 0.36; } 50% { opacity: 1.00; } }",
        f"      @keyframes textGoldSweep {{ 0% {{ transform: translate({sw_from:.1f}px, 0px); }} 100% {{ transform: translate({sw_to:.1f}px, 0px); }} }}",
        "      .text-gold-breath { animation: textGoldBreath 5.2s ease-in-out -1.4s infinite; }",
        "      .text-gold-sweep { transform-box: view-box; animation: textGoldSweep 6.8s ease-in-out -2.6s infinite; }",
    ]

    defs_lines = [
        f'    <linearGradient id="textChalkGold" x1="{tx0:.1f}" y1="{ty0:.1f}" x2="{tx1:.1f}" y2="{ty1:.1f}" gradientUnits="userSpaceOnUse">',
        '      <stop offset="0%" stop-color="#f2efe7"/>',
        '      <stop offset="30%" stop-color="#f6ebd0"/>',
        '      <stop offset="52%" stop-color="#f2efe7"/>',
        '      <stop offset="76%" stop-color="#f4e8ca"/>',
        '      <stop offset="100%" stop-color="#f2efe7"/>',
        "    </linearGradient>",
        f'    <linearGradient id="textGoldTint" x1="{tx0:.1f}" y1="{ty0:.1f}" x2="{tx1:.1f}" y2="{ty1:.1f}" gradientUnits="userSpaceOnUse">',
        '      <stop offset="0%" stop-color="#d8b056"/>',
        '      <stop offset="50%" stop-color="#fae9b0"/>',
        '      <stop offset="100%" stop-color="#cf9f42"/>',
        "    </linearGradient>",
        f'    <linearGradient id="textSweepGrad" x1="{-sweep_w * 0.5:.1f}" y1="0" x2="{sweep_w * 0.5:.1f}" y2="0" gradientUnits="userSpaceOnUse">',
        '      <stop offset="0%" stop-color="#e6c36e" stop-opacity="0"/>',
        '      <stop offset="28%" stop-color="#e6c36e" stop-opacity="0.48"/>',
        '      <stop offset="50%" stop-color="#fff4c8" stop-opacity="0.96"/>',
        '      <stop offset="72%" stop-color="#e6c36e" stop-opacity="0.48"/>',
        '      <stop offset="100%" stop-color="#e6c36e" stop-opacity="0"/>',
        "    </linearGradient>",
        '    <g id="textShapes">',
    ]
    for op in sorted(letter_grouped.keys()):
        paths = letter_grouped[op]
        if paths:
            defs_lines.append(f'      <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
    if sub_d:
        defs_lines.append(f'      <path fill-rule="evenodd" fill-opacity="0.96" d="{sub_d}"/>')
    defs_lines.extend([
        "    </g>",
        f'    <mask id="textGoldMask" maskUnits="userSpaceOnUse" x="{tx0 - 20:.1f}" y="{ty0 - 20:.1f}" width="{tw + 40:.1f}" height="{th + 40:.1f}">',
        f'      <rect x="{tx0 - 20:.1f}" y="{ty0 - 20:.1f}" width="{tw + 40:.1f}" height="{th + 40:.1f}" fill="#000"/>',
        '      <g fill="#fff">',
        '        <use xlink:href="#textShapes"/>',
        "      </g>",
        "    </mask>",
    ])

    poly_pts = (
        f"{-sweep_w * 0.5 + slant:.1f},{ty0 - 18:.1f} "
        f"{sweep_w * 0.5 + slant:.1f},{ty0 - 18:.1f} "
        f"{sweep_w * 0.5 - slant:.1f},{ty1 + 18:.1f} "
        f"{-sweep_w * 0.5 - slant:.1f},{ty1 + 18:.1f}"
    )

    layer_lines = [
        f'    <path fill="#f2efe7" fill-opacity="0.22" fill-rule="evenodd" d="{sub_off_d}"/>' if sub_off_d else "",
        '    <g fill="url(#textChalkGold)" stroke="none">',
        '      <use xlink:href="#textShapes"/>',
        "    </g>",
        '    <g mask="url(#textGoldMask)">',
        f'      <rect class="text-gold-breath" x="{tx0 - 10:.1f}" y="{ty0 - 10:.1f}" width="{tw + 20:.1f}" height="{th + 20:.1f}" fill="url(#textGoldTint)" fill-opacity="0.22"/>',
        '      <g class="text-gold-sweep">',
        f'        <polygon points="{poly_pts}" fill="url(#textSweepGrad)"/>',
        "      </g>",
        "    </g>",
    ]
    return css_lines, defs_lines, [ln for ln in layer_lines if ln]


def write_gold_dark_svg(
    tree_grouped: dict[float, list[str]],
    letter_grouped: dict[float, list[str]],
    subtitle_loops: Sequence[np.ndarray],
    gold_strokes: list[StrokeSpec],
    dust: list[tuple[float, float, float, float, float]],
    glow_dots: list[tuple[float, float, float, float, float]],
    sparkles: list[tuple[float, float, float, float, float]],
    out_path: Path,
    seed: int,
) -> None:
    """Write animated pure-vector rounded #040406 card SVG (CSS keyframes only, no JS, no <text>)."""
    rng_col = np.random.default_rng(seed + 8888)
    filaments = [s for s in gold_strokes if s.kind == "gold_filament"]
    star_accents = [s for s in gold_strokes if s.kind == "gold_star_accent"]
    star_acc_grouped = build_svg_geometry(star_accents) if star_accents else {}

    sway_specs = [
        (5.8, -0.8, 4.5, -1.5, 0.75, 4.2, -1.6, 9.5),
        (6.6, -2.4, -6.0, 2.0, -0.95, 4.8, -2.5, 11.0),
        (6.1, -4.1, 5.0, 1.5, 0.70, 4.5, -2.9, 8.8),
    ]

    ribbon_meta: list[dict[str, object]] = []
    for idx, fil in enumerate(filaments):
        sw_dur, sw_del, dx, dy, rot_deg, fl_dur, fl_del, outer_w = sway_specs[idx % len(sway_specs)]
        c_d, arc_len, cx, cy = _centerline_path_and_len(fil, eps=1.4)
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
                "grouped": build_svg_geometry([fil]),
                "c_d": c_d,
                "arc_len": arc_len,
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

    txt_css, txt_defs, txt_layers = _build_text_gold_parts(letter_grouped, subtitle_loops, 1.0, 0.0, 0.0)

    css_lines = [
        "      /* 固定位置：仅亮度明暗呼吸 */",
        "      @keyframes pulseGlowA { 0%,100% { opacity: 0.22; } 50% { opacity: 1.00; } }",
        "      @keyframes pulseGlowB { 0%,100% { opacity: 0.16; } 46% { opacity: 0.96; } 78% { opacity: 0.48; } }",
        "      @keyframes pulseDust  { 0%,100% { opacity: 0.22; } 50% { opacity: 1.00; } }",
        "      @keyframes pulseStar  { 0%,100% { opacity: 0.24; } 50% { opacity: 1.00; } }",
        "      @keyframes starBreath { 0%,100% { opacity: 0.52; } 50% { opacity: 1.00; } }",
        "      .star-breath { animation: starBreath 5.6s ease-in-out infinite; }",
        "      .glow-a { animation: pulseGlowA 2.9s ease-in-out infinite; }",
        "      .glow-b { animation: pulseGlowB 3.1s ease-in-out infinite; }",
        "      .glow-c { animation: pulseGlowA 3.9s ease-in-out infinite; }",
        "      .glow-d { animation: pulseGlowB 4.2s ease-in-out infinite; }",
        "      .glow-e { animation: pulseGlowA 4.5s ease-in-out infinite; }",
        "      .glow-f { animation: pulseGlowB 5.1s ease-in-out infinite; }",
        "      .dust-0 { animation: pulseDust 3.1s ease-in-out -0.4s infinite; }",
        "      .dust-1 { animation: pulseDust 3.7s ease-in-out -1.5s infinite; }",
        "      .dust-2 { animation: pulseDust 4.3s ease-in-out -2.6s infinite; }",
        "      .dust-3 { animation: pulseDust 2.9s ease-in-out -0.9s infinite; }",
        "      .dust-4 { animation: pulseDust 4.9s ease-in-out -3.2s infinite; }",
        "      .dust-5 { animation: pulseDust 3.9s ease-in-out -1.9s infinite; }",
        "      .sp-1 { animation: pulseStar 3.4s ease-in-out -0.5s infinite; }",
        "      .sp-2 { animation: pulseStar 4.7s ease-in-out -1.8s infinite; }",
        "      .sp-3 { animation: pulseStar 3.1s ease-in-out -2.2s infinite; }",
        "      .sp-4 { animation: pulseStar 4.3s ease-in-out -0.9s infinite; }",
        "      .sp-5 { animation: pulseStar 5.1s ease-in-out -3.1s infinite; }",
        *txt_css,
        "      /* 金色丝带：微风轻摆 + 流金沿路径滑行 */",
        "      .ribbon-wrap { transform-box: view-box; }",
    ]
    for m in ribbon_meta:
        i = m["idx"]
        dx, dy, rot = float(m["dx"]), float(m["dy"]), float(m["rot"])
        css_lines.append(
            f"      @keyframes ribbonSway{i} {{ "
            f"0%,100% {{ transform: translate({-dx:.1f}px, {-dy:.1f}px) rotate({-rot:.2f}deg); }} "
            f"50% {{ transform: translate({dx:.1f}px, {dy:.1f}px) rotate({rot:.2f}deg); }} }}"
        )
        css_lines.append(
            f"      @keyframes ribbonFlowOut{i} {{ "
            f"from {{ stroke-dashoffset: {m['off_out_0']:.1f}; }} "
            f"to {{ stroke-dashoffset: {m['off_out_1']:.1f}; }} }}"
        )
        css_lines.append(
            f"      @keyframes ribbonFlowIn{i} {{ "
            f"from {{ stroke-dashoffset: {m['off_in_0']:.1f}; }} "
            f"to {{ stroke-dashoffset: {m['off_in_1']:.1f}; }} }}"
        )
        css_lines.append(
            f"      .ribbon-{i} {{ transform-origin: {m['cx']:.1f}px {m['cy']:.1f}px; "
            f"animation: ribbonSway{i} {m['sw_dur']:.1f}s ease-in-out {m['sw_del']:.1f}s infinite; }}"
        )
        css_lines.append(
            f"      .flow-out-{i} {{ stroke-dasharray: {m['dash_out']:.1f} {m['gap_out']:.1f}; "
            f"animation: ribbonFlowOut{i} {m['fl_dur']:.1f}s linear {m['fl_del']:.1f}s infinite; }}"
        )
        css_lines.append(
            f"      .flow-in-{i} {{ stroke-dasharray: {m['dash_in']:.1f} {m['gap_in']:.1f}; "
            f"animation: ribbonFlowIn{i} {m['fl_dur']:.1f}s linear {m['fl_del']:.1f}s infinite; }}"
        )

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {CANVAS_W} {CANVAS_H}" '
        f'width="{CANVAS_W}" height="{CANVAS_H}" role="img" '
        f'aria-label="深色版画金丝动态手绘圣诞树 Merry Christmas {SUBTITLE_TEXT}">',
        f"  <title>Merry Christmas - {SUBTITLE_TEXT}</title>",
        "  <!-- Original artwork & pure-CSS animation by SongYunq/MerryChristmas. Please credit the source when reusing. -->",
        "  <style><![CDATA[",
        *css_lines,
        "  ]]></style>",
        "  <defs>",
        f'    <clipPath id="cardClip"><rect x="0" y="0" width="{CANVAS_W}" height="{CANVAS_H}" rx="{CARD_RADIUS}"/></clipPath>',
        '    <radialGradient id="midnightLift" cx="50%" cy="43%" r="50%">',
        '      <stop offset="0%" stop-color="#0b0c10" stop-opacity="0.90"/>',
        '      <stop offset="36%" stop-color="#08090c" stop-opacity="0.45"/>',
        '      <stop offset="64%" stop-color="#050608" stop-opacity="0.12"/>',
        '      <stop offset="86%" stop-color="#040406" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <radialGradient id="starHalo" cx="50%" cy="50%" r="50%">',
        f'      <stop offset="0%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.22"/>',
        f'      <stop offset="36%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.10"/>',
        f'      <stop offset="70%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.025"/>',
        f'      <stop offset="100%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <radialGradient id="dotHalo" cx="50%" cy="50%" r="50%">',
        '      <stop offset="0%" stop-color="#fff3cb" stop-opacity="0.88"/>',
        f'      <stop offset="22%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.30"/>',
        f'      <stop offset="62%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.06"/>',
        f'      <stop offset="100%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <linearGradient id="goldFoil" x1="12%" y1="18%" x2="88%" y2="86%">',
        '      <stop offset="0%" stop-color="#c89f4a"/>',
        '      <stop offset="24%" stop-color="#faeab8"/>',
        '      <stop offset="50%" stop-color="#e1ba60"/>',
        '      <stop offset="75%" stop-color="#faecc0"/>',
        '      <stop offset="100%" stop-color="#c9a14c"/>',
        "    </linearGradient>",
        *txt_defs,
        "  </defs>",
        '  <g clip-path="url(#cardClip)">',
        f'    <rect x="0" y="0" width="{CANVAS_W}" height="{CANVAS_H}" fill="{CARD_BG_HEX}"/>',
        f'    <rect x="0" y="0" width="{CANVAS_W}" height="{CANVAS_H}" fill="url(#midnightLift)"/>',
        '    <circle class="star-breath" cx="500" cy="174" r="154" fill="url(#starHalo)"/>',
        f'    <g fill="{COLOR_DARK_HEX}" stroke="none">',
    ]
    for op in sorted(tree_grouped.keys()):
        paths = tree_grouped[op]
        if paths:
            lines.append(f'      <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
    lines.append("    </g>")

    lines.extend(txt_layers)

    if star_acc_grouped:
        lines.append('    <g class="star-breath" fill="url(#goldFoil)" stroke="none">')
        for op in sorted(star_acc_grouped.keys()):
            paths = star_acc_grouped[op]
            if paths:
                lines.append(f'      <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
        lines.append("    </g>")

    for m in ribbon_meta:
        i = m["idx"]
        lines.append(
            f'    <g class="ribbon-wrap ribbon-{i}" data-ribbon="{i}" '
            f'data-cx="{m["cx"]:.1f}" data-cy="{m["cy"]:.1f}">'
        )
        lines.append('      <g fill="url(#goldFoil)" stroke="none">')
        r_grouped = m["grouped"]
        assert isinstance(r_grouped, dict)
        for op in sorted(r_grouped.keys()):
            paths = r_grouped[op]
            if paths:
                lines.append(f'        <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
        lines.append("      </g>")
        lines.append(
            f'      <path class="flow-out-{i}" d="{m["c_d"]}" fill="none" stroke="#f5d989" '
            f'stroke-width="{m["outer_w"]:.1f}" stroke-linecap="round" stroke-linejoin="round" '
            f'stroke-opacity="0.34"/>'
        )
        lines.append(
            f'      <path class="flow-in-{i}" d="{m["c_d"]}" fill="none" stroke="#fff6d6" '
            f'stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" '
            f'stroke-opacity="0.88"/>'
        )
        lines.append("    </g>")

    glow_classes = ("glow-a", "glow-b", "glow-c", "glow-d", "glow-e", "glow-f")
    glow_delays = (-0.3, -1.7, -2.5, -0.9, -3.4, -1.2, -2.9, -4.1, -0.6, -2.1, -3.7, -1.5, -2.8, -0.8, -3.1)
    lines.append("    <g>")
    for g_idx, (x, y, core_r, halo_r, alpha) in enumerate(glow_dots):
        cls = glow_classes[g_idx % len(glow_classes)]
        delay = glow_delays[g_idx % len(glow_delays)]
        lines.append(f'      <g class="{cls}" style="animation-delay:{delay:.1f}s">')
        lines.append(f'        <circle cx="{x:.1f}" cy="{y:.1f}" r="{halo_r:.1f}" fill="url(#dotHalo)" opacity="{min(1.0, alpha * 3.1):.2f}"/>')
        lines.append(f'        <circle cx="{x:.1f}" cy="{y:.1f}" r="{core_r:.1f}" fill="#fff3cb" opacity="0.96"/>')
        lines.append("      </g>")
    lines.append("    </g>")

    # Include 3 tiny subtle stationary gold specks flanking the Chinese subtitle
    extra_sub_dust = [
        (132.0, 1252.0, 1.8, 1.8, 0.56),
        (866.0, 1262.0, 2.0, 2.0, 0.62),
        (842.0, 1230.0, 1.4, 1.4, 0.44),
    ]
    palette = ("#c89f4a", "#e6c36e", "#f8e6ad")
    dust_buckets: list[list[str]] = [[] for _ in range(6)]
    for d_idx, (x, y, rx, ry, alpha) in enumerate(list(dust) + extra_sub_dust):
        mix = float(rng_col.uniform(0.0, 1.0))
        col = palette[0] if mix < 0.35 else (palette[1] if mix < 0.78 else palette[2])
        if abs(rx - ry) < 0.15:
            elem = f'        <circle cx="{x:.1f}" cy="{y:.1f}" r="{rx:.1f}" fill="{col}" opacity="{alpha:.2f}"/>'
        else:
            elem = f'        <ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{col}" opacity="{alpha:.2f}"/>'
        dust_buckets[d_idx % 6].append(elem)

    lines.append("    <g>")
    for b_idx, elems in enumerate(dust_buckets):
        if elems:
            lines.append(f'      <g class="dust-{b_idx}">')
            lines.extend(elems)
            lines.append("      </g>")
    lines.append("    </g>")

    lines.append("    <g>")
    for s_idx, (sx, sy, size, rot, alpha) in enumerate(sparkles):
        poly = _sparkle_polygon(sx, sy, size, rot)
        d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in poly) + "Z"
        lines.append(f'      <g class="sp-{s_idx + 1}">')
        lines.append(f'        <circle cx="{sx:.1f}" cy="{sy:.1f}" r="{size * 1.9:.1f}" fill="url(#dotHalo)" opacity="0.38"/>')
        lines.append(f'        <path d="{d}" fill="#f8e6ad" opacity="{alpha:.2f}"/>')
        lines.append("      </g>")
    lines.append("    </g>")

    lines.append("  </g>")
    lines.append("</svg>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def transform_strokes(
    strokes: list[StrokeSpec],
    scale: float,
    ox: float,
    oy: float,
) -> list[StrokeSpec]:
    """Map strokes directly into target canvas coords (avoids outer SVG scale transforms)."""
    out: list[StrokeSpec] = []
    for s in strokes:
        pts = s.points * scale + np.array([ox, oy], dtype=np.float64)
        out.append(
            StrokeSpec(
                kind=s.kind,
                points=pts,
                tangents=s.tangents.copy(),
                normals=s.normals.copy(),
                arc=s.arc * scale,
                total_len=s.total_len * scale,
                base_width=s.base_width * scale,
                width_profile=s.width_profile * scale,
                pressure_profile=s.pressure_profile.copy(),
                dryness=s.dryness,
                seed=s.seed,
            )
        )
    return out


def build_banner_ambient_gold(
    banner_w: int,
    banner_h: int,
    rng: np.random.Generator,
) -> tuple[
    list[tuple[float, float, float, float, float]],  # ambient dust
    list[tuple[float, float, float, float, float]],  # ambient glow dots
    list[tuple[float, float, float, float, float]],  # ambient sparkles
]:
    """Generate restrained, fading far-field champagne-gold dust & sparkles in banner side wings."""
    dust: list[tuple[float, float, float, float, float]] = []
    # 40 delicate specks split evenly across left & right midnight sky, sparser near outer edges
    for side in (-1, 1):
        for _ in range(20):
            # Bias distance toward inner wings (closer to tree)
            u = float(rng.random() ** 1.45)  # 0 = near tree, 1 = outer edge
            if side == -1:
                x = 540.0 - u * (540.0 - 70.0)
            else:
                x = 1260.0 + u * (1730.0 - 1260.0)
            y = float(rng.uniform(76.0, banner_h - 86.0))
            r = float(rng.uniform(1.1, 2.55)) * (1.0 - 0.25 * u)
            aspect = float(rng.uniform(0.80, 1.25))
            # Softly fade alpha toward outer frame edges
            alpha = float(rng.uniform(0.24, 0.56)) * (1.0 - 0.52 * u)
            dust.append((x, y, r, r * aspect, max(0.14, alpha)))

    glow_dots = [
        (398.0, 560.0, 2.0, 24.0, 0.22),
        (238.0, 718.0, 1.7, 20.0, 0.16),
        (1402.0, 274.0, 2.1, 25.0, 0.23),
        (1564.0, 688.0, 1.8, 21.0, 0.17),
    ]
    sparkles = [
        (305.0, 290.0, 12.5, math.radians(-7.0), 0.72),
        (1490.0, 415.0, 13.5, math.radians(6.0), 0.76),
    ]
    return dust, glow_dots, sparkles


def write_gold_banner_svg(
    base_strokes: list[StrokeSpec],
    subtitle_loops: Sequence[np.ndarray],
    gold_strokes: list[StrokeSpec],
    dust: list[tuple[float, float, float, float, float]],
    glow_dots: list[tuple[float, float, float, float, float]],
    sparkles: list[tuple[float, float, float, float, float]],
    out_path: Path,
    seed: int,
) -> None:
    """Write full-width widescreen animated SVG banner (1800x1100, pure #040406 edges, zero <text>)."""
    bw, bh = 1800, 1100
    rx = 26
    scale = 0.755
    ox = 522.5
    oy = 36.0

    tree_only_src = [s for s in base_strokes if s.kind != "letter"]
    letter_src = [s for s in base_strokes if s.kind == "letter"]

    b_tree = transform_strokes(tree_only_src, scale, ox, oy)
    b_letters = transform_strokes(letter_src, scale, ox, oy)
    b_sub_loops = transform_loops(subtitle_loops, scale, ox, oy)
    b_gold = transform_strokes(gold_strokes, scale, ox, oy)

    tree_grouped = build_svg_geometry(b_tree)
    letter_grouped = build_svg_geometry(b_letters)

    filaments = [s for s in b_gold if s.kind == "gold_filament"]
    star_accents = [s for s in b_gold if s.kind == "gold_star_accent"]
    star_acc_grouped = build_svg_geometry(star_accents) if star_accents else {}

    m_dust = [(x * scale + ox, y * scale + oy, r1 * scale, r2 * scale, a) for x, y, r1, r2, a in dust]
    m_glow = [(x * scale + ox, y * scale + oy, cr * scale, hr * scale, a) for x, y, cr, hr, a in glow_dots]
    m_sp = [(x * scale + ox, y * scale + oy, sz * scale, rot, a) for x, y, sz, rot, a in sparkles]

    # Subtle stationary specks flanking the Chinese subtitle inside the banner
    extra_sub_dust = [
        (ox + 132.0 * scale, oy + 1252.0 * scale, 1.8 * scale, 1.8 * scale, 0.56),
        (ox + 866.0 * scale, oy + 1262.0 * scale, 2.0 * scale, 2.0 * scale, 0.62),
        (ox + 842.0 * scale, oy + 1230.0 * scale, 1.4 * scale, 1.4 * scale, 0.44),
    ]

    amb_rng = np.random.default_rng(seed + 19991)
    a_dust, a_glow, a_sp = build_banner_ambient_gold(bw, bh, amb_rng)
    all_dust = m_dust + extra_sub_dust + a_dust
    all_glow = m_glow + a_glow
    all_sp = m_sp + a_sp

    star_cx = 500.0 * scale + ox
    star_cy = 174.0 * scale + oy

    sway_specs = [
        (5.8, -0.8, 4.5 * scale, -1.5 * scale, 0.75, 4.2, -1.6, 9.5 * scale),
        (6.6, -2.4, -6.0 * scale, 2.0 * scale, -0.95, 4.8, -2.5, 11.0 * scale),
        (6.1, -4.1, 5.0 * scale, 1.5 * scale, 0.70, 4.5, -2.9, 8.8 * scale),
    ]

    ribbon_meta: list[dict[str, object]] = []
    for idx, fil in enumerate(filaments):
        sw_dur, sw_del, dx, dy, rot_deg, fl_dur, fl_del, outer_w = sway_specs[idx % len(sway_specs)]
        c_d, arc_len, cx, cy = _centerline_path_and_len(fil, eps=1.2)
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
                "grouped": build_svg_geometry([fil]),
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

    txt_css, txt_defs, txt_layers = _build_text_gold_parts(letter_grouped, b_sub_loops, scale, ox, oy)

    css_lines = [
        "      /* 固定位置：仅亮度明暗呼吸 */",
        "      @keyframes pulseGlowA { 0%,100% { opacity: 0.22; } 50% { opacity: 1.00; } }",
        "      @keyframes pulseGlowB { 0%,100% { opacity: 0.16; } 46% { opacity: 0.96; } 78% { opacity: 0.48; } }",
        "      @keyframes pulseDust  { 0%,100% { opacity: 0.22; } 50% { opacity: 1.00; } }",
        "      @keyframes pulseStar  { 0%,100% { opacity: 0.24; } 50% { opacity: 1.00; } }",
        "      @keyframes starBreath { 0%,100% { opacity: 0.52; } 50% { opacity: 1.00; } }",
        "      .star-breath { animation: starBreath 5.6s ease-in-out infinite; }",
        "      .glow-a { animation: pulseGlowA 2.9s ease-in-out infinite; }",
        "      .glow-b { animation: pulseGlowB 3.1s ease-in-out infinite; }",
        "      .glow-c { animation: pulseGlowA 3.9s ease-in-out infinite; }",
        "      .glow-d { animation: pulseGlowB 4.2s ease-in-out infinite; }",
        "      .glow-e { animation: pulseGlowA 4.5s ease-in-out infinite; }",
        "      .glow-f { animation: pulseGlowB 5.1s ease-in-out infinite; }",
        "      .dust-0 { animation: pulseDust 3.1s ease-in-out -0.4s infinite; }",
        "      .dust-1 { animation: pulseDust 3.7s ease-in-out -1.5s infinite; }",
        "      .dust-2 { animation: pulseDust 4.3s ease-in-out -2.6s infinite; }",
        "      .dust-3 { animation: pulseDust 2.9s ease-in-out -0.9s infinite; }",
        "      .dust-4 { animation: pulseDust 4.9s ease-in-out -3.2s infinite; }",
        "      .dust-5 { animation: pulseDust 3.9s ease-in-out -1.9s infinite; }",
        "      .sp-1 { animation: pulseStar 3.4s ease-in-out -0.5s infinite; }",
        "      .sp-2 { animation: pulseStar 4.7s ease-in-out -1.8s infinite; }",
        "      .sp-3 { animation: pulseStar 3.1s ease-in-out -2.2s infinite; }",
        "      .sp-4 { animation: pulseStar 4.3s ease-in-out -0.9s infinite; }",
        "      .sp-5 { animation: pulseStar 5.1s ease-in-out -3.1s infinite; }",
        "      .sp-6 { animation: pulseStar 4.5s ease-in-out -1.4s infinite; }",
        "      .sp-7 { animation: pulseStar 3.8s ease-in-out -2.7s infinite; }",
        *txt_css,
        "      /* 金色丝带：微风轻摆 + 流金沿路径滑行 */",
        "      .ribbon-wrap { transform-box: view-box; }",
    ]
    for m in ribbon_meta:
        i = m["idx"]
        dx, dy, rot = float(m["dx"]), float(m["dy"]), float(m["rot"])
        css_lines.append(
            f"      @keyframes ribbonSway{i} {{ "
            f"0%,100% {{ transform: translate({-dx:.1f}px, {-dy:.1f}px) rotate({-rot:.2f}deg); }} "
            f"50% {{ transform: translate({dx:.1f}px, {dy:.1f}px) rotate({rot:.2f}deg); }} }}"
        )
        css_lines.append(
            f"      @keyframes ribbonFlowOut{i} {{ "
            f"from {{ stroke-dashoffset: {m['off_out_0']:.1f}; }} "
            f"to {{ stroke-dashoffset: {m['off_out_1']:.1f}; }} }}"
        )
        css_lines.append(
            f"      @keyframes ribbonFlowIn{i} {{ "
            f"from {{ stroke-dashoffset: {m['off_in_0']:.1f}; }} "
            f"to {{ stroke-dashoffset: {m['off_in_1']:.1f}; }} }}"
        )
        css_lines.append(
            f"      .ribbon-{i} {{ transform-origin: {m['cx']:.1f}px {m['cy']:.1f}px; "
            f"animation: ribbonSway{i} {m['sw_dur']:.1f}s ease-in-out {m['sw_del']:.1f}s infinite; }}"
        )
        css_lines.append(
            f"      .flow-out-{i} {{ stroke-dasharray: {m['dash_out']:.1f} {m['gap_out']:.1f}; "
            f"animation: ribbonFlowOut{i} {m['fl_dur']:.1f}s linear {m['fl_del']:.1f}s infinite; }}"
        )
        css_lines.append(
            f"      .flow-in-{i} {{ stroke-dasharray: {m['dash_in']:.1f} {m['gap_in']:.1f}; "
            f"animation: ribbonFlowIn{i} {m['fl_dur']:.1f}s linear {m['fl_del']:.1f}s infinite; }}"
        )

    rng_col = np.random.default_rng(seed + 8888)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {bw} {bh}" '
        f'width="{bw}" height="{bh}" role="img" '
        f'aria-label="宽银幕深色版画金丝动态手绘圣诞树 Merry Christmas {SUBTITLE_TEXT}">',
        f"  <title>Merry Christmas - {SUBTITLE_TEXT}</title>",
        "  <!-- Original artwork & pure-CSS animation by SongYunq/MerryChristmas. Please credit the source when reusing. -->",
        "  <style><![CDATA[",
        *css_lines,
        "  ]]></style>",
        "  <defs>",
        f'    <clipPath id="bannerClip"><rect x="0" y="0" width="{bw}" height="{bh}" rx="{rx}"/></clipPath>',
        '    <radialGradient id="midnightLift" cx="50%" cy="44%" r="48%">',
        '      <stop offset="0%" stop-color="#0b0c10" stop-opacity="0.92"/>',
        '      <stop offset="38%" stop-color="#08090c" stop-opacity="0.44"/>',
        '      <stop offset="66%" stop-color="#050608" stop-opacity="0.12"/>',
        '      <stop offset="88%" stop-color="#040406" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <radialGradient id="starHalo" cx="50%" cy="50%" r="50%">',
        f'      <stop offset="0%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.22"/>',
        f'      <stop offset="36%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.10"/>',
        f'      <stop offset="70%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.025"/>',
        f'      <stop offset="100%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <radialGradient id="dotHalo" cx="50%" cy="50%" r="50%">',
        '      <stop offset="0%" stop-color="#fff3cb" stop-opacity="0.88"/>',
        f'      <stop offset="22%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.30"/>',
        f'      <stop offset="62%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0.06"/>',
        f'      <stop offset="100%" stop-color="{GOLD_HALO_HEX}" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <linearGradient id="goldFoil" x1="34%" y1="12%" x2="66%" y2="88%">',
        '      <stop offset="0%" stop-color="#c89f4a"/>',
        '      <stop offset="24%" stop-color="#faeab8"/>',
        '      <stop offset="50%" stop-color="#e1ba60"/>',
        '      <stop offset="75%" stop-color="#faecc0"/>',
        '      <stop offset="100%" stop-color="#c9a14c"/>',
        "    </linearGradient>",
        *txt_defs,
        "  </defs>",
        '  <g clip-path="url(#bannerClip)">',
        f'    <rect x="0" y="0" width="{bw}" height="{bh}" fill="{CARD_BG_HEX}"/>',
        f'    <rect x="0" y="0" width="{bw}" height="{bh}" fill="url(#midnightLift)"/>',
        f'    <circle class="star-breath" cx="{star_cx:.1f}" cy="{star_cy:.1f}" r="{154.0 * scale:.1f}" fill="url(#starHalo)"/>',
        f'    <g fill="{COLOR_DARK_HEX}" stroke="none">',
    ]
    for op in sorted(tree_grouped.keys()):
        paths = tree_grouped[op]
        if paths:
            lines.append(f'      <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
    lines.append("    </g>")

    lines.extend(txt_layers)

    if star_acc_grouped:
        lines.append('    <g class="star-breath" fill="url(#goldFoil)" stroke="none">')
        for op in sorted(star_acc_grouped.keys()):
            paths = star_acc_grouped[op]
            if paths:
                lines.append(f'      <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
        lines.append("    </g>")

    for m in ribbon_meta:
        i = m["idx"]
        lines.append(
            f'    <g class="ribbon-wrap ribbon-{i}" data-ribbon="{i}" '
            f'data-cx="{m["cx"]:.1f}" data-cy="{m["cy"]:.1f}">'
        )
        lines.append('      <g fill="url(#goldFoil)" stroke="none">')
        r_grouped = m["grouped"]
        assert isinstance(r_grouped, dict)
        for op in sorted(r_grouped.keys()):
            paths = r_grouped[op]
            if paths:
                lines.append(f'        <path fill-opacity="{op:.2f}" d="{"".join(paths)}"/>')
        lines.append("      </g>")
        lines.append(
            f'      <path class="flow-out-{i}" d="{m["c_d"]}" fill="none" stroke="#f5d989" '
            f'stroke-width="{m["outer_w"]:.1f}" stroke-linecap="round" stroke-linejoin="round" '
            f'stroke-opacity="0.34"/>'
        )
        lines.append(
            f'      <path class="flow-in-{i}" d="{m["c_d"]}" fill="none" stroke="#fff6d6" '
            f'stroke-width="{3.2 * scale:.1f}" stroke-linecap="round" stroke-linejoin="round" '
            f'stroke-opacity="0.88"/>'
        )
        lines.append("    </g>")

    glow_classes = ("glow-a", "glow-b", "glow-c", "glow-d", "glow-e", "glow-f")
    glow_delays = (-0.3, -1.7, -2.5, -0.9, -3.4, -1.2, -2.9, -4.1, -0.6, -2.1, -3.7, -1.5, -2.8, -0.8, -3.1, -1.4, -2.6, -0.5, -3.3)
    lines.append("    <g>")
    for g_idx, (x, y, core_r, halo_r, alpha) in enumerate(all_glow):
        cls = glow_classes[g_idx % len(glow_classes)]
        delay = glow_delays[g_idx % len(glow_delays)]
        lines.append(f'      <g class="{cls}" style="animation-delay:{delay:.1f}s">')
        lines.append(f'        <circle cx="{x:.1f}" cy="{y:.1f}" r="{halo_r:.1f}" fill="url(#dotHalo)" opacity="{min(1.0, alpha * 3.1):.2f}"/>')
        lines.append(f'        <circle cx="{x:.1f}" cy="{y:.1f}" r="{core_r:.1f}" fill="#fff3cb" opacity="0.96"/>')
        lines.append("      </g>")
    lines.append("    </g>")

    palette = ("#c89f4a", "#e6c36e", "#f8e6ad")
    dust_buckets: list[list[str]] = [[] for _ in range(6)]
    for d_idx, (x, y, rx_d, ry_d, alpha) in enumerate(all_dust):
        mix = float(rng_col.uniform(0.0, 1.0))
        col = palette[0] if mix < 0.35 else (palette[1] if mix < 0.78 else palette[2])
        if abs(rx_d - ry_d) < 0.15:
            elem = f'        <circle cx="{x:.1f}" cy="{y:.1f}" r="{rx_d:.1f}" fill="{col}" opacity="{alpha:.2f}"/>'
        else:
            elem = f'        <ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx_d:.1f}" ry="{ry_d:.1f}" fill="{col}" opacity="{alpha:.2f}"/>'
        dust_buckets[d_idx % 6].append(elem)

    lines.append("    <g>")
    for b_idx, elems in enumerate(dust_buckets):
        if elems:
            lines.append(f'      <g class="dust-{b_idx}">')
            lines.extend(elems)
            lines.append("      </g>")
    lines.append("    </g>")

    lines.append("    <g>")
    for s_idx, (sx, sy, size, rot, alpha) in enumerate(all_sp):
        poly = _sparkle_polygon(sx, sy, size, rot)
        d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in poly) + "Z"
        lines.append(f'      <g class="sp-{s_idx + 1}">')
        lines.append(f'        <circle cx="{sx:.1f}" cy="{sy:.1f}" r="{size * 1.9:.1f}" fill="url(#dotHalo)" opacity="0.38"/>')
        lines.append(f'        <path d="{d}" fill="#f8e6ad" opacity="{alpha:.2f}"/>')
        lines.append("      </g>")
    lines.append("    </g>")

    lines.append("  </g>")
    lines.append("</svg>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_dark_gold_badges(out_dir: Path) -> list[Path]:
    """Write local obsidian-black (#040406) + champagne-gold pill SVG badges (no external shields.io)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    font_stack = "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Helvetica, Arial, sans-serif"

    download_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 326 40" width="326" height="40" role="img" aria-label="下载 MerryChristmas v2.1.0 (ZIP)">
  <title>下载 MerryChristmas v2.1.0 (ZIP)</title>
  <rect x="0.75" y="0.75" width="324.5" height="38.5" rx="19.25" fill="{CARD_BG_HEX}" stroke="#e6c36e" stroke-opacity="0.52" stroke-width="1.2"/>
  <g transform="translate(26, 11)" fill="none" stroke="#e6c36e" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M9 1.5v10.2"/>
    <path d="M4.8 7.8L9 12l4.2-4.2"/>
    <path d="M2.2 15.5h13.6"/>
  </g>
  <text x="176" y="25" text-anchor="middle" font-family="{font_stack}" font-size="14" font-weight="500" fill="#f2efe7" letter-spacing="0.2">下载 MerryChristmas <tspan fill="#e6c36e">v2.1.0</tspan> (ZIP)</text>
</svg>
"""
    dl_path = out_dir / "badge-download.svg"
    dl_path.write_text(download_svg, encoding="utf-8")

    sparkle_poly = _sparkle_polygon(30.0, 20.0, 7.6, math.radians(4.0), pinch=0.22)
    sp_d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in sparkle_poly) + "Z"
    releases_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 156 40" width="156" height="40" role="img" aria-label="查看最新版">
  <title>查看最新版</title>
  <rect x="0.75" y="0.75" width="154.5" height="38.5" rx="19.25" fill="{CARD_BG_HEX}" stroke="#e6c36e" stroke-opacity="0.34" stroke-width="1.2"/>
  <path d="{sp_d}" fill="#e6c36e" opacity="0.92"/>
  <text x="89" y="25" text-anchor="middle" font-family="{font_stack}" font-size="14" font-weight="500" fill="#e8e2d5" letter-spacing="0.4">查看最新版</text>
</svg>
"""
    rel_path = out_dir / "badge-releases.svg"
    rel_path.write_text(releases_svg, encoding="utf-8")

    # Resource & discussion jump badges (height 38, fits cleanly on one row in 916px README column)
    bank_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 198 38" width="198" height="38" role="img" aria-label="总题库 · 209 题">
  <title>总题库 · 209 题</title>
  <rect x="0.75" y="0.75" width="196.5" height="36.5" rx="18.25" fill="{CARD_BG_HEX}" stroke="#e6c36e" stroke-opacity="0.44" stroke-width="1.2"/>
  <g transform="translate(24, 11)" fill="none" stroke="#e6c36e" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
    <path d="M2 2.5C2 1.7 2.7 1 3.5 1H13v14H3.5C2.7 15 2 14.3 2 13.5V2.5Z"/>
    <path d="M5.2 5.2h4.6M5.2 8.4h4.6M5.2 11.4h3"/>
  </g>
  <text x="112" y="24" text-anchor="middle" font-family="{font_stack}" font-size="13.5" font-weight="500" fill="#f2efe7" letter-spacing="0.3">总题库 · <tspan fill="#e6c36e">209</tspan> 题</text>
</svg>
"""
    bank_path = out_dir / "badge-bank.svg"
    bank_path.write_text(bank_svg, encoding="utf-8")

    tests_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 210 38" width="210" height="38" role="img" aria-label="18 轮自测与答案">
  <title>18 轮自测与答案</title>
  <rect x="0.75" y="0.75" width="208.5" height="36.5" rx="18.25" fill="{CARD_BG_HEX}" stroke="#e6c36e" stroke-opacity="0.36" stroke-width="1.2"/>
  <g transform="translate(24, 11)" fill="none" stroke="#e6c36e" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
    <path d="M1.5 8l3.2 3.2L12.5 3.4"/>
    <path d="M1.5 13.5h12" opacity="0.45"/>
  </g>
  <text x="117" y="24" text-anchor="middle" font-family="{font_stack}" font-size="13.5" font-weight="500" fill="#e8e2d5" letter-spacing="0.3"><tspan fill="#e6c36e">18</tspan> 轮自测与答案</text>
</svg>
"""
    tests_path = out_dir / "badge-tests.svg"
    tests_path.write_text(tests_svg, encoding="utf-8")

    scripts_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 206 38" width="206" height="38" role="img" aria-label="导出 / 填选脚本">
  <title>导出 / 填选脚本</title>
  <rect x="0.75" y="0.75" width="204.5" height="36.5" rx="18.25" fill="{CARD_BG_HEX}" stroke="#e6c36e" stroke-opacity="0.36" stroke-width="1.2"/>
  <g transform="translate(24, 11)" fill="none" stroke="#e6c36e" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
    <path d="M5 3.5L1.5 8 5 12.5"/>
    <path d="M10.5 3.5L14 8l-3.5 4.5"/>
  </g>
  <text x="116" y="24" text-anchor="middle" font-family="{font_stack}" font-size="13.5" font-weight="500" fill="#e8e2d5" letter-spacing="0.3">导出 / 填选脚本</text>
</svg>
"""
    scripts_path = out_dir / "badge-scripts.svg"
    scripts_path.write_text(scripts_svg, encoding="utf-8")

    chat_sp = _sparkle_polygon(30.0, 19.0, 6.8, math.radians(4.0), pinch=0.22)
    chat_sp_d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in chat_sp) + "Z"
    discuss_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 206 38" width="206" height="38" role="img" aria-label="欢迎交流 · Issues">
  <title>欢迎交流 · Issues</title>
  <rect x="0.75" y="0.75" width="204.5" height="36.5" rx="18.25" fill="{CARD_BG_HEX}" stroke="#e6c36e" stroke-opacity="0.32" stroke-width="1.2"/>
  <path d="{chat_sp_d}" fill="#e6c36e" opacity="0.90"/>
  <text x="115" y="24" text-anchor="middle" font-family="{font_stack}" font-size="13.5" font-weight="500" fill="#e8e2d5" letter-spacing="0.3">欢迎交流 · Issues</text>
</svg>
"""
    discuss_path = out_dir / "badge-discuss.svg"
    discuss_path.write_text(discuss_svg, encoding="utf-8")

    return [dl_path, rel_path, bank_path, tests_path, scripts_path, discuss_path]


def write_tutorial_card_svg(out_dir: Path) -> Path:
    """Write matching obsidian-black (#040406) dark-mode installation tutorial SVG card."""
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h, rx = 1800, 798, 26
    font_stack = "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Helvetica, Arial, sans-serif"
    mono_stack = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

    sp_poly = _sparkle_polygon(136.0, 82.0, 13.5, math.radians(4.0), pinch=0.20)
    sp_d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in sp_poly) + "Z"

    foot_sp_poly = _sparkle_polygon(128.0, 743.0, 7.2, math.radians(4.0), pinch=0.22)
    foot_sp_d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in foot_sp_poly) + "Z"

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="安装教程与使用方法">
  <title>安装教程与使用方法</title>
  <defs>
    <linearGradient id="goldRule" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#e6c36e" stop-opacity="0.54"/>
      <stop offset="38%" stop-color="#e6c36e" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#e6c36e" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="subRule" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#e6c36e" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#e6c36e" stop-opacity="0.04"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="{w}" height="{h}" rx="{rx}" fill="{CARD_BG_HEX}"/>
  <g font-family="{font_stack}">
    <!-- Title row -->
    <path d="{sp_d}" fill="#e6c36e" opacity="0.92"/>
    <text x="168" y="96" font-size="41" font-weight="600" fill="#f2efe7" letter-spacing="1.4">安装教程</text>
    <line x1="120" y1="134" x2="1680" y2="134" stroke="url(#goldRule)" stroke-width="1.4"/>

    <!-- Upgrade notice -->
    <text x="120" y="190" font-size="25" fill="#aba498" letter-spacing="0.3">如果已安装旧版，请先停用旧版，避免两个版本同时运行。</text>

    <!-- Steps 01 - 04 -->
    <g font-size="27">
      <text x="120" y="264" font-family="{mono_stack}" font-size="25" font-weight="600" fill="#e6c36e" opacity="0.92">01</text>
      <text x="188" y="264" fill="#d9d3c8"><tspan fill="#f2efe7" font-weight="600">解压安装包。</tspan><tspan dx="4">把解压后的</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="25">MerryChristmas</tspan><tspan dx="8">文件夹放在固定位置，安装后请保留它。</tspan></text>

      <text x="120" y="336" font-family="{mono_stack}" font-size="25" font-weight="600" fill="#e6c36e" opacity="0.92">02</text>
      <text x="188" y="336" fill="#d9d3c8"><tspan fill="#f2efe7" font-weight="600">开启开发者模式。</tspan><tspan dx="4">在桌面版 Chrome 的地址栏输入</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="25">chrome://extensions/</tspan><tspan dx="8">并按回车，打开右上角的「开发者模式」。</tspan></text>

      <text x="120" y="408" font-family="{mono_stack}" font-size="25" font-weight="600" fill="#e6c36e" opacity="0.92">03</text>
      <text x="188" y="408" fill="#d9d3c8"><tspan fill="#f2efe7" font-weight="600">加载插件。</tspan><tspan dx="4">点击「加载已解压的扩展程序」，选中</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="25">MerryChristmas</tspan><tspan dx="8">文件夹。打开这个文件夹就能看到</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="25">manifest.json</tspan><tspan>。</tspan></text>

      <text x="120" y="480" font-family="{mono_stack}" font-size="25" font-weight="600" fill="#e6c36e" opacity="0.92">04</text>
      <text x="188" y="480" fill="#d9d3c8"><tspan fill="#f2efe7" font-weight="600">固定到工具栏。</tspan><tspan dx="4">点击 Chrome 工具栏上的拼图图标，再点击</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="25">MerryChristmas</tspan><tspan dx="8">旁的图钉。</tspan></text>
    </g>

    <!-- Bottom divider & finish note -->
    <line x1="120" y1="538" x2="1680" y2="538" stroke="url(#subRule)" stroke-width="1.2"/>
    <text x="120" y="590" font-size="26" fill="#ebe5da"><tspan>看到工具栏上出现</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="24">MerryChristmas</tspan><tspan dx="8">图标，就安装好了。</tspan></text>

    <!-- Usage callout -->
    <rect x="120" y="624" width="1560" height="72" rx="12" fill="#0d0e13"/>
    <rect x="120" y="624" width="4.5" height="72" rx="2.25" fill="#e6c36e" opacity="0.90"/>
    <text x="156" y="669" font-size="24" fill="#d9d3c8"><tspan fill="#e6c36e" font-weight="600" letter-spacing="0.6">使用方法</tspan><tspan dx="28">在允许自动操作的自测页面上，等题目加载完成后，点击工具栏中的</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="23">MerryChristmas</tspan><tspan dx="8">图标，选择「启动自测」即可。</tspan></text>

    <!-- Artwork credit colophon -->
    <path d="{foot_sp_d}" fill="#d8b768" opacity="0.72"/>
    <text x="144" y="750" font-size="20" fill="#8e887d" letter-spacing="0.3"><tspan>顶部圣诞树与流金动效为纯代码原创绘制，喜欢可自取，复用或转载烦请注明来源：</tspan><tspan dx="4" fill="#d8b768" font-family="{mono_stack}" font-size="19" opacity="0.92">SongYunq/MerryChristmas</tspan></text>
  </g>
</svg>
"""
    tut_path = out_dir / "tutorial-card.svg"
    tut_path.write_text(svg, encoding="utf-8")
    return tut_path


def write_tech_card_svg(out_dir: Path) -> Path:
    """Write obsidian-black (#040406) SVG card for technical architecture, story, and credits."""
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h, rx = 1800, 846, 26
    font_stack = "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Helvetica, Arial, sans-serif"
    mono_stack = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

    sp_poly = _sparkle_polygon(136.0, 82.0, 13.5, math.radians(4.0), pinch=0.20)
    sp_d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in sp_poly) + "Z"

    sub_sp_poly = _sparkle_polygon(132.0, 483.0, 9.6, math.radians(4.0), pinch=0.22)
    sub_sp_d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in sub_sp_poly) + "Z"

    foot_sp_poly = _sparkle_polygon(128.0, 795.0, 6.8, math.radians(4.0), pinch=0.22)
    foot_sp_d = "M" + "L".join(f"{p[0]:.1f},{p[1]:.1f}" for p in foot_sp_poly) + "Z"

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="技术实现、制作过程与特别鸣谢">
  <title>技术实现、制作过程与特别鸣谢</title>
  <defs>
    <linearGradient id="techGoldRule" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#e6c36e" stop-opacity="0.54"/>
      <stop offset="38%" stop-color="#e6c36e" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#e6c36e" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="techSubRule" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#e6c36e" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#e6c36e" stop-opacity="0.04"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="{w}" height="{h}" rx="{rx}" fill="{CARD_BG_HEX}"/>
  <g font-family="{font_stack}">
    <!-- Section 1: 技术实现 -->
    <path d="{sp_d}" fill="#e6c36e" opacity="0.92"/>
    <text x="168" y="96" font-size="41" font-weight="600" fill="#f2efe7" letter-spacing="1.4">技术实现</text>
    <line x1="120" y1="134" x2="1680" y2="134" stroke="url(#techGoldRule)" stroke-width="1.4"/>

    <g font-size="25">
      <text x="120" y="194" font-family="{mono_stack}" font-size="24" font-weight="600" fill="#e6c36e" opacity="0.92">01</text>
      <text x="188" y="194" fill="#d9d3c8"><tspan fill="#f2efe7" font-weight="600">纯前端 MV3 离线运行。</tspan><tspan dx="6">基于 Chrome Manifest V3（仅</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="23">activeTab</tspan><tspan dx="8">与</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="23">scripting</tspan><tspan dx="8">权限），不联网、不抓包、不改接口；</tspan></text>
      <text x="188" y="232" fill="#b7b0a4"><tspan>点击图标后注入隔离环境脚本</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="23">runner.js</tspan><tspan dx="8">，直接读取内置本地题库</tspan><tspan dx="8" fill="#f0d284" font-family="{mono_stack}" font-size="23">bank.json</tspan><tspan dx="8">（209 题：单选 107 / 多选 102）。</tspan></text>

      <text x="120" y="294" font-family="{mono_stack}" font-size="24" font-weight="600" fill="#e6c36e" opacity="0.92">02</text>
      <text x="188" y="294" fill="#d9d3c8"><tspan fill="#f2efe7" font-weight="600">纯 DOM 精准匹配与稳定采样。</tspan><tspan dx="6">直接读取页面题型、题干、选项与页码，不靠页码盲选、不做近似猜测；</tspan></text>
      <text x="188" y="332" fill="#b7b0a4">仅在题干与全部选项文字一一对应时点选，并连续两次采样 DOM 选中态确认生效后再翻页。</text>

      <text x="120" y="394" font-family="{mono_stack}" font-size="24" font-weight="600" fill="#e6c36e" opacity="0.92">03</text>
      <text x="188" y="394" fill="#d9d3c8"><tspan fill="#f2efe7" font-weight="600">多重安全保护。</tspan><tspan dx="6">检测到切卷、切后台、弹窗或安全验证自动停止，Shadow DOM 悬浮条可随时中止，绝不点击交卷。</tspan></text>
    </g>

    <!-- Divider -->
    <line x1="120" y1="438" x2="1680" y2="438" stroke="url(#techSubRule)" stroke-width="1.2"/>

    <!-- Section 2: 制作过程与交流 -->
    <path d="{sub_sp_d}" fill="#e6c36e" opacity="0.90"/>
    <text x="156" y="492" font-size="29" font-weight="600" fill="#e6c36e" letter-spacing="0.8">制作过程与交流</text>
    <text x="120" y="544" font-size="24" fill="#d9d3c8">最初先手写了「导出题目」和「导入 TXT 自动填选」两个浏览器控制台脚本。由于部分题目给的答案比较特殊，</text>
    <text x="120" y="584" font-size="24" fill="#d9d3c8"><tspan>连 AI 也难以完全做对，便借这两个脚本实打实跑了</tspan><tspan dx="8" fill="#f0d284" font-weight="600">18</tspan><tspan dx="8">轮自测，反复比对统计才整理出标准题库并封装成插件。</tspan></text>
    <text x="120" y="636" font-size="24" fill="#ebe5da">本项目纯属个人从零独立制作，未参考其他同类项目；如果你有更好的技术实现思路，非常欢迎一起交流探讨。</text>

    <!-- Section 3: 特别鸣谢 -->
    <rect x="120" y="678" width="1560" height="76" rx="12" fill="#0d0e13"/>
    <rect x="120" y="678" width="4.5" height="76" rx="2.25" fill="#e6c36e" opacity="0.92"/>
    <text x="156" y="725" font-size="25" fill="#ebe5da"><tspan fill="#e6c36e" font-weight="600" letter-spacing="0.8">特别鸣谢</tspan><tspan dx="30">感谢原教评助手制作人公开的题库。</tspan></text>

    <!-- Pointer to badges below -->
    <path d="{foot_sp_d}" fill="#d8b768" opacity="0.72"/>
    <text x="144" y="802" font-size="20" fill="#8e887d" letter-spacing="0.3">总题库原文、18 轮自测与答案记录、早期导出 / 填选脚本及交流入口见下方按钮。</text>
  </g>
</svg>
"""
    tech_path = out_dir / "tech-card.svg"
    tech_path.write_text(svg, encoding="utf-8")
    return tech_path


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parents[1]
    parser = argparse.ArgumentParser(description="生成极简手绘干刷/炭笔风圣诞树、横幅、暗金徽章、教程卡片与技术说明卡片")
    parser.add_argument("--seed", type=int, default=20261225, help="随机种子（保证可复现）")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=repo_root / "assets",
        help="生产 SVG 输出目录（默认仓库根目录 assets/）",
    )
    parser.add_argument(
        "--with-drafts",
        action="store_true",
        help="同时输出单色/竖版草稿到 scripts/artwork/drafts/",
    )
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    tree_strokes: list[StrokeSpec] = []
    tree_strokes.extend(build_tree_body(rng))
    tree_strokes.extend(build_trunk(rng))
    star_strokes, star_ring = build_star(rng)
    tree_strokes.extend(star_strokes)
    letter_strokes = build_lettering(rng)
    strokes = tree_strokes + letter_strokes

    # Pure-vector handwritten Chinese subtitle traced from HanziPen SC (NO <text> in SVG!)
    sub_rng = np.random.default_rng(args.seed + 3030)
    subtitle_loops = build_chinese_subtitle_loops(SUBTITLE_TEXT, sub_rng)
    subtitle_d = loops_to_path_d(subtitle_loops)

    print(f"[generate] 基础总笔画数: {len(strokes)}, 中文字幕轮廓数: {len(subtitle_loops)}, seed={args.seed}")

    gold_rng = np.random.default_rng(args.seed + 7001)
    gold_strokes = build_gold_filaments(star_ring, gold_rng)
    dust, glow_dots, sparkles = build_gold_dust(gold_strokes, gold_rng)
    gold_grouped = build_svg_geometry(gold_strokes)
    gold_runs = sum(len(v) for v in gold_grouped.values())

    banner_svg = args.out_dir / "tree-gold-banner.svg"
    write_gold_banner_svg(
        strokes, subtitle_loops, gold_strokes, dust, glow_dots, sparkles, out_path=banner_svg, seed=args.seed
    )
    badges = write_dark_gold_badges(args.out_dir)
    tutorial_svg = write_tutorial_card_svg(args.out_dir)
    tech_svg = write_tech_card_svg(args.out_dir)

    outputs: list[Path] = [banner_svg, *badges, tutorial_svg, tech_svg]

    if args.with_drafts:
        draft_dir = script_dir / "drafts"
        draft_dir.mkdir(parents=True, exist_ok=True)
        tree_alpha_hi = _render_strokes_hi_alpha(tree_strokes, seed=args.seed, dust_specks=True)
        letter_alpha_hi = _render_strokes_hi_alpha(letter_strokes, seed=args.seed + 111, dust_specks=False)
        sub_alpha_hi = rasterize_loops_hi_alpha(subtitle_loops, seed=args.seed)
        text_alpha_hi = np.clip(1.0 - (1.0 - letter_alpha_hi) * (1.0 - sub_alpha_hi), 0.0, 1.0)
        combined_alpha_hi = np.clip(1.0 - (1.0 - tree_alpha_hi) * (1.0 - text_alpha_hi), 0.0, 1.0)
        alpha_u8 = np.asarray(
            Image.fromarray(np.clip(combined_alpha_hi * 255.0, 0, 255).astype(np.uint8), mode="L").resize(
                (CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS
            ),
            dtype=np.uint8,
        )
        light_webp = draft_dir / "tree-light.webp"
        dark_webp = draft_dir / "tree-dark.webp"
        save_webp(alpha_u8, COLOR_LIGHT_RGB, light_webp)
        save_webp(alpha_u8, COLOR_DARK_RGB, dark_webp)

        tree_grouped = build_svg_geometry(tree_strokes)
        letter_grouped = build_svg_geometry(letter_strokes)
        grouped = build_svg_geometry(strokes)
        light_svg = draft_dir / "tree-light.svg"
        dark_svg = draft_dir / "tree-dark.svg"
        write_svg(grouped, COLOR_LIGHT_HEX, light_svg, subtitle_d=subtitle_d)
        write_svg(grouped, COLOR_DARK_HEX, dark_svg, subtitle_d=subtitle_d)

        gold_webp = draft_dir / "tree-gold-dark.webp"
        gold_svg = draft_dir / "tree-gold-dark.svg"
        render_gold_dark_webp(
            tree_alpha_hi, text_alpha_hi, gold_strokes, dust, glow_dots, sparkles, seed=args.seed, out_path=gold_webp
        )
        write_gold_dark_svg(
            tree_grouped, letter_grouped, subtitle_loops, gold_strokes, dust, glow_dots, sparkles, out_path=gold_svg, seed=args.seed
        )
        outputs.extend([light_webp, dark_webp, light_svg, dark_svg, gold_webp, gold_svg])

    print(f"[generate] 金丝片段数: {gold_runs} | 金粉: {len(dust)} | 微光点: {len(glow_dots)} | 星芒: {len(sparkles)}")
    for p in outputs:
        print(f"  -> {p.relative_to(repo_root)}: {p.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
