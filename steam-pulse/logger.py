#!/usr/bin/env python3
"""Hourly Steam concurrent-player logger.

- Discovers games from Steam's official charts endpoints (top by current players
  and most played) and adds them to tracked.json. Once tracked, a game stays
  tracked, so launches that later crash keep their history.
- Logs current player counts for every tracked app via the official
  ISteamUserStats/GetNumberOfCurrentPlayers endpoint (no key needed).
- Appends rows to data/YYYY/MM/DD.csv: ts_utc,appid,players

Stdlib only. Official endpoints only. No SteamDB scraping.
"""
import csv
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

ROOT = os.environ.get("DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
TRACKED = os.path.join(ROOT, "tracked.json")
MAX_TRACKED = int(os.environ.get("MAX_TRACKED", "300"))
DELAY = float(os.environ.get("REQ_DELAY", "0.25"))
API = "https://api.steampowered.com"
UA = "steam-pulse/1.0 (+https://github.com/jasproj/steam-pulse)"


def get_json(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print(f"WARN {url}: {e}", file=sys.stderr)
                return None
            time.sleep(2 * (i + 1))


def discover():
    found = []
    for path in (
        "/ISteamChartsService/GetGamesByConcurrentPlayers/v1/",
        "/ISteamChartsService/GetMostPlayedGames/v1/",
    ):
        data = get_json(API + path)
        ranks = ((data or {}).get("response") or {}).get("ranks") or []
        found += [int(r["appid"]) for r in ranks if r.get("appid")]
    return found


def load_tracked():
    if os.path.exists(TRACKED):
        with open(TRACKED) as f:
            return json.load(f)
    return {}


def main():
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    ts = now.strftime("%Y-%m-%dT%H:00:00Z")
    tracked = load_tracked()

    for appid in discover():
        key = str(appid)
        if key not in tracked and len(tracked) < MAX_TRACKED:
            tracked[key] = {"first_seen": ts}

    rows, misses = [], 0
    for key in sorted(tracked, key=int):
        data = get_json(f"{API}/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid={key}")
        resp = (data or {}).get("response") or {}
        if resp.get("result") == 1 and "player_count" in resp:
            rows.append((ts, key, int(resp["player_count"])))
            tracked[key]["last_ok"] = ts
        else:
            misses += 1
        time.sleep(DELAY)

    if not rows:
        print("ERROR: no player counts returned", file=sys.stderr)
        sys.exit(1)

    out = os.path.join(ROOT, "data", now.strftime("%Y"), now.strftime("%m"), now.strftime("%d") + ".csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    new = not os.path.exists(out)
    with open(out, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["ts_utc", "appid", "players"])
        w.writerows(rows)

    with open(TRACKED, "w") as f:
        json.dump(tracked, f, indent=1, sort_keys=True)

    print(f"{ts}: logged {len(rows)} apps, {misses} misses, tracked {len(tracked)}")


if __name__ == "__main__":
    main()
