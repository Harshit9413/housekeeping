# Changing a video

Find out first how it was made. Is there a settings file in `presentation/project-video/config/`? Then change that
file and run the stages again; only the changed scenes are made again.

| Asked for | Change | Run |
|---|---|---|
| Other voice | `voice.name`, `voice.speed` | `all` (web scenes: also `record SCENE...` if the new voice is much slower) |
| Other words | `lines` | `all`, and `record SCENE` if the action no longer fits |
| Captions off or on | `captions` | `render`, `join`, `qa` |
| Better pictures | `zoom`, `highlight`, `crop`, `cuts`, `points` | `render`, `join`, `qa` |
| Other shape | copy the settings file, new `name` and `format` | `all` |
| Shorter | copy the settings file, new `name`, fewer scenes | `all` |

## Only a finished MP4, no settings file

Keep the original. Write to a new name.

**Cut the end off.** Look at pictures around the cut first, and cut between two scenes:

```bash
IN=old.mp4; OUT=new.mp4; END=120   # seconds to keep
ffmpeg -n -i "$IN" -t $END -vf "fade=t=out:st=$((END-1)):d=1" -af "afade=t=out:st=$((END-1)):d=1" \
  -c:v libx264 -crf 19 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart "$OUT"
uv run scripts/video.py check "$OUT" LOGFOLDER
```

**Add captions, keep the voice.** You need the words with times. Ask for the script, or use a speech-to-text tool that is
already installed and runs on this computer. Correct the words by hand, save an `.srt`, then
`ffmpeg -n -i old.mp4 -vf subtitles=words.srt -c:a copy new.mp4`.

**New voice.** Use the old video as `clip` scenes (`file`, `marks`, `cuts`, `"full": true`) and write lines for it.
Old captions and old sound: burned-in captions stay in the picture (crop them away), the old sound is dropped.
