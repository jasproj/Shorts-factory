"""Per-channel claims check: re-verify what a Short says against a live source before it airs.

The channel picks the check in channel.json -> claims_check.type:
  price_check   spoken prices vs live FareHarbor (upload/price_check.py)
  none          nothing to verify; every Short passes

  python3 upload/claims_check.py <sid>                 -> exit 0 ok, 3 mismatch, 0 (with warning) on skip / API error
  python3 upload/claims_check.py --scheduled <markers> -> prints "<sid> <video_id>" for every scheduled, not-yet-aired,
                                                          not-parked Short whose claim no longer holds

A check is a function check(sid) -> (status, detail), status in ok | mismatch | skip | error.
Only "mismatch" blocks or parks a Short: an API failure is never a mismatch.
"""
import datetime, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from channels.load import CFG


def _price_check():
    import price_check
    return "price", price_check.check


def _none():
    return "claims", lambda sid: ("skip", "channel has no claims check")


CHECKS = {"price_check": _price_check, "none": _none}


def resolve():
    kind = (CFG.get("claims_check") or {}).get("type", "none")
    if kind not in CHECKS:
        sys.exit(f"[claims] unknown claims_check.type '{kind}' (known: {', '.join(sorted(CHECKS))})")
    return CHECKS[kind]()


def scheduled(markers_dir):
    label, check = resolve()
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
        print(f"[{label}] {sid}: {st} — {detail}", file=sys.stderr)
        if st == "mismatch":
            vid = parts[1].rstrip("/").split("/")[-1]
            print(f"{sid} {vid}")


if __name__ == "__main__":
    if sys.argv[1] == "--scheduled":
        scheduled(sys.argv[2])
    else:
        label, check = resolve()
        st, detail = check(sys.argv[1])
        print(f"[{label}] {sys.argv[1]}: {st} — {detail}")
        sys.exit(3 if st == "mismatch" else 0)
