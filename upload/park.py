"""Park scheduled Shorts: make them plain private (no publishAt), so they never go public
unless someone republishes them by hand. Reversible in Studio.
  python3 upload/park.py <video_id> ...
"""
import json, sys, urllib.request
sys.path.insert(0, "upload")
from pin_comment import token, CFG
YT = CFG["youtube"]
tok = token()
for vid in sys.argv[1:]:
    body = {"id": vid, "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": YT["made_for_kids"], "containsSyntheticMedia": YT["contains_synthetic_media"]}}
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=status", method="PUT",
        data=json.dumps(body).encode(), headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    st = json.loads(urllib.request.urlopen(req).read())["status"]
    print(f"[park] {vid}: privacy={st.get('privacyStatus')} publishAt={st.get('publishAt')}")
