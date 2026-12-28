# Directing: what to show, and how

## Kinds of video

| Asked for | Length | Contents |
|---|---|---|
| Full demo (default) | 4–8 min | all main features, one workflow from start to end |
| Overview | 2–3 min | problem, 3–4 best features, outcome |
| One feature | 45–90 s | why, the whole flow once, result |
| Technical walkthrough | 4–8 min | parts and data flow on cards, then real API, terminal or code |
| Portfolio | 1–2 min | result first, your part, the hard bit |
| Client or investor | 2–3 min | problem and outcome first, no code words; numbers only from the project |
| Social (LinkedIn and similar) | 30–60 s | result in the first 3 seconds; 9:16 or 1:1 only when asked; captions always on |

One settings file per video. Different videos can share recordings: a second settings file with a `clip` scene and
`"file": "recordings/main.mp4"`. Its lines still need their own voice and marks (see recording.md).

## Order

Name and purpose → problem → answer → main features → a whole workflow → advanced parts → real example → outcome → closing.
Social: result → problem → how → closing.

## Choosing features

- Take only features you saw working on the test system. A README claim is not proof.
- Prefer flows that cross roles or parts (one person asks, another one sees it).
- Show each thing once. Skip settings pages, login pages and plain lists.
- For every feature say what it does **and** what it saves or prevents.

## Script

- One idea per line, 6–18 words. Easy words. No "simply", no "revolutionary".
- The voice speaks about 150 words a minute: 3 minutes is about 400 words, with the pauses.
- The line starts when the action starts. Say what the eye should look at.
- Say no number that is not in the project.
- Words the voice gets wrong: `voice.say`, for example `"nginx": "engine x"`. The caption keeps the real spelling.

## Look

- Card for the opening, for each new part and for the end. Not between every scene.
- At most one zoom or highlight per line, and only when the thing is small. Boxes are parts of the picture: `[x, y, width, height]`, 0 to 1.
- Take `style` colours from the project. Check that the text can be read on `bg`.
- 9:16 and 1:1: record a phone view (`phone: true`) or use `crop`. The picture is never stretched.
