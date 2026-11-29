"""One-time YouTube OAuth helper. Run in GitHub Actions. Two modes:

  step 1 (no AUTH_CODE):  prints the URL to open in your browser (signed in as the channel owner)
  step 2 (AUTH_CODE set): exchanges the code for a long-lived refresh token and prints it,
                          so you can paste it into the repo as YOUTUBE_REFRESH_TOKEN

Needs secret YOUTUBE_CLIENT_JSON. Scope is youtube.upload only.
"""
import json, os, sys, urllib.parse, urllib.request

SCOPE = "https://www.googleapis.com/auth/youtube.upload"
REDIRECT = "urn:ietf:wg:oauth:2.0:oob"  # out-of-band for desktop apps — Google shows the code on-page

cj = json.loads(os.environ["YOUTUBE_CLIENT_JSON"])
cfg = cj.get("installed") or cj.get("web")
if not cfg: sys.exit("[auth] YOUTUBE_CLIENT_JSON has neither 'installed' nor 'web' — redownload a Desktop client")
cid, csec = cfg["client_id"], cfg["client_secret"]

code = os.environ.get("AUTH_CODE", "").strip()
if not code:
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": SCOPE, "access_type": "offline", "prompt": "consent",
    })
    print("\n==================== STEP 1 ====================")
    print("1) Make sure you're signed into Google as the channel owner (wanderhawaiitours@gmail.com).")
    print("2) Open this URL in your browser:\n")
    print(url)
    print("\n3) Approve the consent screen (you'll see a 'Google hasn't verified this app' warning — click Advanced → Go to wander-shorts-uploader).")
    print("4) Google will show you a long code starting with 4/.  COPY THAT CODE.")
    print("5) Save the code as a repo secret named AUTH_CODE, then re-run this workflow.")
    print("================================================\n")
    sys.exit(0)

resp = urllib.request.urlopen(urllib.request.Request(
    "https://oauth2.googleapis.com/token",
    data=urllib.parse.urlencode({
        "code": code, "client_id": cid, "client_secret": csec,
        "redirect_uri": REDIRECT, "grant_type": "authorization_code",
    }).encode(),
    headers={"Content-Type": "application/x-www-form-urlencoded"},
))
tok = json.loads(resp.read().decode())
rt = tok.get("refresh_token")
if not rt:
    sys.exit(f"[auth] No refresh_token in response: {tok}\nRedownload the client JSON, delete AUTH_CODE, and start over.")
print("\n==================== STEP 2 SUCCESS ====================")
print("Refresh token (copy the whole line, no quotes, no spaces):\n")
print(rt)
print("\nSave it as a repo secret named YOUTUBE_REFRESH_TOKEN, then delete the AUTH_CODE secret.")
print("========================================================\n")
