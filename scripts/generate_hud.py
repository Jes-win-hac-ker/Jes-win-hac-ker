#!/usr/bin/env python3
"""Generate animated Stark HUD / Kinetic ASCII Substrate SVGs with live GitHub telemetry.

Zero external dependencies (Python 3 stdlib only).
Uses GITHUB_TOKEN (if present) without ever printing or logging it.
"""

from __future__ import annotations

import html
import json
import math
import os
import random
import textwrap
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
USER = os.environ.get("GITHUB_USER", "Jes-win-hac-ker").strip() or "Jes-win-hac-ker"
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

MONO_STACK = "'IBM Plex Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

DEFAULT_DOSSIERS = [
    {
        "num": "01",
        "repo": "E.D.I.T.H",
        "title": "E.D.I.T.H",
        "desc": "Stark HUD launcher and OTA runtime engineered with zero-radius obsidian plates and tactical telemetry.",
        "tags": ["PYTHON", "HUD RUNTIME"],
        "signal": "CORE",
        "fallback_lang": "PYTHON",
    },
    {
        "num": "02",
        "repo": "stark-hud-portfolio",
        "title": "STARK-HUD-PORTFOLIO",
        "desc": "WebGL Kinetic ASCII Substrate with custom GLSL shaders, obstacle occlusion, and bow-wave physics.",
        "tags": ["TYPESCRIPT", "THREE.JS / GLSL"],
        "signal": "LIVE",
        "fallback_lang": "TYPESCRIPT",
    },
    {
        "num": "03",
        "repo": "ARIA",
        "title": "ARIA",
        "desc": "Autonomous multi-agent pipeline (Ask, Retrieve, Interrupted, Augment) for resilient orchestration.",
        "tags": ["AGENTIC AI", "ORCHESTRATION"],
        "signal": "SYS",
        "fallback_lang": "HTML",
    },
    {
        "num": "04",
        "repo": "AegisData",
        "title": "AEGISDATA",
        "desc": "Terminal observability dashboard verifying Python compilation against isolated PySpark JVM logs.",
        "tags": ["PYTHON", "PYSPARK / JVM"],
        "signal": "OBS",
        "fallback_lang": "PYTHON",
    },
]


def _request_json(url: str, method: str = "GET", payload: dict[str, Any] | None = None) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "stark-hud-telemetry/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_telemetry() -> dict[str, Any]:
    stats: dict[str, Any] = {
        "public_repos": 0,
        "followers": 0,
        "stars": 0,
        "commits": None,
        "contributions": None,
        "top_lang": "TYPESCRIPT",
        "lang_breakdown": [("TYPESCRIPT", 100.0)],
        "repo_meta": {},
    }

    # 1. User summary
    try:
        user_data = _request_json(f"https://api.github.com/users/{USER}")
        stats["public_repos"] = int(user_data.get("public_repos", 0))
        stats["followers"] = int(user_data.get("followers", 0))
    except Exception:
        pass

    # 2. All public owned repos (paginated)
    repos: list[dict[str, Any]] = []
    try:
        page = 1
        while page <= 10:
            batch = _request_json(
                f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}"
            )
            if not isinstance(batch, list) or not batch:
                break
            repos.extend(batch)
            if len(batch) < 100:
                break
            page += 1
    except Exception:
        repos = []

    if repos:
        total_stars = 0
        lang_counts: dict[str, int] = {}
        repo_meta: dict[str, dict[str, Any]] = {}
        for r in repos:
            name = r.get("name", "")
            stars = int(r.get("stargazers_count", 0))
            lang = r.get("language")
            total_stars += stars
            if lang:
                key = str(lang).upper()
                lang_counts[key] = lang_counts.get(key, 0) + 1
            repo_meta[name] = {
                "stars": stars,
                "lang": str(lang).upper() if lang else "",
            }
        stats["stars"] = total_stars
        stats["repo_meta"] = repo_meta
        if not stats["public_repos"]:
            stats["public_repos"] = len(repos)

        total_tagged = sum(lang_counts.values())
        if total_tagged > 0:
            ordered = sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))
            stats["top_lang"] = ordered[0][0]
            top_four = ordered[:4]
            rest = sum(v for _, v in ordered[4:])
            breakdown = [(k, (v / total_tagged) * 100.0) for k, v in top_four]
            if rest > 0:
                breakdown.append(("OTHER", (rest / total_tagged) * 100.0))
            stats["lang_breakdown"] = breakdown

    # 3. GraphQL contribution counts (requires token)
    if TOKEN:
        query = (
            "query($login: String!) { "
            "user(login: $login) { "
            "contributionsCollection { "
            "totalCommitContributions "
            "contributionCalendar { totalContributions } "
            "} } }"
        )
        try:
            gql = _request_json(
                "https://api.github.com/graphql",
                method="POST",
                payload={"query": query, "variables": {"login": USER}},
            )
            cc = gql["data"]["user"]["contributionsCollection"]
            stats["commits"] = int(cc.get("totalCommitContributions", 0))
            stats["contributions"] = int(
                cc.get("contributionCalendar", {}).get("totalContributions", 0)
            )
        except Exception:
            pass

    return stats


def test_segment_aabb(
    p0: tuple[float, float],
    p1: tuple[float, float],
    bmin: tuple[float, float],
    bmax: tuple[float, float],
) -> bool:
    """2D slab intersection test matching AsciiCircuitStage.tsx obstacle occlusion."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    inv_dx = 1.0 / dx if abs(dx) > 1e-4 else 1e5
    inv_dy = 1.0 / dy if abs(dy) > 1e-4 else 1e5

    tx0 = (bmin[0] - p0[0]) * inv_dx
    tx1 = (bmax[0] - p0[0]) * inv_dx
    ty0 = (bmin[1] - p0[1]) * inv_dy
    ty1 = (bmax[1] - p0[1]) * inv_dy

    t_enter = max(min(tx0, tx1), min(ty0, ty1))
    t_exit = min(max(tx0, tx1), max(ty0, ty1))
    return t_enter < t_exit and t_exit > 0.05 and t_enter < 0.95


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def build_hero_svg(stats: dict[str, Any]) -> str:
    W, H = 880, 424
    # Centered Hero Plate leaving generous open Kinetic ASCII substrate on all 4 sides
    PX, PY, PW, PH = 58, 42, 764, 340
    PR, PB = PX + PW, PY + PH
    perim = 2 * (PW + PH)  # 2208

    # Occlusion box inset slightly inside the outer welded border
    occ_min = (PX + 4.0, PY + 4.0)
    occ_max = (PR - 4.0, PB - 4.0)

    CYCLE = 7.2
    SPEED = 500.0
    MAX_R = 660.0
    O1 = (24.0, 34.0)   # Upper-left detonation (t = 0.0s)
    O2 = (856.0, 390.0) # Lower-right detonation (t = 3.6s)

    # Pre-compute 16 discrete radial push directions for shockwave keyframes
    kf_lines: list[str] = []
    for k in range(16):
        ang = k * (2.0 * math.pi / 16.0)
        ux, uy = math.cos(ang), math.sin(ang)
        dx1, dy1 = ux * 8.5, uy * 8.5
        dx2, dy2 = -ux * 2.8, -uy * 2.8
        # Primary white-hot crest -> crimson recoil -> fade back to invisible overlay
        kf_lines.append(
            f"@keyframes spW{k}{{"
            f"0%{{opacity:0;transform:translate(0px,0px);fill:#FFFFFF}}"
            f"1.8%{{opacity:1;transform:translate({dx1:.1f}px,{dy1:.1f}px);fill:#FFFFFF}}"
            f"4.8%{{opacity:0.9;transform:translate({dx2:.1f}px,{dy2:.1f}px);fill:#FF0A1E}}"
            f"9.5%,100%{{opacity:0;transform:translate(0px,0px);fill:#FF0A1E}}}}"
        )
        kf_lines.append(
            f"@keyframes spR{k}{{"
            f"0%{{opacity:0;transform:translate(0px,0px);fill:#FF0A1E}}"
            f"1.8%{{opacity:1;transform:translate({dx1:.1f}px,{dy1:.1f}px);fill:#FF0A1E}}"
            f"4.8%{{opacity:0.85;transform:translate({dx2:.1f}px,{dy2:.1f}px);fill:#FFFFFF}}"
            f"9.5%,100%{{opacity:0;transform:translate(0px,0px);fill:#FF0A1E}}}}"
        )
        # Matching subtle physical displacement on the base glyph itself
        kf_lines.append(
            f"@keyframes disp{k}{{"
            f"0%{{transform:translate(0px,0px)}}"
            f"1.8%{{transform:translate({dx1 * 0.85:.1f}px,{dy1 * 0.85:.1f}px)}}"
            f"4.8%{{transform:translate({dx2 * 0.85:.1f}px,{dy2 * 0.85:.1f}px)}}"
            f"9.5%,100%{{transform:translate(0px,0px)}}}}"
        )

    rng = random.Random(42)
    glyphs = ["╔", "═", "╗", "║", "╚", "╝", "┼", "╠", "╣", "╦", "╩", "─", "│", "+"]

    ghost_cells: list[str] = []
    base_cells: list[str] = []
    spark_cells: list[str] = []

    col_step = 20
    row_step = 18
    for r_idx, y in enumerate(range(18, H - 6, row_step)):
        for c_idx, x in enumerate(range(24, W - 20, col_step)):
            in_interior = (PX + 6 <= x <= PR - 6) and (PY + 6 <= y <= PB - 6)
            g = rng.choice(glyphs)
            if in_interior:
                # Shielded quiet ghost matrix inside the plate cavity
                if rng.random() > 0.20:
                    continue
                ghost_cells.append(f'<text x="{x}" y="{y}" fill="#14161B">{g}</text>')
                continue

            # Exterior matrix cell: check occlusion & timing for both alternating shockwaves
            base_fill = rng.choice(["#22262E", "#282D37", "#2F3541"])
            amb_delay = ((c_idx * 0.14 + r_idx * 0.21) % 6.0)
            base_cells.append(
                f'<text class="amb" style="animation-delay:{amb_delay:.2f}s" x="{x}" y="{y}" fill="{base_fill}">{g}</text>'
            )

            # Wave 1 (upper-left, t=0.0s)
            d1 = math.hypot(x - O1[0], y - O1[1])
            if d1 <= MAX_R and not test_segment_aabb(O1, (float(x), float(y)), occ_min, occ_max):
                ang1 = math.atan2(y - O1[1], x - O1[0])
                k1 = int(round(ang1 / (2.0 * math.pi / 16.0))) % 16
                delay1 = d1 / SPEED
                cls1 = f"spW{k1}" if rng.random() < 0.56 else f"spR{k1}"
                spark_cells.append(
                    f'<text class="sp" style="animation-name:{cls1};animation-delay:{delay1:.2f}s" x="{x}" y="{y}">{g}</text>'
                )

            # Wave 2 (lower-right, t=3.6s)
            d2 = math.hypot(x - O2[0], y - O2[1])
            if d2 <= MAX_R and not test_segment_aabb(O2, (float(x), float(y)), occ_min, occ_max):
                ang2 = math.atan2(y - O2[1], x - O2[0])
                k2 = int(round(ang2 / (2.0 * math.pi / 16.0))) % 16
                delay2 = 3.6 + (d2 / SPEED)
                cls2 = f"spW{k2}" if rng.random() < 0.56 else f"spR{k2}"
                spark_cells.append(
                    f'<text class="sp" style="animation-name:{cls2};animation-delay:{delay2:.2f}s" x="{x}" y="{y}">{g}</text>'
                )

    # Tactical Edge Graticules (left & right vertical ruler ticks)
    tick_paths: list[str] = []
    for i, ty in enumerate(range(12, H - 6, 12)):
        major = (i % 5 == 0)
        tl = 10 if major else 5
        tick_paths.append(f"M0 {ty} H{tl} M{W} {ty} H{W - tl}")
    ticks_d = " ".join(tick_paths)

    # Synchronized Perimeter Hull Absorption Flares (8 segments per impacted wall)
    flare_rects: list[str] = []
    segs = 8
    # Wave 1 hits Top wall (PY) & Left wall (PX)
    seg_w = PW / segs
    seg_h = PH / segs
    for i in range(segs):
        # Top wall segment
        sx = PX + i * seg_w
        d_top = math.hypot((sx + seg_w * 0.5) - O1[0], PY - O1[1])
        flare_rects.append(
            f'<rect class="flare" style="animation-delay:{d_top / SPEED:.2f}s" '
            f'x="{sx:.1f}" y="{PY - 1}" width="{seg_w - 2:.1f}" height="2" fill="#FFFFFF"/>'
        )
        # Left wall segment
        sy = PY + i * seg_h
        d_left = math.hypot(PX - O1[0], (sy + seg_h * 0.5) - O1[1])
        flare_rects.append(
            f'<rect class="flare" style="animation-delay:{d_left / SPEED:.2f}s" '
            f'x="{PX - 1}" y="{sy:.1f}" width="2" height="{seg_h - 2:.1f}" fill="#FFFFFF"/>'
        )
        # Bottom wall segment (Wave 2)
        d_bot = math.hypot((sx + seg_w * 0.5) - O2[0], PB - O2[1])
        flare_rects.append(
            f'<rect class="flare" style="animation-delay:{3.6 + d_bot / SPEED:.2f}s" '
            f'x="{sx:.1f}" y="{PB - 1}" width="{seg_w - 2:.1f}" height="2" fill="#FFFFFF"/>'
        )
        # Right wall segment (Wave 2)
        d_right = math.hypot(PR - O2[0], (sy + seg_h * 0.5) - O2[1])
        flare_rects.append(
            f'<rect class="flare" style="animation-delay:{3.6 + d_right / SPEED:.2f}s" '
            f'x="{PR - 1}" y="{sy:.1f}" width="2" height="{seg_h - 2:.1f}" fill="#FFFFFF"/>'
        )

    commits_val = str(stats["commits"]) if stats["commits"] is not None else "SYNC"
    repos_val = str(stats["public_repos"])
    stars_val = str(stats["stars"])
    top_lang = esc(stats["top_lang"][:10])

    # Wave epicenter markers (brief stark white/crimson flash at detonation points)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="JESWIN — Creative Developer // Interface Systems">
  <style>
    .mono {{ font-family: {MONO_STACK}; }}
    .matrix {{ font-family: {MONO_STACK}; font-size: 11px; user-select: none; text-anchor: middle; }}
    .amb {{ animation: ambPulse 6s ease-in-out infinite; }}
    .sp {{ opacity: 0; animation-duration: {CYCLE}s; animation-timing-function: linear; animation-iteration-count: infinite; }}
    .pip {{ animation: starkPip 2s ease-in-out infinite; }}
    .scanline {{ animation: starkScan 6.5s linear infinite; }}
    .borderLaser {{ animation: laserOrbit 5.6s linear infinite; }}
    .flare {{ opacity: 0; animation: hullFlare {CYCLE}s linear infinite; }}
    .gtPip {{ animation: graticuleTrack 8s ease-in-out infinite; }}
    .epi1 {{ opacity: 0; animation: epiFlash {CYCLE}s linear infinite; }}
    .epi2 {{ opacity: 0; animation: epiFlash {CYCLE}s linear infinite; animation-delay: 3.6s; }}
    @keyframes ambPulse {{
      0%, 100% {{ opacity: 0.55; }}
      50% {{ opacity: 1; }}
    }}
    @keyframes starkPip {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.3; }}
    }}
    @keyframes starkScan {{
      0% {{ transform: translateY({PY + 43}px); opacity: 0; }}
      8% {{ opacity: 0.45; }}
      88% {{ opacity: 0.45; }}
      100% {{ transform: translateY({PB - 4}px); opacity: 0; }}
    }}
    @keyframes laserOrbit {{
      from {{ stroke-dashoffset: 0; }}
      to {{ stroke-dashoffset: -{perim}; }}
    }}
    @keyframes hullFlare {{
      0% {{ opacity: 0; }}
      1.2% {{ opacity: 1; }}
      4.5% {{ opacity: 0.55; }}
      9%, 100% {{ opacity: 0; }}
    }}
    @keyframes epiFlash {{
      0% {{ opacity: 1; }}
      3% {{ opacity: 0.6; }}
      7%, 100% {{ opacity: 0; }}
    }}
    @keyframes graticuleTrack {{
      0%, 100% {{ transform: translateY(0px); }}
      50% {{ transform: translateY(336px); }}
    }}
    {chr(10).join("    " + ln for ln in kf_lines)}
  </style>

  <!-- Obsidian Void Canvas -->
  <rect x="0" y="0" width="{W}" height="{H}" fill="#050505"/>

  <!-- Exterior Kinetic ASCII Circuit Matrix (Base Layer) -->
  <g class="matrix">
    {chr(10).join("    " + ln for ln in base_cells)}
  </g>

  <!-- Exterior Shockwave Spark Ionization & Displacement Layer (Occluded behind Hero Plate) -->
  <g class="matrix">
    {chr(10).join("    " + ln for ln in spark_cells)}
  </g>

  <!-- Detonation Epicenter Pips -->
  <rect class="epi1" x="{O1[0] - 4:.0f}" y="{O1[1] - 4:.0f}" width="8" height="8" fill="#FFFFFF" stroke="#FF0A1E" stroke-width="1"/>
  <rect class="epi2" x="{O2[0] - 4:.0f}" y="{O2[1] - 4:.0f}" width="8" height="8" fill="#FFFFFF" stroke="#FF0A1E" stroke-width="1"/>

  <!-- Tactical Edge Graticules -->
  <path d="{ticks_d}" stroke="#262626" stroke-width="1" fill="none"/>
  <rect x="0" y="0" width="1" height="{H}" fill="#141414"/>
  <rect x="{W - 1}" y="0" width="1" height="{H}" fill="#141414"/>
  <rect class="gtPip" x="0" y="36" width="5" height="10" fill="#FF0A1E"/>
  <rect class="gtPip" x="{W - 5}" y="36" width="5" height="10" fill="#FF0A1E"/>
  <text class="mono" x="15" y="14" font-size="8" letter-spacing="1.2" fill="#444444">┼</text>
  <text class="mono" x="{W - 15}" y="14" text-anchor="end" font-size="8" letter-spacing="1.2" fill="#444444">┼</text>
  <text class="mono" x="15" y="{H - 8}" font-size="8" letter-spacing="1.2" fill="#444444">┼</text>
  <text class="mono" x="{W - 15}" y="{H - 8}" text-anchor="end" font-size="8" letter-spacing="1.2" fill="#444444">┼</text>

  <!-- Main Hero HUD Plate (0px Radius, Solid Shielded Cavity) -->
  <rect x="{PX}" y="{PY}" width="{PW}" height="{PH}" fill="#070708" fill-opacity="0.95" stroke="#222222" stroke-width="1"/>

  <!-- Shielded Interior Ghost ASCII Matrix -->
  <g class="matrix">
    {chr(10).join("    " + ln for ln in ghost_cells)}
  </g>

  <!-- Synchronized Perimeter Hull Absorption Flares -->
  {chr(10).join("  " + ln for ln in flare_rects)}

  <!-- Continuous Crimson Perimeter Laser Orbit -->
  <rect class="borderLaser" x="{PX}" y="{PY}" width="{PW}" height="{PH}" fill="none" stroke="#FF0A1E" stroke-width="1.5" stroke-dasharray="92 {perim - 92}"/>

  <!-- 4 Asymmetric Corner L-Brackets -->
  <g stroke-width="1.5" fill="none">
    <path d="M{PX} {PY + 28} V{PY} H{PX + 28}" stroke="#FFFFFF"/>
    <path d="M{PR - 28} {PY} H{PR} V{PY + 22}" stroke="#FF0A1E"/>
    <path d="M{PR} {PB - 28} V{PB} H{PR - 28}" stroke="#FFFFFF"/>
    <path d="M{PX + 22} {PB} H{PX} V{PB - 22}" stroke="#FF0A1E"/>
  </g>

  <!-- Subtle Horizontal Scanline Sweep -->
  <rect class="scanline" x="{PX + 1}" y="0" width="{PW - 2}" height="1" fill="#FFFFFF" fill-opacity="0.35"/>

  <!-- Top Header Bar -->
  <rect x="{PX + 1}" y="{PY + 1}" width="{PW - 2}" height="41" fill="#0D0D0D" fill-opacity="0.82"/>
  <rect x="{PX}" y="{PY + 42}" width="{PW}" height="1" fill="#1C1C1C"/>

  <!-- Header Left -->
  <rect class="pip" x="{PX + 20}" y="{PY + 19}" width="5" height="5" fill="#FF0A1E"/>
  <text class="mono" x="{PX + 34}" y="{PY + 25}" font-size="10" font-weight="600" letter-spacing="2" fill="#888888">IDENT // 001</text>
  <text class="mono" x="{PX + 140}" y="{PY + 25}" font-size="10" fill="#333333">—</text>
  <text class="mono" x="{PX + 156}" y="{PY + 25}" font-size="9.5" letter-spacing="1.8" fill="#666666">AKA // NEX</text>

  <!-- Header Right -->
  <text class="mono" x="{PR - 122}" y="{PY + 25}" font-size="9" letter-spacing="1.5" fill="#FF4D5E">[ACT: 01]</text>
  <rect x="{PR - 62}" y="{PY + 12}" width="44" height="19" fill="#050505" stroke="#2A2A2A" stroke-width="1"/>
  <text class="mono" x="{PR - 40}" y="{PY + 25}" text-anchor="middle" font-size="9.5" fill="#777777">[ — ]</text>

  <!-- Headline Block -->
  <text class="mono" x="{PX + 30}" y="{PY + 114}" font-size="46" font-weight="700" letter-spacing="7" fill="#FFFFFF">JESWIN</text>

  <!-- Role Subtitle -->
  <rect x="{PX + 30}" y="{PY + 136}" width="22" height="1" fill="#FF0A1E"/>
  <text class="mono" x="{PX + 62}" y="{PY + 140}" font-size="10.5" letter-spacing="2.2" fill="#9A9A9A">CREATIVE DEVELOPER // INTERFACE SYSTEMS</text>

  <!-- Frameless Horizon Rail -->
  <rect x="{PX + 30}" y="{PY + 168}" width="{PW - 60}" height="1" fill="#222222"/>
  <rect x="{PX + 30}" y="{PY + 168}" width="168" height="1" fill="#FF0A1E"/>
  <rect x="{PX + 90}" y="{PY + 166}" width="5" height="5" fill="#FF0A1E"/>

  <!-- Profile Brief -->
  <text class="mono" x="{PX + 30}" y="{PY + 195}" font-size="9" letter-spacing="2.4" fill="#666666">PROFILE // BRIEF</text>
  <text class="mono" x="{PX + 30}" y="{PY + 220}" font-size="11.5" letter-spacing="0.3" fill="#9A9A9A">I design and build hard-edged interfaces where engineering meets cinema —</text>
  <text class="mono" x="{PX + 30}" y="{PY + 240}" font-size="11.5" letter-spacing="0.3" fill="#9A9A9A">real-time 3D, motion systems and tactical HUD language in the browser.</text>
  <text class="mono" x="{PX + 30}" y="{PY + 260}" font-size="11.5" letter-spacing="0.3" fill="#9A9A9A">Monochrome surfaces, hairline borders and a single crimson signal.</text>

  <!-- Live Telemetry Footer Strip -->
  <rect x="{PX + 30}" y="{PY + 290}" width="{PW - 60}" height="1" fill="#1C1C1C"/>
  <g class="mono" font-size="9" letter-spacing="1.2">
    <text x="{PX + 30}" y="{PY + 315}"><tspan fill="#666666">STATUS: </tspan><tspan font-weight="600" fill="#FF4D5E">AVAILABLE</tspan></text>
    <text x="{PX + 164}" y="{PY + 315}" fill="#262626">|</text>
    <text x="{PX + 178}" y="{PY + 315}"><tspan fill="#666666">COMMITS: </tspan><tspan fill="#FFFFFF">{esc(commits_val)}</tspan></text>
    <text x="{PX + 286}" y="{PY + 315}" fill="#262626">|</text>
    <text x="{PX + 300}" y="{PY + 315}"><tspan fill="#666666">REPOS: </tspan><tspan fill="#FFFFFF">{esc(repos_val)}</tspan></text>
    <text x="{PX + 382}" y="{PY + 315}" fill="#262626">|</text>
    <text x="{PX + 396}" y="{PY + 315}"><tspan fill="#666666">STARS: </tspan><tspan fill="#FFFFFF">{esc(stars_val)}</tspan></text>
    <text x="{PX + 468}" y="{PY + 315}" fill="#262626">|</text>
    <text x="{PX + 482}" y="{PY + 315}"><tspan fill="#666666">TOP: </tspan><tspan fill="#CCCCCC">{top_lang}</tspan></text>
    <text x="{PR - 30}" y="{PY + 315}" text-anchor="end" fill="#FF4D5E">[LIVE]</text>
  </g>
</svg>
'''
    return svg


def build_dossier_svg(item: dict[str, Any], repo_meta: dict[str, dict[str, Any]], idx: int) -> str:
    W, H = 434, 176
    meta = repo_meta.get(item["repo"], {})
    stars = meta.get("stars", 0)
    lang = meta.get("lang") or item["fallback_lang"]

    # Ghost matrix cells inside card
    rng = random.Random(100 + idx)
    glyphs = ["╔", "═", "╗", "║", "╚", "╝", "┼", "─", "│"]
    ghosts = []
    for y in range(44, H - 18, 22):
        for x in range(28, W - 20, 28):
            if rng.random() > 0.25:
                continue
            dly = rng.random() * 5.0
            ghosts.append(
                f'<text class="amb" style="animation-delay:{dly:.2f}s" x="{x}" y="{y}" fill="#13151A">{rng.choice(glyphs)}</text>'
            )

    lines = textwrap.wrap(item["desc"], width=56)[:2]
    desc_svg = "\n".join(
        f'  <text class="mono" x="20" y="{98 + i * 17}" font-size="10.2" letter-spacing="0.2" fill="#9A9A9A">{esc(line)}</text>'
        for i, line in enumerate(lines)
    )

    # Sharp 0px tag micro-cells
    tags_svg = []
    tx = 20
    for t in item["tags"]:
        tw = max(56, len(t) * 6.8 + 16)
        tags_svg.append(f'  <rect x="{tx}" y="138" width="{tw:.0f}" height="20" fill="#0D0D0D" stroke="#242424" stroke-width="1"/>')
        tags_svg.append(f'  <text class="mono" x="{tx + tw / 2:.1f}" y="151.5" text-anchor="middle" font-size="8.5" letter-spacing="1" fill="#CCCCCC">{esc(t)}</text>')
        tx += int(tw) + 6

    sig = item["signal"]
    sw = max(44, len(sig) * 6.8 + 18)
    tags_svg.append(f'  <rect x="{tx}" y="138" width="{sw:.0f}" height="20" fill="#050505" stroke="#FF0A1E" stroke-width="1"/>')
    tags_svg.append(f'  <text class="mono" x="{tx + sw / 2:.1f}" y="151.5" text-anchor="middle" font-size="8.5" font-weight="600" letter-spacing="1" fill="#FF4D5E">{esc(sig)}</text>')

    trace_delay = idx * 0.9
    pip_delay = idx * 0.4

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="DOSSIER // {esc(item['num'])} — {esc(item['title'])}">
  <style>
    .mono {{ font-family: {MONO_STACK}; }}
    .matrix {{ font-family: {MONO_STACK}; font-size: 10px; user-select: none; }}
    .pip {{ animation: starkPip 2.2s ease-in-out infinite; }}
    .amb {{ animation: ambFade 6s ease-in-out infinite; }}
    .trace {{ animation: bottomSweep 4.8s linear infinite; }}
    @keyframes starkPip {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
    @keyframes ambFade {{ 0%, 100% {{ opacity: 0.4; }} 50% {{ opacity: 1; }} }}
    @keyframes bottomSweep {{ from {{ stroke-dashoffset: 434; }} to {{ stroke-dashoffset: -434; }} }}
  </style>
  <rect x="0" y="0" width="{W}" height="{H}" fill="#050505"/>
  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" fill="#09090B" stroke="#1E1E1E" stroke-width="1"/>

  <!-- Subtle Ghost Matrix -->
  <g class="matrix">
    {chr(10).join("    " + ln for ln in ghosts)}
  </g>

  <!-- Corner L-Brackets -->
  <g stroke-width="1.5" fill="none">
    <path d="M1 19 V1 H19" stroke="#FFFFFF"/>
    <path d="M{W - 19} 1 H{W - 1} V19" stroke="#FF0A1E"/>
    <path d="M{W - 1} {H - 19} V{H - 1} H{W - 19}" stroke="#FFFFFF"/>
    <path d="M19 {H - 1} H1 V{H - 19}" stroke="#FF0A1E"/>
  </g>

  <!-- Top Header Strip -->
  <rect x="2" y="2" width="{W - 4}" height="30" fill="#0D0D0D" fill-opacity="0.78"/>
  <rect x="1" y="32" width="{W - 2}" height="1" fill="#1C1C1C"/>
  <rect class="pip" style="animation-delay:{pip_delay:.1f}s" x="14" y="14.5" width="5" height="5" fill="#FF0A1E"/>
  <text class="mono" x="26" y="20.5" font-size="9" font-weight="600" letter-spacing="1.8" fill="#888888">DOSSIER // {esc(item['num'])}</text>
  <text class="mono" x="{W - 16}" y="20.5" text-anchor="end" font-size="8.5" letter-spacing="1.4" fill="#666666">{esc(lang[:12])}  [★ {stars}]</text>

  <!-- Title & Crimson Rule -->
  <text class="mono" x="20" y="64" font-size="16" font-weight="700" letter-spacing="2.2" fill="#FFFFFF">{esc(item['title'])}</text>
  <rect x="20" y="73" width="44" height="1.5" fill="#FF0A1E"/>
  <rect x="64" y="73.5" width="350" height="1" fill="#1C1C1C"/>

  <!-- Brief -->
{desc_svg}

  <!-- Tags & Open Cue -->
{chr(10).join(tags_svg)}
  <text class="mono" x="{W - 20}" y="151.5" text-anchor="end" font-size="9" font-weight="600" letter-spacing="1.4" fill="#FF4D5E">OPEN -&gt;</text>

  <!-- Animated Bottom Horizon Laser -->
  <line class="trace" style="animation-delay:{trace_delay:.1f}s" x1="1" y1="{H - 1}" x2="{W - 1}" y2="{H - 1}" stroke="#FF0A1E" stroke-width="1.5" stroke-dasharray="68 366"/>
</svg>
'''


def build_rail_svg(label: str, right_tag: str, accent_right: bool = True) -> str:
    right_color = "#FF4D5E" if accent_right else "#888888"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 34" width="880" height="34" role="img" aria-label="{esc(label)}">
  <style>
    .mono {{ font-family: {MONO_STACK}; }}
    .pip {{ animation: pulse 2s ease-in-out infinite; }}
    .sweep {{ animation: railSweep 5.2s linear infinite; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    @keyframes railSweep {{ from {{ stroke-dashoffset: 880; }} to {{ stroke-dashoffset: -880; }} }}
  </style>
  <rect x="0" y="0" width="880" height="34" fill="#050505"/>
  <rect x="0" y="33" width="880" height="1" fill="#1C1C1C"/>
  <rect x="0" y="33" width="160" height="1" fill="#FF0A1E"/>
  <line class="sweep" x1="0" y1="33" x2="880" y2="33" stroke="#FFFFFF" stroke-opacity="0.5" stroke-width="1" stroke-dasharray="56 824"/>
  <rect x="70" y="31" width="5" height="5" fill="#FF0A1E"/>
  <rect class="pip" x="14" y="13" width="5" height="5" fill="#FF0A1E"/>
  <text class="mono" x="28" y="19" font-size="10.5" font-weight="600" letter-spacing="2.2" fill="#FFFFFF">{esc(label)}</text>
  <text class="mono" x="866" y="19" text-anchor="end" font-size="9.5" letter-spacing="1.6" fill="{right_color}">{esc(right_tag)}</text>
</svg>
'''


def build_arsenal_svg(stats: dict[str, Any]) -> str:
    W, H = 880, 294
    PX, PY, PW, PH = 18, 14, 844, 266
    cols = [
        ("01 // LANGUAGES", ["TYPESCRIPT", "PYTHON", "C / C++", "GO", "GLSL / SHADERS", "BASH"]),
        ("02 // INTERFACE & 3D", ["THREE.JS / WEBGL", "REACT / VITE", "JETPACK COMPOSE", "TACTICAL HUD UI", "SVG MOTION SYSTEMS"]),
        ("03 // SYSTEMS & SEC", ["ARCH LINUX", "WAYLAND / KDE", "REVERSE ENGINEERING", "DOCKER / CONTAINERS", "AGENTIC WORKFLOWS"]),
    ]

    # Ambient margin ASCII glyphs around outer 18px frame
    rng = random.Random(77)
    glyphs = ["╔", "═", "╗", "║", "╚", "╝", "┼", "─", "│"]
    margin_cells = []
    for y in range(12, H - 6, 18):
        for x in [9, W - 9]:
            dly = rng.random() * 5.0
            margin_cells.append(
                f'<text class="amb" style="animation-delay:{dly:.2f}s" x="{x}" y="{y}" fill="#22252D">{rng.choice(glyphs)}</text>'
            )
    for x in range(28, W - 20, 26):
        for y in [9, H - 3]:
            dly = rng.random() * 5.0
            margin_cells.append(
                f'<text class="amb" style="animation-delay:{dly:.2f}s" x="{x}" y="{y}" fill="#1E2128">{rng.choice(glyphs)}</text>'
            )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Technical Arsenal Matrix">',
        '  <style>',
        f'    .mono {{ font-family: {MONO_STACK}; }}',
        f'    .matrix {{ font-family: {MONO_STACK}; font-size: 9px; text-anchor: middle; user-select: none; }}',
        '    .amb { animation: ambPulse 5.5s ease-in-out infinite; }',
        '    @keyframes ambPulse { 0%, 100% { opacity: 0.35; } 50% { opacity: 1; } }',
        '  </style>',
        f'  <rect x="0" y="0" width="{W}" height="{H}" fill="#050505"/>',
        '  <g class="matrix">',
        *[f"    {ln}" for ln in margin_cells],
        '  </g>',
        f'  <rect x="{PX}" y="{PY}" width="{PW}" height="{PH}" fill="#080809" stroke="#1C1C1C" stroke-width="1"/>',
        '  <g stroke-width="1.5" fill="none">',
        f'    <path d="M{PX} {PY + 18} V{PY} H{PX + 18}" stroke="#FFFFFF"/>',
        f'    <path d="M{PX + PW - 18} {PY} H{PX + PW} V{PY + 18}" stroke="#FF0A1E"/>',
        f'    <path d="M{PX + PW} {PY + PH - 18} V{PY + PH} H{PX + PW - 18}" stroke="#FFFFFF"/>',
        f'    <path d="M{PX + 18} {PY + PH} H{PX} V{PY + PH - 18}" stroke="#FF0A1E"/>',
        '  </g>',
        f'  <rect x="{PX + 281}" y="{PY + 16}" width="1" height="190" fill="#1C1C1C"/>',
        f'  <rect x="{PX + 562}" y="{PY + 16}" width="1" height="190" fill="#1C1C1C"/>',
    ]

    for c_idx, (title, items) in enumerate(cols):
        x0 = PX + c_idx * 281 + 20
        parts.append(
            f'  <text class="mono" x="{x0}" y="{PY + 28}" font-size="9" font-weight="600" letter-spacing="2" fill="#888888">{esc(title)}</text>'
        )
        parts.append(f'  <rect x="{x0}" y="{PY + 36}" width="240" height="1" fill="#1C1C1C"/>')
        parts.append(f'  <rect x="{x0}" y="{PY + 36}" width="38" height="1" fill="#FF0A1E"/>')

        for r_idx, item in enumerate(items):
            y = PY + 46 + r_idx * 26
            pip_color = "#FF0A1E" if r_idx == 0 else "#666666"
            text_color = "#FFFFFF" if r_idx == 0 else "#CCCCCC"
            parts.append(f'  <rect x="{x0}" y="{y}" width="240" height="20" fill="#0D0D0D" stroke="#222222" stroke-width="1"/>')
            parts.append(f'  <rect x="{x0 + 8}" y="{y + 8}" width="4" height="4" fill="{pip_color}"/>')
            parts.append(f'  <text class="mono" x="{x0 + 20}" y="{y + 13.5}" font-size="9.2" letter-spacing="1.4" fill="{text_color}">{esc(item)}</text>')

    # Live Language Telemetry Distribution Bar (largest-remainder rounding to 100%)
    bar_x, bar_y, bar_w, bar_h = PX + 20, PY + 229, PW - 40, 10
    parts.append(f'  <rect x="{bar_x}" y="{PY + 208}" width="{bar_w}" height="1" fill="#1C1C1C"/>')
    parts.append(f'  <text class="mono" x="{bar_x}" y="{PY + 221}" font-size="8.2" letter-spacing="1.8" fill="#666666">LIVE TELEMETRY // LANGUAGE DISTRIBUTION (PUBLIC REPOS)</text>')
    parts.append(f'  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="#0D0D0D" stroke="#222222" stroke-width="1"/>')

    palette = ["#FF0A1E", "#FFFFFF", "#888888", "#4A4A4A", "#262626"]
    breakdown: list[tuple[str, float]] = stats.get("lang_breakdown", [("TYPESCRIPT", 100.0)])
    # Largest-remainder integer percentages summing to 100
    floors = [int(math.floor(p)) for _, p in breakdown]
    rem = 100 - sum(floors)
    order = sorted(range(len(breakdown)), key=lambda idx: -(breakdown[idx][1] - floors[idx]))
    for idx in order[:max(0, rem)]:
        floors[idx] += 1
    cur_x = float(bar_x)
    legend_x = bar_x
    for i, (lang, pct) in enumerate(breakdown):
        seg_w = (bar_w * (pct / 100.0)) if i < len(breakdown) - 1 else (bar_x + bar_w - cur_x)
        seg_w = max(0.0, seg_w)
        col = palette[i % len(palette)]
        parts.append(f'  <rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{col}"/>')
        if i > 0:
            parts.append(f'  <rect x="{cur_x:.1f}" y="{bar_y}" width="1" height="{bar_h}" fill="#050505"/>')
        cur_x += seg_w

        lbl = f"{lang[:11]} {floors[i]}%"
        parts.append(f'  <rect x="{legend_x}" y="{bar_y + 17}" width="5" height="5" fill="{col}"/>')
        parts.append(f'  <text class="mono" x="{legend_x + 10}" y="{bar_y + 22.5}" font-size="8.5" letter-spacing="1.2" fill="#BBBBBB">{esc(lbl)}</text>')
        legend_x += max(96, len(lbl) * 6.8 + 24)

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def build_link_svg(eyebrow: str, label: str, accent: bool = False) -> str:
    W, H = 212, 44
    border = "#FF0A1E" if accent else "#242424"
    pip = "#FF0A1E" if accent else "#888888"
    eyebrow_color = "#FF4D5E" if accent else "#666666"
    bracket_r = "#FF0A1E" if accent else "#FFFFFF"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(label)}">
  <style>
    .mono {{ font-family: {MONO_STACK}; }}
  </style>
  <rect x="0" y="0" width="{W}" height="{H}" fill="#050505"/>
  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" fill="#09090B" stroke="{border}" stroke-width="1"/>
  <g stroke-width="1.2" fill="none">
    <path d="M1 10 V1 H10" stroke="#FFFFFF"/>
    <path d="M{W - 10} 1 H{W - 1} V10" stroke="{bracket_r}"/>
    <path d="M{W - 1} {H - 10} V{H - 1} H{W - 10}" stroke="#FFFFFF"/>
    <path d="M10 {H - 1} H1 V{H - 10}" stroke="{bracket_r}"/>
  </g>
  <rect x="12" y="19.5" width="5" height="5" fill="{pip}"/>
  <text class="mono" x="25" y="16.5" font-size="7.5" letter-spacing="1.6" fill="{eyebrow_color}">{esc(eyebrow)}</text>
  <text class="mono" x="25" y="31" font-size="10.2" font-weight="600" letter-spacing="1.4" fill="#FFFFFF">{esc(label)}</text>
  <text class="mono" x="{W - 12}" y="31" text-anchor="end" font-size="9" fill="{eyebrow_color}">-&gt;</text>
</svg>
'''


def build_footer_svg() -> str:
    W, H = 880, 50
    rng = random.Random(2026)
    glyphs = ["╔", "═", "╗", "║", "╚", "╝", "┼", "─"]
    pulse_row = []
    for x in range(20, W - 12, 24):
        dly = rng.random() * 5.0
        pulse_row.append(
            f'<text class="amb" style="animation-delay:{dly:.2f}s" x="{x}" y="42" fill="#1C1F26">{rng.choice(glyphs)}</text>'
        )

    ticks = " ".join(
        f"M{x} 1 V{8 if x == 440 else (6 if x % 80 == 0 else 4)}"
        for x in range(40, W, 40)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="EOF // JES-WIN-HAC-KER">
  <style>
    .mono {{ font-family: {MONO_STACK}; }}
    .matrix {{ font-family: {MONO_STACK}; font-size: 9px; text-anchor: middle; user-select: none; }}
    .pip {{ animation: pulse 2s ease-in-out infinite; }}
    .amb {{ animation: ambPulse 5.5s ease-in-out infinite; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    @keyframes ambPulse {{ 0%, 100% {{ opacity: 0.3; }} 50% {{ opacity: 1; }} }}
  </style>
  <rect x="0" y="0" width="{W}" height="{H}" fill="#050505"/>
  <rect x="0" y="0" width="{W}" height="1" fill="#1C1C1C"/>
  <path d="{ticks}" stroke="#2A2A2A" stroke-width="1" fill="none"/>
  <rect x="0" y="0" width="128" height="1" fill="#FF0A1E"/>
  <rect class="pip" x="14" y="18" width="5" height="5" fill="#FF0A1E"/>
  <text class="mono" x="28" y="24" font-size="9.5" letter-spacing="2" fill="#888888">EOF // {esc(USER.upper())}</text>
  <text class="mono" x="440" y="24" text-anchor="middle" font-size="8.5" letter-spacing="1.8" fill="#555555">TELEMETRY // AUTO-SYNC 6H</text>
  <text class="mono" x="866" y="24" text-anchor="end" font-size="9" letter-spacing="1.8" fill="#666666">STARK HUD SUBSTRATE // 0PX</text>
  <g class="matrix">
    {chr(10).join("    " + ln for ln in pulse_row)}
  </g>
</svg>
'''


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    stats = fetch_telemetry()

    (ASSETS / "hero-plate.svg").write_text(build_hero_svg(stats), encoding="utf-8")
    (ASSETS / "rail-dossiers.svg").write_text(
        build_rail_svg("SYS.01 // FEATURED DOSSIERS", "[04 ACTIVE]", accent_right=True),
        encoding="utf-8",
    )
    (ASSETS / "rail-arsenal.svg").write_text(
        build_rail_svg("SYS.02 // TECHNICAL ARSENAL", "[STACK MATRIX]", accent_right=False),
        encoding="utf-8",
    )
    (ASSETS / "rail-links.svg").write_text(
        build_rail_svg("SYS.03 // DIRECT UPLINKS", "[SIGNAL LOCKED]", accent_right=True),
        encoding="utf-8",
    )

    for idx, item in enumerate(DEFAULT_DOSSIERS):
        (ASSETS / f"dossier-{item['num']}.svg").write_text(
            build_dossier_svg(item, stats["repo_meta"], idx),
            encoding="utf-8",
        )

    (ASSETS / "arsenal-plate.svg").write_text(build_arsenal_svg(stats), encoding="utf-8")
    (ASSETS / "link-github.svg").write_text(
        build_link_svg("UPLINK // 01", "GITHUB", accent=False), encoding="utf-8"
    )
    (ASSETS / "link-htb.svg").write_text(
        build_link_svg("UPLINK // 02", "HACK THE BOX", accent=False), encoding="utf-8"
    )
    (ASSETS / "link-thm.svg").write_text(
        build_link_svg("UPLINK // 03", "TRYHACKME", accent=False), encoding="utf-8"
    )
    (ASSETS / "link-portfolio.svg").write_text(
        build_link_svg("UPLINK // 04", "PORTFOLIO", accent=True), encoding="utf-8"
    )
    (ASSETS / "footer-rail.svg").write_text(build_footer_svg(), encoding="utf-8")

    print(
        f"HUD generated for {USER}: commits={stats['commits']}, "
        f"repos={stats['public_repos']}, stars={stats['stars']}, top_lang={stats['top_lang']}"
    )


if __name__ == "__main__":
    main()
