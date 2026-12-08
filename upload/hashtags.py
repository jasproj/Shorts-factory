"""Pick 7 fresh hashtags from a pool for a given script id. Deterministic per script+day
so the same Short on the same day never gets two conflicting tag sets, but Shorts across
days get different mixes so YouTube's duplicate-description penalty doesn't fire.

  python3 upload/hashtags.py 01-can-you-swim-in-it   # prints space-separated hashtags
"""
import datetime, hashlib, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG, series as series_cfg

# Topic-anchored first (always included), then rotated extras. All pools live in the channel config.
ANCHORS = list(CFG["hashtags"]["default_anchors"])

POOL = list(CFG["hashtags"]["default_pool"])
COUNT = CFG["hashtags"]["count"]

# kept as names for upload/fix_series_tags.py (one-off)
NZ_POOL = list(CFG["series"].get("nz", {}).get("hashtag_pool", []))
PR_ONLY = set(CFG["series"].get("pr", {}).get("exclusive_hashtags", []))


def pick(script_id, day_iso):
    anchors, pool = ANCHORS, POOL
    # tour Shorts declare their own anchors in the script queue's "hashtags"; extras come from their series' pool
    try:
        import json
        here = os.path.dirname(os.path.abspath(__file__))
        s = [x for x in json.load(open(os.path.join(here, "..", CFG["paths"]["scripts"]))) if x["id"] == script_id][0]
        if s.get("hashtags"):
            anchors, pool = s["hashtags"][:3], series_cfg(s.get("series"))["hashtag_pool"]
    except Exception:
        pass
    seed = hashlib.sha256(f"{script_id}|{day_iso}".encode()).digest()
    # Deterministic in-place shuffle of the pool using bytes of seed
    pool = list(pool); n = len(pool)
    for i in range(n - 1, 0, -1):
        j = seed[i % len(seed)] % (i + 1)
        pool[i], pool[j] = pool[j], pool[i]
    extras = pool[:COUNT - len(anchors)]
    return anchors + extras


if __name__ == "__main__":
    sid = sys.argv[1] if len(sys.argv) > 1 else "test"
    day = sys.argv[2] if len(sys.argv) > 2 else datetime.date.today().isoformat()
    print(" ".join(pick(sid, day)))
