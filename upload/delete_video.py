"""Delete a YouTube video by id."""
import json, os, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG, secret

def main():
    if len(sys.argv) < 2: sys.exit("usage: delete_video.py <video_id>")
    vid = sys.argv[1]
    cj = json.loads(secret("youtube_client_json"))
    cfg = cj.get("installed") or cj.get("web")
    r = urllib.request.urlopen(urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=urllib.parse.urlencode({
            "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
            "refresh_token": secret("youtube_refresh_token"), "grant_type": "refresh_token",
        }).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    ))
    tok = json.loads(r.read())["access_token"]
    req = urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?id={vid}", method="DELETE",
        headers={"Authorization": f"Bearer {tok}"})
    try:
        urllib.request.urlopen(req)
        print(f"deleted {vid}")
    except urllib.error.HTTPError as e:
        print(f"delete failed http={e.code} body={e.read().decode('utf-8','replace')[:400]}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
