"""Stages "render" (one file per scene) and "join" (whole video, loudness, music, subtitle files)."""
import json, re, subprocess
from concurrent.futures import ThreadPoolExecutor
import draw, music
from common import Problem, chunks, digest, ffmpeg, folder, probe, recording, timeline, timings

VERSION = 1  # raise when the look changes, so scenes are made again
WIDTH = {"16:9": 74, "9:16": 34, "1:1": 44}  # caption letters per row


def plan(cfg, s, rows):
    """Everything about a scene that depends on time; used by render, subtitles and qa."""
    durs = [r["dur"] for r in rows]
    if s["type"] == "card":
        return (None, *timeline(durs))
    f, marks, length = recording(cfg, s)
    return (f, *timeline(durs, marks, length, s.get("cuts", [])))


def ass_time(t):
    c = round(t * 100)
    return f"{c // 360000}:{c // 6000 % 60:02d}:{c // 100 % 60:02d}.{c % 100:02d}"


def ass_color(h):
    return f"&H00{h[5:7]}{h[3:5]}{h[1:3]}"


def captions(cfg, starts, rows):
    return [c for t, r in zip(starts, rows) for c in chunks(r["text"], t, r["dur"], WIDTH[cfg["format"]])]


def ass(cfg, caps, path):
    size, margin = {"16:9": (38, 18), "9:16": (54, 250), "1:1": (42, 40)}[cfg["format"]]
    clean = lambda t: t.replace("\\", "/").replace("{", "(").replace("}", ")")
    path.write_text(
        f"[Script Info]\nPlayResX: {cfg['W']}\nPlayResY: {cfg['H']}\nWrapStyle: 0\n[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV\n"
        f"Style: C,{cfg['style']['font']},{size},&H00FFFFFF,{ass_color(cfg['style']['dark'])},&H00000000,1,1,3,0,2,{int(cfg['W'] * .06)},{int(cfg['W'] * .06)},{margin}\n"
        "[Events]\nFormat: Layer,Start,End,Style,Text\n"
        + "".join(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},C,{clean(t)}\n" for a, b, t in caps), "utf8")


def zoom(items, starts, durs, fps, w, h):
    """Smooth zoom to a part of the picture while its line is spoken."""
    z, fx, fy = "1", "0", "0"
    for it in items:
        i, (bx, by, bw, bh) = it.get("line", 0), it["box"]
        Z = min(2.5, 1 / max(bw, bh))
        if Z <= 1.01:
            continue
        a, b = starts[i], starts[i] + durs[i] + .3
        k = f"clip((it-{a:.2f})/0.7,0,1)*clip(({b:.2f}-it)/0.6,0,1)"
        pos = lambda c: min(1, max(0, (c - .5 / Z) / (1 - 1 / Z)))
        z += f"+{Z - 1:.3f}*({k})*({k})*(3-2*({k}))"
        fx = f"if(between(it,{a:.2f},{b:.2f}),{pos(bx + bw / 2):.4f},{fx})"
        fy = f"if(between(it,{a:.2f},{b:.2f}),{pos(by + bh / 2):.4f},{fy})"
    if z == "1":
        return ""
    # twice the size first: zoompan moves in whole pixels and would shake
    return f",scale={w * 2}:{h * 2},zoompan=z='{z}':x='(iw-iw/zoom)*({fx})':y='(ih-ih/zoom)*({fy})':d=1:s={w}x{h}:fps={fps}"


def scene(cfg, s, rows, out):
    fps, W, H = cfg["fps"], cfg["W"], cfg["H"]
    src, starts, L, holds = plan(cfg, s, rows)
    durs = [r["dur"] for r in rows]
    target, keyfile = out / f'{s["id"]}.mkv', out / f'{s["id"]}.key'
    image = cfg["root"] / s["image"] if s.get("image") else None
    stamp = lambda f: f and (f.stat().st_size, f.stat().st_mtime_ns)
    key = digest(VERSION, s, rows, cfg["style"], cfg["format"], fps, cfg.get("captions", True), stamp(src), stamp(image), starts, L)
    if target.exists() and keyfile.exists() and keyfile.read_text() == key:
        return f'{s["id"]}: already done'
    args, titles = [], folder(cfg, f"titles/{cfg['name']}")
    if s["type"] == "card":
        layers = draw.card(cfg, s, titles)
        for p, *_ in layers:
            args += ["-loop", 1, "-framerate", fps, "-t", f"{L:.3f}", "-i", p]
        v = "[0:v]null[x0]"
        for k, (_, line, order) in enumerate(layers[1:], 1):
            a = max(.15, starts[line] - .1) + .35 * order
            v += (f";[{k}:v]format=rgba,fade=in:st={a:.2f}:d=0.6:alpha=1[l{k}]"
                  f";[x{k - 1}][l{k}]overlay=y='26*pow(1-clip((t-{a:.2f})/0.7,0,1),3)'[x{k}]")
        n, last = len(layers), f"x{len(layers) - 1}"
    else:
        vid = next(x for x in probe(src)["streams"] if x["codec_type"] == "video")
        cx, cy, cw, ch = s.get("crop", [0, 0, 1, 1])
        w0, h0 = vid["width"] * cw, vid["height"] * ch
        bx, by, bw, bh = (0, 0, W, H) if s.get("full") else cfg["box"]
        narrow = w0 < h0 and W > H and not s.get("full")
        r = min(bw / w0, bh / h0)  # one scale for both sides: never stretched
        w, h = int(w0 * r) // 2 * 2, int(h0 * r) // 2 * 2
        x, y = (int(W * .92) - w if narrow else bx + (bw - w) // 2), by + (bh - h) // 2
        cuts = s.get("cuts", [])
        shift = "".join(f"-min(max(T-{a:.3f},0),{b - a:.3f})" for a, b in cuts) + "".join(f"+{d:.3f}*gte(T,{e:.3f})" for e, d in holds)
        keep = "*".join(f"not(between(t,{a:.3f},{b:.3f}))" for a, b in cuts)
        v = "[0:v]" + (f"select='{keep}'," if keep else "") + f"setpts='(T{shift})/TB',fps={fps},tpad=stop_mode=clone:stop_duration={L:.2f}"
        if "crop" in s:
            v += f",crop=iw*{cw}:ih*{ch}:iw*{cx}:ih*{cy}"
        for q in s.get("highlight", []):
            i, (qx, qy, qw, qh) = q.get("line", 0), q["box"]
            v += (f",drawbox=x=iw*{qx}:y=ih*{qy}:w=iw*{qw}:h=ih*{qh}:color={cfg['style']['accent'].replace('#', '0x')}:t=6"
                  f":enable='between(t,{starts[i]:.2f},{starts[i] + durs[i]:.2f})'")
        v += zoom(s.get("zoom", []), starts, durs, fps, w, h) or f",scale={w}:{h}:flags=lanczos"
        args = ["-i", src, "-loop", 1, "-framerate", fps, "-t", f"{L:.3f}", "-i", draw.frame(cfg, s, titles, narrow)]
        v += f",setsar=1[c];[1:v][c]overlay={x}:{y}[x]"
        n, last = 2, "x"
    if cfg.get("captions", True):
        a = out / f'{s["id"]}.ass'
        ass(cfg, captions(cfg, starts, rows), a)
        esc = re.sub(r"([\\':,\[\];])", r"\\\1", str(a))
        v += f";[{last}]ass={re.sub(r'([\\\\])', r'\\\\\1', esc)}[z]"
        last = "z"
    fc = cfg["style"]["dark"].replace("#", "0x")
    v += f";[{last}]fade=t=in:d=0.3:color={fc},fade=t=out:st={L - .3:.2f}:d=0.3:color={fc},format=yuv420p[v]"
    for r in rows:
        args += ["-i", cfg["root"] / "audio" / r["file"]]
    v += "".join(f";[{n + i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(t * 1000)}:all=1[a{i}]" for i, t in enumerate(starts))
    v += ";" + "".join(f"[a{i}]" for i in range(len(rows))) + f"amix={len(rows)}:normalize=0,apad[a]"
    part = out / f'{s["id"]}.part.mkv'
    ffmpeg(*args, "-filter_complex", v, "-map", "[v]", "-map", "[a]", "-t", f"{L:.3f}", "-r", fps, "-c:v", "libx264", "-preset", "medium",
           "-crf", 19, "-threads", 4, "-c:a", "pcm_s16le", part)
    part.replace(target)
    keyfile.write_text(key)
    return f'{s["id"]}: {L:.1f}s'


def render(cfg, only=()):
    rows, out, bad = timings(cfg), folder(cfg, f"scenes/{cfg['name']}"), []

    def one(s):
        try:
            print("render:", scene(cfg, s, rows[s["id"]], out), flush=True)
        except Problem as e:
            bad.append(f'{s["id"]}: {e}')
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, [s for s in cfg["scenes"] if not only or s["id"] in only]))
    if bad:
        raise Problem("these scenes failed, the others are kept:\n  " + "\n  ".join(bad))


def loudness(path, pre=""):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", pre + "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    try:
        return json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    except ValueError:
        raise Problem(f"could not measure the sound of {path.name}")


def srt_time(t, dot=","):
    m = round(t * 1000)
    return f"{m // 3600000:02d}:{m // 60000 % 60:02d}:{m // 1000 % 60:02d}{dot}{m % 1000:03d}"


def join(cfg):
    rows, out, subs = timings(cfg), folder(cfg, f"scenes/{cfg['name']}"), folder(cfg, "subtitles")
    at, caps, index = 0.0, [], []
    for s in cfg["scenes"]:
        f = out / f'{s["id"]}.mkv'
        if not f.exists():
            raise Problem(f'scene "{s["id"]}" is not rendered yet')
        length = float(probe(f)["format"]["duration"])
        _, starts, _, _ = plan(cfg, s, rows[s["id"]])
        caps += [(a + at, b + at, t) for a, b, t in captions(cfg, starts, rows[s["id"]])]
        index.append({"id": s["id"], "start": round(at, 3), "len": round(length, 3), "lines": [round(at + t, 3) for t in starts], "durs": [r["dur"] for r in rows[s["id"]]]})
        at += length
    (out / "list.txt").write_text("".join(f"file '{s['id']}.mkv'\n" for s in cfg["scenes"]))
    (out / "index.json").write_text(json.dumps(index, indent=1))
    name = cfg["name"]
    (subs / f"{name}.srt").write_text("".join(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(caps, 1)), "utf8")
    (subs / f"{name}.vtt").write_text("WEBVTT\n\n" + "".join(f"{srt_time(a, '.')} --> {srt_time(b, '.')}\n{t}\n\n" for a, b, t in caps), "utf8")
    voice = out / "voice.wav"
    ffmpeg("-f", "concat", "-i", out / "list.txt", "-vn", "-c:a", "pcm_s16le", voice)
    m = loudness(voice)
    quiet = float(m["input_i"]) < -60 if m["input_i"] != "-inf" else True
    norm = "anull" if quiet else (f"loudnorm=I=-16:TP=-2:LRA=11:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
                                  f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}")
    args, g = ["-f", "concat", "-i", out / "list.txt"], f"[0:a]{norm},aresample=48000"
    mu = cfg["music"]
    if mu["on"]:
        if mu["file"]:
            f = cfg["root"] / mu["file"]
            if not f.exists():
                raise Problem(f"music file not found: {mu['file']}")
            args += ["-stream_loop", -1, "-i", f]
        else:
            f = folder(cfg, "audio") / f"music-{int(at // 60 + 1)}min.wav"
            if not f.exists():
                music.make(f, int(at // 60 + 1) * 60)
            args += ["-i", f]
        gain = mu["loudness"] - float(loudness(f)["input_i"])
        g += (f",asplit[v][k];[1:a]volume={gain:.1f}dB,aresample=48000,aformat=channel_layouts=stereo,atrim=0:{at:.3f},afade=t=in:d=2.5,afade=t=out:st={max(0, at - 3.5):.2f}:d=3.5[m]"
              ";[m][k]sidechaincompress=threshold=0.03:ratio=2.5:attack=150:release=900[d];[v][d]amix=2:duration=first:normalize=0")
    g += ",alimiter=limit=0.79:level=false[a]"
    part = out / "final.part.mp4"
    ffmpeg(*args, "-filter_complex", g, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{at:.3f}", "-movflags", "+faststart", part)
    part.replace(out / "final.mp4")
    print(f"join: {at:.1f}s, {len(index)} scenes, {len(caps)} captions")
