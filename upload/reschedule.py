"""Move scheduled Shorts to a new publishAt and rewrite their markers.
  python3 upload/reschedule.py <markers_dir> <sid>=<publishAt Z> ...
"""
import json, os, sys, urllib.request
sys.path.insert(0, "upload")
from pin_comment import token, CFG
YT = CFG["youtube"]
tok = token()
d = sys.argv[1]
for arg in sys.argv[2:]:
    sid, at = arg.split("=", 1)
    f = os.path.join(d, f"{sid}.txt")
    parts = open(f).read().split()
    vid = parts[1].rstrip("/").split("/")[-1]
    body = {"id": vid, "status": {"privacyStatus": "private", "publishAt": at, "selfDeclaredMadeForKids": YT["made_for_kids"], "containsSyntheticMedia": YT["contains_synthetic_media"]}}
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=status", method="PUT",
        data=json.dumps(body).encode(), headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    st = json.loads(urllib.request.urlopen(req).read())["status"]
    assert st.get("publishAt", "").startswith(at[:16]), st
    parts[0] = at
    open(f, "w").write(" ".join(parts) + "\n")
    print(f"[reschedule] {sid} {vid}: publishAt={st.get('publishAt')}")
