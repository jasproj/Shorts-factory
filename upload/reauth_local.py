"""Re-authorize the YouTube uploader from your Mac in one step.

  curl -fsSL https://raw.githubusercontent.com/jasproj/Shorts-factory/main/upload/reauth_local.py | python3 -

What it does:
  1. Finds the OAuth client JSON you downloaded from Google Cloud (~/Downloads/client_secret_*.json).
  2. Opens Google's consent page in your browser. Sign in as wanderhawaiitours@gmail.com and click Allow.
  3. Catches Google's reply on 127.0.0.1 (nothing leaves your Mac except the call to Google).
  4. Pipes the new refresh token straight into the GitHub secret YOUTUBE_REFRESH_TOKEN with `gh secret set`.
     The token is never printed.
"""
import glob, http.server, json, os, secrets, subprocess, sys, threading, urllib.parse, urllib.request, webbrowser

REPO = "jasproj/Shorts-factory"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl"
PORT = 8765
REDIRECT = f"http://127.0.0.1:{PORT}/"

files = sorted(glob.glob(os.path.expanduser("~/Downloads/client_secret_*.json")) +
               glob.glob(os.path.expanduser("~/Desktop/client_secret_*.json")), key=os.path.getmtime)
files = [f for f in files if "400704949412" in os.path.basename(f)] or files
if not files:
    sys.exit("[reauth] No client_secret_*.json in ~/Downloads or ~/Desktop. Tell Claude: client JSON missing.")
cfg = json.load(open(files[-1]))
cfg = cfg.get("installed") or cfg.get("web")
cid, csec = cfg["client_id"], cfg["client_secret"]
print(f"[reauth] using {os.path.basename(files[-1])}")

state = secrets.token_urlsafe(16)
got = {}

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if q.get("state", [""])[0] == state:
            got["code"] = q.get("code", [""])[0]
            got["error"] = q.get("error", [""])[0]
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
        self.wfile.write(b"<h2>Done. You can close this tab and go back to Terminal.</h2>")
    def log_message(self, *a): pass

srv = http.server.HTTPServer(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
    "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
    "access_type": "offline", "prompt": "consent", "state": state,
    "login_hint": "wanderhawaiitours@gmail.com",
})
print("[reauth] opening Google in your browser. Sign in as wanderhawaiitours@gmail.com, click Continue past the 'unverified app' warning, then Allow.")
webbrowser.open(url)

import time
for _ in range(600):
    if got: break
    time.sleep(0.5)
srv.shutdown()
if not got.get("code"):
    sys.exit(f"[reauth] no code received ({got.get('error') or 'timed out after 5 minutes'}). Run the command again.")

tok = json.loads(urllib.request.urlopen(urllib.request.Request(
    "https://oauth2.googleapis.com/token",
    data=urllib.parse.urlencode({"code": got["code"], "client_id": cid, "client_secret": csec,
                                 "redirect_uri": REDIRECT, "grant_type": "authorization_code"}).encode(),
    headers={"Content-Type": "application/x-www-form-urlencoded"})).read())
rt = tok.get("refresh_token")
if not rt:
    sys.exit("[reauth] Google returned no refresh token. Run the command again.")

r = subprocess.run(["gh", "secret", "set", "YOUTUBE_REFRESH_TOKEN", "-R", REPO], input=rt.encode(), capture_output=True)
if r.returncode:
    sys.exit("[reauth] gh secret set failed: " + r.stderr.decode().strip())
print("[reauth] DONE. YOUTUBE_REFRESH_TOKEN updated on GitHub. Tell Claude 'done'.")
