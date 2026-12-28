# What must be installed

| Needed for | Tool | If it is missing |
|---|---|---|
| everything | `ffmpeg` and `ffprobe` 6 or newer, with libass | system package manager |
| everything | Python 3.10–3.13 | `uv` can bring it |
| Python packages | [`uv`](https://docs.astral.sh/uv/) reads them from the top of `video.py` | or `pip install -r scripts/requirements.txt` in a virtual environment |
| voice | Kokoro files `kokoro-v1.0.onnx`, `voices-v1.0.bin` (about 340 MB) in `~/.cache/kokoro-onnx` or `KOKORO_DIR` | the voice stage prints both addresses; or Piper: `"engine": "piper"`, `"name": "path/voice.onnx"` |
| `web` | Node 20 or newer, Playwright with Chromium, in the project | `npm i -D playwright && npx playwright install chromium` |
| desktop programs | `Xvfb` (Linux) | system package manager |
| mobile apps | `adb` and an emulator, or Xcode | use what the project already uses |

`python3 scripts/detect.py PROJECT` shows what is there. Ask before you install anything on the user's computer.

- The voice runs on this computer: free, and nothing is sent out. Paid voices or AI only if the user says yes.
- `"engine": "none"` makes silent lines, for a quick look at the timing. The quality check refuses such a video.
- The music is made by `music.py`, so nobody else owns it. For your own file: `"music": {"file": "audio/song.mp3"}`, only with a licence.
- Set `style.font` to an installed font that has the letters of your language. Other languages need `voice.lang` and a voice for it.
