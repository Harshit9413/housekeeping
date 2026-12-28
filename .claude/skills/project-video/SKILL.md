---
name: project-video
description: Make, change, shorten or check a video of any software project, with real screen recordings, spoken voice, captions and soft music. Use for a project demo, 3-minute overview, technical walkthrough, single-feature, portfolio, client or investor video, a short LinkedIn or social clip, and for "improve the existing demo video", "change the voice", "add captions", "cut it shorter". Works for web, mobile, desktop, API, AI, command-line and automation projects.
---

# Project video

Real product, real screens, local voice. Result: `presentation/exports/NAME.mp4` (1920x1080, 30 fps, H.264, AAC) with `.srt` and `.vtt`.

`S` is the `scripts` folder of this skill; `C` is the settings file, `presentation/project-video/config/NAME.json`.

## Steps

Look at the project before you ask anything. Ask only what the project cannot tell you; otherwise choose, and say what you chose.

1. **Look.** `python3 $S/detect.py PROJECT`, then the README, the demo notes and the videos already there. Changing a video? Read [editing.md](references/editing.md) and stop here.
2. **Set up.** `uv run $S/video.py init PROJECT`. It never overwrites files.
3. **Plan.** Fill `planning/brief.md`: features you saw working, storyboard, what cannot be shown. See [direction.md](references/direction.md).
4. **Script.** Fill `C`: scenes, spoken lines, cards. Web scenes: also `scripts/scenes.mjs`. See [recording.md](references/recording.md).
5. **Voice.** `uv run $S/video.py voice $C`
6. **Record.** `uv run $S/video.py record $C [SCENE...]`, on a test system with fake data.
7. **Render and join.** `uv run $S/video.py render $C [SCENE...]`, then `join` (captions, loudness, music).
8. **Check.** `uv run $S/video.py qa $C` plays the whole file. Then **open every picture it names** (`logs/qa-NAME-*.png`): right facts, readable text, right order, nothing private.
9. **Deliver.** `uv run $S/video.py export $C`. An older export is kept: the new one gets `-v2`.

`status` shows what is done. `all` runs voice to qa. After a failure, fix the cause and run the same stage again: finished work is kept, and only changed scenes are made again. Missing a tool? See [dependencies.md](references/dependencies.md).

## Scene types

| Type | Use |
|---|---|
| `card` | title, points and picture |
| `web` | real browser, steps in `scenes.mjs` |
| `terminal` | real commands and their real output |
| `clip` | any other recording: phone, desktop (`screen.py`), an older video |

`format`: `16:9`, or `9:16` and `1:1` when asked. Nothing is stretched.

## Safety

- Never show something the project cannot do, and never draw a fake screen. Report what could not be shown.
- Fake data only. No password, key, token, private e-mail or personal data in a picture, a script or a log. The scripts stop on or hide the usual forms, but they do not see everything: look at the pictures yourself.
- Never production, and never change its data. Never the copy the user is working in.
- Stop only programs you started.
- No paid AI or voice without a clear yes.
- Never overwrite a finished video without permission (`--replace` only after a yes). Keep recordings and full versions.
- Only music, pictures and fonts you may use.

## Report

Say: where the file is, its length, what it shows, what you checked yourself, and what could not be shown. Say "done" only after step 8 passed on the exported file.

After a change to the scripts: `uv run $S/selfcheck.py` (about two minutes).
