#!/usr/bin/env python3
"""
Extract ADS-B aircraft trajectories passing through the Strait of Hormuz region
from an ADSB.lol globe_history daily split-tar archive (.tar.aa, .tar.ab, ...).

Streams directly through the tar archive without extracting tens of thousands
of files to disk.
"""
import gzip
import io
import json
import math
import os
import sys
import tarfile
import time
from collections import Counter, defaultdict

# Broad Strait of Hormuz / Persian Gulf / Southern Iran / UAE / Oman bounding box
LAT_MIN, LAT_MAX = 20.5, 32.5
LON_MIN, LON_MAX = 45.5, 62.5

# Tighter Strait of Hormuz core box for passage metrics
CORE_LAT_MIN, CORE_LAT_MAX = 25.2, 27.4
CORE_LON_MIN, CORE_LON_MAX = 54.5, 57.5

# Iran FIR / Southern Iran airspace proxy box (north of Persian Gulf / Strait)
IRAN_LAT_MIN, IRAN_LAT_MAX = 27.0, 32.5
IRAN_LON_MIN, IRAN_LON_MAX = 49.0, 61.5


class MultiFileReader(io.RawIOBase):
    """Concatenate multiple split files (.tar.aa, .tar.ab, ...) into one readable stream."""
    def __init__(self, paths):
        self.paths = list(paths)
        self.idx = 0
        self.cur = open(self.paths[0], "rb") if self.paths else None

    def readable(self):
        return True

    def readinto(self, b):
        if self.cur is None:
            return 0
        while True:
            n = self.cur.readinto(b)
            if n:
                return n
            self.cur.close()
            self.idx += 1
            if self.idx >= len(self.paths):
                self.cur = None
                return 0
            self.cur = open(self.paths[self.idx], "rb")

    def close(self):
        if self.cur is not None:
            self.cur.close()
            self.cur = None
        super().close()


def decode_json_bytes(raw: bytes):
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8", errors="replace"))


def in_box(lat, lon, la0, la1, lo0, lo1):
    return la0 <= lat <= la1 and lo0 <= lon <= lo1


def is_military_flag(db_flags):
    try:
        return bool(int(db_flags or 0) & 1)
    except Exception:
        return False


def main():
    if len(sys.argv) < 3:
        print("Usage: extract_hormuz.py <output_json> <tar_part1> [tar_part2 ...]")
        sys.exit(1)

    out_path = sys.argv[1]
    tar_parts = sys.argv[2:]
    t0 = time.time()

    total_files = 0
    matched_aircraft = []
    hourly_region_icao = defaultdict(set)
    hourly_core_icao = defaultdict(set)
    hourly_iran_icao = defaultdict(set)
    hourly_mil_icao = defaultdict(set)
    hourly_low_nic_icao = defaultdict(set)
    hourly_all_nic_icao = defaultdict(set)
    # 15-minute buckets (0..95) for fine-grained timeline
    q15_region_icao = defaultdict(set)
    q15_core_icao = defaultdict(set)
    q15_iran_icao = defaultdict(set)

    # Heatmap / spatial density before vs after (UTC hours 0..5 vs 8..23)
    type_counter = Counter()
    day_base_ts = None

    raw_stream = MultiFileReader(tar_parts)
    buffered = io.BufferedReader(raw_stream, buffer_size=4 * 1024 * 1024)

    try:
        with tarfile.open(fileobj=buffered, mode="r|") as tf:
            for member in tf:
                if not member.isfile():
                    continue
                name = member.name
                if not (name.endswith(".json") and "trace_full_" in name):
                    continue
                total_files += 1
                if total_files % 20000 == 0:
                    elapsed = time.time() - t0
                    print(f"[{elapsed:.1f}s] Scanned {total_files} traces, matched {len(matched_aircraft)}...", flush=True)

                f = tf.extractfile(member)
                if f is None:
                    continue
                raw = f.read()
                if not raw:
                    continue
                try:
                    obj = decode_json_bytes(raw)
                except Exception:
                    continue

                trace = obj.get("trace")
                if not trace:
                    continue

                base_ts = obj.get("timestamp", 0)
                if day_base_ts is None and base_ts > 1700000000:
                    # Floor to UTC midnight
                    day_base_ts = int(base_ts // 86400) * 86400

                # Fast scan to check if any point falls in region
                pts_in_region = []
                in_core = False
                in_iran = False
                had_low_nic = False
                callsign = ""

                for entry in trace:
                    if not isinstance(entry, list) or len(entry) < 3:
                        continue
                    lat = entry[1]
                    lon = entry[2]
                    if lat is None or lon is None:
                        continue
                    if not in_box(lat, lon, LAT_MIN, LAT_MAX, LON_MIN, LON_MAX):
                        continue

                    t_off = entry[0]
                    abs_ts = base_ts + (t_off if isinstance(t_off, (int, float)) else 0)
                    alt = entry[3] if len(entry) > 3 else None
                    if alt == "ground":
                        alt = 0
                    elif not isinstance(alt, (int, float)):
                        alt = None
                    gs = entry[4] if len(entry) > 4 and isinstance(entry[4], (int, float)) else None
                    trk = entry[5] if len(entry) > 5 and isinstance(entry[5], (int, float)) else None

                    # Extract callsign / NIC from optional aircraft dict at index 8
                    nic = None
                    if len(entry) > 8 and isinstance(entry[8], dict):
                        ad = entry[8]
                        if not callsign:
                            fl = ad.get("flight")
                            if isinstance(fl, str) and fl.strip():
                                callsign = fl.strip()
                        if "nic" in ad and isinstance(ad["nic"], (int, float)):
                            nic = int(ad["nic"])

                    pts_in_region.append((abs_ts, lat, lon, alt, gs, trk, nic))

                if len(pts_in_region) < 2:
                    continue

                icao = str(obj.get("icao", "")).strip()
                reg = str(obj.get("r", "") or "").strip()
                ac_type = str(obj.get("t", "") or "").strip()
                desc = str(obj.get("desc", "") or "").strip()
                mil = is_military_flag(obj.get("dbFlags", 0))

                if day_base_ts is None:
                    day_base_ts = int(pts_in_region[0][0] // 86400) * 86400

                # Downsample points per aircraft for smooth visualization (~45s or >0.05 deg)
                sampled = []
                last_t = -1e18
                last_lat = -999.0
                last_lon = -999.0
                min_t_sec = None
                max_t_sec = None

                for abs_ts, lat, lon, alt, gs, trk, nic in pts_in_region:
                    sec = int(round(abs_ts - day_base_ts))
                    if sec < 0 or sec >= 86400:
                        continue
                    hr = sec // 3600
                    q15 = sec // 900
                    hourly_region_icao[hr].add(icao)
                    q15_region_icao[q15].add(icao)
                    if mil:
                        hourly_mil_icao[hr].add(icao)
                    if in_box(lat, lon, CORE_LAT_MIN, CORE_LAT_MAX, CORE_LON_MIN, CORE_LON_MAX):
                        in_core = True
                        hourly_core_icao[hr].add(icao)
                        q15_core_icao[q15].add(icao)
                    if in_box(lat, lon, IRAN_LAT_MIN, IRAN_LAT_MAX, IRAN_LON_MIN, IRAN_LON_MAX):
                        in_iran = True
                        hourly_iran_icao[hr].add(icao)
                        q15_iran_icao[q15].add(icao)
                    if nic is not None:
                        hourly_all_nic_icao[hr].add(icao)
                        if nic <= 4:
                            had_low_nic = True
                            hourly_low_nic_icao[hr].add(icao)

                    if min_t_sec is None:
                        min_t_sec = sec
                    max_t_sec = sec

                    if (sec - last_t >= 45) or (abs(lat - last_lat) >= 0.06) or (abs(lon - last_lon) >= 0.06):
                        sampled.append([
                            sec,
                            round(lat, 4),
                            round(lon, 4),
                            int(alt) if alt is not None else None,
                            round(gs) if gs is not None else None,
                            nic
                        ])
                        last_t = sec
                        last_lat = lat
                        last_lon = lon

                # Always include the final point if skipped
                if pts_in_region:
                    abs_ts, lat, lon, alt, gs, trk, nic = pts_in_region[-1]
                    sec = int(round(abs_ts - day_base_ts))
                    if 0 <= sec < 86400 and (not sampled or sampled[-1][0] != sec):
                        sampled.append([
                            sec,
                            round(lat, 4),
                            round(lon, 4),
                            int(alt) if alt is not None else None,
                            round(gs) if gs is not None else None,
                            nic
                        ])

                if len(sampled) < 2:
                    continue

                if ac_type:
                    type_counter[ac_type] += 1

                # Detect potential U-turn / diversion (heading reversal >= 135 deg over track)
                u_turn = False
                if len(sampled) >= 6:
                    # Compare initial vector vs final vector
                    dlat1 = sampled[2][1] - sampled[0][1]
                    dlon1 = sampled[2][2] - sampled[0][2]
                    dlat2 = sampled[-1][1] - sampled[-3][1]
                    dlon2 = sampled[-1][2] - sampled[-3][2]
                    m1 = math.hypot(dlat1, dlon1)
                    m2 = math.hypot(dlat2, dlon2)
                    if m1 > 0.15 and m2 > 0.15:
                        cos_a = (dlat1 * dlat2 + dlon1 * dlon2) / (m1 * m2)
                        if cos_a < -0.7:  # > ~135 degrees turn-back
                            u_turn = True

                matched_aircraft.append({
                    "icao": icao,
                    "flight": callsign,
                    "reg": reg,
                    "type": ac_type,
                    "desc": desc,
                    "mil": mil,
                    "core": in_core,
                    "iran": in_iran,
                    "low_nic": had_low_nic,
                    "u_turn": u_turn,
                    "t0": sampled[0][0],
                    "t1": sampled[-1][0],
                    "pts": sampled,
                })
    finally:
        buffered.close()
        raw_stream.close()

    result = {
        "meta": {
            "day_utc_ts": day_base_ts,
            "bbox": [LAT_MIN, LAT_MAX, LON_MIN, LON_MAX],
            "core_bbox": [CORE_LAT_MIN, CORE_LAT_MAX, CORE_LON_MIN, CORE_LON_MAX],
            "iran_bbox": [IRAN_LAT_MIN, IRAN_LAT_MAX, IRAN_LON_MIN, IRAN_LON_MAX],
            "total_traces_scanned": total_files,
            "matched_aircraft_count": len(matched_aircraft),
            "core_aircraft_count": sum(1 for a in matched_aircraft if a["core"]),
            "iran_aircraft_count": sum(1 for a in matched_aircraft if a["iran"]),
            "military_aircraft_count": sum(1 for a in matched_aircraft if a["mil"]),
            "low_nic_aircraft_count": sum(1 for a in matched_aircraft if a["low_nic"]),
            "u_turn_aircraft_count": sum(1 for a in matched_aircraft if a["u_turn"]),
            "top_types": type_counter.most_common(12),
        },
        "hourly": [
            {
                "hour_utc": h,
                "region": len(hourly_region_icao[h]),
                "core": len(hourly_core_icao[h]),
                "iran": len(hourly_iran_icao[h]),
                "mil": len(hourly_mil_icao[h]),
                "low_nic": len(hourly_low_nic_icao[h]),
                "nic_total": len(hourly_all_nic_icao[h]),
            }
            for h in range(24)
        ],
        "q15": [
            {
                "slot": q,
                "region": len(q15_region_icao[q]),
                "core": len(q15_core_icao[q]),
                "iran": len(q15_iran_icao[q]),
            }
            for q in range(96)
        ],
        "aircraft": matched_aircraft,
    }

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fout:
        json.dump(result, fout, separators=(",", ":"))

    elapsed = time.time() - t0
    size_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"DONE in {elapsed:.1f}s! Scanned {total_files}, matched {len(matched_aircraft)} aircraft.")
    print(f"Output: {out_path} ({size_mb:.2f} MB)")
    print("Meta:", json.dumps(result["meta"], indent=2))


if __name__ == "__main__":
    main()
