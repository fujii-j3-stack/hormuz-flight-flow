#!/usr/bin/env python3
"""
Build the multi-day Scrollytelling site for GitHub Pages (index.html + data/packed_*.json)
and a compact (< 512 KB) inline preview HTML for Orca chat.
Editorial cartography & data-journalism aesthetic (NYT / FT / Nikkei Visual Data inspired).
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
OUT_INLINE = os.path.join(SCRATCH_DIR, "hormuz-editorial-2026.html")

DAYS = [
    {"date": "2026-02-27", "short": "2/27", "tiny": "前日", "label": "衝突前日"},
    {"date": "2026-02-28", "short": "2/28", "tiny": "当日", "label": "衝突勃発"},
    {"date": "2026-03-01", "short": "3/01", "tiny": "翌日", "label": "全面回避"},
    {"date": "2026-03-19", "short": "3/19", "tiny": "作戦", "label": "打開作戦"},
    {"date": "2026-06-18", "short": "6/18", "tiny": "停戦", "label": "停戦翌日"},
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
<title>ホルムズ海峡周辺の航空機運航推移（2026年2月–6月）</title>
<style>
  *, *::before, *::after { box-sizing: border-box; }
  .ed-page {
    --paper: #fbfaf7;
    --paper-alt: #f4f2ec;
    --ink: #161614;
    --ink-2: #3a3a36;
    --ink-muted: #6e6c65;
    --rule: #dedad0;
    --rule-strong: #161614;
    --navy: #1d4e78;
    --crimson: #b83227;
    --ochre: #a16207;
    --serif: "Hiragino Kaku Gothic ProN", "Yu Gothic", "Meiryo", -apple-system, BlinkMacSystemFont, sans-serif;
    --sans: "Hiragino Kaku Gothic ProN", "Yu Gothic", "Meiryo", -apple-system, BlinkMacSystemFont, sans-serif;
    --mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  }
  html {
    scroll-behavior: smooth;
    -webkit-text-size-adjust: 100%;
  }
  body {
    margin: 0;
    padding: 0;
    background: #fbfaf7;
    color: #161614;
    font-family: "Hiragino Kaku Gothic ProN", "Yu Gothic", "Meiryo", -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 14.5px;
    line-height: 1.75;
    -webkit-font-smoothing: antialiased;
  }
  .ed-page {
    max-width: 1240px;
    margin: 0 auto;
    padding: 28px 24px 80px;
    color: var(--ink);
  }

  /* Newspaper masthead / deck */
  .masthead {
    border-top: 2px solid var(--rule-strong);
    border-bottom: 1px solid var(--rule);
    padding: 12px 0 14px;
    margin-bottom: 28px;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px 24px;
  }
  .masthead-label {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--ink-muted);
    text-transform: uppercase;
  }
  .masthead-meta {
    font-size: 12px;
    color: var(--ink-muted);
  }

  /* Overview chart band — no boxes, pure hairlines */
  .overview-band {
    margin-bottom: 42px;
    padding-bottom: 24px;
    border-bottom: 1px solid var(--rule);
  }
  .figure-head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 6px 16px;
    margin-bottom: 10px;
  }
  .figure-title {
    font-family: var(--serif);
    font-size: 17px;
    font-weight: 700;
    color: var(--ink);
    margin: 0;
    letter-spacing: 0.01em;
  }
  .figure-sub {
    font-size: 12px;
    color: var(--ink-muted);
  }
  .key-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 18px;
    font-size: 11.5px;
    color: var(--ink-2);
    margin-bottom: 10px;
  }
  .key-item {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
  }
  .key-line {
    width: 14px;
    height: 2.5px;
    display: inline-block;
  }
  .key-sq {
    width: 9px;
    height: 9px;
    display: inline-block;
  }
  .key-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
  }

  .daily-canvas-box {
    width: 100%;
    height: 210px;
    position: relative;
  }
  canvas#dailyChart {
    width: 100%;
    height: 100%;
    display: block;
    cursor: pointer;
    touch-action: manipulation;
  }

  /* Editorial tabular strip for 5 days */
  .day-strip {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    border-top: 1px solid var(--rule);
    margin-top: 14px;
  }
  .day-cell {
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 10px 8px 8px;
    text-align: left;
    cursor: pointer;
    color: var(--ink);
    font-family: var(--sans);
    transition: background 0.15s, border-color 0.15s;
    -webkit-tap-highlight-color: transparent;
  }
  .day-cell:hover { background: var(--paper-alt); }
  .day-cell.active { border-bottom-color: var(--ink); background: var(--paper-alt); }
  .dc-date {
    font-family: var(--mono);
    font-size: 11px;
    color: var(--ink-muted);
  }
  .dc-label {
    font-family: var(--serif);
    font-size: 13px;
    font-weight: 700;
    margin: 1px 0 4px;
  }
  .dc-figs {
    font-size: 11.5px;
    color: var(--ink-muted);
    font-variant-numeric: tabular-nums;
    line-height: 1.45;
  }
  .dc-figs strong { color: var(--ink); font-weight: 700; }

  /* Main Scrollytelling grid: editorial narrative left, clean map plate right */
  .scrolly {
    display: grid;
    grid-template-columns: minmax(290px, 36%) minmax(0, 64%);
    gap: 40px;
    align-items: start;
  }
  .narrative {
    display: flex;
    flex-direction: column;
    padding-bottom: 220px;
  }
  .beat {
    padding: 28px 0 32px;
    border-top: 1px solid var(--rule);
    opacity: 0.42;
    transition: opacity 0.25s ease;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .beat:first-child { border-top: 2px solid var(--rule-strong); }
  .beat:hover { opacity: 0.78; }
  .beat.active { opacity: 1; }

  .beat-kicker {
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.06em;
    color: var(--ink-muted);
    margin-bottom: 6px;
  }
  .beat.active .beat-kicker { color: var(--crimson); }
  .beat-heading {
    font-family: var(--serif);
    font-size: 19px;
    font-weight: 700;
    line-height: 1.4;
    margin: 0 0 10px;
    color: var(--ink);
  }
  .beat-copy {
    margin: 0 0 14px;
    font-size: 14px;
    color: var(--ink-2);
    line-height: 1.8;
  }
  .beat-copy code {
    font-family: var(--mono);
    font-size: 12px;
    color: var(--ink);
    background: var(--paper-alt);
    padding: 1px 4px;
    border-bottom: 1px solid #c9c4b8;
  }
  .beat-stats {
    display: flex;
    flex-wrap: wrap;
    gap: 12px 24px;
    font-variant-numeric: tabular-nums;
    padding-top: 8px;
  }
  .bs-num {
    font-family: var(--serif);
    font-size: 20px;
    font-weight: 700;
    line-height: 1.15;
    color: var(--ink);
  }
  .bs-num.accent-red { color: var(--crimson); }
  .bs-num.accent-ochre { color: var(--ochre); }
  .bs-num.accent-navy { color: var(--navy); }
  .bs-lbl {
    font-size: 11px;
    color: var(--ink-muted);
    margin-top: 2px;
  }

  /* Right sticky map plate */
  .plate-col {
    position: sticky;
    top: 20px;
  }
  .plate {
    background: var(--paper);
  }
  /* Minimalist underline tab bar */
  .plate-nav {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 16px;
    border-top: 1px solid var(--rule-strong);
    border-bottom: 1px solid var(--rule);
    padding: 0;
    margin-bottom: 8px;
  }
  .tab-group {
    display: inline-flex;
    align-items: center;
    gap: 2px;
  }
  .tab {
    background: none;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 8px 10px;
    margin-bottom: -1px;
    font-family: var(--sans);
    font-size: 12px;
    font-weight: 600;
    color: var(--ink-muted);
    cursor: pointer;
    white-space: nowrap;
    -webkit-tap-highlight-color: transparent;
  }
  .tab:hover { color: var(--ink); }
  .tab.active {
    color: var(--ink);
    border-bottom-color: var(--ink);
  }
  .tab.alert.active {
    color: var(--crimson);
    border-bottom-color: var(--crimson);
  }

  .filter-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 8px;
    font-size: 11.5px;
  }
  .flt-btn {
    background: none;
    border: none;
    padding: 3px 0;
    margin-right: 14px;
    font-family: var(--sans);
    font-size: 11.5px;
    color: var(--ink-muted);
    cursor: pointer;
    border-bottom: 1.5px solid transparent;
    white-space: nowrap;
    -webkit-tap-highlight-color: transparent;
  }
  .flt-btn:hover { color: var(--ink); }
  .flt-btn.active {
    color: var(--ink);
    font-weight: 700;
    border-bottom-color: var(--ink);
  }
  .plate-readout {
    font-family: var(--mono);
    font-size: 11.5px;
    color: var(--ink-2);
    font-variant-numeric: tabular-nums;
  }

  .map-frame {
    position: relative;
    width: 100%;
    height: 460px;
    background: #e4ecf2;
    border: 1px solid #cfd6dc;
    overflow: hidden;
  }
  canvas#mapCanvas {
    width: 100%;
    height: 100%;
    display: block;
    cursor: crosshair;
    touch-action: pan-y;
  }

  /* Quiet typographic status strip integrated cleanly on top-left */
  .map-caption-tl {
    position: absolute;
    top: 10px;
    left: 12px;
    background: rgba(251, 250, 247, 0.90);
    border: 1px solid #d4d0c5;
    padding: 5px 10px;
    pointer-events: none;
  }
  .mc-date {
    font-family: var(--mono);
    font-size: 10.5px;
    color: var(--ink-muted);
  }
  .mc-clock {
    font-family: var(--serif);
    font-size: 16px;
    font-weight: 700;
    color: var(--ink);
    line-height: 1.2;
  }
  .mc-nums {
    font-family: var(--mono);
    font-size: 10.5px;
    color: var(--ink-2);
    margin-top: 2px;
  }

  .loading-mask {
    position: absolute;
    inset: 0;
    display: none;
    align-items: center;
    justify-content: center;
    background: rgba(251, 250, 247, 0.72);
    font-family: var(--mono);
    font-size: 12px;
    color: var(--ink-2);
    z-index: 10;
  }
  .tooltip {
    position: absolute;
    display: none;
    pointer-events: none;
    background: rgba(251, 250, 247, 0.97);
    border: 1px solid var(--ink);
    padding: 6px 9px;
    font-size: 11.5px;
    color: var(--ink);
    z-index: 20;
    min-width: 160px;
    max-width: 220px;
  }
  .tooltip strong { font-family: var(--mono); font-size: 12px; }

  .map-legend-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
    padding: 8px 0 4px;
    font-size: 11px;
    color: var(--ink-2);
  }

  /* Minimal playback bar */
  .scrubber {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 0 4px;
    border-top: 1px solid var(--rule);
  }
  .scrubber.hidden-ctrl { display: none; }
  .play-ctrl {
    background: none;
    border: 1px solid var(--rule-strong);
    padding: 3px 9px;
    min-height: 28px;
    font-family: var(--mono);
    font-size: 11.5px;
    font-weight: 700;
    color: var(--ink);
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .play-ctrl:hover { background: var(--ink); color: var(--paper); }
  input[type=range]#timeSlider {
    flex: 1;
    height: 22px;
    accent-color: #161614;
    cursor: pointer;
  }

  .hourly-toggle-wrap { display: none; }
  .hourly-block {
    margin-top: 8px;
    padding-top: 8px;
    border-top: 1px solid var(--rule);
  }
  .hourly-wrap {
    height: 104px;
    width: 100%;
    position: relative;
  }
  canvas#hourlyChart {
    width: 100%;
    height: 100%;
    display: block;
    cursor: pointer;
    touch-action: manipulation;
  }

  .colophon {
    margin-top: 36px;
    padding-top: 14px;
    border-top: 1px solid var(--rule);
    font-size: 11.5px;
    color: var(--ink-muted);
    line-height: 1.7;
  }

  /* ==================== MOBILE & TABLET ==================== */
  @media (max-width: 960px) {
    .ed-page {
      padding: 14px 14px 56px;
    }
    .masthead {
      margin-bottom: 18px;
      padding: 10px 0;
    }
    .overview-band {
      margin-bottom: 20px;
      padding-bottom: 14px;
    }
    .figure-title { font-size: 15.5px; }
    .daily-canvas-box { height: 175px; }
    .day-strip {
      display: flex;
      overflow-x: auto;
      scroll-snap-type: x mandatory;
      -webkit-overflow-scrolling: touch;
      scrollbar-width: none;
    }
    .day-strip::-webkit-scrollbar { display: none; }
    .day-cell {
      flex: 0 0 138px;
      scroll-snap-align: start;
      border-right: 1px solid var(--rule);
    }
    .day-cell:last-child { border-right: none; }

    .scrolly {
      grid-template-columns: 1fr;
      gap: 16px;
    }
    .plate-col {
      order: -1;
      position: sticky;
      top: 0;
      z-index: 25;
      margin: 0 -14px;
      padding: 0 14px 8px;
      background: var(--paper);
      border-bottom: 1px solid var(--rule);
    }
    .plate-nav {
      flex-wrap: nowrap;
      overflow-x: auto;
      scrollbar-width: none;
      margin-bottom: 4px;
    }
    .plate-nav::-webkit-scrollbar { display: none; }
    .tab { padding: 8px 8px; font-size: 11.5px; }
    .filter-bar {
      flex-wrap: nowrap;
      overflow-x: auto;
      scrollbar-width: none;
      margin-bottom: 6px;
    }
    .filter-bar::-webkit-scrollbar { display: none; }
    .plate-readout { display: none; }

    .map-frame {
      height: min(33vh, 240px);
      min-height: 195px;
    }
    .map-caption-tl {
      top: 6px;
      left: 6px;
      padding: 3px 7px;
    }
    .mc-date { font-size: 9.5px; }
    .mc-clock { font-size: 13px; }
    .mc-nums { font-size: 9.5px; }

    .hourly-toggle-wrap { display: inline-flex; }
    .hourly-block.mobile-collapsed { display: none; }
    .hourly-wrap { height: 86px; }

    .narrative { padding-bottom: 40px; }
    .beat {
      padding: 20px 0 22px;
      opacity: 0.72;
    }
    .beat-heading { font-size: 17px; }
    .beat-copy { font-size: 13.5px; }
    .bs-num { font-size: 17.5px; }
  }
</style>
</head>
<body>
<div class="ed-page">
  <header class="masthead">
    <div>
      <div class="masthead-label">ADS-B Flight Archive · Strait of Hormuz · Feb–Jun 2026</div>
      <div class="masthead-meta">ADSB.lol 履歴アーカイブ（5日計 365,981 機走査 / 周辺 延べ 6,291 機抽出）</div>
    </div>
    <div class="masthead-meta" style="font-family:var(--mono)">20.5°–32.5°N, 45.5°–62.5°E</div>
  </header>

  <!-- Band 1: 5-day summary chart -->
  <section class="overview-band">
    <div class="figure-head">
      <h2 class="figure-title">日別の通過機数と GPS 精度低下率（NIC ≤ 4）</h2>
      <span class="figure-sub">各日付をクリックすると該当箇所へ移動</span>
    </div>
    <div class="key-row">
      <span class="key-item"><span class="key-sq" style="background:#1d4e78"></span>周辺空域</span>
      <span class="key-item"><span class="key-sq" style="background:#b83227"></span>ホルムズ海峡コア</span>
      <span class="key-item"><span class="key-sq" style="background:#9a958b"></span>イラン領空側</span>
      <span class="key-item"><span class="key-line" style="background:#a16207"></span>GPS精度低下率（右軸 %）</span>
    </div>
    <div class="daily-canvas-box">
      <canvas id="dailyChart"></canvas>
    </div>
    <div class="day-strip" id="dayStrip"></div>
  </section>

  <!-- Band 2: Scrollytelling -->
  <section class="scrolly">
    <div class="narrative" id="storyCol">
      <article class="beat active" data-date="2026-02-27" data-mode="alltracks" data-filter="all" data-min="720">
        <div class="beat-kicker">01 / 2026年2月27日（衝突前日）</div>
        <h3 class="beat-heading">平時の大動脈：1日1,967機が往来</h3>
        <p class="beat-copy">攻撃前日の2月27日、ホルムズ海峡・ペルシャ湾周辺では1日 1,967 機が通過した。ドバイ、ドーハ、アブダビを結ぶハブ便に加え、欧州とアジアを最短で結ぶ幹線がイラン領空（278 機）と海峡コア（1,070 機）を絶え間なく飛ぶ。GPS 精度低下（低 NIC）は全体の 7.8% に過ぎない。</p>
        <div class="beat-stats">
          <div><div class="bs-num accent-navy">1,967</div><div class="bs-lbl">周辺空域（機）</div></div>
          <div><div class="bs-num accent-red">1,070</div><div class="bs-lbl">海峡コア（機）</div></div>
          <div><div class="bs-num accent-ochre">7.8%</div><div class="bs-lbl">低NIC比率</div></div>
        </div>
      </article>

      <article class="beat" data-date="2026-02-28" data-mode="timelapse" data-filter="all" data-min="370" data-focus="VVPE661">
        <div class="beat-kicker">02 / 2026年2月28日 04:00–07:30 UTC</div>
        <h3 class="beat-heading">衝突勃発、90分で消えたイラン領空の航跡</h3>
        <p class="beat-copy">2月28日未明（03:39–04:48 UTC）、米軍の無人偵察機 RQ-4 Global Hawk（<code>VVPE661</code>）が海峡付近を飛行。06:00 UTC を境にイラン南部領空の通過機は15分あたり 15機 → 7機 → 1機 → 0機 と、わずか90分で姿を消した。</p>
        <div class="beat-stats">
          <div><div class="bs-num">15 → 0</div><div class="bs-lbl">イラン側（06:00→07:30）</div></div>
          <div><div class="bs-num accent-navy">1,296</div><div class="bs-lbl">当日計・周辺（機）</div></div>
        </div>
      </article>

      <article class="beat" data-date="2026-02-28" data-mode="timelapse" data-filter="uturn" data-min="545">
        <div class="beat-kicker">03 / 2026年2月28日 08:30–11:00 UTC</div>
        <h3 class="beat-heading">GPS 精度低下の急増と相次ぐ引き返し</h3>
        <p class="beat-copy">08:00〜09:00 UTC にかけて、低 NIC（≤ 4）を示す機体が 16機/時 から 47機/時 へ約3倍に増加。湾岸へ向かっていた民間機（<code>AXB195</code>、<code>IGO65F</code>、<code>KNE501</code>、<code>MSR901</code> など計 82 機）が次々と空中で反転・引き返した。</p>
        <div class="beat-stats">
          <div><div class="bs-num accent-red">82</div><div class="bs-lbl">Uターン検出（機）</div></div>
          <div><div class="bs-num accent-ochre">47 / 時</div><div class="bs-lbl">09h 低NIC ピーク</div></div>
          <div><div class="bs-num">4 / 時</div><div class="bs-lbl">14h 海峡コア</div></div>
        </div>
      </article>

      <article class="beat" data-date="2026-03-01" data-mode="alltracks" data-filter="all" data-min="720">
        <div class="beat-kicker">04 / 2026年3月1日（衝突翌日）</div>
        <h3 class="beat-heading">全面回避：海峡コア −96.4%、イラン側 −99.3%</h3>
        <p class="beat-copy">翌3月1日、ホルムズ海峡コア領域の通過機数は平時 1,070 機から 38 機（−96.4%）へ急落し、イラン領空はわずか 2 機（−99.3%）に。運航を続けた少数の便はサウジアラビア内陸部やオマーン南岸へ大きく迂回した。</p>
        <div class="beat-stats">
          <div><div class="bs-num accent-navy">438</div><div class="bs-lbl">周辺空域（−78%）</div></div>
          <div><div class="bs-num accent-red">38</div><div class="bs-lbl">海峡コア（−96.4%）</div></div>
          <div><div class="bs-num accent-ochre">42.2%</div><div class="bs-lbl">低NIC比率</div></div>
        </div>
      </article>

      <article class="beat" data-date="2026-03-19" data-mode="alltracks" data-filter="nic" data-min="720">
        <div class="beat-kicker">05 / 2026年3月19日（封鎖打開作戦開始）</div>
        <h3 class="beat-heading">空域の 76.1% に広がった GPS 精度低下</h3>
        <p class="beat-copy">米軍の封鎖打開作戦が始まった3月19日、周辺通過は 966 機（平時の約半分）まで戻った一方、イラン領空は依然 2 機のまま閉鎖が続いた。特筆すべきは電子戦の影響で、抽出機体の 76.1%（735/966 機）に GPS 精度低下（NIC ≤ 4）が記録されている。</p>
        <div class="beat-stats">
          <div><div class="bs-num accent-navy">966</div><div class="bs-lbl">周辺空域（機）</div></div>
          <div><div class="bs-num accent-red">2</div><div class="bs-lbl">イラン領空側（機）</div></div>
          <div><div class="bs-num accent-ochre">76.1%</div><div class="bs-lbl">低NIC比率（735機）</div></div>
        </div>
      </article>

      <article class="beat" data-date="2026-06-18" data-mode="alltracks" data-filter="all" data-min="720">
        <div class="beat-kicker">06 / 2026年6月18日（停戦署名翌日）</div>
        <h3 class="beat-heading">周辺 83% 回復も、残る電子戦と軍用機の展開</h3>
        <p class="beat-copy">6月17日の停戦正式署名の翌日、周辺空域は 1,624 機（平時比 82.6%）まで回復し、海峡コア 549 機、イラン領空側にも 40 機が戻った。だが GPS 精度低下率は 71.1%（1,154 機）と高止まりし、軍用機も平時の2倍となる 52 機が飛ぶなど、緊張の痕跡が色濃く残る。</p>
        <div class="beat-stats">
          <div><div class="bs-num accent-navy">1,624</div><div class="bs-lbl">周辺空域（82.6%回復）</div></div>
          <div><div class="bs-num">52</div><div class="bs-lbl">軍用機（平時比2倍）</div></div>
          <div><div class="bs-num accent-ochre">71.1%</div><div class="bs-lbl">低NIC比率</div></div>
        </div>
      </article>

      <article class="beat" data-date="2026-06-18" data-mode="timelapse" data-filter="all" data-min="480">
        <div class="beat-kicker">07 / INTERACTIVE EXPLORATION</div>
        <h3 class="beat-heading">5日間の実測データを比較・再生する</h3>
        <p class="beat-copy">地図上部のタブから日付・表示モード（全軌跡／タイムラプス）・フィルタを切り替えて自由に比較できます。タイムラプス再生中は機体をタップ／ホバーすると便名・機種が表示されます。</p>
      </article>
    </div>

    <!-- Right sticky map plate -->
    <div class="plate-col">
      <div class="plate">
        <div class="plate-nav">
          <div class="tab-group" id="dateTabs"></div>
          <div class="tab-group">
            <button class="tab active" id="btnAllTracks">全軌跡</button>
            <button class="tab" id="btnTimelapse">タイムラプス</button>
          </div>
        </div>

        <div class="filter-bar">
          <div style="display:inline-flex;align-items:center;flex-shrink:0">
            <button class="flt-btn active" data-filter="all">すべて</button>
            <button class="flt-btn" data-filter="nic">GPS低下</button>
            <button class="flt-btn" data-filter="uturn">Uターン</button>
            <button class="flt-btn" data-filter="mil">軍用機</button>
          </div>
          <span class="plate-readout" id="stageMetaCount">--</span>
        </div>

        <div class="map-frame">
          <canvas id="mapCanvas"></canvas>
          <div class="loading-mask" id="loadingPill">Loading...</div>
          <div class="map-caption-tl">
            <div class="mc-date" id="hudDate">2026-02-27 · 衝突前日</div>
            <div class="mc-clock" id="hudClock">24時間 全軌跡</div>
            <div class="mc-nums" id="hudNums">周辺 1,967 · コア 1,070 · 低NIC 8%</div>
          </div>
          <div class="tooltip" id="tooltip"></div>
        </div>

        <div class="map-legend-bar">
          <div class="key-row" style="margin:0;gap:6px 14px;font-size:11px">
            <span class="key-item"><span class="key-line" style="background:#1d4e78"></span>通常機</span>
            <span class="key-item"><span class="key-line" style="background:#a16207"></span>GPS低下</span>
            <span class="key-item"><span class="key-line" style="background:#b83227"></span>Uターン</span>
            <span class="key-item"><span class="key-dot" style="background:#161614"></span>軍用機</span>
          </div>
          <span class="hourly-toggle-wrap">
            <button class="flt-btn" id="btnToggleHourly" style="margin:0;color:var(--ink)">24h推移 ▾</button>
          </span>
        </div>

        <div class="scrubber hidden-ctrl" id="scrubber">
          <button class="play-ctrl" id="btnPlay">❚❚</button>
          <button class="play-ctrl" id="btnSpeed">3x</button>
          <input type="range" id="timeSlider" min="0" max="1439" value="480" step="1">
          <span style="font-family:var(--mono);font-size:11px;color:var(--ink-2);min-width:60px;text-align:right" id="sliderTime">08:00 UTC</span>
        </div>

        <div class="hourly-block mobile-collapsed" id="hourlyPanel">
          <div class="key-row" style="margin:0 0 6px;font-size:10.5px;gap:6px 12px">
            <span class="key-item" id="hourlyDateLbl" style="font-family:var(--mono);color:var(--ink-muted)">2026-02-27 (UTC)</span>
            <span class="key-item"><span class="key-line" style="background:#1d4e78"></span>周辺</span>
            <span class="key-item"><span class="key-line" style="background:#b83227"></span>コア</span>
            <span class="key-item"><span class="key-line" style="background:#8a857b"></span>イラン側</span>
            <span class="key-item"><span class="key-sq" style="background:rgba(161,98,7,0.35)"></span>低NIC</span>
          </div>
          <div class="hourly-wrap">
            <canvas id="hourlyChart"></canvas>
          </div>
        </div>
      </div>
    </div>
  </section>

  <footer class="colophon">
    出典：ADSB.lol <code>globe_history_2026</code>（2026-02-27 / 02-28 / 03-01 / 03-19 / 06-18、ODbL 1.0）、地形境界：Natural Earth 50m。地上 ADS-B 受信局ベースのため、イラン内陸部など受信局密度が低い区間では軌跡が途切れる場合がある。低 NIC（Navigation Integrity Category ≤ 4）は GPS 位置精度低下を示す指標であり、電子戦による妨害・スプーフィング影響の目安として集計している。
  </footer>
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
let iranHatchPattern = null;

const dailyCanvas = document.getElementById("dailyChart");
const dailyCtx = dailyCanvas.getContext("2d");
const mapCanvas = document.getElementById("mapCanvas");
const mapCtx = mapCanvas.getContext("2d");
const hourlyCanvas = document.getElementById("hourlyChart");
const hourlyCtx = hourlyCanvas.getContext("2d");
const slider = document.getElementById("timeSlider");
const tooltip = document.getElementById("tooltip");
const loadingPill = document.getElementById("loadingPill");

function makeIranPattern(ctx) {
  if (iranHatchPattern) return iranHatchPattern;
  const p = document.createElement("canvas");
  p.width = 8; p.height = 8;
  const pc = p.getContext("2d");
  pc.fillStyle = "#f2ece8";
  pc.fillRect(0, 0, 8, 8);
  pc.strokeStyle = "rgba(184, 50, 39, 0.16)";
  pc.lineWidth = 1;
  pc.beginPath();
  pc.moveTo(0, 8); pc.lineTo(8, 0);
  pc.stroke();
  iranHatchPattern = ctx.createPattern(p, "repeat");
  return iranHatchPattern;
}

function isMobile() { return window.innerWidth <= 960; }
function getDayMeta(dateStr) { return BOOT.days.find(d => d.date === dateStr) || BOOT.days[0]; }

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

  const padL = narrow ? 32 : 42;
  const padR = narrow ? 32 : 42;
  const padT = 18;
  const padB = narrow ? 30 : 26;
  const pw = w - padL - padR;
  const ph = h - padT - padB;
  const days = BOOT.days;
  const maxVal = 2100;

  // Editorial hairlines
  dailyCtx.strokeStyle = "#e6e2d8";
  dailyCtx.lineWidth = 1;
  dailyCtx.font = narrow ? "9.5px ui-monospace, monospace" : "10.5px ui-monospace, monospace";
  dailyCtx.fillStyle = "#6e6c65";
  for (let v = 0; v <= 2000; v += 500) {
    const y = padT + ph * (1 - v / maxVal);
    dailyCtx.beginPath(); dailyCtx.moveTo(padL, y); dailyCtx.lineTo(w - padR, y); dailyCtx.stroke();
    dailyCtx.fillText(narrow && v >= 1000 ? `${v/1000}k` : String(v), 2, y + 3);
  }
  // Baseline stronger rule
  dailyCtx.strokeStyle = "#161614";
  dailyCtx.beginPath(); dailyCtx.moveTo(padL, padT + ph); dailyCtx.lineTo(w - padR, padT + ph); dailyCtx.stroke();

  dailyCtx.fillStyle = "#a16207";
  for (let p = 0; p <= 100; p += 50) {
    const y = padT + ph * (1 - p / 100);
    dailyCtx.fillText(`${p}%`, w - padR + 5, y + 3);
  }

  const slotW = pw / days.length;
  const barW = Math.max(6, Math.min(20, (slotW - (narrow ? 14 : 28)) / 3));

  days.forEach((d, idx) => {
    const cx = padL + slotW * (idx + 0.5);
    if (d.date === activeDate) {
      dailyCtx.fillStyle = "rgba(22, 22, 20, 0.045)";
      dailyCtx.fillRect(padL + slotW * idx + 4, padT, slotW - 8, ph);
    }

    const vals = [
      { v: d.total, c: "#1d4e78" },
      { v: d.core,  c: "#b83227" },
      { v: d.iran,  c: "#9a958b" },
    ];
    vals.forEach((item, bi) => {
      const bx = cx + (bi - 1.5) * (barW + 1.5) + 1;
      const bh = (item.v / maxVal) * ph;
      dailyCtx.fillStyle = item.c;
      dailyCtx.fillRect(bx, padT + ph - bh, barW, bh);
    });

    dailyCtx.fillStyle = d.date === activeDate ? "#161614" : "#6e6c65";
    dailyCtx.textAlign = "center";
    if (narrow) {
      dailyCtx.font = d.date === activeDate ? "700 10.5px ui-monospace, monospace" : "600 10px ui-monospace, monospace";
      dailyCtx.fillText(d.short, cx, h - 15);
      dailyCtx.font = "600 9.5px sans-serif";
      dailyCtx.fillStyle = "#6e6c65";
      dailyCtx.fillText(d.tiny, cx, h - 3);
    } else {
      dailyCtx.font = d.date === activeDate ? "700 11.5px sans-serif" : "500 11px sans-serif";
      dailyCtx.fillText(`${d.short} ${d.label}`, cx, h - 7);
    }
  });

  // Low-NIC % line (ochre)
  dailyCtx.beginPath();
  days.forEach((d, idx) => {
    const cx = padL + slotW * (idx + 0.5);
    const y = padT + ph * (1 - d.nic_pct / 100);
    if (idx === 0) dailyCtx.moveTo(cx, y);
    else dailyCtx.lineTo(cx, y);
  });
  dailyCtx.strokeStyle = "#a16207";
  dailyCtx.lineWidth = 2;
  dailyCtx.stroke();

  days.forEach((d, idx) => {
    const cx = padL + slotW * (idx + 0.5);
    const y = padT + ph * (1 - d.nic_pct / 100);
    dailyCtx.fillStyle = "#fbfaf7";
    dailyCtx.beginPath(); dailyCtx.arc(cx, y, narrow ? 3.2 : 3.8, 0, Math.PI * 2); dailyCtx.fill();
    dailyCtx.strokeStyle = "#a16207";
    dailyCtx.lineWidth = 1.8;
    dailyCtx.stroke();
    dailyCtx.fillStyle = "#854d0e";
    dailyCtx.font = narrow ? "700 9.5px ui-monospace, monospace" : "700 10.5px ui-monospace, monospace";
    dailyCtx.textAlign = "center";
    dailyCtx.fillText(`${Math.round(d.nic_pct)}%`, cx, y - 7);
  });

  dailyCtx.restore();
}

function drawHalo(ctx, text, x, y, fill, halo) {
  ctx.lineWidth = 3;
  ctx.strokeStyle = halo || "rgba(251, 250, 247, 0.9)";
  ctx.lineJoin = "round";
  ctx.strokeText(text, x, y);
  ctx.fillStyle = fill;
  ctx.fillText(text, x, y);
}

function drawBaseMap(ctx, w, h) {
  const compact = w < 460;
  // Calm cartographic sea
  ctx.fillStyle = "#e3ebf0";
  ctx.fillRect(0, 0, w, h);

  // Delicate lat/lon graticule
  ctx.strokeStyle = "rgba(22, 22, 20, 0.05)";
  ctx.lineWidth = 0.8;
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

  const hatch = makeIranPattern(ctx);

  // Landmasses
  for (const c of BOOT.geo) {
    const isIran = c.i === "IRN";
    ctx.fillStyle = isIran ? hatch : "#f5f3ed";
    ctx.strokeStyle = isIran ? "rgba(184, 50, 39, 0.55)" : "#c5c0b5";
    ctx.lineWidth = isIran ? 1.15 : 0.85;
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

  // Strait of Hormuz core box (subtle dashed ink)
  const [cx1, cy1] = proj(CORE_BOX[2], CORE_BOX[1], w, h);
  const [cx2, cy2] = proj(CORE_BOX[3], CORE_BOX[0], w, h);
  ctx.save();
  ctx.setLineDash([4, 3]);
  ctx.strokeStyle = "rgba(184, 50, 39, 0.72)";
  ctx.lineWidth = 1.1;
  ctx.strokeRect(cx1, cy1, cx2 - cx1, cy2 - cy1);
  ctx.restore();

  // Editorial cartography typography
  ctx.save();
  ctx.font = compact ? "700 9.5px sans-serif" : "700 11px sans-serif";
  const [ix, iy] = proj(54.2, 29.9, w, h);
  drawHalo(ctx, compact ? "IRAN" : "I R A N", ix - (compact ? 14 : 24), iy, "#8c241b");

  if (!compact) {
    ctx.font = "500 10.5px sans-serif";
    const [px, py] = proj(50.8, 26.8, w, h);
    drawHalo(ctx, "Persian Gulf", px, py, "#52697a", "rgba(227,235,240,0.85)");
    const [gx, gy] = proj(57.8, 24.7, w, h);
    drawHalo(ctx, "Gulf of Oman", gx, gy, "#52697a", "rgba(227,235,240,0.85)");
  }

  ctx.font = compact ? "600 8.5px sans-serif" : "600 9.5px sans-serif";
  drawHalo(ctx, compact ? "CORE" : "ホルムズ海峡コア", cx1 + 2, cy1 - 4, "#9e2a20");

  ctx.font = compact ? "500 9px sans-serif" : "500 10px sans-serif";
  for (const city of CITIES) {
    if (compact && !city.major) continue;
    const [x, y] = proj(city.lon, city.lat, w, h);
    ctx.fillStyle = city.iran ? "#9e2a20" : "#3a3a36";
    ctx.beginPath(); ctx.arc(x, y, city.major ? 2.1 : 1.6, 0, Math.PI * 2); ctx.fill();
    drawHalo(ctx, city.name, x + 4, y + 3, city.iran ? "#8c241b" : "#3a3a36");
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
      ctx.strokeStyle = filter === "mil" ? "rgba(22,22,20,0.82)" : "rgba(22,22,20,0.45)";
      ctx.lineWidth = filter === "mil" ? 1.6 : 1.05;
    } else if (filter === "nic") {
      ctx.strokeStyle = "rgba(161,98,7,0.34)";
      ctx.lineWidth = 0.95;
    } else if (filter === "uturn") {
      ctx.strokeStyle = "rgba(184,50,39,0.58)";
      ctx.lineWidth = 1.15;
    } else if (isLowNic) {
      ctx.strokeStyle = "rgba(161,98,7,0.24)";
      ctx.lineWidth = 0.8;
    } else {
      ctx.strokeStyle = "rgba(29,78,120,0.22)";
      ctx.lineWidth = 0.8;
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
      ctx.strokeStyle = "rgba(22, 22, 20, 0.35)";
      ctx.lineWidth = 1.8;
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

    let color = "#1d4e78", trailColor = "rgba(29,78,120,0.48)";
    if (isMil) { color = "#161614"; trailColor = "rgba(22,22,20,0.72)"; }
    else if (isUturn) { color = "#b83227"; trailColor = "rgba(184,50,39,0.72)"; }
    else if (isLowNic) { color = "#a16207"; trailColor = "rgba(161,98,7,0.62)"; }
    if (isFocus) { color = "#b83227"; trailColor = "#b83227"; }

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
      ctx.lineWidth = isFocus ? 2.3 : (isMil || isUturn ? 1.45 : 1.0);
      ctx.stroke();
    }

    const [px, py] = proj(curLon, curLat, w, h);
    ctx.fillStyle = color;
    if (isMil) {
      // Diamond marker for military flights
      const sz = isFocus ? 4.5 : 3.2;
      ctx.beginPath();
      ctx.moveTo(px, py - sz); ctx.lineTo(px + sz, py);
      ctx.lineTo(px, py + sz); ctx.lineTo(px - sz, py);
      ctx.closePath();
      ctx.fill();
    } else {
      ctx.beginPath();
      ctx.arc(px, py, isFocus ? 4.0 : (isUturn ? 2.6 : 1.9), 0, Math.PI * 2);
      ctx.fill();
    }

    if (isFocus || (isMil && w >= 420)) {
      ctx.font = "700 9.5px ui-monospace, monospace";
      drawHalo(ctx, fl || ac[0], px + 6, py - 4, "#161614");
    }
    lastScreenPoints.push({ x: px, y: py, ac, lat: curLat, lon: curLon });
  }

  document.getElementById("hudNums").textContent = `表示 ${active} · コア ${core} · 低NIC ${lowNic}`;
  document.getElementById("stageMetaCount").textContent = `同時 ${active} 機`;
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
  hourlyCtx.clearRect(0, 0, w, h);

  const padL = 28, padR = 8, padT = 6, padB = 18;
  const pw = w - padL - padR;
  const ph = h - padT - padB;
  const q15 = meta.q15;
  const hourly = meta.hourly;
  const maxR = 260;

  hourlyCtx.strokeStyle = "#e6e2d8";
  hourlyCtx.font = "9.5px ui-monospace, monospace";
  hourlyCtx.fillStyle = "#6e6c65";
  for (let v = 0; v <= 200; v += 100) {
    const y = padT + ph * (1 - v / maxR);
    hourlyCtx.beginPath(); hourlyCtx.moveTo(padL, y); hourlyCtx.lineTo(w - padR, y); hourlyCtx.stroke();
    hourlyCtx.fillText(String(v), 2, y + 3);
  }
  hourlyCtx.strokeStyle = "#161614";
  hourlyCtx.beginPath(); hourlyCtx.moveTo(padL, padT + ph); hourlyCtx.lineTo(w - padR, padT + ph); hourlyCtx.stroke();

  const stepH = w < 420 ? 6 : 4;
  for (let hr = 0; hr <= 24; hr += stepH) {
    const x = padL + (hr / 24) * pw;
    hourlyCtx.fillText(`${String(hr).padStart(2, "0")}h`, x - 7, h - 3);
  }

  const bw = pw / 24;
  for (const hr of hourly) {
    const x = padL + hr.hour_utc * bw + 1.5;
    const bh = Math.min(1, hr.low_nic / 180) * ph;
    hourlyCtx.fillStyle = "rgba(161, 98, 7, 0.22)";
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
    hourlyCtx.lineWidth = 1.5;
    hourlyCtx.stroke();
    if (fill) {
      hourlyCtx.lineTo(padL + pw, padT + ph);
      hourlyCtx.lineTo(padL, padT + ph);
      hourlyCtx.closePath();
      hourlyCtx.fillStyle = fill;
      hourlyCtx.fill();
    }
  }
  line("region", "#1d4e78", "rgba(29, 78, 120, 0.08)");
  line("core", "#b83227", "rgba(184, 50, 39, 0.08)");
  line("iran", "#8a857b", null);

  if (mode === "timelapse") {
    const cx = padL + (curMin / 1440) * pw;
    hourlyCtx.strokeStyle = "#161614";
    hourlyCtx.lineWidth = 1.4;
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

  if (dayData) {
    if (mode === "alltracks") {
      drawDayTracks(mapCtx, w, h, dayData);
      document.getElementById("hudClock").textContent = "24時間 全軌跡";
      document.getElementById("hudNums").textContent = `周辺 ${meta.total.toLocaleString()} · コア ${meta.core.toLocaleString()} · 低NIC ${meta.nic_pct.toFixed(0)}%`;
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

  document.querySelectorAll("#dateTabs .tab").forEach(b => b.classList.toggle("active", b.dataset.date === activeDate));
  document.querySelectorAll("#dayStrip .day-cell").forEach(p => p.classList.toggle("active", p.dataset.date === activeDate));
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
  const strip = document.getElementById("dayStrip");
  BOOT.days.forEach((d) => {
    const b = document.createElement("button");
    b.className = "tab" + (d.date === activeDate ? " active" : "");
    b.dataset.date = d.date;
    b.textContent = d.short;
    b.onclick = () => selectState({ date: d.date });
    tabs.appendChild(b);

    const p = document.createElement("button");
    p.className = "day-cell" + (d.date === activeDate ? " active" : "");
    p.dataset.date = d.date;
    p.innerHTML = `
      <div class="dc-date">${d.date}</div>
      <div class="dc-label">${d.label}</div>
      <div class="dc-figs">周辺 <strong>${d.total.toLocaleString()}</strong> / コア <strong style="color:var(--crimson)">${d.core.toLocaleString()}</strong><br>低NIC <strong style="color:var(--ochre)">${d.nic_pct.toFixed(1)}%</strong></div>
    `;
    p.onclick = () => {
      const target = document.querySelector(`.beat[data-date="${d.date}"]`);
      if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
      selectState({ date: d.date });
    };
    strip.appendChild(p);
  });
}

function setupScrolly() {
  if (scrollyObserver) scrollyObserver.disconnect();
  const beats = Array.from(document.querySelectorAll(".beat"));
  beats.forEach(c => { c.onclick = () => activateBeat(c); });
  const margin = isMobile() ? "-44% 0px -18% 0px" : "-32% 0px -38% 0px";
  scrollyObserver = new IntersectionObserver((entries) => {
    let best = null;
    for (const e of entries) {
      if (e.isIntersecting && (!best || e.intersectionRatio > best.intersectionRatio)) best = e;
    }
    if (best) activateBeat(best.target);
  }, { rootMargin: margin, threshold: [0.1, 0.35, 0.65] });
  beats.forEach(c => scrollyObserver.observe(c));
}

function activateBeat(card) {
  document.querySelectorAll(".beat").forEach(c => c.classList.remove("active"));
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
  document.getElementById("btnPlay").textContent = playing ? "❚❚" : "▶";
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
  if (!collapsed) { resizeAll(); render(); }
};

hourlyCanvas.addEventListener("click", (e) => {
  const r = hourlyCanvas.getBoundingClientRect();
  const frac = Math.max(0, Math.min(1, (e.clientX - r.left - 28) / (r.width - 36)));
  curMin = Math.floor(frac * 1439);
  selectState({ mode: "timelapse", min: curMin });
});

dailyCanvas.addEventListener("click", (e) => {
  const r = dailyCanvas.getBoundingClientRect();
  const pad = r.width < 520 ? 32 : 42;
  const frac = Math.max(0, Math.min(0.999, (e.clientX - r.left - pad) / (r.width - pad * 2)));
  const idx = Math.floor(frac * BOOT.days.length);
  const d = BOOT.days[idx];
  if (d) {
    const target = document.querySelector(`.beat[data-date="${d.date}"]`);
    if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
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
  if (f & 8) tags.push("GPS低下");
  if (f & 2) tags.push("イラン領空");
  tooltip.innerHTML = `
    <div><strong>${ac[1] || ac[0]}</strong> ${ac[2] ? `(${ac[2]})` : ""}</div>
    <div style="color:#6e6c65">ICAO ${ac[0]} ${ac[3] ? `· ${ac[3]}` : ""}</div>
    <div style="font-family:var(--mono);font-size:10.5px">${best.lat.toFixed(2)}°N, ${best.lon.toFixed(2)}°E</div>
    ${tags.length ? `<div style="margin-top:2px;color:#b83227;font-weight:700">${tags.join(" / ")}</div>` : ""}
  `;
  tooltip.style.display = "block";
  tooltip.style.left = Math.max(6, Math.min(r.width - 175, mx + 10)) + "px";
  tooltip.style.top = Math.max(6, Math.min(r.height - 80, my - 12)) + "px";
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
  if (nowM !== lastWasMobile) { lastWasMobile = nowM; setupScrolly(); }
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
        .replace("padding: 28px 24px 80px;", "padding: 4px 0 24px;")
        .replace("max-width: 1240px;\n    margin: 0 auto;", "width: 100%;")
        .replace("padding-bottom: 220px;", "padding-bottom: 24px;")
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
