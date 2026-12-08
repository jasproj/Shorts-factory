"""Make scheduled videos public now: python3 upload/make_public.py <video_id> ..."""
import json, sys, urllib.request
sys.path.insert(0, "upload")
from pin_comment import token, CFG
YT = CFG["youtube"]
tok = token()
for vid in sys.argv[1:]:
    body = {"id": vid, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": YT["made_for_kids"], "containsSyntheticMedia": YT["contains_synthetic_media"]}}
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=status", method="PUT",
        data=json.dumps(body).encode(), headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    st = json.loads(urllib.request.urlopen(req).read())["status"]
    print(f"[public] {vid}: {st.get('privacyStatus')}")
