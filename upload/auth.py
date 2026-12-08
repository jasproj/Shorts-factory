"""One-time YouTube OAuth helper. Run in GitHub Actions. Two modes:

  step 1 (no AUTH_CODE):  prints the URL to open in your browser (signed in as the channel owner)
  step 2 (AUTH_CODE set): exchanges the code for a long-lived refresh token and prints it,
                          so you can paste it into the repo as YOUTUBE_REFRESH_TOKEN

Needs the channel's client-JSON secret (channel.json -> secrets). Scope is youtube.upload only.
"""
import json, os, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG, secret, secret_name

YT = CFG["youtube"]

SCOPE = "https://www.googleapis.com/auth/youtube.upload"
REDIRECT = "urn:ietf:wg:oauth:2.0:oob"  # out-of-band for desktop apps — Google shows the code on-page

cj = json.loads(secret("youtube_client_json"))
cfg = cj.get("installed") or cj.get("web")
if not cfg: sys.exit(f"[auth] {secret_name('youtube_client_json')} has neither 'installed' nor 'web' — redownload a Desktop client")
cid, csec = cfg["client_id"], cfg["client_secret"]

code = os.environ.get(secret_name("youtube_auth_code"), "").strip()
if not code:
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": SCOPE, "access_type": "offline", "prompt": "consent",
    })
    print("\n==================== STEP 1 ====================")
    print(f"1) Make sure you're signed into Google as the channel owner ({YT['owner_account_hint']}).")
    print("2) Open this URL in your browser:\n")
    print(url)
    print(f"\n3) Approve the consent screen (you'll see a 'Google hasn't verified this app' warning — click Advanced → Go to {YT['oauth_app_name']}).")
    print("4) Google will show you a long code starting with 4/.  COPY THAT CODE.")
    print(f"5) Save the code as a repo secret named {secret_name('youtube_auth_code')}, then re-run this workflow.")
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
print(f"\nSave it as a repo secret named {secret_name('youtube_refresh_token')}, then delete the {secret_name('youtube_auth_code')} secret.")
print("========================================================\n")
