# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["pillow", "numpy", "soundfile", "kokoro-onnx"]
# ///
"""Makes tiny videos in a temporary folder and checks them. Voice lines are test tones, so no voice files are needed."""
import json, re, shutil, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import common, video
from common import SECRET, Problem, load

HERE = Path(__file__).resolve().parent


def fails(f, *a):
    try:
        f(*a)
    except Problem:
        return True
    return False


def make(base, shape):
    name = "t" + shape.replace(":", "x")
    c = base / "config" / f"{name}.json"
    c.write_text(json.dumps({"name": name, "format": shape, "voice": {"engine": "none"}, "scenes": [
        {"id": "open", "type": "card", "title": "Test video", "subtitle": "Made by the self-check", "points": [{"title": "One", "text": "First"}, "Two"],
         "lines": ["This is the first line, it's a test: 100% [ok].", "And this is the second line."]},
        {"id": f"term{name}", "type": "terminal", "label": "Terminal", "lines": ["We run a real command."], "commands": [{"run": "echo hello; echo me@real-mail.org"}]},
        {"id": "clip", "type": "clip", "label": "Clip", "file": "recordings/clip.mp4", "marks": [0, 4], "cuts": [[2.5, 3.5]],
         "lines": ["A clip with a cut.", "And a zoom."], "zoom": [{"line": 1, "box": [.5, .5, .5, .5]}], "highlight": [{"line": 0, "box": [.1, .1, .3, .3]}]}]}))
    run = lambda *a: video.main([a[0], str(c), *a[1:]])
    run("voice")
    for i, r in enumerate(sorted({r["file"]: r["dur"] for s in common.timings(load(c)).values() for r in s}.items())):  # tones in place of silence
        w = base / "audio" / r[0]
        common.ffmpeg("-f", "lavfi", "-i", f"sine=f={300 + 40 * i}:d={r[1]},volume=2", "-ar", 24000, "-ac", 1, w.with_suffix(f".{name}.wav"))
        w.with_suffix(f".{name}.wav").replace(w)
    run("record"), run("render"), run("join"), run("qa")
    return c, run


def main():
    for bad in ("password=hunter22x", "jane@company.com", "ghp_" + "a" * 36, "postgres://u:pw12345@db/x"):
        assert SECRET.search(bad), bad
    for ok in ("jane@example.com", "a@hotel.test", "npm run build", "http://localhost:3000/a"):
        assert not SECRET.search(ok), ok
    for f in (HERE.parent / "SKILL.md", *(HERE.parent / "references").glob("*.md")):  # every script and page that is named exists
        for n in re.findall(r"(?:\$S/|scripts/)([\w]+\.(?:py|mjs|txt))|\((references/[\w]+\.md)\)|\b([a-z_]+\.md)\b", f.read_text("utf8")):
            n = next(filter(None, n))
            assert n in ("scenes.mjs", "brief.md") or any((d / n).exists() for d in (HERE, HERE.parent, HERE.parent / "references")), f"{f.name} names {n}"
    with tempfile.TemporaryDirectory(prefix="project-video-") as tmp:
        video.main(["init", tmp])
        base = Path(tmp, "presentation", "project-video")
        t = base / "config" / "project-demo-full.json"
        assert fails(load, t), "a template that is not filled in must be refused"
        t.write_text(t.read_text().replace("REPLACE", "Text"))
        load(t)
        common.ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=9", "-pix_fmt", "yuv420p", base / "recordings" / "clip.mp4")
        c, run = make(base, "16:9")
        with ThreadPoolExecutor(2) as p:
            list(p.map(lambda s: make(base, s), ("9:16", "1:1")))
        out = base / "scenes" / "t16x9"
        before = {f: f.stat().st_mtime_ns for f in out.glob("*.mkv")}
        (out / "open.mkv").unlink()
        run("render")
        same = [f.name for f, m in before.items() if f.stat().st_mtime_ns == m]
        assert len(same) == 2, f"finished scenes must be kept, kept: {same}"
        run("join"), run("export"), run("export")
        ex = base.parent / "exports"
        assert {f.name for f in ex.glob("*.mp4")} == {"t16x9.mp4", "t16x9-v2.mp4"}, "an export must never overwrite"
        broken = Path(tmp, "broken.mp4")
        common.ffmpeg("-i", ex / "t16x9.mp4", "-vf", "drawbox=c=black:t=fill:enable='between(t,3,6)'", "-af", "volume=0:enable='between(t,3,8)'", "-pix_fmt", "yuv420p", broken)
        assert fails(video.main, ["check", str(broken), tmp]), "a black, silent part must be found"
        if len(sys.argv) > 1:  # keep the pictures to look at
            shutil.copytree(base / "logs", sys.argv[1], dirs_exist_ok=True)
    print("selfcheck: ok")


if __name__ == "__main__":
    main()
