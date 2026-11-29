"""Generate ambient bed and whoosh SFX via ElevenLabs sound-generation. Cached.

  python3 voice/sfx.py bed   <duration_sec>  <out_mp3>
  python3 voice/sfx.py whoosh                <out_mp3>
"""
import json, os, sys, urllib.request

URL = "https://api.elevenlabs.io/v1/sound-generation"
BED_PROMPT = "Gentle tropical night ambient bed: soft distant ocean waves, light wind through mangroves, subtle warm synth drone, cinematic, no music, no voice, no percussion, low in the mix, calm and continuous"
WHOOSH_PROMPT = "Short subtle film transition whoosh, 0.5 seconds, soft airy swoosh with light reverb tail, cinematic, no voice, no music"


def gen(prompt, duration, out):
    key = os.environ["ELEVENLABS_API_KEY"].strip()
    body = {"text": prompt, "model_id": "eleven_text_to_sound_v2"}
    if duration: body["duration_seconds"] = float(duration)
    req = urllib.request.Request(URL, method="POST", data=json.dumps(body).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8","replace")[:400]
        sys.exit(f"[sfx] FAILED http={e.code} body={raw}")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out,"wb").write(data)
    print(f"[sfx] saved {out} ({len(data)//1024}KB)")


def main():
    kind = sys.argv[1]
    if kind == "bed":
        duration = float(sys.argv[2]); out = sys.argv[3]
        gen(BED_PROMPT, duration, out)
    elif kind == "whoosh":
        out = sys.argv[2]
        gen(WHOOSH_PROMPT, 1.0, out)
    else:
        sys.exit(f"[sfx] unknown kind: {kind}")


if __name__ == "__main__":
    main()
