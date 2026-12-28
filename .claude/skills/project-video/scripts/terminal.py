"""Record "terminal" scenes: really runs each command and draws its real output as video.

For command line tools, API calls (curl) and AI scripts. Long waits are shortened, output is never changed,
except that secrets, private e-mail addresses and the home folder are hidden.
ponytail: plain text, colours and progress bars only; for full-screen programs (vim, htop) use screen.py.
"""
import json, os, pty, re, select, shutil, signal, subprocess, time
from pathlib import Path
from PIL import Image, ImageDraw
from common import SECRET, Problem, folder, timings, GAP
from draw import font

COLORS = ["#4d5c5a", "#ff7b72", "#7ee787", "#f2cc60", "#79c0ff", "#d2a8ff", "#76e3ea", "#e6edf3"]
ANSI = re.compile(r"\x1b\[([0-9;?]*)([@-~])|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")
MAX_WAIT, TYPE = 1.2, 0.035


def run_real(cmd, cwd, limit):
    """Yields (seconds, text) of the real program, then its exit code."""
    pid_env = {**os.environ, "TERM": "xterm-256color", "COLUMNS": "100", "LINES": "40"}
    master, slave = pty.openpty()
    p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=pid_env, stdin=subprocess.DEVNULL, stdout=slave, stderr=slave, start_new_session=True)
    os.close(slave)
    t0, out = time.time(), []
    try:
        while True:
            if time.time() - t0 > limit:
                raise Problem(f"command took more than {limit}s: {cmd}")
            if select.select([master], [], [], .1)[0]:
                try:
                    data = os.read(master, 65536)
                except OSError:
                    break
                if not data:
                    break
                out.append((time.time() - t0, data))
            elif p.poll() is not None:
                break
        p.wait(timeout=10)
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)  # only the program started here
        os.close(master)
    return out, p.returncode


def hide(text):
    return SECRET.sub("[hidden]", text.replace(str(Path.home()), "~"))


class Screen:
    def __init__(self, cols):
        self.cols, self.rows, self.x, self.color = cols, [[]], 0, None

    def put(self, text):
        i = 0
        while i < len(text):
            m = ANSI.match(text, i)
            if m:
                i = m.end()
                if m[2] == "m":
                    for c in (m[1] or "0").split(";"):
                        c = int(c or 0) if c.isdigit() or not c else 0
                        if c in (0, 39):
                            self.color = None
                        elif 30 <= c <= 37 or 90 <= c <= 97:
                            self.color = COLORS[c % 10]
                elif m[2] == "K":
                    del self.rows[-1][self.x:]
                continue
            c, i = text[i], i + 1
            if c == "\n":
                self.rows.append([])
                self.x = 0
            elif c == "\r":
                self.x = 0
            elif c == "\b":
                self.x = max(0, self.x - 1)
            elif c >= " " or c == "\t":
                for ch in ("    " if c == "\t" else c):
                    if self.x >= self.cols:
                        self.rows.append([])
                        self.x = 0
                    row = self.rows[-1]
                    row += [(" ", None)] * (self.x - len(row))
                    row[self.x:self.x + 1] = [(ch, self.color)]
                    self.x += 1

    def snap(self, n):
        return [list(r) for r in self.rows[-n:]]


def record(cfg, s):
    _, _, w, h = cfg["box"]
    cols = s.get("cols", 88 if w > 1200 else 52)
    size = next(z for z in range(60, 8, -1) if font("DejaVu Sans Mono", z).getlength("M") * cols <= w - 80)
    f, lh = font("DejaVu Sans Mono", size), int(size * 1.4)
    cw, rows = f.getlength("M"), (h - 110) // lh
    durs = [r["dur"] for r in timings(cfg)[s["id"]]]
    scr, t, states, marks, saved = Screen(cols), .4, [], [], 0.0
    prompt = s.get("prompt", "$ ")
    cwd = (cfg["root"] / s.get("cwd", "../..")).resolve()
    show = lambda: states.append((t, scr.snap(rows)))
    show()
    for i, d in enumerate(durs):
        marks.append(round(t, 3))
        begin = t
        for c in (c for c in s["commands"] if c.get("line", 0) == i):
            scr.color = COLORS[2]
            scr.put(prompt)
            scr.color = None
            for ch in hide(c.get("show", c["run"])):
                scr.put(ch)
                t += TYPE
                show()
            t += .35
            scr.put("\n")
            events, code = run_real(c["run"], cwd, c.get("timeout", 120))
            if code != c.get("exit", 0):
                tail = hide(b"".join(x for _, x in events).decode("utf8", "replace"))[-600:]
                raise Problem(f'scene "{s["id"]}": command ended with code {code}: {hide(c["run"])}\n{tail}')
            # join bytes first, so a secret or a letter that arrives in two parts is still seen whole
            last, line = 0.0, b""
            for k, (at, data) in enumerate(events):
                wait = at - last
                t += min(wait, MAX_WAIT)
                saved += max(0, wait - MAX_WAIT)
                last, line = at, line + data
                cut = len(line) if k == len(events) - 1 else max(line.rfind(b"\n"), line.rfind(b"\r")) + 1
                scr.put(hide(line[:cut].decode("utf8", "replace").replace("\r\n", "\n")))
                line = line[cut:]
                show()
            if scr.rows[-1]:
                scr.put("\n")
            t += .3
            show()
        t = max(t, begin + d + GAP)
    length = t + .5
    if (cfg["root"] / "recordings" / f'{s["id"]}.mp4').exists():
        keep_old(cfg, s["id"])
    out = folder(cfg, "recordings") / f'{s["id"]}.mp4'
    fps, st = cfg["fps"], cfg["style"]
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    j, raw = -1, b""
    for k in range(int(length * fps)):
        new = j
        while new + 1 < len(states) and states[new + 1][0] <= k / fps:
            new += 1
        if new != j or not raw:
            j = max(new, 0)
            img = Image.new("RGB", (w, h), "#0d1117")
            d = ImageDraw.Draw(img)
            d.rectangle((0, 0, w, 52), fill="#1c2430")
            for n, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
                d.ellipse((24 + n * 30, 18, 40 + n * 30, 34), fill=c)
            for y, row in enumerate(states[j][1]):
                for x, (ch, c) in enumerate(row):
                    if ch != " ":
                        d.text((40 + x * cw, 74 + y * lh), ch, font=f, fill=c or "#e6edf3")
            raw = img.tobytes()
        ff.stdin.write(raw)
    ff.stdin.close()
    if ff.wait():
        raise Problem("ffmpeg could not write the terminal recording")
    out.with_suffix(".json").write_text(json.dumps({"marks": marks, "len": length, "waits_removed": round(saved, 1)}))
    print(f'record: {s["id"]} {length:.1f}s (terminal, {saved:.1f}s of waiting removed)')


def keep_old(cfg, sid):
    """Source recordings are never deleted: the old one moves to recordings/old/."""
    rec, old = folder(cfg, "recordings"), folder(cfg, "recordings/old")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for e in (".mp4", ".json"):
        if (rec / (sid + e)).exists():
            shutil.move(rec / (sid + e), old / f"{sid}-{stamp}{e}")
