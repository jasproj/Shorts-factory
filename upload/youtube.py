"""Upload a finished Short to YouTube as unlisted (first week) via the resumable upload API.

  python3 upload/youtube.py path/to/short.mp4 --title "…" --description "…" --tags "bio bay,puerto rico"

Needs the channel's YouTube secrets (channel.json -> secrets; for wander-pr: YOUTUBE_CLIENT_JSON, YOUTUBE_REFRESH_TOKEN).
"""
import argparse, json, mimetypes, os, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG, secret

YT = CFG["youtube"]

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"


def access_token():
    cj = json.loads(secret("youtube_client_json"))
    cfg = cj.get("installed") or cj.get("web")
    body = urllib.parse.urlencode({
        "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
        "refresh_token": secret("youtube_refresh_token"), "grant_type": "refresh_token",
    }).encode()
    r = urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"}))
    tok = json.loads(r.read())
    if "access_token" not in tok: sys.exit(f"[upload] token refresh failed: {tok}")
    return tok["access_token"]


def start_upload(token, meta, size):
    body = json.dumps(meta).encode()
    req = urllib.request.Request(UPLOAD_URL, data=body, headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Length": str(size),
        "X-Upload-Content-Type": "video/mp4",
    })
    try:
        r = urllib.request.urlopen(req)
        return r.getheader("Location") or sys.exit(f"[upload] no Location header")
    except urllib.error.HTTPError as e:
        sys.exit(f"[upload] start failed http={e.code} body={e.read().decode('utf-8','replace')[:400]}")


def upload_bytes(url, path, token):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        req = urllib.request.Request(url, data=f.read(), method="PUT", headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "video/mp4",
            "Content-Length": str(size),
        })
        try:
            r = urllib.request.urlopen(req)
            return json.loads(r.read())
        except urllib.error.HTTPError as e:
            sys.exit(f"[upload] put failed http={e.code} body={e.read().decode('utf-8','replace')[:400]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--title", required=True)
    ap.add_argument("--description", default="")
    ap.add_argument("--tags", default="")  # comma-separated
    ap.add_argument("--privacy", default=YT["default_privacy"], choices=["private", "unlisted", "public"])
    ap.add_argument("--category", default=YT["category_id"])  # wander-pr: 19 = Travel & Events
    ap.add_argument("--publish-at", default="")  # RFC3339 UTC; uploads private and YouTube publishes it then
    a = ap.parse_args()
    if not os.path.exists(a.video): sys.exit(f"[upload] no file: {a.video}")
    size = os.path.getsize(a.video)
    meta = {
        "snippet": {
            "title": a.title[:100],
            "description": a.description,
            "tags": [t.strip() for t in a.tags.split(",") if t.strip()][:30],
            "categoryId": a.category,
        },
        "status": {
            "privacyStatus": "private" if a.publish_at else a.privacy,
            "selfDeclaredMadeForKids": YT["made_for_kids"],
            "containsSyntheticMedia": YT["contains_synthetic_media"],  # realistic AI video (Kling): YouTube requires disclosure
        },
    }
    if a.publish_at:
        meta["status"]["publishAt"] = a.publish_at
    tok = access_token()
    url = start_upload(tok, meta, size)
    print(f"[upload] starting {a.video} ({size // 1024}KB) as {'scheduled ' + a.publish_at if a.publish_at else a.privacy}", file=sys.stderr)
    resp = upload_bytes(url, a.video, tok)
    vid = resp.get("id")
    if not vid: sys.exit(f"[upload] no video id in response: {resp}")
    print(f"[upload] done: https://www.youtube.com/shorts/{vid}")


if __name__ == "__main__":
    main()
