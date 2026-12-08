"""Text-to-speech via ElevenLabs. One script in, one MP3 per voice out, plus per-character timings.

  python3 voice/tts.py scripts/batch-01.json 01 --voices FGY2WhTYpPnrIDTdsKH5,cgSgspJ2msm6clMCkdW9,9BWtsMINqrJLrRacOk9x --out out/voices/

Without --voices it speaks in the channel's voice (channel.json -> voice). Model: ELEVEN_MODEL env, else the channel's.
Spend guards: a matching (voice_id, text) file already present is skipped; MAX_TTS caps new calls per run.
"""
import argparse, base64, hashlib, json, os, sys, time, urllib.error, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG, secret_name, repo_path

VOICE = CFG["voice"]
KEY_ENV = secret_name("elevenlabs_api_key")
BASE = "https://api.elevenlabs.io/v1"
MODEL = os.environ.get("ELEVEN_MODEL", VOICE["model"])
MAX_TTS = int(os.environ.get("MAX_TTS", "10"))
LOG = None

VOICES = {
    "FGY2WhTYpPnrIDTdsKH5": "laura-upbeat",
    "pMsXgVXv3BLzUgSXRplE": "serena-intimate",
    "XB0fDUnXU5powFXDhCwa": "charlotte-sultry",
    "piTKgcLEGmPE4e6mEKli": "nicole-whisper",
    "cgSgspJ2msm6clMCkdW9": "jessica-expressive",
    "9BWtsMINqrJLrRacOk9x": "aria-expressive",
    "21m00Tcm4TlvDq8ikWAM": "rachel-calm",
    "EXAVITQu4vr4xnSDxMaL": "bella-soft",
}
VOICES[VOICE["voice_id"]] = VOICE["label"]  # the channel's voice always resolves to its label


def log(m):
    line = f"{time.strftime('%H:%M:%S')} {m}"
    print(line, file=sys.stderr)
    if LOG: LOG.write(line + "\n"); LOG.flush()


def ensure_pron_dict(out_dir, log):
    import time
    cache = os.path.join(out_dir, "_pron.json")
    if os.path.exists(cache):
        return json.load(open(cache))
    rules_path = repo_path(CFG["paths"]["pronunciation"])
    if not os.path.exists(rules_path):
        log(f"pron: no {CFG['paths']['pronunciation']} — skipping"); return None
    rules = json.load(open(rules_path))
    key = os.environ[KEY_ENV].strip()
    req = urllib.request.Request(
        f"{BASE}/pronunciation-dictionaries/add-from-rules",
        method="POST",
        data=json.dumps(rules).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode("utf-8","replace"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8","replace")
        log(f"pron: CREATE FAILED http={e.code} body={body[:300]} — continuing without")
        return None
    loc = {"pronunciation_dictionary_id": d.get("id"), "version_id": d.get("version_id") or d.get("latest_version_id")}
    if not loc["pronunciation_dictionary_id"] or not loc["version_id"]:
        log(f"pron: response missing ids: {d} — continuing without")
        return None
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    json.dump(loc, open(cache,"w"), indent=1)
    log(f"pron: created dict {loc['pronunciation_dictionary_id']} v{loc['version_id']} (cached)")
    return loc


def call(path, body, voice_id):
    key = os.environ[KEY_ENV].strip()
    req = urllib.request.Request(
        BASE + path,
        method="POST",
        data=json.dumps(body).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try: return e.code, json.loads(raw)
        except Exception: return e.code, {"raw": raw[:400]}


def char_to_word_times(chars, starts, ends):
    """Collapse per-character timings into [(word, start, end)]."""
    words, cur, cur_start = [], "", None
    for ch, a, b in zip(chars, starts, ends):
        if ch.isspace():
            if cur:
                words.append((cur, cur_start, prev_end)); cur, cur_start = "", None
            continue
        if not cur: cur_start = a
        cur += ch; prev_end = b
    if cur: words.append((cur, cur_start, prev_end))
    return words


def make(script, voice_id, out_dir):
    label = VOICES.get(voice_id, voice_id[:8])
    tag = hashlib.sha1((voice_id + MODEL + script["vo"]).encode()).hexdigest()[:8]
    base = os.path.join(out_dir, script["id"], f"{label}-{tag}")
    mp3, tim = base + ".mp3", base + ".json"
    if os.path.exists(mp3) and os.path.exists(tim):
        log(f"{script['id']} / {label}: SKIP — already have {mp3}")
        return "have"
    if make.spent >= MAX_TTS:
        log(f"{script['id']} / {label}: NOT STARTED — MAX_TTS={MAX_TTS} reached this run"); return "capped"
    req_body = {"text": script["vo"], "model_id": MODEL,
                "voice_settings": dict(VOICE["settings"])}
    if make.pron:
        req_body["pronunciation_dictionary_locators"] = [make.pron]
    code, resp = call(
        f"/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128",
        req_body,
        voice_id,
    )
    if code != 200 or "audio_base64" not in resp:
        log(f"{script['id']} / {label}: FAILED http={code} body={json.dumps(resp)[:400]}"); return "failed"
    make.spent += 1
    os.makedirs(os.path.dirname(mp3), exist_ok=True)
    open(mp3, "wb").write(base64.b64decode(resp["audio_base64"]))
    alt = resp.get("alignment") or resp.get("normalized_alignment") or {}
    words = char_to_word_times(alt.get("characters", []), alt.get("character_start_times_seconds", []), alt.get("character_end_times_seconds", []))
    json.dump({"voice_id": voice_id, "voice_label": label, "model": MODEL, "text": script["vo"],
               "duration": max([w[2] for w in words], default=0.0), "words": [[w, round(a, 3), round(b, 3)] for w, a, b in words]},
              open(tim, "w"), indent=1)
    log(f"{script['id']} / {label}: saved {os.path.getsize(mp3) // 1024}KB, {len(words)} words, {max([w[2] for w in words], default=0):.2f}s")
    return "new"


make.spent = 0
make.pron = None


def main():
    global LOG
    ap = argparse.ArgumentParser()
    ap.add_argument("queue"); ap.add_argument("key")
    ap.add_argument("--voices", default=VOICE["voice_id"])
    ap.add_argument("--out", default="out/voices")
    a = ap.parse_args()
    q = json.load(open(a.queue))
    hits = [s for s in q if s["id"] == a.key or s["id"].split("-")[0] == a.key.zfill(2)]
    if len(hits) != 1: sys.exit(f"[tts] key '{a.key}' matched {len(hits)} scripts in queue")
    s = hits[0]
    os.makedirs(os.path.join(a.out, "_log"), exist_ok=True)
    LOG = open(os.path.join(a.out, "_log", f"{s['id']}.log"), "a")
    log(f"=== {s['id']}: {len(a.voices.split(','))} voices, model={MODEL}, len(vo)={len(s['vo'].split())}w")
    if not os.environ.get(KEY_ENV, "").strip():
        log(f"NO KEY — set {KEY_ENV} as a repo secret."); sys.exit(2)
    make.pron = ensure_pron_dict(a.out, log)
    results = {vid: make(s, vid, a.out) for vid in a.voices.split(",")}
    log(f"=== result: {json.dumps(results)}  new TTS calls this run: {make.spent}")
    sys.exit(0 if all(v in ("new", "have") for v in results.values()) else 1)


if __name__ == "__main__":
    main()
