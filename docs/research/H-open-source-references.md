# H. Open-source references: hotel, housekeeping, PMS and task-dispatch projects

**Plain summary (5 lines)**
1. There are real, maintained open-source hotel systems. Kamra PMS (Apache-2.0) is the closest to our idea: a room board, a phone app for cleaners, and photo-on-finish.
2. No open-source project found does AI photo inspection, smart room assignment or repair triage. Those parts are still ours to build.
3. Many good projects use the AGPL licence (OCA Odoo modules, HotelDruid, Atlas CMMS, Frappe Helpdesk). Copying their code could force our whole app to become AGPL, so borrow ideas, not code.
4. QloApps and Kamra are useful as a "second PMS" (Property Management System, the hotel's main booking software) to connect to, next to the mock PMS (report P7).
5. GitHub stars are listed only for context. They do not prove quality or real hotel use.

Labels: **[VP]** Verified production use · **[OD]** Officially documented capability · **[EXP]** Experimental · **[COM]** Community · **[OWN]** Own recommendation · **Not verified** = no evidence found.
Sources are numbered [S1]…; the list is at the end. All were accessed **2026-12-07**.
Repository facts were checked on the GitHub API on 2026-12-07.

---

## 1. Licence basics (why it matters)

- **MIT / Apache-2.0**: we may copy and change the code, keeping the licence notice. **[OWN]**
- **AGPL-3.0**: if we copy AGPL code into our app and let people use it over a network, we must share our whole app's source under AGPL. **[OWN]** Get legal advice before copying AGPL code into a product.
- **OSL-3.0** (QloApps): also a copyleft licence (share-alike: changes must be shared under the same licence). Whether its terms reach our separate app when we only call its API is **Not verified**. Read the licence before copying any QloApps code.
- **[OWN] Rule:** from AGPL/OSL projects, take **ideas** (screens, states, workflows), not code. Calling their API from our app is a separate matter from copying their code.

## 2. Hotel / PMS / housekeeping projects

| Project | URL | Licence | Last release / push | What to borrow | What to avoid | Label |
|---|---|---|---|---|---|---|
| **Kamra PMS** | https://github.com/Kamra-PMS/kamra-pms | Apache-2.0 (older releases AGPL-3.0; the name is covered by a trademark file) | v2.8.7 (2026-12-05); push 2026-12-07; 127 stars | Closest match. Supervisor Room Board; `/hk` phone app (claim → start → finish with photo); tasks with deadline + escalation; guest requests with SLA; laundry; lost & found; shift handover; "prices computed by code, not AI"; MCP tools | Built on Frappe (a full Python framework); too heavy to embed. Production use **Not verified** (one hotel named, only in issue reports). Very new (repo created 2026-07). Do not use the "Kamra" name | [COM] [S1][S2] |
| **QloApps** | https://github.com/Qloapps/QloApps | OSL-3.0 | v1.8.0 (2026-11-06); push 2026-11-20; ~14.6k stars | Self-hosted PMS to test a real PMS connection (P7) | Housekeeping is a **paid** Webkul add-on that needs core code changes; price **Not verified** [S3]. Do not depend on it | [OD] [S1][S3] |
| **OCA hotel_housekeeping** (Odoo) | https://github.com/OCA/vertical-hotel | AGPL-3 | No GitHub releases; push 2026-11-18; 160 stars. Module exists in branches 16.0–19.0 (19.0 manifest: version 19.0.1.0.0, installable) | Simple stage model Clean → Inspect → Done, with history of each change | AGPL code; needs a full Odoo install. Listed as "Beta" on Odoo Apps for 16.0 [S4]; 19.0 maturity **Not verified** | [OD] [S1][S4] |
| **OCA/pms** ("Property Management System on Odoo") | https://github.com/OCA/pms | AGPL-3.0 | No releases; push 2026-12-07; 94 stars | Data model ideas for rooms, room types, reservations | AGPL; full Odoo needed | [OD] [S1] |
| **HotelDruid** | https://hoteldruid.com/ | AGPL-3.0+ | v3.0.8 (2025-12-04) | Long-lived small-hotel PMS; reference for simple room/booking screens | AGPL; no AI; booking engine and channel manager are proprietary hosted modules | [OD] [S1] |
| **HAIP** (Hotel AI Platform) | https://github.com/TelivityAI/haip | Apache-2.0 | v3.3.1 (2026-11-30); 64 stars | "API-first" PMS in TypeScript/NestJS; API design ideas | Small project; quality and use **Not verified** | [COM] [S1] |
| **openfront-hotel** | https://github.com/openshiporg/openfront-hotel | MIT | No releases; push 2026-12-06; 1 star | "Open source Cloudbeds alternative" (Next.js + Keystone.js) | Tiny, early project | [COM] [S1] |
| **Apaleo MCP server** (paid cloud PMS, not open source) | https://apaleo.dev/mcp/ | Proprietary | Not checked | Pattern: AI agents act with the user's own permissions, and every action goes in an audit trail | Paid product; sandbox only for the POC (P7) | [OD] [S1][S5] |

Smaller 2026 repositories (MIT/Apache, 2–8 stars, use as ideas only) **[COM]** [S1]:
- Mik2503/hospitality-mcp: an unofficial MCP server for hotel PMSs (MIT).
- sensepraxis/fangmanle-ai-native-pms: open core (Apache-2.0).
- msg2ai/hotel-team-skills: Claude Code hotel role-skills (MIT).

A GitHub search for "hotel housekeeping" finds about 448 repositories. The ones sampled were student or personal projects (0–7 stars). **[COM]** [S1]

## 3. Task-dispatch and maintenance references (for agents #6 and #10)

| Project | URL | Licence | Last release / push | What to borrow | What to avoid | Label |
|---|---|---|---|---|---|---|
| **Atlas CMMS** (maintenance work orders) | https://github.com/Grashjs/cmms | AGPL-3.0 | v1.9.0 (2026-09-22); push 2026-12-06; 886 stars | "Self hosted CMMS web & mobile application" (CMMS: maintenance management software). Ideas for work-order states, asset history, mobile repair flow | AGPL; Java/React stack differs from ours | [COM] [S6] |
| **Frappe Helpdesk** | https://github.com/frappe/helpdesk | AGPL-3.0 | v16.3.0 (2026-12-04); push 2026-12-07; ~3.5k stars | Ticket + SLA timer ideas (for guest requests and repair deadlines) | AGPL; Frappe framework | [COM] [S6] |

- Queue/worker libraries for our own dispatch (Procrastinate, PgQueuer: job queues that live inside Postgres) are covered in the stack research (report P3). They are not repeated here. [S7]

## 4. What none of them do (our gap)

- No open-source project found does any of these:
  - vision (photo) inspection
  - optimised room assignment
  - linen/laundry forecasting
  - damage triage

  **[OWN]** [S1]
- **[OWN]** So the POC's unique parts are agents #1, #3, #5, #7 and #9 (PROJECT_PLAN §5). Room boards, phone checklists and lost & found are "table stakes" (things everyone already has). Copy known good patterns for those, and do not invent new ones.

## 5. Recommended use

**[OWN] Proposal — to decide (links to P7):**
1. Study Kamra's `/hk` phone flow and Room Board (screenshots and README) before writing UI_SPEC.md. Apache-2.0 allows reusing code, but our stack differs (React vs Frappe), so ideas are enough.
2. Use the OCA Clean → Inspect → Done stages as a check against our room states (PI-01).
3. Keep the mock PMS as the main test partner. Add one real adapter later: Apaleo sandbox first (P7), then QloApps or Kamra (self-hosted, ₹0).
4. Do not copy any AGPL/OSL code. Write in DECISIONS.md which project each idea came from.

---

## Open questions / plan issues found

1. **"Not another PMS."** Kamra already covers much of the basic housekeeping flow. The plan should state the platform is a PMS-agnostic housekeeping layer that adds AI on top. *(Proposal — to decide)*
2. **Second PMS adapter.** Plan §10 / report P7 name Apaleo first. Is a self-hosted QloApps or Kamra adapter in POC scope, or later? Kamra is new and production use is **Not verified**.
3. **Licence policy.** There is no written rule on copying code from other projects. Proposal: "MIT/Apache/BSD only; AGPL/OSL ideas only; record the source in DECISIONS.md". *(Proposal — to decide)*
4. Not checked in this pass: code quality, test coverage, contributor counts and commit frequency of any project.

## Sources (all accessed 2026-12-07)

| # | Title | URL |
|---|---|---|
| S1 | Research note: competitors and production AI, Q2 (GitHub API checks 2026-12-07) | /home/harshit-jangid/research_notes/Housekeeping multi agent platform design/competitors_and_production_ai.md |
| S2 | Kamra-PMS/kamra-pms (GitHub README, releases, TRADEMARK.md) | https://github.com/Kamra-PMS/kamra-pms |
| S3 | Webkul store: QloApps Housekeeping | https://store.webkul.com/qloapps-housekeeping.html |
| S4 | Odoo Apps: hotel_housekeeping 16.0; OCA/vertical-hotel 19.0 manifest; PyPI odoo-addon-hotel-housekeeping | https://apps.odoo.com/apps/modules/16.0/hotel_housekeeping ; https://github.com/OCA/vertical-hotel ; https://pypi.org/project/odoo-addon-hotel-housekeeping/ |
| S5 | Apaleo MCP server | https://apaleo.dev/mcp/ |
| S6 | GitHub API repo checks: Grashjs/cmms, frappe/helpdesk | https://github.com/Grashjs/cmms ; https://github.com/frappe/helpdesk |
| S7 | Report: Housekeeping multi agent platform design, §5 (P3) | /home/harshit-jangid/reports/Housekeeping multi agent platform design.md |
