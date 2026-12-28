"""Record a desktop program for a "clip" scene, in its own hidden screen (Linux + Xvfb), so the user's desktop is never filmed.

  uv run screen.py CONFIG SCENE --run "my-app --test-data" [--drive "python3 steps.py"] [--size 1600x900] [--warmup 3]

--drive is a program that uses the app (xdotool, pyautogui...). It gets DISPLAY, and it prints "line 1", "line 2"...
when the action for that spoken line starts. Without it the lines simply follow each other.
"""
import argparse, json, os, shlex, signal, subprocess, sys, threading, time
from common import GAP, LEAD, Problem, folder, load, timings
from terminal import keep_old


def stop(p):
    if p and p.poll() is None:
        os.killpg(p.pid, signal.SIGTERM)  # only programs started here
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("config"), a.add_argument("scene")
    a.add_argument("--run", required=True)
    a.add_argument("--drive")
    a.add_argument("--size", default="1600x900")
    a.add_argument("--warmup", type=float, default=3)
    a = a.parse_args()
    cfg = load(a.config)
    if a.scene not in [s["id"] for s in cfg["scenes"]]:
        raise Problem(f"no scene {a.scene}")
    durs = [r["dur"] for r in timings(cfg)[a.scene]]
    r, w = os.pipe()
    x = app = drive = None
    try:
        x = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", a.size + "x24", "-nolisten", "tcp"], pass_fds=[w], stderr=subprocess.DEVNULL, start_new_session=True)
        os.close(w)
        n = os.read(r, 16).decode().strip()
        if not n:
            raise Problem("Xvfb did not start")
        env = {**os.environ, "DISPLAY": ":" + n}
        env.pop("WAYLAND_DISPLAY", None)
        app = subprocess.Popen(shlex.split(a.run), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        time.sleep(a.warmup)
        if app.poll() is not None:
            raise Problem(f"the program stopped at once (code {app.returncode})")
        if (cfg["root"] / "recordings" / f"{a.scene}.mp4").exists():
            keep_old(cfg, a.scene)
        out = folder(cfg, "recordings") / f"{a.scene}.mp4"
        rec = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-framerate", str(cfg["fps"]), "-video_size", a.size, "-i", ":" + n,
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
        t0, marks = time.time(), [LEAD]
        for d in durs[:-1]:
            marks.append(marks[-1] + d + GAP)
        need = marks[-1] + durs[-1] + .5
        if a.drive:
            marks = [LEAD]
            drive = subprocess.Popen(shlex.split(a.drive), env=env, stdout=subprocess.PIPE, text=True, start_new_session=True)

            def read():
                for row in drive.stdout:
                    if row.strip() == f"line {len(marks)}":
                        marks.append(round(time.time() - t0, 2))
            th = threading.Thread(target=read, daemon=True)
            th.start()
            if drive.wait(600):
                raise Problem("the --drive program failed")
            th.join(5)
            if len(marks) != len(durs):
                raise Problem(f'--drive must print "line 1" to "line {len(durs) - 1}"; got {len(marks) - 1}')
        time.sleep(max(0, t0 + need - time.time()))
        rec.communicate(b"q", timeout=30)
        out.with_suffix(".json").write_text(json.dumps({"marks": marks}))
        print(f"record: {a.scene} {time.time() - t0:.1f}s (screen)")
    finally:
        for p in (drive, app, x):
            stop(p)


if __name__ == "__main__":
    try:
        main()
    except Problem as e:
        sys.exit(f"ERROR: {e}")
