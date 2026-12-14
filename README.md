# ホルムズ海峡 航空機フロー可視化プロトタイプ（2026-02-28 ADS-B 実測）

**Demo (GitHub Pages)**: https://fujii-j3-stack.github.io/hormuz-flight-flow/

2026年2月28日（米国・イラン軍事衝突勃発当日）の **ADSB.lol** オープン履歴アーカイブ（`v2026.02.28-planes-readsb-prod-0`、全世界 70,970 機）から、ホルムズ海峡・ペルシャ湾周辺（北緯 20.5°〜32.5°、東経 45.5°〜62.5°）を通過した全 **1,296 機** の実測軌跡を抽出し、インタラクティブに可視化したプロトタイプです。

## 主な機能
- **24時間タイムラプス再生**: 15分刻みの通過機数チャートと連動した 60fps 航跡アニメーション
- **攻撃前／後 重ね比較モード**: 攻撃前（00:00–06:00 UTC）と攻撃後（11:00–23:00 UTC）の航路変化を一望
- **レイヤーフィルタ**: 全機体（1,296） / Uターン・引き返し検出（82） / GPS精度低下 NIC≤4（235） / 軍用機（11）
- **ストーリーチャプター & 注目便ハイライト**: 米軍 RQ-4 Global Hawk（`VVPE661`）や引き返し民間機の軌跡へワンクリックジャンプ

## 構成ファイル
- `index.html` — 単一ファイル完結のインタラクティブ可視化プロトタイプ
- `data/hormuz_2026-02-28.json` — 抽出済み ADS-B 実測データ（45秒刻み）
- `data/hormuz_geo.json` — ホルムズ海峡周辺の海岸線・国境ポリゴン（Natural Earth 50m）
- `scripts/extract_hormuz.py` — ADSB.lol 分割 tar アーカイブからストリーム抽出するスクリプト
- `scripts/build_prototype.py` — 可視化 HTML のビルドスクリプト

## データ出典
- ADS-B 履歴データ: [ADSB.lol `globe_history_2026`](https://www.adsb.lol/docs/open-data/historical/) (ODbL 1.0)
- 海岸線・国境: [Natural Earth 50m](https://www.naturalearthdata.com/)
