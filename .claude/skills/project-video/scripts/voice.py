"""Stage "voice": one WAV per spoken line. A line is made again only when its words or voice change."""
import json, os, wave
from pathlib import Path
from common import Problem, digest, folder

KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


def kokoro_dir():
    for d in (os.environ.get("KOKORO_DIR"), "~/.cache/kokoro-onnx", "~/.cache/pipecat/kokoro-onnx"):
        if d and (p := Path(d).expanduser()).joinpath("kokoro-v1.0.onnx").exists() and p.joinpath("voices-v1.0.bin").exists():
            return p


def speaker(v):
    """Returns speak(text, file). Only local voices: nothing is sent out and nothing costs money."""
    if v["engine"] == "kokoro":
        d = kokoro_dir()
        if not d:
            raise Problem("Kokoro voice files not found. Download both (about 340 MB) into ~/.cache/kokoro-onnx, "
                          f"or set KOKORO_DIR:\n  {KOKORO}kokoro-v1.0.onnx\n  {KOKORO}voices-v1.0.bin")
        try:
            import soundfile
            from kokoro_onnx import Kokoro
        except ImportError as e:
            raise Problem(f"{e}. Start this script with `uv run`, or install requirements.txt")
        k = Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin"))
        if v["name"] not in k.get_voices():
            raise Problem(f'voice "{v["name"]}" not found. Voices: {", ".join(k.get_voices())}')

        def speak(text, f):
            a, rate = k.create(text, voice=v["name"], speed=v["speed"], lang=v["lang"])
            soundfile.write(f, a, rate, subtype="PCM_16")
    elif v["engine"] == "piper":  # "name" is the path of a .onnx voice
        try:
            from piper import PiperVoice
            from piper.config import SynthesisConfig
        except ImportError:
            raise Problem("Piper is not installed. Start with `uv run --with piper-tts ...`")
        p, c = PiperVoice.load(str(Path(v["name"]).expanduser())), SynthesisConfig(length_scale=1 / v["speed"])

        def speak(text, f):
            with wave.open(str(f), "wb") as w:
                p.synthesize_wav(text, w, syn_config=c)
    elif v["engine"] == "none":  # silent draft, to test timing only; the qa stage refuses it

        def speak(text, f):
            with wave.open(str(f), "wb") as w:
                w.setparams((1, 2, 24000, 0, "NONE", ""))
                w.writeframes(b"\0\0" * int(24000 * max(1, len(text) / 15)))
    else:
        raise Problem('voice engine must be "kokoro", "piper" or "none"')
    return speak


def spoken(text, say):
    for a, b in say.items():
        text = text.replace(a, b)
    return text


def run(cfg):
    v, out, made, speak, table = cfg["voice"], folder(cfg, "audio"), 0, None, {}
    for s in cfg["scenes"]:
        rows = table[s["id"]] = []
        for text in s["lines"]:
            words = spoken(text, v["say"])
            f = out / f'{digest(words, v["engine"], v["name"], v["speed"], v["lang"])}.wav'
            if not f.exists():
                speak = speak or speaker(v)
                tmp = f.with_name("part.wav")
                speak(words, tmp)
                tmp.rename(f)
                made += 1
            with wave.open(str(f)) as w:
                rows.append({"text": text, "file": f.name, "dur": round(w.getnframes() / w.getframerate(), 3)})
    (out / f"timings-{cfg['name']}.json").write_text(json.dumps(table, indent=1, ensure_ascii=False))
    n = sum(map(len, table.values()))
    print(f"voice: {n} lines, {made} new, {sum(r['dur'] for x in table.values() for r in x):.0f}s of speech")
