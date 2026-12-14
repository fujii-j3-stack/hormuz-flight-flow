#!/usr/bin/env python3
"""
Build the interactive Strait of Hormuz ADS-B flow prototype HTML files:
  1. Full standalone version in workspace (index.html)
  2. Compact inline visual (< 512 KB) in ORCA_CHAT_SCRATCH_DIR
"""
import json
import os
import sys

WORKSPACE = r"C:\Users\jun\orca\workspaces\record\menhaden"
DATA_PATH = os.path.join(WORKSPACE, "data", "hormuz_2026-02-28.json")
GEO_PATH = os.path.join(WORKSPACE, "data", "hormuz_geo.json")
OUT_WORKSPACE = os.path.join(WORKSPACE, "index.html")
SCRATCH_DIR = os.environ.get(
    "ORCA_CHAT_SCRATCH_DIR",
    r"C:\Users\jun\AppData\Roaming\orca\chat-scratch\3f32ab363559d9d03b732e6643c55fb5",
)
OUT_INLINE = os.path.join(SCRATCH_DIR, "hormuz-flight-flow-20260228.html")

FEATURED_CALLSIGNS = ["VVPE661", "AXB195", "IGO65F", "KNE501", "KMF995", "MSR901"]


def compress_geo(geo, step_deg=0.05):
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
                # Flatten to [lo,la,lo,la,...] scaled by 100
                flat = []
                for lo2, la2 in sr:
                    flat.append(int(round(lo2 * 100)))
                    flat.append(int(round(la2 * 100)))
                rings.append(flat)
        if rings:
            out.append({"i": c["iso"], "r": rings})
    return out


def pack_aircraft(aircraft_list, max_pts_normal=16, max_pts_special=36, min_dt_sec=90):
    """
    Pack all aircraft compactly:
      [id, flight, type, reg, flags_bitmask, flat_pts]
    flags_bitmask: 1=core, 2=iran, 4=mil, 8=low_nic, 16=u_turn, 32=featured
    flat_pts: [t_min, lat*100, lon*100, ...] (integers)
    """
    packed = []
    for idx, a in enumerate(aircraft_list):
        fl = a.get("flight") or ""
        is_feat = fl in FEATURED_CALLSIGNS
        is_spec = is_feat or a["mil"] or a["u_turn"]
        pts = a["pts"]
        if len(pts) < 2:
            continue

        limit = max_pts_special if is_spec else max_pts_normal
        dt_req = 45 if is_spec else min_dt_sec

        chosen = [pts[0]]
        last_t = pts[0][0]
        last_la = pts[0][1]
        last_lo = pts[0][2]
        for p in pts[1:-1]:
            if (p[0] - last_t >= dt_req) or (abs(p[1] - last_la) >= 0.14) or (abs(p[2] - last_lo) >= 0.14):
                chosen.append(p)
                last_t, last_la, last_lo = p[0], p[1], p[2]
        if pts[-1][0] != chosen[-1][0]:
            chosen.append(pts[-1])

        # Uniform decimation if still above limit
        if len(chosen) > limit:
            step = (len(chosen) - 1) / (limit - 1)
            chosen = [chosen[int(round(i * step))] for i in range(limit)]

        flat = []
        for p in chosen:
            flat.append(int(round(p[0] / 60)))        # minutes 0..1440
            flat.append(int(round(p[1] * 100)))       # lat * 100
            flat.append(int(round(p[2] * 100)))       # lon * 100

        flags = (
            (1 if a["core"] else 0)
            | (2 if a["iran"] else 0)
            | (4 if a["mil"] else 0)
            | (8 if a["low_nic"] else 0)
            | (16 if a["u_turn"] else 0)
            | (32 if is_feat else 0)
        )
        packed.append([
            a["icao"],
            fl,
            a.get("type") or "",
            a.get("reg") or "",
            flags,
            flat,
        ])
    return packed


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ホルムズ海峡 航空機フロー可視化（2026-02-28 ADS-B 実測プロトタイプ）</title>
<style>
  *, *::before, *::after { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    background: var(--background, #0b111c);
    color: var(--foreground, #e5ecf6);
    font-family: var(--font-sans, "Segoe UI", "Hiragino Kaku Gothic ProN", "Yu Gothic UI", system-ui, sans-serif);
    font-size: 14px;
    line-height: 1.5;
  }
  .viz-root {
    width: 100%;
    __ROOT_EXTRA_CSS__
  }
  .editorial-head {
    margin-bottom: 14px;
  }
  .eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--chart-1, #38bdf8);
    margin-bottom: 4px;
  }
  .eyebrow-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #f43f5e;
    display: inline-block;
  }
  h1 {
    margin: 0 0 6px 0;
    font-size: 20px;
    font-weight: 800;
    letter-spacing: -0.01em;
    line-height: 1.3;
  }
  .lead {
    margin: 0;
    font-size: 13px;
    color: var(--muted-foreground, #94a3b8);
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
    margin: 14px 0;
  }
  @media (max-width: 720px) {
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  .kpi {
    background: var(--card, #111927);
    border: 1px solid var(--border, #233044);
    border-radius: var(--radius, 8px);
    padding: 10px 12px;
  }
  .kpi-label {
    font-size: 11px;
    color: var(--muted-foreground, #94a3b8);
    margin-bottom: 2px;
  }
  .kpi-val {
    font-size: 19px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
  }
  .kpi-sub {
    font-size: 11px;
    color: var(--muted-foreground, #94a3b8);
    margin-top: 2px;
  }
  .kpi-accent-red { color: #f43f5e; }
  .kpi-accent-amber { color: #f59e0b; }
  .kpi-accent-cyan { color: #38bdf8; }
  .kpi-accent-violet { color: #a78bfa; }

  .chapters {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 8px;
    margin-bottom: 12px;
  }
  @media (max-width: 760px) {
    .chapters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  .chap-btn {
    text-align: left;
    background: var(--card, #111927);
    color: var(--card-foreground, #e5ecf6);
    border: 1px solid var(--border, #233044);
    border-radius: var(--radius, 8px);
    padding: 8px 10px;
    cursor: pointer;
    transition: border-color 0.15s, background 0.15s;
  }
  .chap-btn:hover {
    background: var(--accent, #1b283d);
    color: var(--accent-foreground, #f8fafc);
  }
  .chap-btn.active {
    border-color: #38bdf8;
    box-shadow: inset 0 0 0 1px #38bdf8;
  }
  .chap-time {
    font-family: var(--font-mono, ui-monospace, monospace);
    font-size: 11px;
    font-weight: 700;
    color: #38bdf8;
  }
  .chap-title {
    font-size: 12px;
    font-weight: 700;
    margin: 2px 0;
  }
  .chap-desc {
    font-size: 11px;
    color: var(--muted-foreground, #94a3b8);
    line-height: 1.35;
  }

  /* Scoped dark radar stage */
  .radar-stage {
    background: #070d18;
    color: #e2e8f0;
    border: 1px solid var(--border, #233044);
    border-radius: var(--radius, 10px);
    padding: 16px;
    position: relative;
  }
  .stage-toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }
  .btn-group {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 5px;
    align-items: center;
  }
  .ctrl-btn {
    background: #132036;
    color: #cbd5e1;
    border: 1px solid #263956;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .ctrl-btn:hover { background: #1c2f4f; color: #ffffff; }
  .ctrl-btn.active {
    background: #0ea5e9;
    border-color: #38bdf8;
    color: #03111f;
  }
  .ctrl-btn.warn.active {
    background: #f59e0b;
    border-color: #fbbf24;
    color: #1c1000;
  }
  .ctrl-btn.danger.active {
    background: #f43f5e;
    border-color: #fb7185;
    color: #ffffff;
  }
  .ctrl-btn.mil.active {
    background: #a78bfa;
    border-color: #c4b5fd;
    color: #120624;
  }

  .map-wrap {
    position: relative;
    width: 100%;
    height: 440px;
    border-radius: 8px;
    overflow: hidden;
    background: #060b14;
    border: 1px solid #1b2b44;
  }
  canvas#mapCanvas {
    width: 100%;
    height: 100%;
    display: block;
    cursor: crosshair;
  }
  .hud-clock {
    position: absolute;
    top: 12px;
    left: 12px;
    background: rgba(7, 13, 24, 0.86);
    border: 1px solid #243754;
    border-radius: 8px;
    padding: 8px 12px;
    pointer-events: none;
    backdrop-filter: blur(4px);
  }
  .hud-utc {
    font-family: var(--font-mono, ui-monospace, monospace);
    font-size: 20px;
    font-weight: 800;
    color: #f8fafc;
    letter-spacing: 0.03em;
  }
  .hud-local {
    font-family: var(--font-mono, ui-monospace, monospace);
    font-size: 11px;
    color: #94a3b8;
  }
  .hud-live-counts {
    display: flex;
    gap: 10px;
    margin-top: 5px;
    font-size: 11px;
    font-weight: 700;
  }
  .hud-badge {
    position: absolute;
    top: 12px;
    right: 12px;
    max-width: 280px;
    background: rgba(7, 13, 24, 0.88);
    border: 1px solid #243754;
    border-left: 3px solid #38bdf8;
    border-radius: 6px;
    padding: 7px 10px;
    font-size: 11.5px;
    line-height: 1.4;
    color: #e2e8f0;
    pointer-events: none;
  }
  .hud-legend {
    position: absolute;
    bottom: 10px;
    left: 12px;
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    background: rgba(7, 13, 24, 0.82);
    border: 1px solid #1e2f4a;
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 11px;
    color: #cbd5e1;
    pointer-events: none;
  }
  .leg-item { display: inline-flex; align-items: center; gap: 5px; }
  .leg-sw { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }

  .tooltip {
    position: absolute;
    display: none;
    pointer-events: none;
    background: rgba(9, 16, 30, 0.96);
    border: 1px solid #38bdf8;
    border-radius: 6px;
    padding: 7px 10px;
    font-size: 11.5px;
    color: #f1f5f9;
    z-index: 20;
    min-width: 170px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.5);
  }
  .tooltip strong { color: #38bdf8; font-size: 13px; }

  .scrubber-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-top: 10px;
  }
  input[type=range]#timeSlider {
    flex: 1;
    accent-color: #38bdf8;
    cursor: pointer;
  }
  .chart-wrap {
    margin-top: 10px;
    height: 145px;
    width: 100%;
    position: relative;
    background: #0a1220;
    border: 1px solid #1b2b44;
    border-radius: 8px;
    overflow: hidden;
  }
  canvas#chartCanvas {
    width: 100%;
    height: 100%;
    display: block;
    cursor: pointer;
  }

  .featured-section {
    margin-top: 12px;
    background: var(--card, #111927);
    border: 1px solid var(--border, #233044);
    border-radius: var(--radius, 8px);
    padding: 12px 14px;
  }
  .featured-title {
    font-size: 12px;
    font-weight: 700;
    margin: 0 0 8px 0;
    color: var(--foreground, #e5ecf6);
  }
  .featured-list {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .feat-chip {
    background: var(--secondary, #182336);
    color: var(--secondary-foreground, #e2e8f0);
    border: 1px solid var(--border, #293850);
    border-radius: 999px;
    padding: 4px 10px;
    font-size: 11.5px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .feat-chip:hover {
    background: var(--accent, #22324d);
    color: var(--accent-foreground, #ffffff);
  }
  .feat-chip.active {
    border-color: #f43f5e;
    box-shadow: inset 0 0 0 1px #f43f5e;
  }
  .chip-tag {
    font-size: 10px;
    font-weight: 700;
    padding: 1px 5px;
    border-radius: 4px;
  }
  .tag-mil { background: rgba(167,139,250,0.22); color: #c4b5fd; }
  .tag-uturn { background: rgba(244,63,94,0.22); color: #fda4af; }
  .tag-nic { background: rgba(245,158,11,0.22); color: #fcd34d; }

  .footnote {
    margin-top: 10px;
    font-size: 11px;
    color: var(--muted-foreground, #94a3b8);
  }
</style>
</head>
<body>
<div class="viz-root">
  <div class="editorial-head">
    <div class="eyebrow"><span class="eyebrow-dot"></span>ADS-B REAL DATA PROTOTYPE · 2026-02-28 (UTC)</div>
    <h1>ホルムズ海峡、空白の空へ — 衝突当日の航空機フロー 24時間</h1>
    <p class="lead">ADSB.lol オープン履歴アーカイブ（全世界 70,970 機）からホルムズ海峡・ペルシャ湾周辺を通過した全 1,296 機を抽出。攻撃開始に伴うイラン領空の空白化、GPS精度低下（NIC≤4）の急増、民間機のUターン・迂回を再現。</p>
  </div>

  <div class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">周辺空域の総抽出機数</div>
      <div class="kpi-val kpi-accent-cyan">1,296 機</div>
      <div class="kpi-sub">海峡コア通過 560 機 / イラン側 105 機</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">ホルムズ海峡コア通過（時間あたり）</div>
      <div class="kpi-val kpi-accent-red">129 → 0 機/時</div>
      <div class="kpi-sub">05h UTC ピークから 14h には 4 機（-97%）</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">GPS精度低下（低NIC ≤ 4）検出</div>
      <div class="kpi-val kpi-accent-amber">235 機</div>
      <div class="kpi-sub">09h UTC に 47 機/時へ急増（平時比 約3倍）</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">引き返し・Uターン挙動 / 軍用機</div>
      <div class="kpi-val kpi-accent-violet">82 機 / 11 機</div>
      <div class="kpi-sub">04h台に米無人偵察機 RQ-4 を確認</div>
    </div>
  </div>

  <div class="chapters" id="chapters">
    <button class="chap-btn active" data-min="245" data-mode="timelapse">
      <div class="chap-time">04:05 UTC (現地 08:05)</div>
      <div class="chap-title">① 平時の大動脈と偵察</div>
      <div class="chap-desc">毎時300機超が往来。03:39〜04:48に米軍 RQ-4 Global Hawk が海峡付近を飛行。</div>
    </button>
    <button class="chap-btn" data-min="450" data-mode="timelapse">
      <div class="chap-time">07:30 UTC (現地 11:30)</div>
      <div class="chap-title">② イラン領空が空白化</div>
      <div class="chap-desc">06:00以降、イラン南部領空の通過機が90分で 15機→0機 に急落。</div>
    </button>
    <button class="chap-btn" data-min="570" data-mode="timelapse">
      <div class="chap-time">09:30 UTC (現地 13:30)</div>
      <div class="chap-title">③ GPS妨害ピークとUターン</div>
      <div class="chap-desc">低NIC機が47機/時に急増。民間機が湾岸手前で次々と引き返し・迂回。</div>
    </button>
    <button class="chap-btn" data-min="840" data-mode="compare">
      <div class="chap-time">比較モード（攻撃前 vs 後）</div>
      <div class="chap-title">④ 沈黙した海峡（重ね比較）</div>
      <div class="chap-desc">攻撃前（00–06h）の過密航路と攻撃後（11–23h）の迂回・空白を一望。</div>
    </button>
  </div>

  <div class="radar-stage">
    <div class="stage-toolbar">
      <div class="btn-group">
        <button class="ctrl-btn active" id="btnModeTimelapse">▶ タイムラプス再生</button>
        <button class="ctrl-btn" id="btnModeCompare">⇄ 攻撃前／後 重ね比較</button>
      </div>
      <div class="btn-group">
        <button class="ctrl-btn active" data-filter="all">全機体 (1,296)</button>
        <button class="ctrl-btn danger" data-filter="uturn">Uターン (82)</button>
        <button class="ctrl-btn warn" data-filter="nic">GPS低下 (235)</button>
        <button class="ctrl-btn mil" data-filter="mil">軍用機 (11)</button>
      </div>
    </div>

    <div class="map-wrap">
      <canvas id="mapCanvas"></canvas>
      <div class="hud-clock">
        <div class="hud-utc" id="hudUtc">04:05 UTC</div>
        <div class="hud-local" id="hudLocal">ドバイ/UAE 08:05 · テヘラン 07:35 · 日本 13:05</div>
        <div class="hud-live-counts">
          <span style="color:#38bdf8" id="hudRegion">周辺: --機</span>
          <span style="color:#f43f5e" id="hudCore">海峡コア: --機</span>
          <span style="color:#f59e0b" id="hudIran">イラン側: --機</span>
        </div>
      </div>
      <div class="hud-badge" id="hudNarrative">
        平時のホルムズ海峡。欧州・インド・湾岸を結ぶ民間機が過密に往来。
      </div>
      <div class="hud-legend" id="hudLegend"></div>
      <div class="tooltip" id="tooltip"></div>
    </div>

    <div class="scrubber-row" id="scrubberRow">
      <button class="ctrl-btn active" id="btnPlayPause">❚❚ 一時停止</button>
      <button class="ctrl-btn" id="btnSpeed">速度 3x</button>
      <input type="range" id="timeSlider" min="0" max="1439" value="245" step="1">
      <span style="font-family:var(--font-mono,monospace);font-size:11px;color:#94a3b8;min-width:74px;text-align:right" id="sliderLabel">04:05 UTC</span>
    </div>

    <div class="chart-wrap">
      <canvas id="chartCanvas"></canvas>
    </div>
  </div>

  <div class="featured-section">
    <div class="featured-title">注目フライトをハイライト（クリックで該当時刻へジャンプ＆軌跡強調）</div>
    <div class="featured-list" id="featuredList"></div>
  </div>

  <div class="footnote">
    出典: ADSB.lol globe_history_2026 (v2026.02.28-planes-readsb-prod-0, ODbL 1.0) / 地図境界: Natural Earth 50m。地上ADS-B受信局ベースのため、イラン内陸部など受信局密度が低い区間では軌跡が途切れる場合があります。
  </div>
</div>

<script>
const DATA = __EMBEDDED_DATA__;

// Projection bounds
const LON_MIN = 45.5, LON_MAX = 62.5;
const LAT_MIN = 20.5, LAT_MAX = 32.5;
const CORE_BOX = [25.2, 27.4, 54.5, 57.5]; // lat0, lat1, lon0, lon1

const CITIES = [
  { name: "Dubai (DXB)", lat: 25.25, lon: 55.36, hub: true },
  { name: "Doha (DOH)", lat: 25.27, lon: 51.61, hub: true },
  { name: "Abu Dhabi (AUH)", lat: 24.43, lon: 54.65, hub: true },
  { name: "Muscat (MCT)", lat: 23.59, lon: 58.28, hub: true },
  { name: "Bandar Abbas", lat: 27.22, lon: 56.38, iran: true },
  { name: "Shiraz (SYZ)", lat: 29.54, lon: 52.59, iran: true },
  { name: "Kuwait (KWI)", lat: 29.23, lon: 47.97, hub: false },
  { name: "Bahrain (BAH)", lat: 26.27, lon: 50.63, hub: false },
  { name: "Riyadh (RUH)", lat: 24.96, lon: 46.70, hub: false },
];

const FEATURED_INFO = {
  "VVPE661": { label: "VVPE661 (米軍 RQ-4 Global Hawk)", tag: "軍用偵察", cls: "tag-mil", focusMin: 245 },
  "AXB195":  { label: "AXB195 (Air India Express)", tag: "Uターン", cls: "tag-uturn", focusMin: 440 },
  "IGO65F":  { label: "IGO65F (IndiGo)", tag: "Uターン+GPS低下", cls: "tag-nic", focusMin: 410 },
  "KNE501":  { label: "KNE501 (flynas)", tag: "Uターン", cls: "tag-uturn", focusMin: 460 },
  "KMF995":  { label: "KMF995 (Kam Air)", tag: "イラン側+Uターン", cls: "tag-uturn", focusMin: 480 },
  "MSR901":  { label: "MSR901 (EgyptAir)", tag: "Uターン", cls: "tag-uturn", focusMin: 390 },
};

// State
let mode = "timelapse"; // "timelapse" | "compare"
let filter = "all";     // "all" | "uturn" | "nic" | "mil"
let curMin = 245;       // 0..1439 (minutes from 00:00 UTC)
let playing = true;
let speedIdx = 1;
const SPEEDS = [1, 3, 6]; // sim minutes per ~sec (scaled nicely)
let selectedFlight = null;
let hoveredAircraft = null;
let lastScreenPoints = [];

const mapCanvas = document.getElementById("mapCanvas");
const mapCtx = mapCanvas.getContext("2d");
const chartCanvas = document.getElementById("chartCanvas");
const chartCtx = chartCanvas.getContext("2d");
const slider = document.getElementById("timeSlider");
const tooltip = document.getElementById("tooltip");

function fmtTime(mins) {
  const m = Math.max(0, Math.min(1439, Math.floor(mins)));
  const hh = String(Math.floor(m / 60)).padStart(2, "0");
  const mm = String(m % 60).padStart(2, "0");
  return `${hh}:${mm}`;
}

function fmtOffset(mins, offsetMin) {
  const m = (Math.floor(mins) + offsetMin + 1440) % 1440;
  return fmtTime(m);
}

function proj(lon, lat, w, h) {
  // Equirectangular adjusted by cos(26.5 deg) for natural aspect ratio
  const cosLat = Math.cos(26.5 * Math.PI / 180);
  const geoW = (LON_MAX - LON_MIN) * cosLat;
  const geoH = (LAT_MAX - LAT_MIN);
  const scale = Math.min(w / geoW, h / geoH);
  const ox = (w - geoW * scale) * 0.5;
  const oy = (h - geoH * scale) * 0.5;
  const x = ox + (lon - LON_MIN) * cosLat * scale;
  const y = oy + (LAT_MAX - lat) * scale;
  return [x, y];
}

function resizeCanvases() {
  const dpr = window.devicePixelRatio || 1;
  for (const cv of [mapCanvas, chartCanvas]) {
    const rect = cv.getBoundingClientRect();
    cv.width = Math.max(1, Math.floor(rect.width * dpr));
    cv.height = Math.max(1, Math.floor(rect.height * dpr));
  }
}

function matchesFilter(ac) {
  const f = ac[4];
  if (filter === "uturn") return (f & 16) !== 0;
  if (filter === "nic") return (f & 8) !== 0;
  if (filter === "mil") return (f & 4) !== 0;
  return true;
}

function getNarrative(m) {
  if (mode === "compare") {
    return "シアン＝攻撃前（00:00–06:00 UTC）の過密な通過航路 / アンバー＝攻撃後（11:00–23:00 UTC）。イラン領空とホルムズ海峡がぽっかり空白化し、サウジ・オマーン側へ退避。";
  }
  if (selectedFlight && FEATURED_INFO[selectedFlight]) {
    return `ハイライト中: ${FEATURED_INFO[selectedFlight].label} — クリック解除で通常表示へ戻ります。`;
  }
  if (m < 360) {
    return "【平時・攻撃前】毎時300機超が往来。03:39–04:48 UTC には米無人偵察機 RQ-4 Global Hawk (VVPE661) が海峡付近を飛行。";
  }
  if (m < 480) {
    return "【第1波・イラン領空空白化】06:00 UTC 以降、イラン南部領空の通過機が90分で 15機→0機 へ急落。";
  }
  if (m < 660) {
    return "【第2波・GPS妨害急増とUターン連鎖】09h UTC に低NIC（GPS精度低下）が47機/時へ急増。湾岸へ向かっていた民間機が次々と引き返し。";
  }
  return "【海峡の沈黙】ホルムズ海峡コア領域は平時129機/時→0〜15機/時へ激減。残る便もサウジ・オマーン側へ大きく迂回。";
}

function updateLegend() {
  const el = document.getElementById("hudLegend");
  if (mode === "compare") {
    el.innerHTML = `
      <span class="leg-item"><span class="leg-sw" style="background:#38bdf8"></span>攻撃前 00:00–06:00 UTC</span>
      <span class="leg-item"><span class="leg-sw" style="background:#f97316"></span>攻撃後 11:00–23:00 UTC</span>
      <span class="leg-item"><span class="leg-sw" style="background:#a78bfa"></span>軍用機</span>
    `;
  } else {
    el.innerHTML = `
      <span class="leg-item"><span class="leg-sw" style="background:#38bdf8"></span>民間機</span>
      <span class="leg-item"><span class="leg-sw" style="background:#f59e0b"></span>GPS低下 (NIC≤4)</span>
      <span class="leg-item"><span class="leg-sw" style="background:#f43f5e"></span>Uターン・引き返し</span>
      <span class="leg-item"><span class="leg-sw" style="background:#c084fc"></span>軍用機</span>
    `;
  }
}

function drawBaseMap(ctx, w, h) {
  // Deep sea background
  ctx.fillStyle = "#060c17";
  ctx.fillRect(0, 0, w, h);

  // Subtle graticule
  ctx.strokeStyle = "rgba(56, 189, 248, 0.06)";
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
  for (const c of DATA.geo) {
    const isIran = c.i === "IRN";
    ctx.fillStyle = isIran ? "#1a131c" : "#0f1a2b";
    ctx.strokeStyle = isIran ? "rgba(244, 63, 94, 0.42)" : "rgba(148, 163, 184, 0.25)";
    ctx.lineWidth = isIran ? 1.4 : 1.0;

    for (const flat of c.r) {
      ctx.beginPath();
      for (let i = 0; i < flat.length; i += 2) {
        const [x, y] = proj(flat[i] / 100, flat[i + 1] / 100, w, h);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  }

  // Strait of Hormuz core box highlight
  const [cx1, cy1] = proj(CORE_BOX[2], CORE_BOX[1], w, h);
  const [cx2, cy2] = proj(CORE_BOX[3], CORE_BOX[0], w, h);
  ctx.save();
  ctx.setLineDash([5, 4]);
  ctx.strokeStyle = "rgba(244, 63, 94, 0.55)";
  ctx.fillStyle = "rgba(244, 63, 94, 0.05)";
  ctx.lineWidth = 1.2;
  ctx.fillRect(cx1, cy1, cx2 - cx1, cy2 - cy1);
  ctx.strokeRect(cx1, cy1, cx2 - cx1, cy2 - cy1);
  ctx.restore();

  // Region labels
  ctx.save();
  ctx.font = "700 12px system-ui, sans-serif";
  ctx.fillStyle = "rgba(244, 63, 94, 0.72)";
  const [ix, iy] = proj(54.0, 29.8, w, h);
  ctx.fillText("IRAN AIRSPACE (イラン領空)", ix - 70, iy);

  ctx.font = "700 11px system-ui, sans-serif";
  ctx.fillStyle = "rgba(251, 113, 133, 0.9)";
  ctx.fillText("ホルムズ海峡コア", cx1 + 4, cy1 - 5);

  ctx.fillStyle = "rgba(148, 163, 184, 0.5)";
  ctx.font = "600 11px system-ui, sans-serif";
  const [sx, sy] = proj(47.2, 23.0, w, h);
  ctx.fillText("SAUDI ARABIA", sx, sy);
  const [ox, oy] = proj(56.7, 22.0, w, h);
  ctx.fillText("OMAN", ox, oy);
  const [px, py] = proj(51.2, 26.8, w, h);
  ctx.fillText("Persian Gulf", px, py);
  ctx.restore();

  // City / airport markers
  ctx.save();
  ctx.font = "600 10px system-ui, sans-serif";
  for (const city of CITIES) {
    const [x, y] = proj(city.lon, city.lat, w, h);
    ctx.fillStyle = city.iran ? "#fb7185" : (city.hub ? "#94a3b8" : "#64748b");
    ctx.beginPath();
    ctx.arc(x, y, city.hub ? 2.8 : 2.0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = city.iran ? "rgba(253,164,175,0.85)" : "rgba(203,213,225,0.72)";
    ctx.fillText(city.name, x + 5, y + 3);
  }
  ctx.restore();
}

function drawCompare(ctx, w, h) {
  lastScreenPoints = [];
  for (const ac of DATA.aircraft) {
    if (!matchesFilter(ac)) continue;
    const pts = ac[5];
    const t0 = pts[0], t1 = pts[pts.length - 3];
    const flags = ac[4];
    const isSel = selectedFlight && ac[1] === selectedFlight;
    const isMil = (flags & 4) !== 0;

    // Classify pre-conflict (0..360) vs post-conflict (660..1440)
    const isPre = t0 < 360;
    const isPost = t1 >= 660;
    if (!isPre && !isPost && !isSel && !isMil) continue;

    ctx.beginPath();
    for (let i = 0; i < pts.length; i += 3) {
      const [x, y] = proj(pts[i + 2] / 100, pts[i + 1] / 100, w, h);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    if (isSel) {
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 2.6;
    } else if (isMil) {
      ctx.strokeStyle = "rgba(192, 132, 252, 0.85)";
      ctx.lineWidth = 1.6;
    } else if (isPost) {
      ctx.strokeStyle = "rgba(249, 115, 22, 0.42)";
      ctx.lineWidth = 1.05;
    } else {
      ctx.strokeStyle = "rgba(56, 189, 248, 0.22)";
      ctx.lineWidth = 0.9;
    }
    ctx.stroke();
  }
}

function drawTimelapse(ctx, w, h) {
  lastScreenPoints = [];
  const trailMins = 28; // visible wake trail length
  let activeRegion = 0, activeCore = 0, activeIran = 0;

  for (const ac of DATA.aircraft) {
    const fl = ac[1];
    const flags = ac[4];
    const isSel = selectedFlight && fl === selectedFlight;
    if (!isSel && !matchesFilter(ac)) continue;

    const pts = ac[5];
    const tStart = pts[0];
    const tEnd = pts[pts.length - 3];

    // If selected, draw full day path faintly
    if (isSel) {
      ctx.beginPath();
      for (let i = 0; i < pts.length; i += 3) {
        const [x, y] = proj(pts[i + 2] / 100, pts[i + 1] / 100, w, h);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = "rgba(255, 255, 255, 0.35)";
      ctx.lineWidth = 2.0;
      ctx.stroke();
    }

    if (curMin < tStart || curMin > tEnd + 6) continue;

    // Interpolate current position and collect trail points
    let curLat = null, curLon = null;
    const trail = [];
    for (let i = 0; i < pts.length; i += 3) {
      const t = pts[i], la = pts[i + 1] / 100, lo = pts[i + 2] / 100;
      if (t >= curMin - trailMins && t <= curMin) {
        trail.push([lo, la]);
      }
      if (i + 3 < pts.length) {
        const tn = pts[i + 3];
        if (t <= curMin && curMin <= tn) {
          const r = tn > t ? (curMin - t) / (tn - t) : 0;
          const lan = pts[i + 4] / 100, lon = pts[i + 5] / 100;
          // Ignore huge telemetry jumps (>2.5 deg)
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
      } else {
        continue;
      }
    }

    activeRegion++;
    if (curLat >= CORE_BOX[0] && curLat <= CORE_BOX[1] && curLon >= CORE_BOX[2] && curLon <= CORE_BOX[3]) activeCore++;
    if (curLat >= 27.0 && curLon >= 49.0) activeIran++;

    const isMil = (flags & 4) !== 0;
    const isUturn = (flags & 16) !== 0;
    const isLowNic = (flags & 8) !== 0;

    let color = "#38bdf8";
    let trailColor = "rgba(56, 189, 248, 0.45)";
    if (isMil) { color = "#c084fc"; trailColor = "rgba(192, 132, 252, 0.78)"; }
    else if (isUturn) { color = "#f43f5e"; trailColor = "rgba(244, 63, 94, 0.72)"; }
    else if (isLowNic) { color = "#f59e0b"; trailColor = "rgba(245, 158, 11, 0.62)"; }
    if (isSel) { color = "#ffffff"; trailColor = "#f43f5e"; }

    if (trail.length >= 2) {
      ctx.beginPath();
      let started = false;
      let prevLo = null, prevLa = null;
      for (const [lo, la] of trail) {
        const [x, y] = proj(lo, la, w, h);
        if (!started || (prevLo !== null && (Math.abs(lo - prevLo) > 2.2 || Math.abs(la - prevLa) > 2.2))) {
          ctx.moveTo(x, y);
          started = true;
        } else {
          ctx.lineTo(x, y);
        }
        prevLo = lo; prevLa = la;
      }
      ctx.strokeStyle = trailColor;
      ctx.lineWidth = isSel ? 2.6 : (isMil || isUturn ? 1.6 : 1.05);
      ctx.stroke();
    }

    const [px, py] = proj(curLon, curLat, w, h);
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(px, py, isSel ? 4.8 : (isMil || isUturn ? 3.0 : 2.1), 0, Math.PI * 2);
    ctx.fill();

    if (isSel || isMil) {
      ctx.font = "700 10px ui-monospace, monospace";
      ctx.fillStyle = "#ffffff";
      ctx.fillText(fl || ac[0], px + 6, py - 4);
    }

    lastScreenPoints.push({ x: px, y: py, ac, lat: curLat, lon: curLon });
  }

  document.getElementById("hudRegion").textContent = `表示中: ${activeRegion}機`;
  document.getElementById("hudCore").textContent = `海峡コア: ${activeCore}機`;
  document.getElementById("hudIran").textContent = `イラン側: ${activeIran}機`;
}

function drawChart() {
  const dpr = window.devicePixelRatio || 1;
  const w = chartCanvas.width / dpr;
  const h = chartCanvas.height / dpr;
  chartCtx.save();
  chartCtx.scale(dpr, dpr);

  chartCtx.fillStyle = "#0a1220";
  chartCtx.fillRect(0, 0, w, h);

  const padL = 36, padR = 14, padT = 18, padB = 24;
  const pw = w - padL - padR;
  const ph = h - padT - padB;

  const q15 = DATA.q15;
  const hourly = DATA.hourly;
  const maxRegion = Math.max(...q15.map(d => d.region), 200);
  const maxNic = Math.max(...hourly.map(d => d.low_nic), 50);

  // Horizontal grid
  chartCtx.strokeStyle = "rgba(148,163,184,0.12)";
  chartCtx.lineWidth = 1;
  chartCtx.font = "10px ui-monospace, monospace";
  chartCtx.fillStyle = "#64748b";
  for (let v = 0; v <= 200; v += 50) {
    const y = padT + ph * (1 - v / maxRegion);
    chartCtx.beginPath(); chartCtx.moveTo(padL, y); chartCtx.lineTo(w - padR, y); chartCtx.stroke();
    chartCtx.fillText(String(v), 6, y + 3);
  }

  // Hour ticks
  for (let hr = 0; hr <= 24; hr += 3) {
    const x = padL + (hr / 24) * pw;
    chartCtx.beginPath(); chartCtx.moveTo(x, padT); chartCtx.lineTo(x, h - padB); chartCtx.stroke();
    chartCtx.fillText(`${String(hr).padStart(2, "0")}h`, x - 8, h - 8);
  }

  // Highlight conflict onset band (06:00-10:00 UTC)
  const xOn0 = padL + (6 / 24) * pw;
  const xOn1 = padL + (10 / 24) * pw;
  chartCtx.fillStyle = "rgba(244, 63, 94, 0.09)";
  chartCtx.fillRect(xOn0, padT, xOn1 - xOn0, ph);

  // Hourly Low-NIC bars (background amber)
  const barW = pw / 24;
  for (const hr of hourly) {
    const x = padL + hr.hour_utc * barW + 2;
    const bh = (hr.low_nic / maxNic) * (ph * 0.45);
    chartCtx.fillStyle = "rgba(245, 158, 11, 0.28)";
    chartCtx.fillRect(x, padT + ph - bh, Math.max(2, barW - 4), bh);
  }

  // Helper to draw q15 series
  function drawSeries(key, stroke, fill) {
    chartCtx.beginPath();
    q15.forEach((d, idx) => {
      const x = padL + (idx / 95) * pw;
      const y = padT + ph * (1 - d[key] / maxRegion);
      if (idx === 0) chartCtx.moveTo(x, y);
      else chartCtx.lineTo(x, y);
    });
    chartCtx.strokeStyle = stroke;
    chartCtx.lineWidth = 1.8;
    chartCtx.stroke();

    if (fill) {
      chartCtx.lineTo(padL + pw, padT + ph);
      chartCtx.lineTo(padL, padT + ph);
      chartCtx.closePath();
      chartCtx.fillStyle = fill;
      chartCtx.fill();
    }
  }

  drawSeries("region", "#38bdf8", "rgba(56, 189, 248, 0.10)");
  drawSeries("core", "#f43f5e", "rgba(244, 63, 94, 0.14)");
  drawSeries("iran", "#c084fc", null);

  // Current time cursor
  if (mode === "timelapse") {
    const cx = padL + (curMin / 1440) * pw;
    chartCtx.strokeStyle = "#ffffff";
    chartCtx.lineWidth = 1.6;
    chartCtx.beginPath(); chartCtx.moveTo(cx, padT - 4); chartCtx.lineTo(cx, padT + ph); chartCtx.stroke();
    chartCtx.fillStyle = "#ffffff";
    chartCtx.beginPath(); chartCtx.arc(cx, padT - 4, 3, 0, Math.PI * 2); chartCtx.fill();
  }

  // Chart inline legend
  chartCtx.font = "600 10px system-ui, sans-serif";
  chartCtx.fillStyle = "#38bdf8"; chartCtx.fillText("━ 周辺全体(15分)", padL + 6, 12);
  chartCtx.fillStyle = "#f43f5e"; chartCtx.fillText("━ 海峡コア", padL + 106, 12);
  chartCtx.fillStyle = "#c084fc"; chartCtx.fillText("━ イラン側", padL + 172, 12);
  chartCtx.fillStyle = "#f59e0b"; chartCtx.fillText("■ GPS低下(毎時)", padL + 236, 12);

  chartCtx.restore();
}

function render() {
  const dpr = window.devicePixelRatio || 1;
  const w = mapCanvas.width / dpr;
  const h = mapCanvas.height / dpr;

  mapCtx.save();
  mapCtx.scale(dpr, dpr);
  drawBaseMap(mapCtx, w, h);
  if (mode === "compare") {
    drawCompare(mapCtx, w, h);
    document.getElementById("hudUtc").textContent = "前 vs 後 比較";
    document.getElementById("hudLocal").textContent = "攻撃前 00–06h UTC vs 攻撃後 11–23h UTC";
    document.getElementById("hudRegion").textContent = "全1,296機";
    document.getElementById("hudCore").textContent = "コア 560機";
    document.getElementById("hudIran").textContent = "イラン側 105機";
  } else {
    drawTimelapse(mapCtx, w, h);
    document.getElementById("hudUtc").textContent = `${fmtTime(curMin)} UTC`;
    document.getElementById("hudLocal").textContent = `UAE ${fmtOffset(curMin, 240)} · テヘラン ${fmtOffset(curMin, 210)} · 日本 ${fmtOffset(curMin, 540)}`;
    document.getElementById("sliderLabel").textContent = `${fmtTime(curMin)} UTC`;
    slider.value = Math.floor(curMin);
  }
  mapCtx.restore();

  document.getElementById("hudNarrative").textContent = getNarrative(curMin);
  drawChart();
}

// Animation loop
let lastTs = 0;
function tick(ts) {
  if (!lastTs) lastTs = ts;
  const dt = Math.min(0.1, (ts - lastTs) / 1000);
  lastTs = ts;
  if (mode === "timelapse" && playing) {
    curMin += dt * SPEEDS[speedIdx] * 6; // smooth speed
    if (curMin >= 1439) curMin = 0;
    render();
  }
  requestAnimationFrame(tick);
}

// UI wiring
function setMode(m) {
  mode = m;
  document.getElementById("btnModeTimelapse").classList.toggle("active", m === "timelapse");
  document.getElementById("btnModeCompare").classList.toggle("active", m === "compare");
  document.getElementById("scrubberRow").style.opacity = m === "compare" ? "0.4" : "1";
  updateLegend();
  render();
}

document.getElementById("btnModeTimelapse").onclick = () => setMode("timelapse");
document.getElementById("btnModeCompare").onclick = () => setMode("compare");

document.querySelectorAll("[data-filter]").forEach(btn => {
  btn.onclick = () => {
    filter = btn.dataset.filter;
    document.querySelectorAll("[data-filter]").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    render();
  };
});

document.getElementById("btnPlayPause").onclick = () => {
  playing = !playing;
  const b = document.getElementById("btnPlayPause");
  b.textContent = playing ? "❚❚ 一時停止" : "▶ 再生";
  b.classList.toggle("active", playing);
};

document.getElementById("btnSpeed").onclick = () => {
  speedIdx = (speedIdx + 1) % SPEEDS.length;
  document.getElementById("btnSpeed").textContent = `速度 ${SPEEDS[speedIdx]}x`;
};

slider.oninput = () => {
  curMin = Number(slider.value);
  setMode("timelapse");
  render();
};

// Click on chart to jump to time
chartCanvas.addEventListener("click", (e) => {
  const rect = chartCanvas.getBoundingClientRect();
  const x = e.clientX - rect.left;
  const padL = 36, padR = 14;
  const frac = Math.max(0, Math.min(1, (x - padL) / (rect.width - padL - padR)));
  curMin = Math.floor(frac * 1439);
  setMode("timelapse");
  render();
});

// Chapters
document.querySelectorAll(".chap-btn").forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll(".chap-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    selectedFlight = null;
    updateFeaturedChips();
    curMin = Number(btn.dataset.min);
    setMode(btn.dataset.mode);
    if (btn.dataset.mode === "timelapse") {
      playing = true;
      document.getElementById("btnPlayPause").textContent = "❚❚ 一時停止";
      document.getElementById("btnPlayPause").classList.add("active");
    }
    render();
  };
});

// Featured chips
function updateFeaturedChips() {
  const wrap = document.getElementById("featuredList");
  wrap.innerHTML = "";
  for (const [cs, info] of Object.entries(FEATURED_INFO)) {
    const btn = document.createElement("button");
    btn.className = "feat-chip" + (selectedFlight === cs ? " active" : "");
    btn.innerHTML = `<span class="chip-tag ${info.cls}">${info.tag}</span>${info.label}`;
    btn.onclick = () => {
      if (selectedFlight === cs) {
        selectedFlight = null;
      } else {
        selectedFlight = cs;
        curMin = info.focusMin;
        setMode("timelapse");
      }
      updateFeaturedChips();
      render();
    };
    wrap.appendChild(btn);
  }
}

// Hover tooltip on map
mapCanvas.addEventListener("mousemove", (e) => {
  if (mode !== "timelapse") { tooltip.style.display = "none"; return; }
  const rect = mapCanvas.getBoundingClientRect();
  const mx = e.clientX - rect.left;
  const my = e.clientY - rect.top;
  let best = null, bestD = 14;
  for (const sp of lastScreenPoints) {
    const d = Math.hypot(sp.x - mx, sp.y - my);
    if (d < bestD) { bestD = d; best = sp; }
  }
  if (!best) {
    tooltip.style.display = "none";
    return;
  }
  const ac = best.ac;
  const flags = ac[4];
  const badges = [];
  if (flags & 4) badges.push("軍用機");
  if (flags & 16) badges.push("Uターン検出");
  if (flags & 8) badges.push("GPS低下(NIC≤4)");
  if (flags & 2) badges.push("イラン領空通過");
  tooltip.innerHTML = `
    <div><strong>${ac[1] || ac[0]}</strong> ${ac[2] ? `(${ac[2]})` : ""}</div>
    <div>ICAO: ${ac[0]} ${ac[3] ? `· Reg: ${ac[3]}` : ""}</div>
    <div>位置: ${best.lat.toFixed(2)}°N, ${best.lon.toFixed(2)}°E</div>
    ${badges.length ? `<div style="margin-top:3px;color:#fbbf24">${badges.join(" / ")}</div>` : ""}
  `;
  tooltip.style.display = "block";
  tooltip.style.left = Math.min(rect.width - 190, mx + 12) + "px";
  tooltip.style.top = Math.max(8, my - 10) + "px";
});
mapCanvas.addEventListener("mouseleave", () => { tooltip.style.display = "none"; });

window.addEventListener("resize", () => { resizeCanvases(); render(); });
resizeCanvases();
updateLegend();
updateFeaturedChips();
render();
requestAnimationFrame(tick);
</script>
</body>
</html>
"""


def build_one(raw_data, raw_geo, out_path, is_inline):
    if is_inline:
        geo = compress_geo(raw_geo, step_deg=0.06)
        ac = pack_aircraft(raw_data["aircraft"], max_pts_normal=12, max_pts_special=28, min_dt_sec=120)
        root_css = ""
    else:
        geo = compress_geo(raw_geo, step_deg=0.025)
        ac = pack_aircraft(raw_data["aircraft"], max_pts_normal=28, max_pts_special=60, min_dt_sec=45)
        root_css = "max-width: 1180px; margin: 0 auto; padding: 20px;"

    payload = {
        "geo": geo,
        "hourly": raw_data["hourly"],
        "q15": raw_data["q15"],
        "aircraft": ac,
    }
    json_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    html = HTML_TEMPLATE.replace("__ROOT_EXTRA_CSS__", root_css).replace("__EMBEDDED_DATA__", json_str)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    kb = os.path.getsize(out_path) / 1024
    print(f"Built {out_path}: {kb:.1f} KB ({len(ac)} aircraft)")
    return kb


def main():
    with open(DATA_PATH, encoding="utf-8") as f:
        raw_data = json.load(f)
    with open(GEO_PATH, encoding="utf-8") as f:
        raw_geo = json.load(f)

    build_one(raw_data, raw_geo, OUT_WORKSPACE, is_inline=False)
    kb_inline = build_one(raw_data, raw_geo, OUT_INLINE, is_inline=True)
    if kb_inline >= 505:
        print(f"WARNING: Inline file is {kb_inline:.1f} KB (limit 512 KB)! Tightening...")
        geo = compress_geo(raw_geo, step_deg=0.08)
        ac = pack_aircraft(raw_data["aircraft"], max_pts_normal=8, max_pts_special=22, min_dt_sec=180)
        payload = {"geo": geo, "hourly": raw_data["hourly"], "q15": raw_data["q15"], "aircraft": ac}
        html = HTML_TEMPLATE.replace("__ROOT_EXTRA_CSS__", "").replace("__EMBEDDED_DATA__", json.dumps(payload, separators=(",", ":"), ensure_ascii=False))
        with open(OUT_INLINE, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Rebuilt inline {OUT_INLINE}: {os.path.getsize(OUT_INLINE)/1024:.1f} KB")


if __name__ == "__main__":
    main()
