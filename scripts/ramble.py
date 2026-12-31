#!/usr/bin/env python3
"""ramble: raw talking videos -> short captioned reels.

  recent [--hours 24] [--dir D]     list videos that recently landed (default ~/Downloads)
  new NAME FILE|FOLDER...           start a session (originals are referenced, never copied or changed)
  add NAME FILE|FOLDER...           add more videos to a session
  transcribe NAME                   word-level transcripts -> sessions/NAME/transcript.md
  render NAME [ID...] [--draft]     build reels from sessions/NAME/plan.json
  check NAME [ID...]                contact sheet + re-transcribe each render to compare
"""
import argparse, difflib, json, os, re, subprocess, sys, time, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SKILL = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("RAMBLE_HOME", "~/ramble")).expanduser()   # your videos' sessions, look and speech model live here
SESS = HOME / "sessions"
MODELS = {"ggml-large-v3-turbo.bin": "large.v3.turbo", "ggml-small.en.bin": "small.en"}   # file -> whisper.cpp timing preset
EXT = {".mov", ".mp4", ".m4v"}
W, H, FPS, SR = 1080, 1920, 30, 48000
FILLER = {"um", "uh", "umm", "uhh", "uhm", "erm", "hmm", "mm"}

def run(cmd, **k):
    try: r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **k)
    except FileNotFoundError: sys.exit(f"{cmd[0]} is not installed. Run setup.py and follow what it says.")
    if r.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))[:400]}\n{r.stderr[-1800:]}")
    return r.stdout

def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def save(p, d): Path(p).write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower())

def sess(name):
    d = SESS / name
    if not (d / "session.json").exists(): sys.exit(f"no session called {name}; have: {[x.name for x in SESS.iterdir() if x.is_dir()] if SESS.exists() else []}")
    return d, load(d / "session.json")

def probe(f):
    j = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f]))
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    if not v: return None
    rot = next((abs(int(x["rotation"])) for x in v.get("side_data_list", []) if "rotation" in x), 0)
    w, h = v["width"], v["height"]
    if rot in (90, 270): w, h = h, w
    return dict(w=w, h=h, dur=float(j["format"]["duration"]), transfer=v.get("color_transfer", ""),
                audio=any(s["codec_type"] == "audio" for s in j["streams"]))

def videos(paths):
    out = []
    for p in map(lambda x: Path(x).expanduser().resolve(), paths):
        if p.is_dir(): out += sorted((f for f in p.iterdir() if f.suffix.lower() in EXT), key=lambda f: f.stat().st_mtime)
        elif p.is_file(): out.append(p)
        else: sys.exit(f"not found: {p}")
    return out

def letters(i): return chr(65 + i) if i < 26 else chr(64 + i // 26) + chr(65 + i % 26)

def cmd_recent(a):
    d = Path(a.dir).expanduser(); now = time.time()
    fs = sorted((f for f in d.iterdir() if f.suffix.lower() in EXT and now - f.stat().st_mtime < a.hours * 3600), key=lambda f: f.stat().st_mtime)
    for f in fs:
        p = probe(f)
        if p: print(f"{time.strftime('%b %d %H:%M', time.localtime(f.stat().st_mtime))}  {p['dur']:6.0f}s  {p['w']}x{p['h']}  {f}")
    if not fs: print(f"no videos in {d} from the last {a.hours:g} hours")

def cmd_new(a, adding=False):
    d = SESS / a.name
    if adding: _, s = sess(a.name)
    elif (d / "session.json").exists(): sys.exit("that session exists; use add")
    else: s = dict(sources={})
    d.mkdir(parents=True, exist_ok=True)
    have = {x["file"] for x in s["sources"].values()}
    for f in videos(a.files):
        if str(f) in have: continue
        p = probe(f)
        if not p or not p["audio"]: print(f"skipped (no video or no sound): {f.name}"); continue
        k = letters(len(s["sources"])); s["sources"][k] = dict(file=str(f), **p)
        print(f"{k}  {p['dur']:.0f}s  {p['w']}x{p['h']}{'  HDR' if p['transfer'] in ('arib-std-b67','smpte2084') else ''}  {f.name}")
    save(d / "session.json", s)

def words_from(js):
    words = []
    for seg in js["transcription"]:
        for t in seg.get("tokens", []):
            x = t["text"]
            if x.startswith("[_") or not x.strip(): continue
            st = t["t_dtw"] / 100 if t.get("t_dtw", -1) >= 0 else t["offsets"]["from"] / 1000
            if x.startswith(" ") or not words: words.append(dict(w=x.strip(), s=st, e=st))
            else: words[-1]["w"] += x
            words[-1]["last"] = st
            words[-1]["oe"] = t["offsets"]["to"] / 1000
    words = [w for w in words if norm(w["w"])]
    for i, w in enumerate(words):
        nxt = words[i + 1]["s"] if i + 1 < len(words) else w["last"] + .6
        w["e"] = round(max(w["last"] + .05, min(nxt, w["last"] + .6)), 3); w["s"] = round(w["s"], 3)
        w.pop("last"); w.pop("oe")
    return words

def whisper(wav, base):
    model = next((HOME / "models" / m for m in MODELS if (HOME / "models" / m).exists()), None)
    if not model: sys.exit("the speech model is missing. Run setup.py")
    run(["whisper-cli", "-m", model, "-f", wav, "-ojf", "-of", base, "-t", max(2, (os.cpu_count() or 4) // 2), "-dtw", MODELS[model.name], "-nfa", "-l", "en", "-np",
         "--prompt", "Um, so, uh, I, I mean, like, you know, the, the thing is, um..."])
    return words_from(json.loads(Path(str(base) + ".json").read_text(encoding="utf-8", errors="replace")))

def cmd_transcribe(a):
    d, s = sess(a.name); (d / "work").mkdir(exist_ok=True); md = []
    for k, src in s["sources"].items():
        wf = d / "work" / f"{k}.words.json"; wav = d / "work" / f"{k}.wav"
        if not wav.exists(): run(["ffmpeg", "-y", "-v", "error", "-i", src["file"], "-map", "0:a:0", "-ac", 1, "-ar", SR, wav])
        if not wf.exists():
            t = time.time(); w16 = d / "work" / f"{k}.16k.wav"
            run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-ar", 16000, w16])
            save(wf, whisper(w16, d / "work" / f"{k}.whisper")); print(f"{k}: {src['dur']:.0f}s of video transcribed in {time.time()-t:.0f}s")
        ws = load(wf); md.append(f"\n## {k}: {Path(src['file']).name} ({src['dur']:.0f}s)\n"); line = []
        for i, w in enumerate(ws):
            line.append(w["w"]); gap = ws[i + 1]["s"] - w["e"] if i + 1 < len(ws) else 9
            if len(line) == 1: st = w["s"]
            if gap > .7 or (w["w"][-1] in ".?!" and len(line) > 3) or len(line) > 28:
                md.append(f"[{st:.1f}] {' '.join(line)}" + (f"  (pause {gap:.1f}s)" if .7 < gap < 9 else "")); line = []
    (d / "transcript.md").write_text("\n".join(md), encoding="utf-8"); print(d / "transcript.md")

def find(ws, text, near, after=0):
    q = [norm(x) for x in text.split() if norm(x)]; n = [norm(w["w"]) for w in ws]
    hits = [i for i in range(after, len(n) - len(q) + 1) if n[i:i + len(q)] == q]
    if not hits: sys.exit(f"these words are not in the transcript as written: \"{text}\"")
    if len(hits) > 1 and near is None and not after: sys.exit(f"\"{text}\" appears {len(hits)} times at {[ws[i]['s'] for i in hits]}; add \"near\"")
    i = min(hits, key=lambda i: abs(ws[i]["s"] - near)) if near is not None else hits[0]
    return i, i + len(q) - 1

def read_wav(p):
    with wave.open(str(p)) as w: return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768

def loud(x):
    n = SR // 100; m = len(x) // n
    db = 20 * np.log10(np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(1)) + 1e-6)
    lo, hi = np.percentile(db, 10), np.percentile(db, 95)
    return db, db > max(lo + .3 * (hi - lo), hi - 35)

def align(ws, sp):
    """the speech model marks words late; measure how late on words that follow a pause, then shift"""
    lag = []
    for i, w in enumerate(ws):
        k = int(w["s"] * 100)
        for on in range(max(8, k - 45), min(len(sp), k + 15)):
            if sp[on] and not sp[on - 8:on].any(): 
                if i == 0 or w["s"] - ws[i - 1]["s"] > .5: lag.append(w["s"] - on / 100)
                break
    d = float(np.clip(np.median(lag), 0, .35)) if len(lag) >= 2 else .15
    return [dict(w=w["w"], s=max(0, w["s"] - d), e=max(.05, w["e"] - d)) for w in ws]

def quietest(db, t0, t1):
    a, b = max(1, int(t0 * 100)), min(len(db) - 1, int(t1 * 100))
    if b <= a: return t0
    return (a + int(np.argmin([db[k - 1:k + 2].mean() for k in range(a, b)]))) / 100

def pieces(seg, ws, db, sp, st):
    """one plan segment -> tight (start, end) keeps, in source seconds"""
    i, _ = find(ws, seg["start"], seg.get("near")); _, j = find(ws, seg["end"], None, i)
    s0 = ws[i]["s"]; lo = ws[i - 1]["s"] + .08 if i else 0
    on = next((k for k in range(int((s0 + .1) * 100), int(max(lo, s0 - .4) * 100), -1) if k < len(sp) and sp[k] and not sp[max(0, k - 8):k].any()), None)
    a = max(0, on / 100 - .06) if on is not None else quietest(db, max(lo, s0 - .12), s0 + .08)
    s1 = ws[j]["s"] + .12; nx = ws[j + 1]["s"] if j + 1 < len(ws) else len(sp) / 100
    off = next((k for k in range(int(s1 * 100), int(nx * 100)) if not sp[k:k + 15].any()), None)
    b = min(off / 100 + .1, len(sp) / 100) if off is not None else quietest(db, max(s1, nx - .12), nx + .08)
    a, b = seg.get("from", a), seg.get("to", b)          # exact seconds win, for stumbles with no gap
    cuts = [(max(a, w["s"] - .02), min(b, ws[n + 1]["s"] - .02 if n < j else w["e"])) for n, w in enumerate(ws[:j + 1]) if n >= i and norm(w["w"]) in FILLER]
    q, keep = st["silence_keep"] / 2, None
    for k in range(int(a * 100), int(b * 100) + 1):
        quiet = k < len(sp) and not sp[k]
        if quiet and keep is None: keep = k
        if not quiet and keep is not None:
            if (k - keep) / 100 > st["silence_longer_than"] and not seg.get("keep_pauses"): cuts.append((keep / 100 + q, k / 100 - q))
            keep = None
    out, t = [], a
    for c, e in sorted(cuts):
        if c - t > .12: out.append((t, c))
        t = max(t, e)
    if b - t > .05: out.append((t, b))
    return out, ws[i:j + 1]

def cap_png(path, group, active, st, font, h):
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    if group:
        t = [g.upper() if st["uppercase"] else g for g in group]; sp = dr.textlength(" ", font=font)
        ln = [dr.textlength(x, font=font) for x in t]; tot = sum(ln) + sp * (len(t) - 1); f = font
        if tot > W - 140:
            f = font.font_variant(size=int(font.size * (W - 140) / tot)); sp = dr.textlength(" ", font=f)
            ln = [dr.textlength(x, font=f) for x in t]; tot = sum(ln) + sp * (len(t) - 1)
        x = (W - tot) / 2
        for n, (word, l) in enumerate(zip(t, ln)):
            dr.text((x, h / 2), word, font=f, anchor="lm", fill=st["highlight"] if n == active else st["color"], stroke_width=st["stroke"], stroke_fill="#000000")
            x += l + sp
    im.save(path)

def captions(words, total, st, d):
    font = ImageFont.truetype(str(SKILL / Path(st["font"]).expanduser()), st["size"]); h = int(st["size"] * 2.2)
    groups, g = [], []
    for n, w in enumerate(words):
        g.append(w); nx = words[n + 1] if n + 1 < len(words) else None
        if not nx or len(g) >= st["max_words"] or len(" ".join(x["w"] for x in g)) + len(nx["w"]) + 1 > st["max_chars"] or w["w"][-1] in ".?!," or nx["s"] - w["e"] > .5 or nx["seg"] != w["seg"]:
            groups.append(g); g = []
    ev = []
    for gi, g in enumerate(groups):
        end = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else total
        end = min(end, g[-1]["e"] + .4)
        for n, w in enumerate(g): ev.append((w["s"], g[n + 1]["s"] if n + 1 < len(g) else end, [re.sub(r"[.,]+$", "", x["w"]) for x in g], n))
    blank = d / "blank.png"; cap_png(blank, None, 0, st, font, h); lst, t = [], 0
    def put(p, until):
        nonlocal t
        u = round(until * FPS)
        if u > t: lst.append(f"file '{p.name}'\nduration {(u - t) / FPS:.6f}"); t = u
    for n, (s, e, g, act) in enumerate(ev):
        put(blank, s); p = d / f"c{n:04d}.png"; cap_png(p, g, act, st, font, h); put(p, e)
    put(blank, total + 1); lst.append(f"file '{blank.name}'")
    (d / "caps.txt").write_text("\n".join(lst)); return h

def cmd_render(a):
    d, s = sess(a.name); plan = load(d / "plan.json"); (d / "out").mkdir(exist_ok=True)
    base = {**load(SKILL / "style.json"), **(load(HOME / "style.json") if (HOME / "style.json").exists() else {})}; snd = {}
    for c in plan["clips"]:
        if a.ids and c["id"] not in a.ids: continue
        t0 = time.time(); st = {**base, **c.get("style", {})}; wd = d / "work" / f"r{c['id']}"; wd.mkdir(parents=True, exist_ok=True)
        vids, aud, caps, frames, zoomed, last = [], [], [], 0, False, 0
        for sn, seg in enumerate(c["segments"]):
            k = seg["src"]; src = s["sources"][k]; ws = load(d / "work" / f"{k}.words.json")
            if k not in snd: x = read_wav(d / "work" / f"{k}.wav"); snd[k] = (x, *loud(x))
            x, db, sp = snd[k]; ps, used = pieces(seg, align(ws, sp), db, sp, st)
            for p, q in ps:
                n = max(2, round((q - p) * FPS)); at = frames / FPS
                if vids and at - last >= st["min_hold_between_zooms"]: zoomed = not zoomed; last = at
                z = st["punch_zoom"] if zoomed else 1; zw, zh = round(W * z / 2) * 2, round(H * z / 2) * 2
                cx = seg.get("crop_x", .5)
                hdr = src["transfer"] in ("arib-std-b67", "smpte2084")
                sc = f"scale={zw}:{zh}:force_original_aspect_ratio=increase:flags=lanczos" + (":out_primaries=bt709:out_transfer=bt709:out_color_matrix=bt709:out_range=tv:intent=perceptual" if hdr else "")
                vf = f"{sc},crop={W}:{H}:(iw-{W})*{cx}:(ih-{H})*0.4,setsar=1,setpts=PTS-STARTPTS,fps={FPS},tpad=stop_mode=clone:stop=30,format=yuv420p"
                o = wd / f"v{len(vids):03d}.mp4"
                run(["ffmpeg", "-y", "-v", "error", "-ss", f"{p:.3f}", "-i", src["file"], "-map", "0:v:0", "-an", "-vf", vf, "-frames:v", n, "-c:v", "libx264", "-preset", "ultrafast" if a.draft else "veryfast", "-crf", 15, "-video_track_timescale", 15360, o])
                vids.append(o); m = n * SR // FPS; b = x[int(p * SR):int(p * SR) + m].copy(); b = np.pad(b, (0, m - len(b)))
                f = np.linspace(0, 1, SR // 125); b[:len(f)] *= f; b[-len(f):] *= f[::-1]; aud.append(b)
                for w in used:
                    if norm(w["w"]) in FILLER: continue
                    mid = w["s"] + .04
                    if p - .06 <= mid < q or (p <= w["e"] - .03 < q and not p - .06 <= mid):
                        if caps and caps[-1].get("id") == (sn, w["s"]): continue
                        caps.append(dict(w=w["w"], s=max(at, at + w["s"] - p), e=min(at + n / FPS, at + max(w["e"] - p, .1)), seg=sn, id=(sn, w["s"])))
                frames += n
        total = frames / FPS; (wd / "v.txt").write_text("\n".join(f"file '{v.name}'" for v in vids))
        y = (np.concatenate(aud) * 32767).clip(-32768, 32767).astype(np.int16)
        with wave.open(str(wd / "a.wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
        h = captions(caps, total, st, wd); slug = re.sub(r"[^a-z0-9]+", "-", c["title"].lower()).strip("-")[:50]
        out = d / "out" / f"{c['id']}-{slug}.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", 0, "-i", wd / "v.txt", "-f", "concat", "-safe", 0, "-i", wd / "caps.txt", "-i", wd / "a.wav",
             "-filter_complex", f"[1:v]fps={FPS},format=rgba[c];[0:v][c]overlay=0:{int(H * st['caption_y'] - h / 2)}:eof_action=pass,format=yuv420p[v];[2:a]highpass=f=70,loudnorm=I={st['loudness']}:TP=-1.5:LRA=11,aresample={SR}[a]",
             "-map", "[v]", "-map", "[a]", "-frames:v", frames, "-c:v", "libx264", "-preset", "ultrafast" if a.draft else "medium", "-crf", 19, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.4f}", "-movflags", "+faststart", out])
        save(wd / "timeline.json", dict(out=str(out), total=total, cuts=len(vids), words=[w["w"] for w in caps]))
        print(f"{c['id']}  {total:.1f}s, {len(vids)} pieces, made in {time.time()-t0:.0f}s  {out}")

def cmd_check(a):
    d, s = sess(a.name)
    for c in load(d / "plan.json")["clips"]:
        if a.ids and c["id"] not in a.ids: continue
        wd = d / "work" / f"r{c['id']}"
        if not (wd / "timeline.json").exists(): continue
        t = load(wd / "timeline.json"); p = probe(t["out"])
        run(["ffmpeg", "-y", "-v", "error", "-i", t["out"], "-vf", f"fps=12/{t['total']:.3f},scale=270:-2,tile=6x2", "-frames:v", 1, wd / "sheet.jpg"])
        run(["ffmpeg", "-y", "-v", "error", "-i", t["out"], "-ac", 1, "-ar", 16000, wd / "chk.wav"])
        got = [w["w"] for w in whisper(wd / "chk.wav", wd / "chk")]
        x, y = [norm(w) for w in t["words"]], [norm(w) for w in got]; sm = difflib.SequenceMatcher(None, x, y, autojunk=False)
        print(f"\n{c['id']}  {p['w']}x{p['h']} {p['dur']:.2f}s  words match {sm.ratio():.0%}  sheet: {wd / 'sheet.jpg'}")
        for op, i, j, m, n in sm.get_opcodes():
            if op != "equal": print(f"   planned \"{' '.join(t['words'][i:j])}\"  heard \"{' '.join(got[m:n])}\"")

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="c", required=True)
p = sub.add_parser("recent"); p.add_argument("--hours", type=float, default=24); p.add_argument("--dir", default="~/Downloads")
for n in ("new", "add"): p = sub.add_parser(n); p.add_argument("name"); p.add_argument("files", nargs="+")
p = sub.add_parser("transcribe"); p.add_argument("name")
for n in ("render", "check"): p = sub.add_parser(n); p.add_argument("name"); p.add_argument("ids", nargs="*"); p.add_argument("--draft", action="store_true")
a = ap.parse_args()
{"recent": cmd_recent, "new": cmd_new, "add": lambda a: cmd_new(a, True), "transcribe": cmd_transcribe, "render": cmd_render, "check": cmd_check}[a.c](a)
