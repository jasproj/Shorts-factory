"""End-to-end: script id + voice label -> finished Short MP4.

Reads clips from <repo>/clips_out/<script_id>/*.mp4 and voice from
<repo>/clips_out/voices/<script_id>/<voice_label>-*.mp3 (and matching .json timings).
In CI the clips branch is checked out as 'clips_out/'.

  python3 render/render_final.py 01 laura-upbeat out/
"""
import glob, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_short as RS
from PIL import Image, ImageDraw, ImageFont

def main():
    if len(sys.argv) != 4: sys.exit("usage: render_final.py <key> <voice_label> <out_dir>")
    key, voice_label, out_dir = sys.argv[1:]
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    queue = json.load(open(os.path.join(repo, "scripts", "batch-01.json")))
    s = next((x for x in queue if x["id"] == key or x["id"].split("-")[0] == key.zfill(2)), None)
    if not s: sys.exit(f"[final] script key '{key}' not in batch-01.json")

    clips_root = os.path.join(repo, "clips_out")
    clip_dir = os.path.join(clips_root, s["id"])
    clips = sorted(glob.glob(os.path.join(clip_dir, "*.mp4")))
    if not clips: sys.exit(f"[final] no clips under {clip_dir} — generate them first")
    vdir = os.path.join(clips_root, "voices", s["id"])
    mp3 = next(iter(sorted(glob.glob(os.path.join(vdir, f"{voice_label}-*.mp3")))), None)
    tim = re.sub(r"\.mp3$", ".json", mp3) if mp3 else None
    if not mp3 or not os.path.exists(tim): sys.exit(f"[final] missing voice for {voice_label} under {vdir}")

    out_dir = os.path.join(repo, out_dir) if not os.path.isabs(out_dir) else out_dir
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{s['id']}.mp4")

    LEAD = 0.3
    timings = json.load(open(tim))["words"]
    wt = [(w, round(a + LEAD, 3), round(b + LEAD, 3)) for w, a, b in timings]
    cards = RS.chunks(wt)
    total = wt[-1][2] + 0.6

    W, H, FPS = 1080, 1920, 30
    FB = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
    FM = "/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf"
    GLOW = (90, 255, 220)
    font = lambda p, sz: ImageFont.truetype(p, sz)

    def card_png(text, idx):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        lines = RS.wrap(s["bubble"], 26); x0, y0 = 90, 330
        y1 = y0 + 124 + 62 * len(lines) + 30
        d.rounded_rectangle((x0, y0, W - 90, y1), 36, fill=(255, 255, 255, 255))
        d.ellipse((x0 + 34, y0 + 34, x0 + 94, y0 + 94), fill=(120, 150, 160, 255))
        d.text((x0 + 116, y0 + 44), "Reply to a viewer", font=font(FM, 34), fill=(110, 110, 120, 255))
        d.multiline_text((x0 + 40, y0 + 112), "\n".join(lines), font=font(FB, 50), fill=(20, 20, 25, 255), spacing=8)
        f = font(FB, 104); y = 1020
        for ln in RS.wrap(text, 15):
            ws = ln.split(); sp = d.textlength(" ", font=f)
            x = W // 2 - (sum(d.textlength(w, font=f) for w in ws) + sp * (len(ws) - 1)) / 2
            for w in ws:
                col = GLOW if RS.is_hi(w, s["highlights"]) else (255, 255, 255)
                d.text((x, y), w, font=f, fill=col + (255,), stroke_width=8, stroke_fill=(0, 0, 0, 255))
                x += d.textlength(w, font=f) + sp
            y += 122
        p = os.path.join(out_dir, f".ov_{s['id']}_{idx:02d}.png"); lay.save(p); return p

    seen = {}
    ov_paths = []
    for i, (_, _, text) in enumerate(cards):
        if text not in seen: seen[text] = card_png(text, i)
        ov_paths.append(seen[text])

    n = len(clips)
    # Trim each clip so the total matches the audio length (keeps bg in sync with the voice).
    # Minimum 1.8s/clip for visual rhythm; if that forces > total, drop trailing clips.
    MIN_CLIP = 1.8
    max_clips = max(1, int(total // MIN_CLIP))
    if max_clips < n:
        clips = clips[:max_clips]; ov_paths_adj = ov_paths; n = max_clips
    per_clip = total / n
    print(f"[final] {n} clips, {per_clip:.2f}s each (audio {total:.2f}s)", file=sys.stderr)
    inputs = []
    for c in clips: inputs += ["-i", c]
    inputs += ["-i", mp3]
    for p in ov_paths: inputs += ["-loop", "1", "-i", p]
    fc = []
    for i in range(n):
        fc.append(f"[{i}:v]scale=1080:1920,setsar=1,fps={FPS},trim=duration={per_clip:.3f},setpts=PTS-STARTPTS[v{i}]")
    fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[bg]")
    cur = "bg"
    for i, (a, b, _) in enumerate(cards):
        src = n + 1 + i
        o = f"o{i}" if i < len(cards) - 1 else "vout"
        fc.append(f"[{src}:v]setpts=PTS-STARTPTS[ov{i}]")
        fc.append(f"[{cur}][ov{i}]overlay=enable='between(t,{a:.2f},{b:.2f})':x=0:y=0[{o}]")
        cur = o
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + inputs + [
        "-filter_complex", ";".join(fc),
        "-map", "[vout]", "-map", f"{n}:a",
        "-t", f"{total:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "160k", "-af", f"adelay={int(LEAD*1000)}:all=1,loudnorm=I=-14:TP=-1.5",
        out_path,
    ]
    r = subprocess.run(cmd)
    if r.returncode != 0: sys.exit(r.returncode)
    for p in seen.values():
        try: os.remove(p)
        except Exception: pass
    print(out_path)

if __name__ == "__main__":
    main()
