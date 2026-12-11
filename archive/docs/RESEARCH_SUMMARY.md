# Research Summary — Phase 0

Date: 2026-12-07. Written in easy words.
Full details and all sources are in the 9 research files in docs/research/.

**Important:** everything marked *Proposal* is **not decided**. The plan (docs/PROJECT_PLAN.md) is **not changed**. The owner decides.

Research files:

| Topic | File | Open questions |
|---|---|---|
| A. Housekeeping work | research/A-housekeeping-operations.md | A-Q1 … A-Q8 |
| B. PMS link (hotel system) | research/B-pms-integration.md | B-Q1 … B-Q13 |
| C. Agent design | research/C-multi-agent-design.md | 7 |
| D. Backend | research/D-backend.md | 7 |
| E. AI | research/E-ai.md | 8 |
| F. Frontend and phones | research/F-frontend.md | 7 |
| G. Testing | research/G-testing.md | 7 |
| H. Open-source projects | research/H-open-source-references.md | 4 |
| I. Security and privacy | research/I-security-privacy.md | 11 |
| Extra | research/agent-examples.md; research/Housekeeping multi agent platform design.md (the big report, with P1–P17) | — |

---

## 1. What we will copy (good ideas, with sources)

1. **Keep room facts separate.** Who is in the room (occupancy), how clean it is (condition) and flags (DND, refused) are stored apart. Letter codes like "VD" are only labels, because they mean different things in different hotels. → A, A-Q2. The plan already does this.
2. **One mapping table per PMS** (PMS = the hotel's main booking system). Our 6 conditions are turned into each PMS's own words. → B, status table. Sources: Mews, Cloudbeds, OHIP, Apaleo docs (B1–B14).
3. **Always add a catch-up check** (a timed "poll" that asks the PMS what changed), plus a rule that ignores the same event twice. Webhooks (messages the PMS sends us) can be lost or arrive out of order. → B-Q5.
4. **Code decides, AI helps.** Fixed code runs the flow. The AI only looks at photos and text. This matches Anthropic's own advice: use simple fixed steps unless you really need an AI to choose the steps. → C. Source: [Anthropic, "Building effective agents"](https://www.anthropic.com/engineering/building-effective-agents).
5. **"Needs review" from clear code rules**, not only from the AI's own score. Research shows AI scores of its own certainty are not reliable. → C, E. Source: [Xiong et al., arXiv 2306.13063](https://arxiv.org/abs/2306.13063).
6. **Two-person rule** (approver ≠ requester) for overrides and closing a repair without proof. → C. Source: [NIST "separation of duty"](https://csrc.nist.gov/glossary/term/separation_of_duty).
7. **Hotel walls in the database** (row-level security = the database itself hides other hotels' rows). It only works if the app logs in as a normal user, not the table owner. → D, I. Source: [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).
8. **Strong password and PIN storage** (Argon2id) and a lock after too many wrong PINs. → I. Source: [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
9. **Remove photo location data by re-saving the image**, and test it. → I. Source: [Pillow ImageOps](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html).
10. **Phone app that works offline**: vite-plugin-pwa (MIT) and Dexie (Apache-2.0) for saving actions on the phone. → F.
11. **Live board updates with SSE** (one-way live messages from server to browser). These need cookie login, because the browser's SSE tool cannot send a login header. → F, I. Source: [MDN EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource).
12. **Big buttons**: at least 48 dp on phones. → F. Sources: [Android accessibility](https://developer.android.com/guide/topics/ui/accessibility/apps), [WCAG 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).
13. **Tests on a real Postgres** (testcontainers) and Playwright for browser tests, with offline tests using `setOffline`. → G.
14. **Free security scanners**: Bandit, pip-audit, npm audit, gitleaks, Trivy, ZAP. → I.
15. **Ideas from open-source projects**: Kamra PMS (Apache-2.0) is the closest. QloApps (OSL-3.0) could be a second test PMS. → H.

## 2. What we will avoid

1. **AGPL code** (a licence that can force us to share all our code). Examples: Ultralytics YOLO, OCA hotel modules, HotelDruid, Atlas CMMS, Frappe. Ideas only, no code. → E, H. Source: [Ultralytics licence](https://www.ultralytics.com/license).
2. **Redis 8 licence** is RSAL/SSPL/AGPL. If a cache is ever needed, Valkey (BSD-3) is the free choice. → D. Sources: [Redis licences](https://redis.io/legal/licenses/), [Valkey COPYING](https://raw.githubusercontent.com/valkey-io/valkey/unstable/COPYING).
3. **arq** (a job queue tool) is in maintenance only. → D. Source: [arq issue #510](https://github.com/python-arq/arq/issues/510).
4. **OHIP (Oracle) as the first PMS.** It costs money even in its test system. That breaks the ₹0 budget. → B-Q10.
5. **Browser speech recognition** (it sends audio to Google or Apple). → E. Source: [MDN SpeechRecognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition).
6. **Free cloud AI tiers with real data.** Gemini's free tier may use the data. Fake data only. → E, I. Source: [Gemini API terms](https://aistudio.google.com/docs/terms).
7. **promptfoo** for now (it was bought by OpenAI; terms unclear). → G.
8. **GPS tracking of staff, hidden scores, automatic punishment.** Unions and laws push back on this. → I.
9. **Trusting a "skipped" test.** A skipped test counts as a bug. → G.

## 3. What is still unknown

1. **How well a free local AI model judges room photos.** No public test found. Only our own 50-photo test can show it. → E.
2. **Hindi.** Not named in the Qwen3.5 or Gemma 4 model cards. Whisper's Hindi accuracy is not verified. → E.
3. **The book question (A-Q1).** The book title in the master prompt seems to belong to different authors. → A.
4. **Apaleo webhook signing** and whether its room-change event fires on condition changes. → B-Q11, D.
5. **Cloudbeds "inspected"** — its own docs disagree. → B-Q12.
6. **pgvector licence and support on PostgreSQL 19.** For now, use PostgreSQL 18. → D.
7. **TypeScript 7** working with our tools. → F.
8. **Indian law details**: exact DPDP rule numbers, rules for sending data abroad, rules on watching staff at work, the local law on how long to keep lost property. → A-Q7, I.
9. **Kamra PMS** is new; real hotel use is not verified. → H.

---

## 4. Cross-check: missing topics

| # | What is missing | Where found |
|---|---|---|
| M1 | **Done 2026-12-08** (P0-T04): the 12 project skills now exist in .claude/skills. Was: the 12 project skills (.claude/skills) do not exist yet. Every agent file names skills that are not there. They fall back to MASTER_PROMPT until then. | Agent files; PROGRESS P0-T04 |
| M2 | **Done 2026-12-08** (P0-T06): planning docs and CLAUDE.md are written. Was: planning docs and CLAUDE.md are not written (on hold — owner said do not change the plan yet). | PROGRESS P0-T06 |
| M3 | **Hosting** (how the demo is reached from outside) has no research file of its own. It is only in the big report (P6). | Report P6 |
| M4 | **Cost and limits** (₹0 budget per AI call, per hotel) — no table or limit in the data model. | E Q7 |
| M5 | **Breach plan, data agreement with hotels, data-keeping table.** | I Q10 |
| M6 | **Prompt-injection tests** (tricks hidden in photos or notes). | E Q8, G |
| M7 | **Welfare check for long DND**, room mismatches, inspection sampling rate. | A-Q3, A-Q5, A-Q8 |
| M8 | **Room move and late checkout** events. | B-Q6 |
| M9 | **Reference phone** (which cheap Android phone we test on). | F Q1, G Q6 |
| M10 | **Second language** choice. | F Q4; plan §10 decision 6 |
| M11 | **Licence rule** for copying code from other projects. | H Q3 |
| M12 | The rest of the owner's research prompt was cut off ("Agents approving their…"). Parts after that may be missing. | Chat |

## 5. Cross-check: duplicate or overlapping jobs (our 12 project sub-agents)

| # | Overlap | Proposal — to decide |
|---|---|---|
| O1 | **CLAUDE.md**: docs-writer owns it, but master prompt Step 4 says the lead writes it. | Lead writes the first version; docs-writer keeps it current. |
| O2 | **50-photo test**: ai-engineer owns the set and scoring; qa-engineer runs tests and can block. | ai-engineer builds and scores; qa-engineer checks the result and reports it. |
| O3 | **Who can block a phase**: lead-reviewer, security-reviewer and qa-engineer. | All three can block; project-manager records it; the owner has the final say. |
| O4 | **PMS adapter**: architect writes the contract; backend-engineer writes the code. | Fine as is; write it down in AGENT_CONTRACTS.md. |
| O5 | **Offline clash rule**: PI-05 and P10 describe the same thing two ways. | Merge into one rule (one doc). |

## 6. Cross-check: conflicting recommendations

| # | Conflict | Side A | Side B | Proposal — to decide |
|---|---|---|---|---|
| X1 | Redis | Plan §6 and devops-engineer file | D, P3: drop it, use Postgres | Decided: Postgres jobs table (D-023). |
| X2 | AI provider | MASTER_PROMPT §9: Anthropic adapter first (paid). Plan §10 decision 4 is open and names no provider. | E, P5: local model (free) | Owner decides. Note: P5 needs a local model tool, which is on hold by D-005. |
| X3 | Seed data | database-engineer: 1 hotel | G: 2 hotels (to test that hotels can't see each other) | 2 hotels. |
| X4 | Test folder | Playwright default `tests/` | Master prompt `tests/e2e/` | Keep `tests/e2e/`, set it in the Playwright config. |
| X5 | Write-back to PMS | Plan §4: all 6 conditions | Plan §6: only 4 | B-Q1: send all 6 where the PMS supports it. |
| X6 | "Needs review" | Plan §5: AI score threshold | C, E: add code rules | Keep the threshold and add code rules. |
| X7 | Tracing | OTel (Beta package) | P16: our own tables | Our own tables for the POC. |
| X8 | Database layer | SQLModel (FastAPI template) | Plain SQLAlchemy 2 (plan) | Plain SQLAlchemy 2. |
| X9 | Book author | Master prompt: Nitschke & Frye | A: Martin & Jones | Owner confirms (A-Q1). |
| X10 | "Pickup" | OPERA: quick touch-up | Cloudbeds: "vacant pickup" | One meaning in ROOM_STATES.md (A-Q4). |

## 7. Main tech choices and their sources

Versions checked on 2026-12-07 (details in D):

| Choice | Version / status | Source |
|---|---|---|
| FastAPI | 0.165.2 | [PyPI](https://pypi.org/project/fastapi/) |
| SQLAlchemy | 2.1.10 | [PyPI](https://pypi.org/project/SQLAlchemy/) |
| Alembic / Pydantic | 1.20.1 / 2.14.4 | [PyPI alembic](https://pypi.org/project/alembic/), [PyPI pydantic](https://pypi.org/project/pydantic/) |
| PostgreSQL | 18.x recommended (19.0 is new) | [postgresql.org versions](https://www.postgresql.org/versions.rss) |
| pgvector | 0.8.7 | [GitHub releases](https://github.com/pgvector/pgvector/releases.atom) |
| Postgres job queue (if P3) | Procrastinate 3.12.0 (MIT) or PgQueuer 2.3.1 (MIT) | [Procrastinate](https://pypi.org/project/procrastinate/), [PgQueuer](https://pypi.org/project/pgqueuer/) |
| Phone speech-to-text (if P14) | whisper.cpp; Vosk for Hindi | [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [Vosk](https://alphacephei.com/vosk/models) |
| People-in-photo check (if P13) | MediaPipe or RF-DETR (not YOLO) | [MediaPipe](https://developers.google.com/edge/mediapipe/solutions/vision/object_detector) |
| First PMS sandbox (if P7) | Apaleo | [Apaleo webhooks](https://apaleo.dev/guides/webhook/configuration.html) |
| India privacy law | DPDP Rules notified 14 Nov 2025; fully in force about May 2027 | [PIB](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf) |
