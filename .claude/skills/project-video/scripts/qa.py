"""Stage "qa": plays the whole file and checks it. Also makes contact sheets that a person (or Claude) must look at."""
import array, json, math, re, subprocess
from pathlib import Path
from common import Problem, folder, probe
from build import loudness


def raw(args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *map(str, args)], capture_output=True)
    if r.returncode:
        raise Problem(r.stderr.decode()[-300:])
    return r.stdout


def small(path, t):
    return raw(["-ss", f"{t:.3f}", "-i", path, "-frames:v", 1, "-vf", "scale=32:18,format=gray", "-f", "rawvideo", "-"])


def level(pcm, a, b, rate=8000):
    x = pcm[int(a * rate):int(b * rate)]
    return 20 * math.log10(max(1, math.sqrt(sum(v * v for v in x) / max(1, len(x)))) / 32768)


def sheets(path, times, stem):
    """16 small pictures per sheet, each named scene-line."""
    out = []
    for c in range(0, len(times), 16):
        sel, args, f = times[c:c + 16], [], ""
        for i, (name, t) in enumerate(sel):
            args += ["-ss", f"{t:.2f}", "-i", path]
            f += (f"[{i}:v]trim=end_frame=1,setpts=0,scale=480:270:force_original_aspect_ratio=decrease,pad=480:296:(ow-iw)/2:24:gray,"
                  f"drawtext=text='{name}':x=6:y=4:fontsize=16:fontcolor=white[v{i}];")
        f += "".join(f"[v{i}]" for i in range(len(sel)))
        f += (f"xstack=inputs={len(sel)}:fill=black:layout=" + "|".join(f"{i % 4 * 480}_{i // 4 * 296}" for i in range(len(sel))) if len(sel) > 1 else "null") + "[o]"
        p = stem.with_name(f"{stem.name}-{c // 16}.png")
        raw(["-y", *args, "-filter_complex", f, "-map", "[o]", "-frames:v", 1, p])
        out.append(p)
    return out


def check(path, size=None, fps=None, index=None, scenes=None):
    """Returns (problems, notes, facts). index and scenes are known only for a video made by this skill."""
    path, bad, notes = Path(path), [], []
    info = probe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    if not v or not a:
        raise Problem(f"{path.name} has no {'picture' if not v else 'sound'}")
    dur = float(info["format"]["duration"])
    n, d = map(int, v["avg_frame_rate"].split("/"))
    rate = n / d if d else 0
    facts = {"seconds": round(dur, 2), "size": f"{v['width']}x{v['height']}", "fps": round(rate, 2), "video": v["codec_name"], "audio": a["codec_name"],
             "MB": round(int(info["format"]["size"]) / 1e6, 1)}
    if size and (v["width"], v["height"]) != tuple(size):
        bad.append(f"size is {facts['size']}, wanted {size[0]}x{size[1]}")
    if fps and abs(rate - fps) > .1:
        bad.append(f"{rate:.2f} frames per second, wanted {fps}")
    if (v["codec_name"], v.get("pix_fmt"), a["codec_name"]) != ("h264", "yuv420p", "aac"):
        bad.append(f"formats are {v['codec_name']}/{v.get('pix_fmt')}/{a['codec_name']}, wanted h264/yuv420p/aac")
    if v.get("sample_aspect_ratio", "1:1") not in ("1:1", "0:1"):
        bad.append("the picture is stretched")
    if abs(float(v.get("duration", dur)) - float(a.get("duration", dur))) > .3:
        bad.append("picture and sound have different lengths")
    # play every frame once
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "info", "-i", str(path), "-vf", "blackdetect=d=0.4:pic_th=0.99:pix_th=0.03,freezedetect=n=-60dB:d=9",
                        "-af", "silencedetect=n=-55dB:d=3", "-f", "null", "-"], capture_output=True, text=True)
    err = r.stderr
    if r.returncode or re.search(r"error|corrupt|invalid", err, re.I):
        bad.append("errors while playing: " + "; ".join(re.findall(r".*(?:error|corrupt|invalid).*", err, re.I)[:3]))
    bad += [f"black picture at {float(x):.1f}s" for x in re.findall(r"black_start:([\d.]+)", err)]
    notes += [f"picture stands still from {float(x):.1f}s" for x in re.findall(r"freeze_start: ([\d.]+)", err)]
    bad += [f"no sound from {float(x):.1f}s" for x in re.findall(r"silence_start: ([\d.-]+)", err)]
    m = loudness(path)
    lufs, peak = float(m["input_i"]), float(m["input_tp"])
    facts.update(loudness=lufs, peak=peak)
    if not -18 <= lufs <= -14:
        bad.append(f"loudness is {lufs} LUFS, wanted about -16")
    if peak > -0.5:
        bad.append(f"sound is clipping (peak {peak} dB)")
    if index:
        total = sum(x["len"] for x in index)
        if abs(total - dur) > .3:
            bad.append(f"length is {dur:.1f}s, the scenes together are {total:.1f}s")
        pcm = array.array("h", raw(["-i", scenes / "voice.wav", "-ac", 1, "-ar", 8000, "-f", "s16le", "-"]))
        mix = array.array("h", raw(["-i", path, "-vn", "-ac", 1, "-ar", 8000, "-f", "s16le", "-"]))
        levels = {}
        for x in index:
            t = x["start"] + x["len"] / 2
            diff = [abs(p - q) for p, q in zip(small(path, t), small(scenes / f'{x["id"]}.mkv', x["len"] / 2))]
            if not diff or sum(diff) / len(diff) > 12:
                bad.append(f'scene "{x["id"]}" is missing or in the wrong place')
            for i, (t, d) in enumerate(zip(x["lines"], x["durs"])):
                w = f'{x["id"]} line {i}'
                on, before = level(pcm, t, t + d), level(pcm, t - .2, t - .03)
                if on < -45:
                    bad.append(f"no voice under the caption of {w}")
                elif before > on - 12:
                    bad.append(f"voice and caption are not together at {w}")
                levels[w] = level(mix, t, t + d)
        mid = sorted(levels.values())[len(levels) // 2]
        notes += [f"{w} is {abs(l - mid):.0f} dB {'louder' if l > mid else 'quieter'} than the rest" for w, l in levels.items() if abs(l - mid) > 6]
    return bad, notes, facts


def report(bad, notes, facts, pics):
    print("qa:", json.dumps(facts))
    for x in notes:
        print("  note:", x)
    for x in bad:
        print("  PROBLEM:", x)
    print("  look at:", *pics)
    if bad:
        raise Problem(f"{len(bad)} problem(s) found: the video is not finished")
    print("qa: automatic checks passed. Now look at the pictures: right facts, readable text, no private data.")


def run(cfg, path=None):
    out = cfg["root"] / "scenes" / cfg["name"]
    path = Path(path) if path else out / "final.mp4"
    if not path.exists():
        raise Problem("no joined video yet: run the join stage")
    index = json.loads((out / "index.json").read_text())
    res = check(path, (cfg["W"], cfg["H"]), cfg["fps"], index, out)
    # two pictures per line: the middle and near the end, when the action is done
    times = [(f'{x["id"]}-{i}{p}', t + d * q) for x in index for i, (t, d) in enumerate(zip(x["lines"], x["durs"])) for p, q in (("a", .5), ("b", .95))]
    logs = folder(cfg, "logs")
    for old in logs.glob(f"qa-{cfg['name']}-*.png"):
        old.unlink()
    report(*res, sheets(path, times, logs / f"qa-{cfg['name']}"))


def run_file(path, outdir):
    """Check any finished video, also one that this skill did not make."""
    res = check(path)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    n = res[2]["seconds"]
    report(*res, sheets(path, [(f"{t:.0f}s", t) for t in (n * (i + .5) / 32 for i in range(32))], outdir / f"qa-{Path(path).stem}"))
