"""One-off: list channel uploads, add booking comment to the given Shorts, and
fix descriptions that lost their booking URL (BOOK_URL was unset in publish.yml).

  python3 upload/backfill_links.py <sid>=<video_id> ...
"""
import json, sys, urllib.request
sys.path.insert(0, "upload")
from pin_comment import token, post_then_pin

API = "https://www.googleapis.com/youtube/v3"
tok = token()
def call(path, body=None, method=None):
    req = urllib.request.Request(f"{API}/{path}", method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())

# 1) list every upload (to spot the stale duplicate 05)
ch = call("channels?part=contentDetails,snippet&mine=true")["items"][0]
print(f"[list] channel: {ch['snippet']['title']}")
pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
items = call(f"playlistItems?part=snippet&maxResults=50&playlistId={pl}")["items"]
for it in items:
    sn = it["snippet"]
    print(f"[list] {sn['resourceId']['videoId']}  {sn['publishedAt']}  {sn['title']}")

for arg in sys.argv[1:]:
    sid, vid = arg.split("=")
    url = f"https://wanderpuertorico.com/?utm_source=youtube&utm_medium=shorts&utm_campaign={sid}"
    # 2) description fix
    v = call(f"videos?part=snippet&id={vid}")["items"][0]
    sn = v["snippet"]
    if "wanderpuertorico.com" not in sn.get("description", ""):
        sn["description"] = sn["description"].replace("book a tour: ", f"book a tour: {url}", 1)
        if "wanderpuertorico.com" not in sn["description"]:
            sn["description"] = f"Book a tour: {url}\n\n" + sn["description"]
        call("videos?part=snippet", {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "categoryId", "tags") if k in sn}}, "PUT")
        print(f"[desc] fixed {sid} {vid}")
    else:
        print(f"[desc] ok {sid} {vid}")
    # 3) booking comment
    post_then_pin(vid, f"👉 Book your bio bay tour here: {url}  —  real answers to real traveler questions, new Shorts daily.")
