# rev 1 — retrigger
# rev 3 — re-kick chain
# rev 4 — kick publish after 03 is complete
# rev 5 — publish 03 now that b-ferry landed
"""End-to-end polished Short: script id + voice label -> finished Short MP4.

Reads clips from <repo>/clips_out/<script_id>/*.mp4 and voice from
<repo>/clips_out/voices/<script_id>/<voice_label>-*.mp3 (and matching .json timings).
Also uses <repo>/clips_out/sfx/{bed-<secs>.mp3, whoosh.mp3} if present (optional).

Polish applied here:
- Animated per-word captions: each word pops in as spoken, previous words stay,
  spoken word highlighted in brand glow colour, 3-word rolling window.
- Color grade: unified warm highlights + cool shadows + slight saturation bump.
- Dynamic clip trim so background matches voice length (min 1.8s/clip).
- Sound design: subtle ambient bed under voice, soft whooshes at each clip cut.

  python3 render/render_final.py 01 serena-intimate out/
"""
import glob, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG, series as series_cfg
import render_short as RS
from PIL import Image, ImageDraw, ImageFont

STYLE, AUDIO = CFG["style"], CFG["audio"]
DEFAULT_SERIES = series_cfg()  # CTA_TEXT / CTA_SUB / MUSIC env override these per Short (publish.yml sets them per series)
W, H, FPS = 1080, 1920, 30
FB = STYLE["font_bold"]
FM = STYLE["font_medium"]
GLOW = tuple(STYLE["glow"])     # highlight colour
WHITE = (255, 255, 255)
font = lambda p, sz: ImageFont.truetype(p, sz)

WORDS_PER_PAGE = STYLE["caption_words_per_page"]    # caption page size
WORD_FONT_PX = STYLE["caption_font_px"]
OPENER = STYLE["opener"]  # default frame-one opener; OPENER env overrides
BUBBLE_TOP = 330


def wrap_words(ws, max_chars):
    lines, cur = [], ""
    for w in ws:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + ([cur] if cur else [])


def draw_bubble(d, bubble_text):
    lines = wrap_words(bubble_text.split(), 26)
    x0, y0 = 90, BUBBLE_TOP
    y1 = y0 + 124 + 62 * len(lines) + 30
    d.rounded_rectangle((x0, y0, W - 90, y1), 36, fill=(255, 255, 255, 255))
    d.ellipse((x0 + 34, y0 + 34, x0 + 94, y0 + 94), fill=(120, 150, 160, 255))
    d.text((x0 + 116, y0 + 44), STYLE["bubble_label"], font=font(FM, 34), fill=(110, 110, 120, 255))
    d.multiline_text((x0 + 40, y0 + 112), "\n".join(lines),
                     font=font(FB, 50), fill=(20, 20, 25, 255), spacing=8)


def is_highlight(word, highlights):
    norm = lambda s: re.sub(r"[^a-z0-9']", "", s.lower())
    w = norm(word)
    for h in highlights:
        parts = [norm(p) for p in h.split()]
        if w and w in parts: return True
    return False


def pages_of(words, max_words=WORDS_PER_PAGE):
    """Group words into caption pages: up to max_words, and a sentence end closes a page."""
    pages, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        ends = lambda k: k < len(words) and re.search(r"[.?!]$", words[k])
        # don't strand 1-2 words: stretch the page to finish a sentence that ends within 2 words
        if re.search(r"[.?!]$", w) or (len(cur) >= max_words and not ((ends(i + 1) or ends(i + 2)) and len(cur) < max_words + 2)):
            pages.append(cur); cur = []
    return pages + ([cur] if cur else [])


def word_card_png(word_states, current_idx, highlights, out):
    """Render the caption frame for the word at current_idx: the whole page that contains
    it stays on screen (readable ahead), with the current word highlighted."""
    page = next(p for p in pages_of(word_states) if current_idx in p)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = font(FB, WORD_FONT_PX)
    sp = d.textlength(" ", font=f)
    # wrap by pixel width
    lines, cur, cw = [], [], 0.0
    for i in page:
        ww = d.textlength(word_states[i], font=f)
        if cur and cw + sp + ww > W - 120:
            lines.append(cur); cur, cw = [], 0.0
        cw = cw + (sp if cur else 0) + ww; cur.append(i)
    if cur: lines.append(cur)
    lh = int(WORD_FONT_PX * 1.2)
    y = 1120 - lh * (len(lines) - 1) // 2
    for line in lines:
        tw = sum(d.textlength(word_states[i], font=f) for i in line) + sp * (len(line) - 1)
        x = W // 2 - tw / 2
        for i in line:
            w = word_states[i]
            col = GLOW if (i == current_idx or is_highlight(w, highlights)) else WHITE
            d.text((x, y), w, font=f, fill=col + (255,), stroke_width=8, stroke_fill=(0, 0, 0, 255))
            x += d.textlength(w, font=f) + sp
        y += lh
    lay.save(out)


def hook_png(script, out):
    """Frame-one hook: big bold line in the top third (no comment bubble). Uses script["hook"],
    falling back to the bubble question. Last word(s) after '|' are drawn in the glow colour."""
    text = script.get("hook") or script["bubble"].rstrip("?") + "?"
    main_txt, _, accent = text.partition("|")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    size = 118
    words = [(w, WHITE) for w in main_txt.split()] + [(w, GLOW) for w in accent.split()]
    while True:
        f = font(FB, size); sp = d.textlength(" ", font=f)
        lines, cur, cw = [], [], 0.0
        for w, c in words:
            ww = d.textlength(w, font=f)
            if cur and cw + sp + ww > W - 140:
                lines.append(cur); cur, cw = [], 0.0
            cw += (sp if cur else 0) + ww; cur.append((w, c))
        if cur: lines.append(cur)
        if len(lines) <= 3 or size <= 80: break
        size -= 8
    lh = int(size * 1.15)
    top = int(os.environ.get("HOOK_TOP", str(STYLE["hook_top"])))  # below the Shorts app's top bar (~18% of height)
    d.rounded_rectangle((40, top - 40, W - 40, top + lh * len(lines) + 30), 40, fill=(0, 0, 0, 120))
    y = top
    for line in lines:
        tw = sum(d.textlength(w, font=f) for w, _ in line) + sp * (len(line) - 1)
        x = W / 2 - tw / 2
        for w, c in line:
            d.text((x, y), w, font=f, fill=c + (255,), stroke_width=9, stroke_fill=(0, 0, 0, 255))
            x += d.textlength(w, font=f) + sp
        y += lh
    lay.save(out)


def bubble_png(script, out):
    if os.environ.get("OPENER", OPENER) == "hook":
        return hook_png(script, out)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    draw_bubble(d, script["bubble"])
    lay.save(out)


def main():
    if len(sys.argv) != 4: sys.exit("usage: render_final.py <key> <voice_label> <out_dir>")
    key, voice_label, out_dir = sys.argv[1:]
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    queue = json.load(open(os.path.join(repo, CFG["paths"]["scripts"])))
    s = next((x for x in queue if x["id"] == key or x["id"].split("-")[0] == key.zfill(2)), None)
    if not s: sys.exit(f"[final] script key '{key}' not in {os.path.basename(CFG['paths']['scripts'])}")

    clips_root = os.path.join(repo, "clips_out")
    clip_dir = os.path.join(clips_root, s["id"])
    clips = sorted(glob.glob(os.path.join(clip_dir, "*.mp4")))
    if not clips: sys.exit(f"[final] no clips under {clip_dir}")
    vdir = os.path.join(clips_root, "voices", s["id"])
    mp3 = next(iter(sorted(glob.glob(os.path.join(vdir, f"{voice_label}-*.mp3")))), None)
    tim = re.sub(r"\.mp3$", ".json", mp3) if mp3 else None
    if not mp3 or not os.path.exists(tim): sys.exit(f"[final] missing voice for {voice_label} under {vdir}")

    out_dir = os.path.join(repo, out_dir) if not os.path.isabs(out_dir) else out_dir
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{s['id']}.mp4")

    LEAD = 0.3
    timings = json.load(open(tim))["words"]
    SPEED = float(os.environ.get("VOICE_SPEED", str(CFG["voice"]["speed"])))  # pitch-preserving speedup; captions scale with it
    wt = [(w, round(a / SPEED + LEAD, 3), round(b / SPEED + LEAD, 3)) for w, a, b in timings]
    audio_end = wt[-1][2]
    total = audio_end + 0.6

    # Trim clips to match voice length
    MIN_CLIP = 1.8
    max_clips = max(1, int(total // MIN_CLIP))
    if max_clips < len(clips): clips = clips[:max_clips]
    n = len(clips)
    per_clip = total / n
    print(f"[final] {n} clips, {per_clip:.2f}s each (voice {total:.2f}s)", file=sys.stderr)

    # CTA: white pill at bottom with the booking URL in brand accent colour, last 2s of voice
    CTA_END = audio_end + 0.3
    CTA_START = max(0.0, CTA_END - 2.2)
    cta_path = os.path.join(out_dir, "_ov_cache", f"{s['id']}_cta.png")

    # Pre-render word overlays: one PNG per spoken word
    ov = {}
    cache_dir = os.path.join(out_dir, "_ov_cache")
    os.makedirs(cache_dir, exist_ok=True)
    words_only = [w for w, _, _ in wt]
    for i, (w, a, b) in enumerate(wt):
        p = os.path.join(cache_dir, f"{s['id']}_w_{i:03d}.png")
        if not os.path.exists(p):
            word_card_png(words_only, i, s["highlights"], p)
        ov[i] = (p, a, b)
    # Bubble as a static overlay (shown during first 60% of voice, then fades)
    bubble_path = os.path.join(cache_dir, f"{s['id']}_bubble.png")
    bubble_png(s, bubble_path)
    bubble_end = min(audio_end * 0.6, 6.5) if os.environ.get("OPENER", OPENER) != "hook" else min(audio_end * 0.4, 3.2)

    # CTA pill with bookings URL — shown at the end
    cta_lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cta_lay)
    cta_text = os.environ.get("CTA_TEXT", DEFAULT_SERIES["cta_text"])
    f_cta = font(FB, 64)
    tw = cd.textlength(cta_text, font=f_cta)
    th = 100
    pill_pad = 50
    pill_x0 = W // 2 - int(tw / 2) - pill_pad
    pill_y0 = 1500
    pill_x1 = W // 2 + int(tw / 2) + pill_pad
    pill_y1 = pill_y0 + th + 20
    cd.rounded_rectangle((pill_x0, pill_y0, pill_x1, pill_y1), 60, fill=GLOW + (255,))
    cd.text((W // 2, pill_y0 + (th + 20) // 2), cta_text, font=f_cta, fill=(10, 30, 35, 255), anchor="mm")
    # affiliate disclosure + spoken-URL fallback under the pill
    cd.text((W // 2, pill_y1 + 46), os.environ.get("CTA_SUB", DEFAULT_SERIES["cta_sub"]), font=font(FB, 38),
            fill=(255, 255, 255, 255), anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0, 255))
    cta_lay.save(cta_path)

    # Optional SFX
    sfx_dir = os.path.join(clips_root, "sfx")
    bed_path = os.path.join(sfx_dir, f"bed-{int(round(total))}.mp3")
    # Fallback: nearest bed <= total if exact length missing
    if not os.path.exists(bed_path):
        candidates = sorted(glob.glob(os.path.join(sfx_dir, "bed-*.mp3")))
        bed_path = candidates[-1] if candidates else None
    # Music (clips branch music/*.mp3, YouTube Audio Library, no attribution) replaces the ambient bed.
    # Track is picked deterministically per script so a re-render keeps the same song.
    music = sorted(glob.glob(os.path.join(clips_root, AUDIO["music_dir"], "*.mp3")))
    is_music = bool(music) and os.environ.get("MUSIC", DEFAULT_SERIES["music"]) != "off"
    if is_music:
        import hashlib
        bed_path = music[int(hashlib.md5(s["id"].encode()).hexdigest(), 16) % len(music)]
        print(f"[final] music: {os.path.basename(bed_path)}")
    whoosh_path = os.path.join(sfx_dir, "whoosh.mp3")
    whoosh_path = whoosh_path if os.path.exists(whoosh_path) else None

    # Build ffmpeg command
    inputs = []
    for c in clips: inputs += ["-i", c]
    inputs += ["-i", mp3]                     # audio input index = n
    inputs += ["-loop", "1", "-i", bubble_path]  # index n+1
    inputs += ["-loop", "1", "-i", cta_path]     # index n+2
    cta_input_idx = n + 2
    for i in range(len(wt)):
        inputs += ["-loop", "1", "-i", ov[i][0]]  # index n+3+i
    bed_idx = None; whoosh_idx = None
    if bed_path:
        inputs += (["-ss", str(AUDIO["music_skip_seconds"])] if is_music else []) + ["-i", bed_path]
        bed_idx = n + 3 + len(wt)  # clips(n) + voice(1) + bubble(1) + cta(1) + word overlays(len(wt))
    if whoosh_path:
        inputs += ["-stream_loop", "-1", "-i", whoosh_path]
        whoosh_idx = (bed_idx + 1) if bed_idx is not None else (n + 3 + len(wt))

    fc = []
    # Per-clip: scale + fps + trim + color grade
    GRADE = STYLE["grade"]
    for i in range(n):
        fc.append(f"[{i}:v]scale=1080:1920,setsar=1,fps={FPS},trim=duration={per_clip:.3f},setpts=PTS-STARTPTS,{GRADE}[v{i}]")
    fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[bg]")

    # Chain overlays
    cur = "bg"
    # Bubble overlay (fade out over 0.4s at bubble_end)
    bidx = n + 1
    fc.append(f"[{bidx}:v]setpts=PTS-STARTPTS,fade=t=out:st={bubble_end-0.4:.2f}:d=0.4:alpha=1[ov_bub]")
    out_tag = "ob"
    fc.append(f"[{cur}][ov_bub]overlay=enable='between(t,0,{bubble_end:.2f})':x=0:y=0[{out_tag}]")
    cur = out_tag

    for i, (p, a, b) in ov.items():
        src = n + 3 + i  # +1 to account for CTA input slot
        # Extend each word until the next word's start (or audio end for the last word)
        end = ov[i + 1][1] if (i + 1) in ov else (audio_end + 0.3)
        if os.environ.get("OPENER", OPENER) == "hook":
            a = max(a, bubble_end)  # no captions while the hook card is up (no double text)
            if end <= a:
                end = a + 0.001  # zero-length window keeps the filter chain intact
        tag = f"w{i}" if i < len(wt) - 1 else "wlast"
        fc.append(f"[{src}:v]setpts=PTS-STARTPTS[ov_w{i}]")
        fc.append(f"[{cur}][ov_w{i}]overlay=enable='gte(t,{a:.3f})*lt(t,{end:.3f})':x=0:y=0[{tag}]")
        cur = tag
    # CTA overlay at the end
    fc.append(f"[{cta_input_idx}:v]setpts=PTS-STARTPTS,fade=t=in:st=0:d=0.3:alpha=1[ov_cta]")
    fc.append(f"[{cur}][ov_cta]overlay=enable='between(t,{CTA_START:.2f},{CTA_END:.2f})':x=0:y=0[vout]")
    cur = "vout" 

    # Audio mixing
    audio_parts = []
    audio_parts.append(f"[{n}:a]atempo={SPEED},adelay={int(LEAD*1000)}:all=1,volume=1.0[voice]")
    amap = ["[voice]"]
    if bed_idx is not None:
        audio_parts.append(f"[{bed_idx}:a]volume={AUDIO["music_volume"] if is_music else AUDIO["bed_volume"]},atrim=duration={total:.2f},afade=t=in:st=0:d=0.4,afade=t=out:st={total-0.6:.2f}:d=0.6[bed]")
        amap.append("[bed]")
    # Whoosh at each clip transition (every per_clip seconds, from clip 1 onward)
    whoosh_tags = []
    if whoosh_idx is not None:
        for i in range(1, n):
            t = per_clip * i
            audio_parts.append(f"[{whoosh_idx}:a]atrim=duration=0.7,asetpts=PTS-STARTPTS,adelay={int(t*1000)}:all=1,volume=0.35[wh{i}]")
            whoosh_tags.append(f"[wh{i}]")
    # For whooshes we need multiple copies of the whoosh input — asplit
    if whoosh_idx is not None and n > 1:
        audio_parts = [f"[{whoosh_idx}:a]asplit={n-1}" + "".join(f"[wh_src_{k}]" for k in range(n-1))] + \
                      [p for p in audio_parts if not p.startswith(f"[{whoosh_idx}:a]")]
        for k in range(n-1):
            i = k + 1; t = per_clip * i
            audio_parts.append(f"[wh_src_{k}]atrim=duration=0.7,asetpts=PTS-STARTPTS,adelay={int(t*1000)}:all=1,volume=0.35[wh{i}]")
    audio_parts.append(f"{''.join(amap + whoosh_tags)}amix=inputs={len(amap)+len(whoosh_tags)}:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5[a]")
    fc += audio_parts

    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + inputs + [
        "-filter_complex", ";".join(fc),
        "-map", "[vout]", "-map", "[a]",
        "-t", f"{total:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "160k",
        out_path,
    ]
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print(" ".join(cmd[:20]) + " ...", file=sys.stderr)
        sys.exit(r.returncode)
    print(out_path)


if __name__ == "__main__":
    main()

# pub-kick 2026-11-30T13:50Z
