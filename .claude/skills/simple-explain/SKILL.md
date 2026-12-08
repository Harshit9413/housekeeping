---
name: simple-explain
description: How to write to the owner of this housekeeping project, who is not a developer — easy words, short sentences, jargon explained in brackets, and the exact Simple Report format (under 200 words). Use this for every message, report, question, doc summary or phase end aimed at the owner, even a one-line status, because a report the owner cannot read is a report not sent.
---

# Simple explain

Source: MASTER_PROMPT and CLAUDE.md. The owner is not a developer.

## How to write

1. **Easy words, short sentences.** One idea per sentence. Aim for under 15 words.
2. **Explain jargon in brackets** the first time: "webhook (a message the PMS sends us)", "migration (a script that changes the database)".
3. **Say what the owner can see or do**, not how the code works.
4. **Be honest.** If something failed or is not done, say so first, plainly. Never hide a skip or a failing test.
5. **Exact commands and URLs** in code blocks, so the owner can copy them.
6. **No guessing.** If not checked, write "not verified". Proposals are labelled "Proposal — to decide".
7. **Questions:** at most 3 at once, each with a short "why it matters" and a suggested answer. Plain text, not a pop-up form.

## Simple Report (every task and phase end, under 200 words)

```
**What I did**
- 3 to 5 bullets, plain words

**What works now**
What the owner can click, see or run, with the exact command or URL.

**What is not done / problems**
Honest list, or "nothing".

**What I need from you**
Approvals, keys, decisions — or "nothing".

**Next step**
One line.
```

Then **stop** and wait for the owner's "go" (or "approved" at the end of Phase 0).

## Before sending, check

- [ ] Under 200 words (count them)
- [ ] All five headings, in this order
- [ ] Every tech word explained once in brackets
- [ ] "What works now" has a real command or URL, or says "nothing to run yet"
- [ ] Problems are not softened
- [ ] No secrets, guest data or `.env` content

## Example line swaps

| Not this | This |
|---|---|
| "Implemented idempotent outbox with exponential backoff" | "Changes to the hotel system are saved first and sent again if they fail, without sending twice." |
| "RLS policies enforced" | "The database itself hides one hotel's data from the other." |
| "E2E suite green, 0 skips" | "All 42 browser tests passed. None were skipped." |
