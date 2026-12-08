"""Re-check spoken prices against live FareHarbor before a Short airs.
This is the "price_check" claims check; the pipeline calls it through upload/claims_check.py.

  python3 upload/price_check.py <sid>                 -> exit 0 ok, 3 mismatch, 0 (with warning) if no price_check / API error
  python3 upload/price_check.py --scheduled <markers> -> prints "<sid> <video_id>" for every scheduled, not-yet-aired,
                                                         not-parked Short whose price no longer matches

A script's `price_check` is "<shortname>/<pk> <label> $X [<label> $Y ...]". Every $ amount in it must
appear among the live customer-type prices (price-preview, next open date). Missing amounts = mismatch.
An API failure is NOT a mismatch (never park on a network blip); it prints a warning instead.
"""
import datetime, json, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG

SCRIPTS = CFG["paths"]["scripts"]
FIELD = (CFG.get("claims_check") or {}).get("script_field", "price_check")


def script(sid):
    for s in json.load(open(SCRIPTS)):
        if s["id"] == sid:
            return s
    return None


def live_prices(sn, pk):
    url = f"https://fareharbor.com/api/embed/{sn}/price-preview/per-item/v2/?item_pks={pk}&include_breakdown=yes"
    req = urllib.request.Request(url, headers={"User-Agent": "shorts-factory/1.0 (+https://github.com/jasproj/Shorts-factory)"})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    out = set()
    for it in d.get("items", []):
        p = it.get("price") or {}
        for c in (p.get("breakdown") or {}).get("customer_types", []):
            if c.get("price") is not None:
                out.add(round(c["price"] / 100))
        for k in ("low", "high"):
            if p.get(k) is not None:
                out.add(round(p[k] / 100))
    return out


def check(sid):
    """Returns (status, detail): status in ok | mismatch | skip | error."""
    s = script(sid)
    pc = (s or {}).get(FIELD, "")
    m = re.match(r"\s*([a-z0-9-]+)/(\d+)\s+(.*)", pc)
    if not m:
        return "skip", "no price_check"
    sn, pk, rest = m.group(1), m.group(2), m.group(3)
    want = {int(x.replace(",", "")) for x in re.findall(r"\$([\d,]+)", rest)}
    try:
        have = live_prices(sn, pk)
    except Exception as e:
        return "error", f"{sn}/{pk}: {e}"
    if not have:
        return "error", f"{sn}/{pk}: no price returned (no open dates?)"
    missing = want - have
    if missing:
        return "mismatch", f"{sn}/{pk}: script says {sorted(want)}, live {sorted(have)}"
    return "ok", f"{sn}/{pk}: {sorted(want)} matches live {sorted(have)}"


def scheduled(markers_dir):
    now = datetime.datetime.now(datetime.timezone.utc)
    for f in sorted(os.listdir(markers_dir)):
        if not f.endswith(".txt") or f == "README.md":
            continue
        parts = open(os.path.join(markers_dir, f)).read().split()
        if len(parts) < 3 or "parked" in parts:
            continue
        try:
            at = datetime.datetime.fromisoformat(parts[0].replace("Z", "+00:00"))
        except ValueError:
            continue
        if at <= now:
            continue
        sid = f[:-4]
        st, detail = check(sid)
        print(f"[price] {sid}: {st} — {detail}", file=sys.stderr)
        if st == "mismatch":
            vid = parts[1].rstrip("/").split("/")[-1]
            print(f"{sid} {vid}")


if __name__ == "__main__":
    if sys.argv[1] == "--scheduled":
        scheduled(sys.argv[2])
    else:
        st, detail = check(sys.argv[1])
        print(f"[price] {sys.argv[1]}: {st} — {detail}")
        sys.exit(3 if st == "mismatch" else 0)
