"""Post + pin a top-level comment on a YouTube video (as the channel owner).

  python3 upload/pin_comment.py <video_id> <comment_text>

Needs the channel's YouTube secrets (channel.json -> secrets).
Requires the key to have been created with youtube.force-ssl scope (we only
asked for youtube.upload originally, so if this fails 403 we just skip and
the uploader keeps the link in the description).
"""
import json, os, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG, secret

def token():
    cj = json.loads(secret("youtube_client_json"))
    cfg = cj.get("installed") or cj.get("web")
    r = urllib.request.urlopen(urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=urllib.parse.urlencode({
            "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
            "refresh_token": secret("youtube_refresh_token"), "grant_type": "refresh_token",
        }).encode(),
        headers={"Content-Type":"application/x-www-form-urlencoded"},
    ))
    return json.loads(r.read())["access_token"]

def post_then_pin(vid, text):
    tok = token()
    # 1) insert top-level comment
    body = {
      "snippet": {
        "videoId": vid,
        "topLevelComment": {"snippet": {"textOriginal": text}},
      }
    }
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
        data=json.dumps(body).encode(),
        headers={"Authorization":f"Bearer {tok}","Content-Type":"application/json"},
    )
    try:
        r = urllib.request.urlopen(req)
        thread = json.loads(r.read())
        cid = thread["snippet"]["topLevelComment"]["id"]
        print(f"[pin] posted comment {cid} on {vid}")
    except urllib.error.HTTPError as e:
        print(f"[pin] comment post FAILED http={e.code} body={e.read().decode('utf-8','replace')[:400]}", file=sys.stderr)
        sys.exit(1)
    # 2) set moderation status to published (pinning via API isn't officially exposed yet;
    # the owner's own comment is auto-ranked high and can be pinned manually in Studio).
    # We don't attempt the undocumented pin endpoint — just log the id and move on.
    print(f"[pin] visible as channel-owner comment. To pin: Studio → video → comments → pin.")

def main():
    if len(sys.argv) < 3: sys.exit("usage: pin_comment.py <video_id> <text>")
    post_then_pin(sys.argv[1], sys.argv[2])

if __name__ == "__main__":
    main()
