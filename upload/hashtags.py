"""Pick 7 fresh hashtags from a pool for a given script id. Deterministic per script+day
so the same Short on the same day never gets two conflicting tag sets, but Shorts across
days get different mixes so YouTube's duplicate-description penalty doesn't fire.

  python3 upload/hashtags.py 01-can-you-swim-in-it   # prints space-separated hashtags
"""
import datetime, hashlib, sys

# Topic-anchored first (always included), then rotated extras
ANCHORS = ["#biobay", "#puertorico", "#travelshorts"]

POOL = [
    "#biobaypuertorico", "#bioluminescent", "#bioluminescence", "#glowingwater",
    "#vieques", "#fajardo", "#laparguera", "#lagunagrande", "#mosquitobay",
    "#puertoricotravel", "#prtravel", "#visitpuertorico", "#islandlife",
    "#caribbean", "#caribbeantravel", "#traveltips", "#traveladvice",
    "#kayaking", "#kayaktour", "#nighttour", "#traveldaily", "#hiddengems",
    "#bucketlist", "#traveltok", "#shortsfeed", "#explorepage",
]


GENERIC_POOL = [
    "#puertoricotravel", "#prtravel", "#visitpuertorico", "#islandlife", "#caribbean",
    "#caribbeantravel", "#traveltips", "#bucketlist", "#shortsfeed", "#explorepage",
    "#fajardo", "#sanjuan", "#travelshorts", "#vacationideas", "#thingstodo",
]


NZ_POOL = [
    "#nztravel", "#newzealandtravel", "#purenz", "#nzmustdo", "#southisland",
    "#northisland", "#traveltips", "#bucketlist", "#shortsfeed", "#explorepage",
    "#travelshorts", "#vacationideas", "#thingstodo", "#adventuretravel", "#roadtripnz",
]
PR_ONLY = {"#puertoricotravel", "#prtravel", "#visitpuertorico", "#islandlife", "#caribbean",
           "#caribbeantravel", "#fajardo", "#sanjuan"}


def pick(script_id, day_iso):
    # tour Shorts declare their own anchors in scripts/batch-01.json "hashtags"
    try:
        import json, os
        here = os.path.dirname(os.path.abspath(__file__))
        s = [x for x in json.load(open(os.path.join(here, "..", "scripts", "batch-01.json"))) if x["id"] == script_id][0]
        if s.get("hashtags"):
            global ANCHORS, POOL
            ANCHORS, POOL = s["hashtags"][:3], (NZ_POOL if s.get("series") == "nz" else GENERIC_POOL)
    except Exception:
        pass
    seed = hashlib.sha256(f"{script_id}|{day_iso}".encode()).digest()
    # Deterministic in-place shuffle of POOL using bytes of seed
    pool = POOL.copy(); n = len(pool)
    for i in range(n - 1, 0, -1):
        j = seed[i % len(seed)] % (i + 1)
        pool[i], pool[j] = pool[j], pool[i]
    extras = pool[:7 - len(ANCHORS)]
    return ANCHORS + extras


if __name__ == "__main__":
    sid = sys.argv[1] if len(sys.argv) > 1 else "test"
    day = sys.argv[2] if len(sys.argv) > 2 else datetime.date.today().isoformat()
    print(" ".join(pick(sid, day)))
