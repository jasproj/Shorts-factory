"""One-off: strip Puerto Rico hashtags from New Zealand Shorts descriptions and refill from NZ_POOL.

  python3 upload/fix_series_tags.py <sid>=<video_id> ...
"""
import json, re, sys, urllib.request
sys.path.insert(0, "upload")
from pin_comment import token
from hashtags import NZ_POOL, PR_ONLY

API = "https://www.googleapis.com/youtube/v3"
import urllib.error
try:
    tok = token()
except urllib.error.HTTPError as e:
    print("[token] HTTP", e.code, e.read().decode()[:300]); sys.exit(1)
def call(path, body=None, method=None):
    req = urllib.request.Request(f"{API}/{path}", method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())

for arg in sys.argv[1:]:
    sid, vid = arg.split("=")
    sn = call(f"videos?part=snippet&id={vid}")["items"][0]["snippet"]
    d = sn["description"]
    have = re.findall(r"#\w+", d)
    bad = [h for h in have if h.lower() in PR_ONLY]
    fill = [h for h in NZ_POOL if h not in have]
    for h in bad:
        d = re.sub(rf"(?<!\w){re.escape(h)}(?!\w)", fill.pop(0), d, count=1)
    if d == sn["description"]:
        print(f"[tags] ok {sid} {vid}"); continue
    sn["description"] = d
    call("videos?part=snippet", {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "categoryId", "tags", "defaultLanguage") if k in sn}}, "PUT")
    print(f"[tags] fixed {sid} {vid}: removed {bad}")
