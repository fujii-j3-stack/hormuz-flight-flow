#!/usr/bin/env python3
"""
Build the multi-day Scrollytelling site for GitHub Pages (index.html + data/packed_*.json)
and a compact (< 512 KB) inline preview HTML for Orca chat.
Light editorial theme + mobile-optimized responsive layout.
"""
import json
import os

WORKSPACE = r"C:\Users\jun\orca\workspaces\record\menhaden"
DATA_DIR = os.path.join(WORKSPACE, "data")
GEO_PATH = os.path.join(DATA_DIR, "hormuz_geo.json")
OUT_INDEX = os.path.join(WORKSPACE, "index.html")
SCRATCH_DIR = os.environ.get(
    "ORCA_CHAT_SCRATCH_DIR",
    r"C:\Users\jun\AppData\Roaming\orca\chat-scratch\3f32ab363559d9d03b732e6643c55fb5",
)
OUT_INLINE = os.path.join(SCRATCH_DIR, "hormuz-multiday-light-2026.html")

DAYS = [
    {"date": "2026-02-27", "short": "2/27", "tiny": "平時", "label": "平時（衝突前日）"},
    {"date": "2026-02-28", "short": "2/28", "tiny": "勃発", "label": "衝突勃発当日"},
    {"date": "2026-03-01", "short": "3/01", "tiny": "翌日", "label": "衝突翌日（回避）"},
    {"date": "2026-03-19", "short": "3/19", "tiny": "作戦", "label": "封鎖打開作戦"},
    {"date": "2026-06-18", "short": "6/18", "tiny": "停戦", "label": "停戦署名翌日"},
]

FEATURED_CALLSIGNS = {"VVPE661", "AXB195", "IGO65F", "KNE501", "KMF995", "MSR901"}


def compress_geo(geo, step_deg=0.03):
    out = []
    for c in geo["countries"]:
        rings = []
        for r in c["rings"]:
            sr = []
            for lo, la in r:
                lo2, la2 = round(lo, 2), round(la, 2)
                if not sr or abs(lo2 - sr[-1][0]) >= step_deg or abs(la2 - sr[-1][1]) >= step_deg:
                    sr.append([lo2, la2])
            if len(sr) >= 4:
                if sr[0] != sr[-1]:
                    sr.append(sr[0])
                flat = []
                for lo2, la2 in sr:
                    flat.append(int(round(lo2 * 100)))
                    flat.append(int(round(la2 * 100)))
                rings.append(flat)
        if rings:
            out.append({"i": c["iso"], "r": rings})
    return out


def pack_aircraft_list(aircraft_list, max_pts_normal=18, max_pts_special=40, min_dt_sec=90, sample_cap=None):
    src = aircraft_list
    if sample_cap and len(src) > sample_cap:
        specials = [a for a in src if a["mil"] or a["iran"] or (a.get("flight") in FEATURED_CALLSIGNS)]
        special_ids = {a["icao"] for a in specials}
        others = [a for a in src if a["icao"] not in special_ids]
        rem = max(0, sample_cap - len(specials))
        if len(others) > rem > 0:
            step = len(others) / rem
            others = [others[int(i * step)] for i in range(rem)]
        src = specials + others

    packed = []
    for a in src:
        pts = a["pts"]
        if len(pts) < 2:
            continue
        fl = a.get("flight") or ""
        is_feat = fl in FEATURED_CALLSIGNS
        is_spec = is_feat or a["mil"] or a["u_turn"]
        limit = max_pts_special if is_spec else max_pts_normal
        dt_req = 45 if is_spec else min_dt_sec

        chosen = [pts[0]]
        last_t, last_la, last_lo = pts[0][0], pts[0][1], pts[0][2]
        for p in pts[1:-1]:
            if (p[0] - last_t >= dt_req) or (abs(p[1] - last_la) >= 0.14) or (abs(p[2] - last_lo) >= 0.14):
                chosen.append(p)
                last_t, last_la, last_lo = p[0], p[1], p[2]
        if pts[-1][0] != chosen[-1][0]:
            chosen.append(pts[-1])

        if len(chosen) > limit:
            step = (len(chosen) - 1) / (limit - 1)
            chosen = [chosen[int(round(i * step))] for i in range(limit)]

        flat = []
        for p in chosen:
            flat.append(int(round(p[0] / 60)))
            flat.append(int(round(p[1] * 100)))
            flat.append(int(round(p[2] * 100)))

        flags = (
            (1 if a["core"] else 0)
            | (2 if a["iran"] else 0)
            | (4 if a["mil"] else 0)
            | (8 if a["low_nic"] else 0)
            | (16 if a["u_turn"] else 0)
            | (32 if is_feat else 0)
        )
        packed.append([a["icao"], fl, a.get("type") or "", a.get("reg") or "", flags, flat])
    return packed


SCROLLY_HTML = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>ホルムズ海峡 航空機フロー推移（2026年2月〜6月 ADS-B 実測）</title>
<style>
  *, *::before, *::after { box-sizing: border-box; }
  .hz-scope {
    --hz-bg: #f5f7fa;
    --hz-surface: #ffffff;
    --hz-surface-2: #f1f5f9;
    --hz-border: #dce3ed;
    --hz-text: #0f172a;
    --hz-body: #334155;
    --hz-muted: #64748b;
    --hz-blue: #0284c7;
    --hz-red: #e11d48;
    --hz-amber: #d97706;
    --hz-violet: #7c3aed;
    --hz-emerald: #059669;
    --hz-mono: ui-monospace, "Cascadia Code", "SFMono-Regular", Menlo, Consolas, monospace;
    --hz-sans: "Segoe UI", "Hiragino Kaku Gothic ProN", "Yu Gothic UI", system-ui, -apple-system, sans-serif;
  }
  html {
    scroll-behavior: smooth;
    -webkit-text-size-adjust: 100%;
  }
  body {
    margin: 0;
    padding: 0;
    background: #f5f7fa;
    color: #0f172a;
    font-family: "Segoe UI", "Hiragino Kaku Gothic ProN", "Yu Gothic UI", system-ui, -apple-system, sans-serif;
    font-size: 14px;
    line-height: 1.65;
  }
  .container {
    max-width: 1320px;
    margin: 0 auto;
    padding: 20px 18px 64px;
    color: var(--hz-text);
  }

  /* Minimal editorial header */
  .top-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--hz-border);
    margin-bottom: 16px;
  }
  .kicker {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-family: var(--hz-mono);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: var(--hz-blue);
    text-transform: uppercase;
  }
  .dot-live {
    width: 7px; height: 7px; border-radius: 50%; background: var(--hz-red); display: inline-block; flex-shrink: 0;
  }
  .sub-meta {
    font-size: 12px;
    color: var(--hz-muted);
    margin-top: 3px;
  }
  .bbox-tag {
    font-family: var(--hz-mono);
    font-size: 11px;
    color: var(--hz-muted);
  }

  /* Reusable HTML legend row */
  .chart-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 12px;
    font-size: 11px;
    color: var(--hz-body);
    margin-bottom: 8px;
  }
  .leg { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; font-weight: 600; }
  .sw { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
  .sw-sq { width: 8px; height: 8px; border-radius: 2px; display: inline-block; flex-shrink: 0; }

  /* Daily comparison chart section */
  .daily-card {
    background: var(--hz-surface);
    border: 1px solid var(--hz-border);
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 22px;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
  }
  .daily-head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 6px;
    margin-bottom: 8px;
  }
  .section-label {
    font-size: 13.5px;
    font-weight: 800;
    color: var(--hz-text);
  }
  .daily-hint {
    font-size: 11px;
    color: var(--hz-muted);
  }
  .daily-chart-wrap {
    width: 100%;
    height: 205px;
    position: relative;
  }
  canvas#dailyChart {
    width: 100%;
    height: 100%;
    display: block;
    cursor: pointer;
    touch-action: manipulation;
  }
  .daily-pills {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 8px;
    margin-top: 10px;
  }
  .day-pill {
    background: var(--hz-surface-2);
    border: 1px solid var(--hz-border);
    border-radius: 8px;
    padding: 8px 10px;
    cursor: pointer;
    text-align: left;
    color: var(--hz-text);
    transition: border-color 0.15s, background 0.15s, box-shadow 0.15s;
    -webkit-tap-highlight-color: transparent;
  }
  .day-pill:hover { background: #e8eef6; }
  .day-pill.active {
    background: #ffffff;
    border-color: var(--hz-blue);
    box-shadow: inset 0 0 0 1px var(--hz-blue), 0 2px 8px rgba(2,132,199,0.12);
  }
  .dp-date { font-family: var(--hz-mono); font-size: 11px; font-weight: 700; color: var(--hz-blue); }
  .dp-name { font-size: 12px; font-weight: 700; margin: 1px 0 4px; color: var(--hz-text); }
  .dp-nums {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 8px;
    font-size: 11px;
    color: var(--hz-muted);
    font-variant-numeric: tabular-nums;
  }
  .dp-nums strong { color: var(--hz-text); }

  /* Scrollytelling 2-column layout */
  .scrolly-grid {
    display: grid;
    grid-template-columns: minmax(300px, 38%) minmax(0, 62%);
    gap: 22px;
    align-items: start;
  }
  .story-col {
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding-bottom: 180px;
  }
  .step-card {
    background: var(--hz-surface);
    border: 1px solid var(--hz-border);
    border-left: 4px solid #cbd5e1;
    border-radius: 10px;
    padding: 16px;
    min-height: 228px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    opacity: 0.72;
    transition: opacity 0.22s, border-color 0.22s, box-shadow 0.22s;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .step-card:hover { opacity: 0.95; }
  .step-card.active {
    opacity: 1;
    border-color: #cbd5e1;
    border-left-color: var(--hz-blue);
    background: #ffffff;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
  }
  .step-card.alert-step.active { border-left-color: var(--hz-red); }
  .step-card.warn-step.active { border-left-color: var(--hz-amber); }
  .step-card.recover-step.active { border-left-color: var(--hz-emerald); }

  .step-tag {
    font-family: var(--hz-mono);
    font-size: 11px;
    font-weight: 700;
    color: var(--hz-blue);
    letter-spacing: 0.04em;
    margin-bottom: 5px;
  }
  .step-card.alert-step .step-tag { color: var(--hz-red); }
  .step-card.warn-step .step-tag { color: var(--hz-amber); }
  .step-card.recover-step .step-tag { color: var(--hz-emerald); }

  .step-title {
    margin: 0 0 7px;
    font-size: 15.5px;
    font-weight: 800;
    color: var(--hz-text);
    line-height: 1.35;
  }
  .step-body {
    margin: 0 0 12px;
    font-size: 13px;
    color: var(--hz-body);
  }
  .step-body code {
    font-family: var(--hz-mono);
    font-size: 11.5px;
    background: #eff6ff;
    color: #0369a1;
    border: 1px solid #dbeafe;
    padding: 0 4px;
    border-radius: 4px;
  }
  .step-metrics {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    padding-top: 10px;
    border-top: 1px solid #eef2f7;
  }
  .sm-item { font-variant-numeric: tabular-nums; }
  .sm-k { font-size: 10.5px; color: var(--hz-muted); }
  .sm-v { font-size: 14.5px; font-weight: 800; line-height: 1.25; color: var(--hz-text); }

  /* Sticky right visualization column */
  .sticky-col {
    position: sticky;
    top: 14px;
  }
  .stage {
    background: var(--hz-surface);
    border: 1px solid var(--hz-border);
    border-radius: 12px;
    padding: 12px;
    box-shadow: 0 8px 28px rgba(15, 23, 42, 0.07);
  }
  .stage-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-bottom: 8px;
  }
  .btn-row {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 5px;
    align-items: center;
  }
  .btn {
    background: #f1f5f9;
    color: #334155;
    border: 1px solid #d5dee9;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 30px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    font-family: var(--hz-sans);
    white-space: nowrap;
    -webkit-tap-highlight-color: transparent;
  }
  .btn:hover { background: #e2e8f0; color: #0f172a; }
  .btn.active { background: #0284c7; border-color: #0284c7; color: #ffffff; }
  .btn.warn.active { background: #d97706; border-color: #d97706; color: #ffffff; }
  .btn.danger.active { background: #e11d48; border-color: #e11d48; color: #ffffff; }
  .btn.mil.active { background: #7c3aed; border-color: #7c3aed; color: #ffffff; }

  .map-box {
    position: relative;
    width: 100%;
    height: 440px;
    border-radius: 8px;
    overflow: hidden;
    background: #dceaf7;
    border: 1px solid #cbd5e1;
  }
  canvas#mapCanvas {
    width: 100%;
    height: 100%;
    display: block;
    cursor: crosshair;
    touch-action: pan-y;
  }
  .hud-tl {
    position: absolute;
    top: 8px;
    left: 8px;
    background: rgba(255, 255, 255, 0.92);
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 6px 10px;
    pointer-events: none;
    backdrop-filter: blur(4px);
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.08);
  }
  .hud-date {
    font-family: var(--hz-mono);
    font-size: 10.5px;
    font-weight: 700;
    color: var(--hz-blue);
  }
  .hud-clock {
    font-family: var(--hz-mono);
    font-size: 16px;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.2;
  }
  .hud-counts {
    display: flex;
    gap: 8px;
    margin-top: 3px;
    font-size: 10.5px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }
  .hud-tr {
    position: absolute;
    top: 8px;
    right: 8px;
    max-width: 235px;
    background: rgba(255, 255, 255, 0.92);
    border: 1px solid #cbd5e1;
    border-left: 3px solid var(--hz-blue);
    border-radius: 6px;
    padding: 6px 9px;
    font-size: 11px;
    line-height: 1.38;
    color: #1e293b;
    pointer-events: none;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.08);
  }
  .map-footer-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 10px;
    margin-top: 7px;
    font-size: 10.5px;
    color: var(--hz-body);
  }
  .loading-pill {
    position: absolute;
    inset: 0;
    display: none;
    align-items: center;
    justify-content: center;
    background: rgba(255, 255, 255, 0.72);
    font-family: var(--hz-mono);
    font-size: 12px;
    font-weight: 700;
    color: var(--hz-blue);
    z-index: 10;
  }
  .tooltip {
    position: absolute;
    display: none;
    pointer-events: none;
    background: rgba(255, 255, 255, 0.97);
    border: 1px solid var(--hz-blue);
    border-radius: 6px;
    padding: 7px 10px;
    font-size: 11.5px;
    color: #0f172a;
    z-index: 20;
    min-width: 165px;
    max-width: 220px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.16);
  }
  .tooltip strong { color: var(--hz-blue); font-size: 12.5px; }

  .scrubber {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 7px;
  }
  .scrubber.hidden-ctrl {
    display: none;
  }
  input[type=range]#timeSlider {
    flex: 1;
    height: 24px;
    accent-color: var(--hz-blue);
    cursor: pointer;
  }
  .hourly-toggle-row {
    display: none;
    margin-top: 6px;
  }
  .hourly-panel {
    margin-top: 8px;
  }
  .hourly-wrap {
    height: 114px;
    width: 100%;
    background: #fafbfd;
    border: 1px solid var(--hz-border);
    border-radius: 8px;
    overflow: hidden;
  }
  canvas#hourlyChart {
    width: 100%;
    height: 100%;
    display: block;
    cursor: pointer;
    touch-action: manipulation;
  }
  .footnote {
    margin-top: 24px;
    padding-top: 12px;
    border-top: 1px solid var(--hz-border);
    font-size: 11.5px;
    color: var(--hz-muted);
  }

  /* ==================== MOBILE & TABLET OPTIMIZATION ==================== */
  @media (max-width: 980px) {
    .container {
      padding: 12px 12px 48px;
    }
    .bbox-tag { display: none; }
    .daily-card {
      padding: 12px;
      margin-bottom: 14px;
    }
    .daily-chart-wrap {
      height: 175px;
    }
    .daily-pills {
      display: flex;
      overflow-x: auto;
      gap: 8px;
      padding-bottom: 4px;
      scroll-snap-type: x mandatory;
      -webkit-overflow-scrolling: touch;
      scrollbar-width: none;
    }
    .daily-pills::-webkit-scrollbar { display: none; }
    .day-pill {
      flex: 0 0 148px;
      scroll-snap-align: start;
      padding: 8px 9px;
    }

    .scrolly-grid {
      grid-template-columns: 1fr;
      gap: 14px;
    }
    .sticky-col {
      order: -1;
      position: sticky;
      top: 0;
      z-index: 25;
      margin: 0 -12px;
      padding: 6px 8px 4px;
      background: linear-gradient(180deg, rgba(245,247,250,0.98) 88%, rgba(245,247,250,0));
    }
    .stage {
      padding: 8px;
      border-radius: 10px;
      box-shadow: 0 8px 22px rgba(15, 23, 42, 0.12);
    }
    .stage-bar {
      flex-wrap: nowrap;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
      scrollbar-width: none;
      margin-bottom: 6px;
      gap: 6px;
    }
    .stage-bar::-webkit-scrollbar { display: none; }
    .btn-row {
      flex-wrap: nowrap;
      flex-shrink: 0;
    }
    .btn {
      padding: 6px 10px;
      min-height: 32px;
      font-size: 11.5px;
    }
    .map-box {
      height: min(33vh, 245px);
      min-height: 195px;
    }
    .hud-tl {
      top: 6px;
      left: 6px;
      padding: 4px 7px;
    }
    .hud-date { font-size: 9.5px; }
    .hud-clock { font-size: 13px; }
    .hud-counts { font-size: 9.5px; gap: 6px; margin-top: 2px; }
    .hud-tr { display: none; }
    .map-footer-bar {
      margin-top: 5px;
      font-size: 10px;
    }
    #stageMetaCount { display: none; }

    .hourly-toggle-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .hourly-panel.mobile-collapsed {
      display: none;
    }
    .hourly-wrap {
      height: 92px;
    }

    .story-col {
      gap: 12px;
      padding-bottom: 36px;
    }
    .step-card {
      min-height: auto;
      padding: 14px;
      opacity: 0.88;
    }
    .step-title { font-size: 15px; }
    .step-body { font-size: 13px; margin-bottom: 10px; }
    .sm-v { font-size: 13.5px; }
  }
</style>
</head>
<body>
<div class="container hz-scope">
  <div class="top-meta">
    <div>
      <div class="kicker"><span class="dot-live"></span>ADS-B TRAJECTORY · STRAIT OF HORMUZ · FEB–JUN 2026</div>
      <div class="sub-meta">ADSB.lol 実測アーカイブ（5日計 365,981 機走査 / 周辺 延べ 6,291 機抽出）</div>
    </div>
    <div class="bbox-tag">BBOX: 20.5°–32.5°N, 45.5°–62.5°E</div>
  </div>

  <!-- Section 1: Multi-day comparison chart -->
  <div class="daily-card">
    <div class="daily-head">
      <div class="section-label">5日間の通過機数と GPS 精度低下率（NIC ≤ 4）</div>
      <div class="daily-hint">タップで該当ステップへ移動</div>
    </div>
    <div class="chart-legend">
      <span class="leg"><span class="sw-sq" style="background:#0284c7"></span>周辺空域</span>
      <span class="leg"><span class="sw-sq" style="background:#e11d48"></span>ホルムズ海峡コア</span>
      <span class="leg"><span class="sw-sq" style="background:#7c3aed"></span>イラン領空側</span>
      <span class="leg"><span class="sw" style="background:#d97706"></span>GPS低下率 (右軸%)</span>
    </div>
    <div class="daily-chart-wrap">
      <canvas id="dailyChart"></canvas>
    </div>
    <div class="daily-pills" id="dailyPills"></div>
  </div>

  <!-- Section 2: Scrollytelling -->
  <div class="scrolly-grid">
    <div class="story-col" id="storyCol">
      <article class="step-card active" data-step="0" data-date="2026-02-27" data-mode="alltracks" data-filter="all" data-min="720">
        <div>
          <div class="step-tag">01 · 2026-02-27 · BASELINE</div>
          <h2 class="step-title">衝突前日：世界屈指の幹線コリドー</h2>
          <p class="step-body">攻撃前日の2月27日、ホルムズ海峡・ペルシャ湾周辺では1日 1,967 機が通過。ドバイ・ドーハ・アブダビのハブ便に加え、欧州とアジアを結ぶ便がイラン領空（278 機）と海峡コア（1,070 機）を絶え間なく往来していました。GPS精度低下（低NIC）は全体の 7.8% に留まっています。</p>
        </div>
        <div class="step-metrics">
          <div class="sm-item"><div class="sm-k">周辺空域</div><div class="sm-v" style="color:var(--hz-blue)">1,967 機</div></div>
          <div class="sm-item"><div class="sm-k">海峡コア</div><div class="sm-v" style="color:var(--hz-red)">1,070 機</div></div>
          <div class="sm-item"><div class="sm-k">GPS低下率</div><div class="sm-v" style="color:var(--hz-amber)">7.8%</div></div>
        </div>
      </article>

      <article class="step-card alert-step" data-step="1" data-date="2026-02-28" data-mode="timelapse" data-filter="all" data-min="370" data-focus="VVPE661">
        <div>
          <div class="step-tag">02 · 2026-02-28 04:00–07:30 UTC · OUTBREAK</div>
          <h2 class="step-title">衝突勃発：90分で消えたイラン領空の航跡</h2>
          <p class="step-body">2月28日未明（03:39–04:48 UTC）、米軍の無人偵察機 RQ-4 Global Hawk（<code>VVPE661</code>）が海峡付近を飛行。その後 06:00 UTC を境に、イラン南部領空の通過機は 15分あたり 15機→7機→1機→0機 とわずか90分で空白化しました。</p>
        </div>
        <div class="step-metrics">
          <div class="sm-item"><div class="sm-k">06:00 イラン側</div><div class="sm-v" style="color:var(--hz-violet)">15 機</div></div>
          <div class="sm-item"><div class="sm-k">07:30 イラン側</div><div class="sm-v" style="color:var(--hz-red)">0 機</div></div>
          <div class="sm-item"><div class="sm-k">当日計（周辺）</div><div class="sm-v" style="color:var(--hz-blue)">1,296 機</div></div>
        </div>
      </article>

      <article class="step-card warn-step" data-step="2" data-date="2026-02-28" data-mode="timelapse" data-filter="uturn" data-min="545">
        <div>
          <div class="step-tag">03 · 2026-02-28 08:30–11:00 UTC · DISRUPTION</div>
          <h2 class="step-title">GPS精度低下の急増と民間機のUターン連鎖</h2>
          <p class="step-body">08:00〜09:00 UTC にかけて、GPS精度低下（低NIC ≤ 4）機が 16機/時→47機/時 へと約3倍に急増。湾岸や海峡へ向かっていた民間機（<code>AXB195</code>・<code>IGO65F</code>・<code>KNE501</code>・<code>MSR901</code> など計 82 機）が次々と空中で引き返しました。</p>
        </div>
        <div class="step-metrics">
          <div class="sm-item"><div class="sm-k">Uターン検出</div><div class="sm-v" style="color:var(--hz-red)">82 機</div></div>
          <div class="sm-item"><div class="sm-k">09h GPS低下</div><div class="sm-v" style="color:var(--hz-amber)">47 機/時</div></div>
          <div class="sm-item"><div class="sm-k">14h 海峡コア</div><div class="sm-v" style="color:var(--hz-blue)">4 機/時</div></div>
        </div>
      </article>

      <article class="step-card alert-step" data-step="3" data-date="2026-03-01" data-mode="alltracks" data-filter="all" data-min="720">
        <div>
          <div class="step-tag">04 · 2026-03-01 · FULL AVOIDANCE</div>
          <h2 class="step-title">衝突翌日：海峡コア -96.4%、イラン領空 -99.3%</h2>
          <p class="step-body">翌3月1日には空域の空白が全面化。ホルムズ海峡コア領域の通過機数は平時 1,070 機から <strong>38 機（-96.4%）</strong>、イラン領空側は 278 機から <strong>2 機（-99.3%）</strong> まで激減。残る便はサウジアラビア内陸部やオマーン南岸へ大きく迂回しています。</p>
        </div>
        <div class="step-metrics">
          <div class="sm-item"><div class="sm-k">周辺空域</div><div class="sm-v" style="color:var(--hz-blue)">438 機 (-78%)</div></div>
          <div class="sm-item"><div class="sm-k">海峡コア</div><div class="sm-v" style="color:var(--hz-red)">38 機 (-96%)</div></div>
          <div class="sm-item"><div class="sm-k">GPS低下率</div><div class="sm-v" style="color:var(--hz-amber)">42.2%</div></div>
        </div>
      </article>

      <article class="step-card warn-step" data-step="4" data-date="2026-03-19" data-mode="alltracks" data-filter="nic" data-min="720">
        <div>
          <div class="step-tag">05 · 2026-03-19 · STRAIT OPERATION</div>
          <h2 class="step-title">封鎖打開作戦当日：76.1% に GPS 精度低下</h2>
          <p class="step-body">米軍の封鎖打開作戦が始まった3月19日。周辺通過は 966 機（平時の約半分）まで戻ったもののイラン領空は依然 2 機のまま。特筆すべきは電子戦の影響で、<strong>抽出機体の 76.1%（735/966 機）</strong> で GPS 精度低下（NIC ≤ 4）が記録されました。</p>
        </div>
        <div class="step-metrics">
          <div class="sm-item"><div class="sm-k">周辺空域</div><div class="sm-v" style="color:var(--hz-blue)">966 機</div></div>
          <div class="sm-item"><div class="sm-k">イラン側</div><div class="sm-v" style="color:var(--hz-red)">2 機 (-99%)</div></div>
          <div class="sm-item"><div class="sm-k">GPS低下率</div><div class="sm-v" style="color:var(--hz-amber)">76.1%</div></div>
        </div>
      </article>

      <article class="step-card recover-step" data-step="5" data-date="2026-06-18" data-mode="alltracks" data-filter="all" data-min="720">
        <div>
          <div class="step-tag">06 · 2026-06-18 · CEASEFIRE REOPENING</div>
          <h2 class="step-title">停戦署名翌日：周辺 83% 回復も残る緊張</h2>
          <p class="step-body">6月17日の停戦正式署名の翌日、周辺空域は <strong>1,624 機（平時比 82.6%）</strong> まで回復し、海峡コアも 549 機、イラン側も 40 機が復帰。一方、GPS 精度低下率は <strong>71.1%（1,154 機）</strong> と高止まりし、軍用機も平時の2倍となる <strong>52 機</strong> が展開中です。</p>
        </div>
        <div class="step-metrics">
          <div class="sm-item"><div class="sm-k">周辺回復</div><div class="sm-v" style="color:var(--hz-emerald)">82.6%</div></div>
          <div class="sm-item"><div class="sm-k">軍用機</div><div class="sm-v" style="color:var(--hz-violet)">52 機 (2倍)</div></div>
          <div class="sm-item"><div class="sm-k">GPS低下率</div><div class="sm-v" style="color:var(--hz-amber)">71.1%</div></div>
        </div>
      </article>

      <article class="step-card" data-step="6" data-date="2026-06-18" data-mode="timelapse" data-filter="all" data-min="480">
        <div>
          <div class="step-tag">07 · EXPLORE</div>
          <h2 class="step-title">5日間の実測データを自由に比較・再生</h2>
          <p class="step-body">地図パネルの日付タブ・表示モード（全軌跡／24hタイムラプス）・フィルタを切り替えて、5日間の空域変化を自由に検証できます。タイムラプス再生時は地図上の機体をタップ／ホバーすると便名・機種が表示されます。</p>
        </div>
        <div class="step-metrics">
          <div class="sm-item"><div class="sm-k">総抽出機数</div><div class="sm-v" style="color:var(--hz-blue)">6,291 機</div></div>
          <div class="sm-item"><div class="sm-k">収録日数</div><div class="sm-v">5 日間</div></div>
          <div class="sm-item"><div class="sm-k">データ課金</div><div class="sm-v" style="color:var(--hz-emerald)">$0</div></div>
        </div>
      </article>
    </div>

    <!-- Sticky visualization panel -->
    <div class="sticky-col">
      <div class="stage">
        <div class="stage-bar">
          <div class="btn-row" id="dateTabs"></div>
          <div class="btn-row">
            <button class="btn active" id="btnAllTracks">全軌跡</button>
            <button class="btn" id="btnTimelapse">▶ 再生</button>
          </div>
        </div>
        <div class="stage-bar" style="margin-bottom:6px">
          <div class="btn-row">
            <button class="btn active" data-filter="all">全機体</button>
            <button class="btn warn" data-filter="nic">GPS低下</button>
            <button class="btn danger" data-filter="uturn">Uターン</button>
            <button class="btn mil" data-filter="mil">軍用機</button>
          </div>
          <span style="font-family:var(--hz-mono);font-size:11px;color:#64748b" id="stageMetaCount">--</span>
        </div>

        <div class="map-box">
          <canvas id="mapCanvas"></canvas>
          <div class="loading-pill" id="loadingPill">Loading...</div>
          <div class="hud-tl">
            <div class="hud-date" id="hudDate">2026-02-27 · 平時（衝突前日）</div>
            <div class="hud-clock" id="hudClock">ALL DAY TRACKS</div>
            <div class="hud-counts">
              <span style="color:var(--hz-blue)" id="hudC1">周辺: --</span>
              <span style="color:var(--hz-red)" id="hudC2">コア: --</span>
              <span style="color:var(--hz-amber)" id="hudC3">低NIC: --</span>
            </div>
          </div>
          <div class="hud-tr" id="hudNote">5日間の実測軌跡を比較中</div>
          <div class="tooltip" id="tooltip"></div>
        </div>

        <div class="map-footer-bar">
          <div class="chart-legend" style="margin:0;gap:4px 10px;font-size:10.5px">
            <span class="leg"><span class="sw" style="background:#0284c7"></span>通常機</span>
            <span class="leg"><span class="sw" style="background:#d97706"></span>GPS低下</span>
            <span class="leg"><span class="sw" style="background:#e11d48"></span>Uターン</span>
            <span class="leg"><span class="sw" style="background:#7c3aed"></span>軍用機</span>
          </div>
          <div class="hourly-toggle-row" style="margin:0">
            <button class="btn" id="btnToggleHourly" style="padding:3px 8px;min-height:26px;font-size:10.5px">24h推移 ▾</button>
          </div>
        </div>

        <div class="scrubber hidden-ctrl" id="scrubber">
          <button class="btn active" id="btnPlay" style="min-width:34px">❚❚</button>
          <button class="btn" id="btnSpeed" style="min-width:38px">3x</button>
          <input type="range" id="timeSlider" min="0" max="1439" value="480" step="1">
          <span style="font-family:var(--hz-mono);font-size:11px;color:#475569;min-width:60px;text-align:right" id="sliderTime">08:00 UTC</span>
        </div>

        <div class="hourly-panel mobile-collapsed" id="hourlyPanel">
          <div class="chart-legend" style="margin:0 0 4px 0;font-size:10px;gap:4px 10px">
            <span class="leg" id="hourlyDateLbl" style="color:#64748b;font-family:var(--hz-mono)">2026-02-27 (UTC)</span>
            <span class="leg"><span class="sw-sq" style="background:#0284c7"></span>周辺</span>
            <span class="leg"><span class="sw-sq" style="background:#e11d48"></span>コア</span>
            <span class="leg"><span class="sw-sq" style="background:#7c3aed"></span>イラン側</span>
            <span class="leg"><span class="sw-sq" style="background:#d97706"></span>低NIC</span>
          </div>
          <div class="hourly-wrap">
            <canvas id="hourlyChart"></canvas>
          </div>
        </div>
      </div>
    </div>
  </div>

  <div class="footnote">
    出典: ADSB.lol globe_history_2026 (v2026.02.27 / 02.28 / 03.01 / 03.19 / 06.18, ODbL 1.0) · 地図境界: Natural Earth 50m。地上 ADS-B 受信局ベースのため、イラン内陸部など受信局密度の低いエリアでは軌跡が途切れる場合があります。低NIC（NIC ≤ 4）はナビゲーション整合性カテゴリ低下を示す指標です。
  </div>
</div>

<script>
const BOOT = __BOOT_DATA__;
const LON_MIN = 45.5, LON_MAX = 62.5;
const LAT_MIN = 20.5, LAT_MAX = 32.5;
const CORE_BOX = [25.2, 27.4, 54.5, 57.5];

const CITIES = [
  { name: "Dubai", lat: 25.25, lon: 55.36, major: true },
  { name: "Doha", lat: 25.27, lon: 51.61, major: true },
  { name: "Abu Dhabi", lat: 24.43, lon: 54.65, major: false },
  { name: "Muscat", lat: 23.59, lon: 58.28, major: true },
  { name: "Bandar Abbas", lat: 27.22, lon: 56.38, iran: true, major: true },
  { name: "Shiraz", lat: 29.54, lon: 52.59, iran: true, major: false },
  { name: "Kuwait", lat: 29.23, lon: 47.97, major: false },
  { name: "Riyadh", lat: 24.96, lon: 46.70, major: false },
];

const dayCache = {};
let activeDate = "2026-02-27";
let mode = "alltracks";
let filter = "all";
let curMin = 720;
let playing = true;
let speedIdx = 1;
const SPEEDS = [1, 3, 6];
let focusCallsign = null;
let lastScreenPoints = [];
let scrollyObserver = null;

const dailyCanvas = document.getElementById("dailyChart");
const dailyCtx = dailyCanvas.getContext("2d");
const mapCanvas = document.getElementById("mapCanvas");
const mapCtx = mapCanvas.getContext("2d");
const hourlyCanvas = document.getElementById("hourlyChart");
const hourlyCtx = hourlyCanvas.getContext("2d");
const slider = document.getElementById("timeSlider");
const tooltip = document.getElementById("tooltip");
const loadingPill = document.getElementById("loadingPill");

function isMobile() {
  return window.innerWidth <= 980;
}

function getDayMeta(dateStr) {
  return BOOT.days.find(d => d.date === dateStr) || BOOT.days[0];
}

async function loadDay(dateStr) {
  if (dayCache[dateStr]) return dayCache[dateStr];
  if (BOOT.inlineDays && BOOT.inlineDays[dateStr]) {
    dayCache[dateStr] = BOOT.inlineDays[dateStr];
    return dayCache[dateStr];
  }
  loadingPill.style.display = "flex";
  try {
    const resp = await fetch(`data/packed_${dateStr}.json`);
    const json = await resp.json();
    dayCache[dateStr] = json;
    return json;
  } finally {
    loadingPill.style.display = "none";
  }
}

function fmtTime(m) {
  const mm = Math.max(0, Math.min(1439, Math.floor(m)));
  return `${String(Math.floor(mm / 60)).padStart(2, "0")}:${String(mm % 60).padStart(2, "0")}`;
}

function proj(lon, lat, w, h) {
  const cosLat = Math.cos(26.5 * Math.PI / 180);
  const geoW = (LON_MAX - LON_MIN) * cosLat;
  const geoH = (LAT_MAX - LAT_MIN);
  const scale = Math.min(w / geoW, h / geoH);
  const ox = (w - geoW * scale) * 0.5;
  const oy = (h - geoH * scale) * 0.5;
  return [ox + (lon - LON_MIN) * cosLat * scale, oy + (LAT_MAX - lat) * scale];
}

function resizeAll() {
  const dpr = window.devicePixelRatio || 1;
  for (const cv of [dailyCanvas, mapCanvas, hourlyCanvas]) {
    const r = cv.getBoundingClientRect();
    if (r.width > 0 && r.height > 0) {
      cv.width = Math.max(1, Math.floor(r.width * dpr));
      cv.height = Math.max(1, Math.floor(r.height * dpr));
    }
  }
}

function matchesFilter(ac) {
  const f = ac[4];
  if (filter === "nic") return (f & 8) !== 0;
  if (filter === "uturn") return (f & 16) !== 0;
  if (filter === "mil") return (f & 4) !== 0;
  return true;
}

function drawDailyChart() {
  const dpr = window.devicePixelRatio || 1;
  const w = dailyCanvas.width / dpr;
  const h = dailyCanvas.height / dpr;
  if (w < 10 || h < 10) return;

  const narrow = w < 520;
  dailyCtx.save();
  dailyCtx.scale(dpr, dpr);
  dailyCtx.clearRect(0, 0, w, h);

  const padL = narrow ? 34 : 44;
  const padR = narrow ? 34 : 44;
  const padT = 18;
  const padB = narrow ? 32 : 28;
  const pw = w - padL - padR;
  const ph = h - padT - padB;
  const days = BOOT.days;
  const maxVal = 2100;

  dailyCtx.strokeStyle = "#e2e8f0";
  dailyCtx.lineWidth = 1;
  dailyCtx.font = narrow ? "9.5px ui-monospace, monospace" : "10.5px ui-monospace, monospace";
  dailyCtx.fillStyle = "#64748b";
  for (let v = 0; v <= 2000; v += 500) {
    const y = padT + ph * (1 - v / maxVal);
    dailyCtx.beginPath(); dailyCtx.moveTo(padL, y); dailyCtx.lineTo(w - padR, y); dailyCtx.stroke();
    dailyCtx.fillText(narrow && v >= 1000 ? `${v/1000}k` : String(v), 4, y + 3);
  }
  dailyCtx.fillStyle = "#d97706";
  for (let p = 0; p <= 100; p += 50) {
    const y = padT + ph * (1 - p / 100);
    dailyCtx.fillText(`${p}%`, w - padR + 4, y + 3);
  }

  const slotW = pw / days.length;
  const barW = Math.max(6, Math.min(22, (slotW - (narrow ? 12 : 24)) / 3));

  days.forEach((d, idx) => {
    const cx = padL + slotW * (idx + 0.5);
    if (d.date === activeDate) {
      dailyCtx.fillStyle = "rgba(2, 132, 199, 0.08)";
      dailyCtx.fillRect(padL + slotW * idx + 3, padT, slotW - 6, ph);
    }

    const vals = [
      { v: d.total, c: "#0284c7" },
      { v: d.core,  c: "#e11d48" },
      { v: d.iran,  c: "#7c3aed" },
    ];
    vals.forEach((item, bi) => {
      const bx = cx + (bi - 1.5) * (barW + 1.5) + 1;
      const bh = (item.v / maxVal) * ph;
      dailyCtx.fillStyle = item.c;
      dailyCtx.fillRect(bx, padT + ph - bh, barW, bh);
    });

    dailyCtx.fillStyle = d.date === activeDate ? "#0f172a" : "#64748b";
    dailyCtx.textAlign = "center";
    if (narrow) {
      dailyCtx.font = d.date === activeDate ? "700 10.5px ui-monospace, monospace" : "600 10px ui-monospace, monospace";
      dailyCtx.fillText(d.short, cx, h - 16);
      dailyCtx.font = "600 9.5px system-ui, sans-serif";
      dailyCtx.fillStyle = "#64748b";
      dailyCtx.fillText(d.tiny, cx, h - 4);
    } else {
      dailyCtx.font = d.date === activeDate ? "700 11.5px system-ui, sans-serif" : "600 11px system-ui, sans-serif";
      dailyCtx.fillText(`${d.short} ${d.label}`, cx, h - 8);
    }
  });

  // Low-NIC % line
  dailyCtx.beginPath();
  days.forEach((d, idx) => {
    const cx = padL + slotW * (idx + 0.5);
    const y = padT + ph * (1 - d.nic_pct / 100);
    if (idx === 0) dailyCtx.moveTo(cx, y);
    else dailyCtx.lineTo(cx, y);
  });
  dailyCtx.strokeStyle = "#d97706";
  dailyCtx.lineWidth = 2.2;
  dailyCtx.stroke();

  days.forEach((d, idx) => {
    const cx = padL + slotW * (idx + 0.5);
    const y = padT + ph * (1 - d.nic_pct / 100);
    dailyCtx.fillStyle = "#ffffff";
    dailyCtx.beginPath(); dailyCtx.arc(cx, y, narrow ? 3.5 : 4.2, 0, Math.PI * 2); dailyCtx.fill();
    dailyCtx.strokeStyle = "#d97706";
    dailyCtx.lineWidth = 2;
    dailyCtx.stroke();
    dailyCtx.fillStyle = "#b45309";
    dailyCtx.font = narrow ? "700 9.5px ui-monospace, monospace" : "700 10.5px ui-monospace, monospace";
    dailyCtx.textAlign = "center";
    dailyCtx.fillText(`${Math.round(d.nic_pct)}%`, cx, y - 7);
  });

  dailyCtx.restore();
}

function drawTextHalo(ctx, text, x, y, fill, halo) {
  ctx.lineWidth = 3;
  ctx.strokeStyle = halo || "rgba(255,255,255,0.88)";
  ctx.lineJoin = "round";
  ctx.strokeText(text, x, y);
  ctx.fillStyle = fill;
  ctx.fillText(text, x, y);
}

function drawBaseMap(ctx, w, h) {
  const compact = w < 460;
  // Bright editorial sea
  ctx.fillStyle = "#d8e9f8";
  ctx.fillRect(0, 0, w, h);

  // Subtle graticule
  ctx.strokeStyle = "rgba(15, 23, 42, 0.055)";
  ctx.lineWidth = 1;
  for (let lo = 46; lo <= 62; lo += 2) {
    const [x1, y1] = proj(lo, LAT_MIN, w, h);
    const [x2, y2] = proj(lo, LAT_MAX, w, h);
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  }
  for (let la = 22; la <= 32; la += 2) {
    const [x1, y1] = proj(LON_MIN, la, w, h);
    const [x2, y2] = proj(LON_MAX, la, w, h);
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  }

  // Country polygons
  for (const c of BOOT.geo) {
    const isIran = c.i === "IRN";
    ctx.fillStyle = isIran ? "#f8e8ec" : "#f4f2ec";
    ctx.strokeStyle = isIran ? "rgba(225, 29, 72, 0.48)" : "#b6c2d1";
    ctx.lineWidth = isIran ? 1.25 : 0.9;
    for (const flat of c.r) {
      ctx.beginPath();
      for (let i = 0; i < flat.length; i += 2) {
        const [x, y] = proj(flat[i] / 100, flat[i + 1] / 100, w, h);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  }

  // Strait of Hormuz core box
  const [cx1, cy1] = proj(CORE_BOX[2], CORE_BOX[1], w, h);
  const [cx2, cy2] = proj(CORE_BOX[3], CORE_BOX[0], w, h);
  ctx.save();
  ctx.setLineDash([4, 3]);
  ctx.strokeStyle = "rgba(225, 29, 72, 0.65)";
  ctx.fillStyle = "rgba(225, 29, 72, 0.06)";
  ctx.lineWidth = 1.2;
  ctx.fillRect(cx1, cy1, cx2 - cx1, cy2 - cy1);
  ctx.strokeRect(cx1, cy1, cx2 - cx1, cy2 - cy1);
  ctx.restore();

  ctx.save();
  ctx.font = compact ? "700 9.5px system-ui, sans-serif" : "700 11px system-ui, sans-serif";
  const [ix, iy] = proj(54.2, 29.9, w, h);
  drawTextHalo(ctx, compact ? "IRAN" : "IRAN AIRSPACE", ix - (compact ? 14 : 45), iy, "rgba(190, 18, 60, 0.85)");
  drawTextHalo(ctx, compact ? "CORE" : "STRAIT CORE", cx1 + 3, cy1 - 4, "#be123c");

  ctx.font = compact ? "600 9px system-ui, sans-serif" : "600 10px system-ui, sans-serif";
  for (const city of CITIES) {
    if (compact && !city.major) continue;
    const [x, y] = proj(city.lon, city.lat, w, h);
    ctx.fillStyle = city.iran ? "#be123c" : "#334155";
    ctx.beginPath(); ctx.arc(x, y, city.major ? 2.4 : 1.8, 0, Math.PI * 2); ctx.fill();
    drawTextHalo(ctx, city.name, x + 4, y + 3, city.iran ? "#9f1239" : "#334155");
  }
  ctx.restore();
}

function drawDayTracks(ctx, w, h, dayData) {
  lastScreenPoints = [];
  let drawn = 0;
  for (const ac of dayData.aircraft) {
    if (!matchesFilter(ac)) continue;
    const pts = ac[5];
    const flags = ac[4];
    const isMil = (flags & 4) !== 0;
    const isLowNic = (flags & 8) !== 0;

    ctx.beginPath();
    let prevLo = null, prevLa = null;
    for (let i = 0; i < pts.length; i += 3) {
      const la = pts[i + 1] / 100, lo = pts[i + 2] / 100;
      const [x, y] = proj(lo, la, w, h);
      if (i === 0 || (prevLo !== null && (Math.abs(lo - prevLo) > 2.2 || Math.abs(la - prevLa) > 2.2))) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }
      prevLo = lo; prevLa = la;
    }

    if (isMil) {
      ctx.strokeStyle = filter === "mil" ? "rgba(124,58,237,0.88)" : "rgba(124,58,237,0.58)";
      ctx.lineWidth = filter === "mil" ? 1.8 : 1.15;
    } else if (filter === "nic") {
      ctx.strokeStyle = "rgba(217,119,6,0.38)";
      ctx.lineWidth = 1.05;
    } else if (filter === "uturn") {
      ctx.strokeStyle = "rgba(225,29,72,0.62)";
      ctx.lineWidth = 1.25;
    } else if (isLowNic) {
      ctx.strokeStyle = "rgba(217,119,6,0.28)";
      ctx.lineWidth = 0.9;
    } else {
      ctx.strokeStyle = "rgba(2,132,199,0.26)";
      ctx.lineWidth = 0.9;
    }
    ctx.stroke();
    drawn++;
  }
  document.getElementById("stageMetaCount").textContent = `${drawn} 軌跡`;
}

function drawDayTimelapse(ctx, w, h, dayData) {
  lastScreenPoints = [];
  const trailMins = 28;
  let active = 0, core = 0, lowNic = 0;

  for (const ac of dayData.aircraft) {
    const fl = ac[1];
    const isFocus = focusCallsign && fl === focusCallsign;
    if (!isFocus && !matchesFilter(ac)) continue;

    const pts = ac[5];
    const tStart = pts[0], tEnd = pts[pts.length - 3];
    const flags = ac[4];

    if (isFocus) {
      ctx.beginPath();
      for (let i = 0; i < pts.length; i += 3) {
        const [x, y] = proj(pts[i + 2] / 100, pts[i + 1] / 100, w, h);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = "rgba(15, 23, 42, 0.35)";
      ctx.lineWidth = 2.0;
      ctx.stroke();
    }

    if (curMin < tStart || curMin > tEnd + 6) continue;

    let curLat = null, curLon = null;
    const trail = [];
    for (let i = 0; i < pts.length; i += 3) {
      const t = pts[i], la = pts[i + 1] / 100, lo = pts[i + 2] / 100;
      if (t >= curMin - trailMins && t <= curMin) trail.push([lo, la]);
      if (i + 3 < pts.length) {
        const tn = pts[i + 3];
        if (t <= curMin && curMin <= tn) {
          const r = tn > t ? (curMin - t) / (tn - t) : 0;
          const lan = pts[i + 4] / 100, lon = pts[i + 5] / 100;
          if (Math.abs(lan - la) < 2.5 && Math.abs(lon - lo) < 2.5) {
            curLat = la + (lan - la) * r;
            curLon = lo + (lon - lo) * r;
            trail.push([curLon, curLat]);
          }
          break;
        }
      }
    }
    if (curLat === null) {
      if (curMin >= tEnd && curMin <= tEnd + 6) {
        curLat = pts[pts.length - 2] / 100;
        curLon = pts[pts.length - 1] / 100;
      } else continue;
    }

    active++;
    if (curLat >= CORE_BOX[0] && curLat <= CORE_BOX[1] && curLon >= CORE_BOX[2] && curLon <= CORE_BOX[3]) core++;
    if (flags & 8) lowNic++;

    const isMil = (flags & 4) !== 0;
    const isUturn = (flags & 16) !== 0;
    const isLowNic = (flags & 8) !== 0;

    let color = "#0284c7", trailColor = "rgba(2,132,199,0.52)";
    if (isMil) { color = "#7c3aed"; trailColor = "rgba(124,58,237,0.82)"; }
    else if (isUturn) { color = "#e11d48"; trailColor = "rgba(225,29,72,0.75)"; }
    else if (isLowNic) { color = "#d97706"; trailColor = "rgba(217,119,6,0.68)"; }
    if (isFocus) { color = "#0f172a"; trailColor = "#e11d48"; }

    if (trail.length >= 2) {
      ctx.beginPath();
      let started = false, pLo = null, pLa = null;
      for (const [lo, la] of trail) {
        const [x, y] = proj(lo, la, w, h);
        if (!started || (pLo !== null && (Math.abs(lo - pLo) > 2.2 || Math.abs(la - pLa) > 2.2))) {
          ctx.moveTo(x, y); started = true;
        } else ctx.lineTo(x, y);
        pLo = lo; pLa = la;
      }
      ctx.strokeStyle = trailColor;
      ctx.lineWidth = isFocus ? 2.5 : (isMil || isUturn ? 1.55 : 1.1);
      ctx.stroke();
    }

    const [px, py] = proj(curLon, curLat, w, h);
    ctx.fillStyle = color;
    ctx.beginPath(); ctx.arc(px, py, isFocus ? 4.4 : (isMil || isUturn ? 2.8 : 2.1), 0, Math.PI * 2); ctx.fill();
    if (isFocus || isMil) {
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 1.2;
      ctx.stroke();
    }

    if (isFocus || (isMil && w >= 420)) {
      ctx.font = "700 9.5px ui-monospace, monospace";
      drawTextHalo(ctx, fl || ac[0], px + 5, py - 4, "#0f172a");
    }
    lastScreenPoints.push({ x: px, y: py, ac, lat: curLat, lon: curLon });
  }

  document.getElementById("hudC1").textContent = `表示: ${active}`;
  document.getElementById("hudC2").textContent = `コア: ${core}`;
  document.getElementById("hudC3").textContent = `低NIC: ${lowNic}`;
  document.getElementById("stageMetaCount").textContent = `同時 ${active}機`;
}

function drawHourlyChart(meta) {
  const panel = document.getElementById("hourlyPanel");
  if (getComputedStyle(panel).display === "none") return;
  const dpr = window.devicePixelRatio || 1;
  const w = hourlyCanvas.width / dpr;
  const h = hourlyCanvas.height / dpr;
  if (w < 10 || h < 10) return;

  hourlyCtx.save();
  hourlyCtx.scale(dpr, dpr);
  hourlyCtx.fillStyle = "#fafbfd";
  hourlyCtx.fillRect(0, 0, w, h);

  const padL = 30, padR = 10, padT = 8, padB = 18;
  const pw = w - padL - padR;
  const ph = h - padT - padB;
  const q15 = meta.q15;
  const hourly = meta.hourly;
  const maxR = 260;

  hourlyCtx.strokeStyle = "#e2e8f0";
  hourlyCtx.font = "9.5px ui-monospace, monospace";
  hourlyCtx.fillStyle = "#64748b";
  for (let v = 0; v <= 200; v += 100) {
    const y = padT + ph * (1 - v / maxR);
    hourlyCtx.beginPath(); hourlyCtx.moveTo(padL, y); hourlyCtx.lineTo(w - padR, y); hourlyCtx.stroke();
    hourlyCtx.fillText(String(v), 4, y + 3);
  }
  const stepH = w < 420 ? 6 : 4;
  for (let hr = 0; hr <= 24; hr += stepH) {
    const x = padL + (hr / 24) * pw;
    hourlyCtx.fillText(`${String(hr).padStart(2, "0")}h`, x - 7, h - 4);
  }

  const bw = pw / 24;
  for (const hr of hourly) {
    const x = padL + hr.hour_utc * bw + 1.5;
    const bh = Math.min(1, hr.low_nic / 180) * ph;
    hourlyCtx.fillStyle = "rgba(217,119,6,0.24)";
    hourlyCtx.fillRect(x, padT + ph - bh, Math.max(2, bw - 3), bh);
  }

  function line(key, stroke, fill) {
    hourlyCtx.beginPath();
    q15.forEach((d, i) => {
      const x = padL + (i / 95) * pw;
      const y = padT + ph * (1 - Math.min(maxR, d[key]) / maxR);
      if (i === 0) hourlyCtx.moveTo(x, y); else hourlyCtx.lineTo(x, y);
    });
    hourlyCtx.strokeStyle = stroke;
    hourlyCtx.lineWidth = 1.6;
    hourlyCtx.stroke();
    if (fill) {
      hourlyCtx.lineTo(padL + pw, padT + ph);
      hourlyCtx.lineTo(padL, padT + ph);
      hourlyCtx.closePath();
      hourlyCtx.fillStyle = fill;
      hourlyCtx.fill();
    }
  }
  line("region", "#0284c7", "rgba(2,132,199,0.10)");
  line("core", "#e11d48", "rgba(225,29,72,0.12)");
  line("iran", "#7c3aed", null);

  if (mode === "timelapse") {
    const cx = padL + (curMin / 1440) * pw;
    hourlyCtx.strokeStyle = "#0f172a";
    hourlyCtx.lineWidth = 1.5;
    hourlyCtx.beginPath(); hourlyCtx.moveTo(cx, padT); hourlyCtx.lineTo(cx, padT + ph); hourlyCtx.stroke();
  }
  hourlyCtx.restore();
}

function render() {
  const meta = getDayMeta(activeDate);
  const dpr = window.devicePixelRatio || 1;
  const w = mapCanvas.width / dpr;
  const h = mapCanvas.height / dpr;

  mapCtx.save();
  mapCtx.scale(dpr, dpr);
  drawBaseMap(mapCtx, w, h);

  const dayData = dayCache[activeDate];
  document.getElementById("hudDate").textContent = `${meta.date} · ${meta.label}`;
  document.getElementById("hourlyDateLbl").textContent = `${meta.date} (UTC)`;
  document.getElementById("hudNote").textContent =
    filter === "nic" ? `${meta.date}: GPS精度低下（NIC≤4） ${meta.low_nic}機 (${meta.nic_pct.toFixed(1)}%)` :
    filter === "uturn" ? `${meta.date}: Uターン検出 ${meta.u_turn}機` :
    filter === "mil" ? `${meta.date}: 軍用機 ${meta.mil}機` :
    `${meta.date}: 周辺 ${meta.total}機 / コア ${meta.core}機 / イラン側 ${meta.iran}機`;

  if (dayData) {
    if (mode === "alltracks") {
      drawDayTracks(mapCtx, w, h, dayData);
      document.getElementById("hudClock").textContent = "24H ALL TRACKS";
      document.getElementById("hudC1").textContent = `周辺:${meta.total}`;
      document.getElementById("hudC2").textContent = `コア:${meta.core}`;
      document.getElementById("hudC3").textContent = `低NIC:${meta.nic_pct.toFixed(0)}%`;
    } else {
      drawDayTimelapse(mapCtx, w, h, dayData);
      document.getElementById("hudClock").textContent = `${fmtTime(curMin)} UTC`;
      document.getElementById("sliderTime").textContent = `${fmtTime(curMin)} UTC`;
      slider.value = Math.floor(curMin);
    }
  }
  mapCtx.restore();

  drawHourlyChart(meta);
  drawDailyChart();
}

async function selectState(opts) {
  if (opts.date) activeDate = opts.date;
  if (opts.mode) mode = opts.mode;
  if (opts.filter) filter = opts.filter;
  if (typeof opts.min === "number") curMin = opts.min;
  focusCallsign = opts.focus || null;

  document.querySelectorAll("#dateTabs .btn").forEach(b => b.classList.toggle("active", b.dataset.date === activeDate));
  document.querySelectorAll("#dailyPills .day-pill").forEach(p => p.classList.toggle("active", p.dataset.date === activeDate));
  document.getElementById("btnAllTracks").classList.toggle("active", mode === "alltracks");
  document.getElementById("btnTimelapse").classList.toggle("active", mode === "timelapse");
  document.getElementById("scrubber").classList.toggle("hidden-ctrl", mode !== "timelapse");
  document.querySelectorAll("[data-filter]").forEach(b => b.classList.toggle("active", b.dataset.filter === filter));

  render();
  await loadDay(activeDate);
  render();
}

function buildNavUI() {
  const tabs = document.getElementById("dateTabs");
  const pills = document.getElementById("dailyPills");
  BOOT.days.forEach((d) => {
    const b = document.createElement("button");
    b.className = "btn" + (d.date === activeDate ? " active" : "");
    b.dataset.date = d.date;
    b.textContent = d.short;
    b.onclick = () => selectState({ date: d.date });
    tabs.appendChild(b);

    const p = document.createElement("button");
    p.className = "day-pill" + (d.date === activeDate ? " active" : "");
    p.dataset.date = d.date;
    p.innerHTML = `
      <div class="dp-date">${d.date}</div>
      <div class="dp-name">${d.label}</div>
      <div class="dp-nums">
        <span>周辺 <strong>${d.total}</strong></span>
        <span>コア <strong style="color:var(--hz-red)">${d.core}</strong></span>
        <span>低NIC <strong style="color:var(--hz-amber)">${d.nic_pct.toFixed(0)}%</strong></span>
      </div>
    `;
    p.onclick = () => {
      const targetStep = document.querySelector(`.step-card[data-date="${d.date}"]`);
      if (targetStep) targetStep.scrollIntoView({ behavior: "smooth", block: "center" });
      selectState({ date: d.date });
    };
    pills.appendChild(p);
  });
}

function setupScrolly() {
  if (scrollyObserver) scrollyObserver.disconnect();
  const cards = Array.from(document.querySelectorAll(".step-card"));
  cards.forEach(c => {
    c.onclick = () => activateCard(c);
  });
  const margin = isMobile() ? "-44% 0px -18% 0px" : "-32% 0px -38% 0px";
  scrollyObserver = new IntersectionObserver((entries) => {
    let best = null;
    for (const e of entries) {
      if (e.isIntersecting && (!best || e.intersectionRatio > best.intersectionRatio)) {
        best = e;
      }
    }
    if (best) activateCard(best.target);
  }, { rootMargin: margin, threshold: [0.1, 0.35, 0.65] });

  cards.forEach(c => scrollyObserver.observe(c));
}

function activateCard(card) {
  document.querySelectorAll(".step-card").forEach(c => c.classList.remove("active"));
  card.classList.add("active");
  selectState({
    date: card.dataset.date,
    mode: card.dataset.mode,
    filter: card.dataset.filter,
    min: Number(card.dataset.min || 480),
    focus: card.dataset.focus || null,
  });
}

document.getElementById("btnAllTracks").onclick = () => selectState({ mode: "alltracks" });
document.getElementById("btnTimelapse").onclick = () => selectState({ mode: "timelapse" });
document.querySelectorAll("[data-filter]").forEach(b => {
  b.onclick = () => selectState({ filter: b.dataset.filter });
});
document.getElementById("btnPlay").onclick = () => {
  playing = !playing;
  const b = document.getElementById("btnPlay");
  b.textContent = playing ? "❚❚" : "▶";
  b.classList.toggle("active", playing);
};
document.getElementById("btnSpeed").onclick = () => {
  speedIdx = (speedIdx + 1) % SPEEDS.length;
  document.getElementById("btnSpeed").textContent = `${SPEEDS[speedIdx]}x`;
};
slider.oninput = () => {
  curMin = Number(slider.value);
  if (mode !== "timelapse") selectState({ mode: "timelapse" });
  render();
};

document.getElementById("btnToggleHourly").onclick = () => {
  const panel = document.getElementById("hourlyPanel");
  const collapsed = panel.classList.toggle("mobile-collapsed");
  document.getElementById("btnToggleHourly").textContent = collapsed ? "24h推移 ▾" : "24h推移 ▴";
  if (!collapsed) {
    resizeAll();
    render();
  }
};

hourlyCanvas.addEventListener("click", (e) => {
  const r = hourlyCanvas.getBoundingClientRect();
  const frac = Math.max(0, Math.min(1, (e.clientX - r.left - 30) / (r.width - 40)));
  curMin = Math.floor(frac * 1439);
  selectState({ mode: "timelapse", min: curMin });
});

dailyCanvas.addEventListener("click", (e) => {
  const r = dailyCanvas.getBoundingClientRect();
  const pad = r.width < 520 ? 34 : 44;
  const frac = Math.max(0, Math.min(0.999, (e.clientX - r.left - pad) / (r.width - pad * 2)));
  const idx = Math.floor(frac * BOOT.days.length);
  const d = BOOT.days[idx];
  if (d) {
    const targetStep = document.querySelector(`.step-card[data-date="${d.date}"]`);
    if (targetStep) targetStep.scrollIntoView({ behavior: "smooth", block: "center" });
    selectState({ date: d.date });
  }
});

function showTooltipAt(clientX, clientY, radius) {
  if (mode !== "timelapse") { tooltip.style.display = "none"; return; }
  const r = mapCanvas.getBoundingClientRect();
  const mx = clientX - r.left, my = clientY - r.top;
  let best = null, bestD = radius;
  for (const sp of lastScreenPoints) {
    const d = Math.hypot(sp.x - mx, sp.y - my);
    if (d < bestD) { bestD = d; best = sp; }
  }
  if (!best) { tooltip.style.display = "none"; return; }
  const ac = best.ac, f = ac[4];
  const tags = [];
  if (f & 4) tags.push("軍用機");
  if (f & 16) tags.push("Uターン");
  if (f & 8) tags.push("GPS低下(NIC≤4)");
  if (f & 2) tags.push("イラン領空");
  tooltip.innerHTML = `
    <div><strong>${ac[1] || ac[0]}</strong> ${ac[2] ? `(${ac[2]})` : ""}</div>
    <div>ICAO: ${ac[0]} ${ac[3] ? `· ${ac[3]}` : ""}</div>
    <div>${best.lat.toFixed(2)}°N, ${best.lon.toFixed(2)}°E</div>
    ${tags.length ? `<div style="margin-top:2px;color:#b45309;font-weight:700">${tags.join(" / ")}</div>` : ""}
  `;
  tooltip.style.display = "block";
  const tx = Math.max(6, Math.min(r.width - 180, mx + 10));
  const ty = Math.max(6, Math.min(r.height - 82, my - 12));
  tooltip.style.left = tx + "px";
  tooltip.style.top = ty + "px";
}

mapCanvas.addEventListener("mousemove", (e) => showTooltipAt(e.clientX, e.clientY, 14));
mapCanvas.addEventListener("click", (e) => showTooltipAt(e.clientX, e.clientY, 22));
mapCanvas.addEventListener("mouseleave", () => { tooltip.style.display = "none"; });

let lastTs = 0;
function tick(ts) {
  if (!lastTs) lastTs = ts;
  const dt = Math.min(0.1, (ts - lastTs) / 1000);
  lastTs = ts;
  if (mode === "timelapse" && playing && dayCache[activeDate]) {
    curMin += dt * SPEEDS[speedIdx] * 6;
    if (curMin >= 1439) curMin = 0;
    render();
  }
  requestAnimationFrame(tick);
}

let lastWasMobile = isMobile();
window.addEventListener("resize", () => {
  resizeAll();
  const nowM = isMobile();
  if (nowM !== lastWasMobile) {
    lastWasMobile = nowM;
    setupScrolly();
  }
  render();
});

buildNavUI();
resizeAll();
setupScrolly();
selectState({ date: "2026-02-27", mode: "alltracks", filter: "all" }).then(() => {
  for (const d of BOOT.days) {
    if (d.date !== activeDate) loadDay(d.date).catch(() => {});
  }
});
requestAnimationFrame(tick);
</script>
</body>
</html>
"""


def main():
    raw_geo = json.load(open(GEO_PATH, encoding="utf-8"))
    geo_full = compress_geo(raw_geo, step_deg=0.03)
    geo_compact = compress_geo(raw_geo, step_deg=0.07)

    days_summary = []
    inline_days = {}

    for info in DAYS:
        d = info["date"]
        raw = json.load(open(os.path.join(DATA_DIR, f"hormuz_{d}.json"), encoding="utf-8"))
        m = raw["meta"]
        total = m["matched_aircraft_count"]
        nic_pct = round(100.0 * m["low_nic_aircraft_count"] / max(1, total), 1)
        days_summary.append({
            "date": d,
            "short": info["short"],
            "tiny": info["tiny"],
            "label": info["label"],
            "total": total,
            "core": m["core_aircraft_count"],
            "iran": m["iran_aircraft_count"],
            "mil": m["military_aircraft_count"],
            "low_nic": m["low_nic_aircraft_count"],
            "nic_pct": nic_pct,
            "u_turn": m["u_turn_aircraft_count"],
            "hourly": raw["hourly"],
            "q15": raw["q15"],
        })

        packed_full = pack_aircraft_list(raw["aircraft"], max_pts_normal=18, max_pts_special=42, min_dt_sec=90)
        packed_path = os.path.join(DATA_DIR, f"packed_{d}.json")
        with open(packed_path, "w", encoding="utf-8") as f:
            json.dump({"date": d, "aircraft": packed_full}, f, separators=(",", ":"), ensure_ascii=False)

        packed_inline = pack_aircraft_list(raw["aircraft"], max_pts_normal=6, max_pts_special=14, min_dt_sec=260, sample_cap=200)
        inline_days[d] = {"date": d, "aircraft": packed_inline}

    boot_pages = {"geo": geo_full, "days": days_summary, "inlineDays": None}
    html_pages = SCROLLY_HTML.replace("__BOOT_DATA__", json.dumps(boot_pages, separators=(",", ":"), ensure_ascii=False))
    with open(OUT_INDEX, "w", encoding="utf-8") as f:
        f.write(html_pages)
    print(f"Built {OUT_INDEX}: {os.path.getsize(OUT_INDEX)/1024:.1f} KB")

    boot_inline = {"geo": geo_compact, "days": days_summary, "inlineDays": inline_days}
    html_inline = (
        SCROLLY_HTML
        .replace("padding: 20px 18px 64px;", "padding: 4px 0 24px;")
        .replace("max-width: 1320px;\n    margin: 0 auto;", "width: 100%;")
        .replace("padding-bottom: 180px;", "padding-bottom: 24px;")
        .replace("__BOOT_DATA__", json.dumps(boot_inline, separators=(",", ":"), ensure_ascii=False))
    )
    os.makedirs(os.path.dirname(OUT_INLINE), exist_ok=True)
    with open(OUT_INLINE, "w", encoding="utf-8") as f:
        f.write(html_inline)
    kb_in = os.path.getsize(OUT_INLINE) / 1024
    print(f"Built inline {OUT_INLINE}: {kb_in:.1f} KB")
    if kb_in >= 505:
        raise RuntimeError(f"Inline HTML too large: {kb_in:.1f} KB")


if __name__ == "__main__":
    main()
