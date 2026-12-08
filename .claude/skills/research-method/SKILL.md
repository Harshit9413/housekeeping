---
name: research-method
description: How to research for this housekeeping project — source order (official docs first), recording title/URL/date, [OD] vs [OWN] labels, "Not verified", licence checks, no long copying, book rules, and using official docs/PyPI/npm because context7 is missing. Use this whenever you look up a library, a PMS API, a law, a hotel practice or a version, or write anything into docs/research/ or TECH_STACK.md, even a quick version check, because only sourced facts go into this project's docs.
---

# Research method

Source: MASTER_PROMPT research rules, D-002, owner's "no assumptions in docs" rule. Existing research lives in docs/research/ (A–I) and docs/RESEARCH_SUMMARY.md. Read those first; do not redo work already there.

## Source order

1. **Official docs** (vendor docs, API references, standards, laws).
2. **Maintained repos** (recent commits, a licence file, real users).
3. **Articles** (named author, dated).
4. **Books** (see below).

Use a lower source only when the higher one is silent, and say so.

context7 is not installed (D-002). For library facts use the official docs, PyPI and npm pages. **Never write a library call or version from memory.** Record version + date checked.

## Record every source

For each fact: **title, URL, date checked**. Put the source next to the fact, not only in a list at the end.

## Label every claim

| Label | Means |
|---|---|
| **[OD]** Officially documented capability | The vendor's own docs say it |
| **[OWN]** Own recommendation | Our idea or judgment |
| **Not verified** | Could not confirm; do not build on it without checking |

Anything that changes the plan is written as **"Proposal — to decide"** and goes to docs/PLAN_ISSUES.md. The plan is never edited.

## Licences

- Check the licence before copying any code or idea-level design that is close to code. Write it in docs/DECISIONS.md.
- **No AGPL code** (Ultralytics YOLO, OCA, HotelDruid, Atlas CMMS, Frappe): ideas only.
- Redis 8 is RSAL/SSPL/AGPL: avoid. Dramatiq is LGPL: check before use.
- Photos and datasets need a clear licence too (PI-10).

## No long copying

Summarise in our own words. Short quotes only, with the source. Why: copyright, and summaries are easier for the owner.

## Books

- Never claim to have read a full book. Say what you actually saw (table of contents, publisher page, a review) and cite that.
- The book author in the master prompt is **open (X9 / A-Q1)**. Do not settle it yourself.

## Things not to research into action

- Do not install Ollama or run model speed/quality tests (D-005). Local models may be listed as options only.
- Do not sign up for paid PMS sandboxes (OHIP costs money). Ask the owner first for any account.
- Do not send real data to free cloud AI tiers.

## Output format for a research file

```
# <Topic> — research
Date: YYYY-MM-DD
## Findings
- Fact. [OD] Source: Title, URL, checked YYYY-MM-DD
- Idea. [OWN]
## Not verified
## Open questions (<Letter>-Q1 …)
```

Keep it in easy words (see `simple-explain`). Then update logs (`logging-and-progress`).
