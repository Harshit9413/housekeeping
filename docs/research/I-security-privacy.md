# I. Security and privacy: roles, multi-hotel data, photos, guest and staff data, law, OWASP, scanners

**Plain summary (5 lines)**
1. The biggest real risk is one hotel seeing another hotel's data. Use Postgres Row-Level Security with `FORCE`, and have the app connect as a role that does not own the tables. Add a test that tries every endpoint with the other hotel's IDs.
2. The AI must never be able to mark a room "Ready" or act on its own. It only proposes a typed result, and code plus a human decide. This is the main defence against prompt injection (hidden instructions in text or photos).
3. Photos: rooms only, no people, location data removed by re-saving the image (and a test that proves it), deleted after 90 days. Guest names never go to the AI.
4. Staff workload numbers are the most sensitive part, legally and for trust. No GPS, the formula is shown to staff, and nothing is disciplined automatically. Hotel unions have pushed back against apps like this before.
5. India's DPDP Rules were notified in November 2025 and apply in full from about 13 May 2027. GDPR applies if an EU hotel ever uses this. This file is **not legal advice**.

Labels: **[VP]** Verified production use · **[OD]** Officially documented capability · **[EXP]** Experimental · **[COM]** Community · **[OWN]** Own recommendation · **Not verified** = no evidence found.
Sources are numbered [S1]…; the list is at the end. All were accessed **2026-12-07**.

---

## 1. Roles and login

Plan §3 roles: Manager, Supervisor, Front Desk (view + rush request, PI-06), Staff (own rooms only, PI-09), Maintenance, Admin. Staff phones use a PIN plus a name picker. Plan §6 says role and hotel are checked on every API call.

| Topic | What the source says | Label |
|---|---|---|
| Password hashing | Use **Argon2id** with at least 19 MiB memory, 2 iterations, parallelism 1. If Argon2id is not available, use scrypt (N=2^17, r=8, p=1). bcrypt is for legacy systems only (cost 10 or more; passwords are cut at 72 bytes). | [OD] [S2] |
| PINs | The OWASP cheat sheet gives no rule for short PINs. **Not verified** (no source found) | — |
| PIN protection | A 4–6 digit PIN can be guessed quickly. Limit tries per staff member and per device (for example, 5 wrong tries = 5-minute lock), log failures in audit_log, and let a supervisor reset a PIN. Hash PINs with Argon2id like passwords. | [OWN] |
| Broken access control | Top of the OWASP web list (A01:2025). On APIs, "Broken Object Level Authorization" (BOLA: changing an ID in the URL to see someone else's record) is API1:2023. | [OD] [S3][S4] |
| Role check | One FastAPI dependency checks role + hotel on every route. A test lists all routes and fails if any route lacks the check. | [OWN] |
| Front Desk / Staff | Front Desk gets read + "rush request" only (PI-06). Staff can see and change only rooms assigned to them (PI-09). Test both with a second user. | [OWN] |

## 2. Multi-hotel data: Postgres Row-Level Security (RLS)

RLS (Row-Level Security: the database itself hides rows that don't belong to you) [S5]:
- `ALTER TABLE … ENABLE ROW LEVEL SECURITY`. With RLS on and no policy, nothing is visible (default deny). **[OD]**
- **Superusers and roles with `BYPASSRLS` always skip RLS. The table owner also skips it unless you add `FORCE ROW LEVEL SECURITY`.** **[OD]**
- `USING` filters what you can read. `WITH CHECK` stops you writing rows you could not read. **[OD]**
- Permissive policies combine with OR. Restrictive policies combine with AND. **[OD]**
- Foreign-key checks bypass RLS. **[OD]**
- If `row_security = off` is set and a query would be filtered, Postgres raises an error instead of silently bypassing. **[OD]**

**[OWN] Recommended setup (Proposal — to decide):**
1. Two database roles: `hk_owner` runs Alembic migrations and owns tables, and `hk_app` is what FastAPI connects as (not owner, not superuser, no BYPASSRLS).
2. On every table with `hotel_id`: `ENABLE` + `FORCE ROW LEVEL SECURITY`, and one policy `USING (hotel_id = current_setting('app.hotel_id')::uuid) WITH CHECK (same)`. Adjust `::uuid` to the real column type.
3. At the start of each request's transaction: `SET LOCAL app.hotel_id = …` from the logged-in user. `SET LOCAL` ends with the transaction, so a pooled connection does not carry it to the next request.
4. Keep the app-level hotel check too (defence in depth: two locks, not one).
5. Test (see G-testing.md): connect as `hk_app`, create two hotels, call every endpoint with hotel B's IDs while logged in to hotel A, and expect 404/403.
6. Background jobs (agents, PMS sync) must also set `app.hotel_id`, or they will see nothing. That is the safe failure.

## 3. Photos

| Rule | Detail | Label |
|---|---|---|
| Rooms only, never people | Plan §8, PI-11: a camera-screen reminder, plus an AI person check that deletes the photo if a person is found. Person detector must not be AGPL (P13: MediaPipe or RF-DETR). | Plan + [OWN] |
| Remove location (EXIF) data | Pillow's `ImageOps.exif_transpose` rotates the image and removes **only** the orientation tag. It is **not** documented as removing GPS or other EXIF data. | [OD] [S6] |
| How to strip | Rotate with `exif_transpose`, resize, then save as a new JPEG/WebP **without** passing `exif=` (re-encode). Then add a test that uploads a photo with GPS tags and checks the stored file has none. | [OWN] |
| Resize | Plan §6. Smaller files also lower the AI cost. | Plan |
| Keep 90 days | Plan §8. A daily job deletes the file and the database row's file path, and writes a line in audit_log. Inspection results (text) can stay longer. Proposal — to decide: how long results stay. | [OWN] |
| Storage | Local disk for the POC (P4). Files outside the web root, served only through an endpoint that checks role + hotel. Random file names (UUIDs), not room numbers. | [OWN] |
| Lost & Found | Never store ID-card images (plan §8). Show a camera warning, and let the person check flag ID-like photos for deletion. | Plan + [OWN] |

## 4. Guest data

| Data | Handling | Label |
|---|---|---|
| Guest name | Do not store unless needed. Use the PMS reservation ID. Never send to the AI. | Plan §8 + [OWN] |
| Complaints / guest requests | Remove names before AI use. Treat the text as untrusted input (it may contain hidden instructions). | [OWN] [S7] |
| Voice notes | Delete the audio once it is transcribed. Keep the text only. | [OWN] |
| Logs | Mask names, phone numbers and emails. Keep security logs at least 1 year (see DPDP below). | Plan §8 + [COM] [S10] |
| Tests and seed data | Fake guests only (plan §8). | Plan |

**Free AI tiers:** The Gemini API terms (effective 23 March 2026) say unpaid-tier content may be used to improve Google's products and may be read by human reviewers. They tell users not to send sensitive or personal data on the unpaid tier, and say unpaid services may not be used for apps serving users in the EEA, UK or Switzerland. **[OD]** [S8]
**[OWN]** So free tiers are for fake/demo data only. Real hotel data goes only to the local model (P5: Ollama + Qwen) or a paid tier with a data agreement (paid tier is a labelled alternative, not in the ₹0 budget).

## 5. Staff monitoring, unions and workload law

### What happened elsewhere
- **Marriott / HotSOS (2018):** union housekeepers said the room-assignment app made their day harder (more walking between floors, less control over order). **[VP]** [S11]
- **Las Vegas (Culinary Union):** the union got GPS tracking turned off, but rooms were still timed. Article date not confirmed. **[COM]** [S12]
- **US Senate testimony (UNITE HERE, Aramayo):** asks for "algorithmic guidance, not algorithmic management". Also complains that apps put checkouts at the start of the shift. **[COM]** [S13]
- **Research study (NSF-funded):** housekeepers and algorithmic task apps. **[EXP]** [S14]
- **Los Angeles Hotel Worker Protection Ordinance:** daily room-cleaning cap of 3,500 sq ft (hotels with 60+ rooms) or 4,000 sq ft (45–59 rooms) per 8-hour day. The cap is lower for extra-heavy rooms, extra buildings and floors beyond two. Going over means double pay for the day, and assignments must show each room's square footage. LA County has a similar law for hotels with 40+ rooms, operative 1 April 2026. **[VP]** [S15] (figures from law-firm and city summaries; the full code text was not re-read in this pass)
- Indian labour or workplace-monitoring rules for hotels: **Not verified** (no source found).

### Design safeguards (P15, extended)
**[OWN] Proposal — to decide:**
1. No GPS or location tracking of staff. Room status taps only.
2. The workload formula is shown on the staff phone and the manager screen (P15).
3. No automatic warnings, pay changes or discipline from metrics. A person decides and writes a reason.
4. Breaks and waiting time (for example, a guest still in the room) do not count against the cleaner.
5. Spread checkouts across the shift. Do not front-load them.
6. Tell staff in writing what is recorded and why, before go-live. Consult staff or the union.
7. Make the workload cap type a hotel setting: credits, or square feet as in LA. This needs room square footage on `room_types` (PI-15).

### EU AI Act (only if sold in the EU)
- Annex III point 4(b) lists as **high-risk** any AI used "to allocate tasks based on individual behaviour or personal traits or characteristics or to monitor and evaluate the performance and behaviour of persons" at work. **[OD]** [S16]
- Draft Commission guidelines (June 2026) say task allocation based on behaviour signals (for example, speed or ratings) is high-risk. This is a draft, read through a law-firm summary. **[COM]** [S17]
- A provisional "Digital Omnibus" deal (7 May 2026) moves the Annex III high-risk date to **2 December 2027**. Formal adoption is **Not verified**. **[COM]** [S17]
- **[OWN]** Room assignment that uses each cleaner's past speed would likely be high-risk in the EU. Assignment by room type, floor and fixed credits is less exposed.

## 6. Law: India DPDP and EU GDPR (not legal advice)

**This section is a research summary, not legal advice. A lawyer must check it before any real hotel data is used.**

Roles: the **hotel** decides why data is used, so it is the "Data Fiduciary" (DPDP) or "controller" (GDPR). **Our platform** handles data for the hotel, so it is a "Data Processor". That means a written data processing agreement (DPA) with each hotel. **[OWN]** based on [S18][S20]

### India: Digital Personal Data Protection Act 2023 + DPDP Rules 2025

| Point | Detail | Label |
|---|---|---|
| Rules notified | 14 November 2025 per the PIB release. Some summaries say 13 November. | [OD] [S9] |
| Phase-in | Most duties apply after 18 months, about **13 May 2027** (one source says 12 May). Consent Manager rules after about 12 months (~13 Nov 2026). | [OD] [S9] |
| Penalties | Up to ₹250 crore for failing to take security safeguards; up to ₹200 crore for not reporting a breach or breaking children's-data rules; up to ₹50 crore for other breaches. | [OD] [S9] |
| Breach notice | Tell affected people without delay. | [OD] [S9] |
| Breach report to the Data Protection Board | Detailed report within 72 hours. | [COM] [S10] |
| Log retention | Keep logs for at least 1 year. Summaries give different rule numbers. | [COM] [S10] |
| Rights requests | Answer within 90 days. | [OD] [S9] |
| Staff data | Section 7 allows "legitimate use" without consent for employment purposes. | [OD] [S18] |
| Cross-border transfer | Rules for sending data abroad (relevant if an overseas AI API is used): **Not verified** in this pass. | — |
| "Significant Data Fiduciary" | Whether a hotel chain could be one: **Not verified**. | — |

### EU / UK: GDPR

| Point | Detail | Label |
|---|---|---|
| Reach | Article 3(2): applies to non-EU companies that monitor people in the EU. | [OD] [S20] |
| Processor contract | Article 28: a written contract between hotel (controller) and platform (processor). | [OD] [S20] |
| Breach notice | Article 33: report to the authority within 72 hours. | [OD] [S20] |
| Impact assessment | Article 35: a DPIA (Data Protection Impact Assessment: a written risk check before high-risk processing). Staff monitoring is likely to need one. | [OD] [S20] |
| Employment rules | Article 88: each country may add its own workplace data rules. | [OD] [S20] |
| Transfers | Articles 44 and after: rules for sending data outside the EU. | [OD] [S20] |
| Consent from staff | Employees can rarely give free consent because of the power imbalance, so use another legal basis. | [OD] [S19] (WP29 Opinion 2/2017) |
| Monitoring workers | UK ICO guidance: tell workers, keep monitoring necessary and proportionate, do a DPIA. | [OD] [S21] |

## 7. OWASP Top 10 (web, 2025) mapped to the plan

OWASP Top 10:2025 [S3]. Exact release date **Not verified**.

| # | Risk | Where it hits our plan | Control | Label |
|---|---|---|---|---|
| A01 | Broken Access Control | Cross-hotel data; Staff seeing others' rooms; photo URLs | RLS FORCE + role check + BOLA test (§1, §2) | [OWN] |
| A02 | Security Misconfiguration | Docker Compose defaults, FastAPI debug, open Postgres port, CORS | No published DB port; debug off; strict CORS; ZAP baseline | [OWN] |
| A03 | Software Supply Chain Failures | pip/npm packages, Docker images, AI models | Lock files; pip-audit, npm audit, Trivy; pin image tags | [OWN] |
| A04 | Cryptographic Failures | Passwords, PINs, tunnel HTTPS | Argon2id; HTTPS only through the Cloudflare tunnel (P6); secure cookies | [OWN] |
| A05 | Injection | SQL, AI text shown in the UI | SQLAlchemy bound parameters; React escaping; no `dangerouslySetInnerHTML` on AI text | [OWN] |
| A06 | Insecure Design | AI setting room status; self-approval | No AI path to `set_room_ready`; approver is not the requester (P9) | [OWN] |
| A07 | Authentication Failures | Short PINs; session theft | PIN rate limit + lockout; HttpOnly SameSite cookies; session expiry | [OWN] |
| A08 | Software or Data Integrity Failures | Offline outbox replay; PMS webhooks | Idempotent client UUIDs; version numbers (P10); signed or secret-checked webhooks | [OWN] |
| A09 | Security Logging and Alerting Failures | Overrides, logins, deletions | audit_log + ai_calls tables (P16); log failed logins; masked logs | [OWN] |
| A10 | Mishandling of Exceptional Conditions | AI gateway timeouts; bad photos | Fail closed: on AI error the room stays "needs inspection", never "ready" | [OWN] |

## 8. OWASP LLM Top 10 (2025) and Agentic Top 10 mapped to the plan

Sources: LLM Top 10 2025 [S7]; Agentic Top 10 (published 9 December 2025) [S22]. The LLM01 page lists indirect injection (instructions hidden in documents or **images**). Its fixes include checking output with code, least privilege, human approval for risky actions, and red-team testing. **[OD]**

| Risk | Our exposure | Control | Test | Label |
|---|---|---|---|---|
| LLM01 Prompt Injection / ASI01 Agent Goal Hijack | Complaint text, voice notes, text written on a photo | AI returns only a typed proposal (Pydantic schema); untrusted text wrapped in clear delimiters; code decides | 20–50 known injection strings in eval set | [OWN] |
| LLM02 Sensitive Information Disclosure | Guest names in prompts | Strip names before the gateway | Test that gateway payloads contain no seeded guest names | [OWN] |
| LLM05 Improper Output Handling | AI text shown in UI or stored | Escape output; never build SQL from AI text | Script/SQL string in AI output test | [OWN] |
| LLM06 Excessive Agency | AI marking rooms ready or assigning staff | No AI code path to `set_room_ready`; humans approve | Property test: no AI route changes room to Ready | [OWN] |
| LLM07 System Prompt Leakage | Prompts contain rules only | No secrets or keys in prompts | Review | [OWN] |
| LLM08 Vector and Embedding Weaknesses | pgvector across hotels | `hotel_id` + RLS on embedding tables too | Cross-hotel search test | [OWN] |
| LLM09 Misinformation / ASI09 Human-Agent Trust Exploitation | Supervisor trusts a wrong "clean" verdict | Show photo + confidence + "AI suggestion" label; human reviews low-confidence cases | UI review; review-rate metric (G-testing.md) | [OWN] |
| LLM10 Unbounded Consumption | Photo floods raise AI cost | Per-hotel and per-user daily limits in the gateway | Limit test | [OWN] |
| LLM03 Supply Chain / LLM04 Poisoning | Downloaded models | Official model sources only; record versions | Review | [OWN] |
| ASI08 Cascading Failures | One agent's event triggers others repeatedly | Idempotent events; loop limits | Replay test | [OWN] |
| Read-only MCP later (P17) | External agent reads data | Read-only tools, scoped to one hotel | Later | [OWN] |

## 9. Free security scanners (₹0)

| Tool | What it checks | Licence | Label |
|---|---|---|---|
| Bandit | Python code for common security mistakes | Apache-2.0 (last push 2026-11-30) | [OD] [S23] |
| Semgrep Community Edition | Code patterns, many languages | LGPL-2.1 | [OD] [S23] |
| pip-audit | Known-vulnerable Python packages | Apache-2.0 | [OD] [S23] |
| npm audit | Known-vulnerable npm packages | Built into npm | [OD] [S23] |
| gitleaks | Secrets committed to git | MIT | [OD] [S23] |
| Trivy | Docker images and dependencies | Apache-2.0 | [OD] [S23] |
| OWASP ZAP | Running web app (baseline scan) | Apache-2.0 | [OD] [S23] |

**[OWN] Proposal — to decide:** on every push, run Bandit + pip-audit + npm audit + gitleaks. Run Trivy on built images. Run a ZAP baseline scan before each demo. This matches plan §8's "OWASP review every phase".

---

## Open questions / plan issues found

1. **App database role.** Plan §6 says hotel is checked on every call but does not say the app must connect as a non-owner, non-superuser role. Without that, RLS is silently skipped. *(Proposal — to decide)*
2. **PIN brute force.** Plan §3 PIN login has no try limit or lockout rule. *(Proposal — to decide)*
3. **EXIF removal.** Plan §6 says "strip location data" but the usual Pillow call does not do it. Needs a re-encode and a test. *(Proposal — to decide)*
4. **SSE login.** Live updates (F-frontend.md) need cookie-based sessions, since EventSource cannot send custom headers. This affects the auth design.
5. **Front Desk and Staff scope** (PI-06, PI-09) need written permission tables before coding.
6. **Workload cap type.** Square feet (LA law) vs credits. Needs square footage on `room_types` (PI-15). *(Proposal — to decide)*
7. **Union / staff consultation** is not in the plan. Recommend a written staff notice before any pilot. *(Proposal — to decide)*
8. **EU AI Act 4(b)** matters only if sold in the EU. Behaviour-based assignment would likely be high-risk. Decide if "speed-based assignment" stays out of scope.
9. **Free AI tiers** must be fake-data only (Gemini terms). Plan should say this. *(Proposal — to decide)*
10. **Missing documents:** breach runbook (72-hour reports under DPDP and GDPR), DPA template with hotels, retention table (photos 90 days; results, logs ≥1 year).
11. **Gaps not verified:** DPDP rule numbers (summaries conflict), DPDP cross-border transfer rules, Indian labour/monitoring law, OWASP ASVS current version, OWASP Top 10:2025 release date, OWASP PIN guidance, full text of the LA ordinance.

## Sources (all accessed 2026-12-07)

| # | Title | URL |
|---|---|---|
| S1 | Research notes: testing, security, privacy; competitors adjacent and technical; housekeeping workflows | /home/harshit-jangid/research_notes/Housekeeping multi agent platform design/testing_security_privacy.md ; /home/harshit-jangid/research_notes/Hotel housekeeping AI competitors/adjacent_and_technical.md ; /home/harshit-jangid/research_notes/Housekeeping multi agent platform design/housekeeping_workflows.md |
| S2 | OWASP Password Storage Cheat Sheet | https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html |
| S3 | OWASP Top 10:2025 | https://top10.owasp.org/2025 |
| S4 | OWASP API Security Top 10 2023 | https://owasp.org/API-Security/ |
| S5 | PostgreSQL docs: Row Security Policies | https://www.postgresql.org/docs/current/ddl-rowsecurity.html |
| S6 | Pillow docs: ImageOps (exif_transpose) | https://pillow.readthedocs.io/en/stable/reference/ImageOps.html |
| S7 | OWASP Top 10 for LLM Applications 2025 | https://genai.owasp.org/llm-top-10/ |
| S8 | Gemini API Additional Terms of Service | https://aistudio.google.com/docs/terms |
| S9 | PIB: DPDP Rules 2025 notified | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf |
| S10 | Legal500: A closer look at the DPDP Rules 2025; Mondaq: A closer look at the DPDP Rules 2025 | https://www.legal500.com/intelligence/india/privacy/a-closer-look-at-the-dpdp-rules-2025 ; https://www.mondaq.com/india/data-protection/1706890/a-closer-look-at-the-dpdp-rules-2025 |
| S11 | Philadelphia Inquirer, 2 Jul 2018: housekeepers, HotSOS app at Marriott | https://www.inquirer.com/philly/news/hotel-housekeepers-schedules-app-marriott-union-hotsos-20180702.html |
| S12 | Fortune: unions and workplace technology | https://fortune.com/longform/unions-workplace-technology/ |
| S13 | US Senate HELP Committee: Aramayo testimony | https://www.help.senate.gov/download/aramayo-testimonypdf |
| S14 | NSF Public Access Repository, PAR 10464185 | https://par.nsf.gov/servlets/purl/10464185 |
| S15 | LA Municipal Code; Littler; LA City notice of workers' rights 2026; Sheppard Mullin (LA County) | https://codelibrary.amlegal.com/codes/los_angeles/latest/lamc/0-0-0-358736 ; https://www.littler.com/news-analysis/asap/panic-buttons-and-workload-limits-los-angeles-hotel-workers-get-new-protections ; https://wagesla.lacity.gov/sites/g/files/wph1941/files/2026-04/Hotel%20Worker%20Protection%20Notice%20of%20Workers%20Rights%20ADA.pdf ; https://www.sheppard.com/insights/blogs/wake-up-call-la-countys-hotel-worker-protection-ordinance-is-in-effect |
| S16 | EU AI Act Annex III | https://artificialintelligenceact.eu/annex/3/ |
| S17 | Faegre Drinker, 15 Jun 2026 (draft guidelines); Gibson Dunn (Digital Omnibus) | https://www.faegredrinker.com/zh/insights/publications/2026/6/draft-commission-guidelines-on-high-risk-ai-implications-for-the-workplace ; https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/ |
| S18 | DPDP Act 2023 (MeitY PDF) | https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf |
| S19 | Hunton: WP29 Opinion 2/2017 on data processing at work | https://www.hunton.com/privacy-and-cybersecurity-law-blog/article-29-working-party-releases-opinion-on-data-processing-at-work |
| S20 | GDPR, Regulation (EU) 2016/679 (EUR-Lex) | https://eur-lex.europa.eu/eli/reg/2016/679/oj |
| S21 | ICO: data protection and monitoring workers | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/employment/monitoring-workers/data-protection-and-monitoring-workers/ |
| S22 | OWASP Top 10 for Agentic Applications 2026 (OWASP GenAI, 9 Dec 2025) | https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agent |
| S23 | GitHub repo checks for scanners, done 2026-12-07 (recorded in research notes S1); npm audit is part of npm | https://github.com/PyCQA/bandit ; https://github.com/semgrep/semgrep ; https://github.com/pypa/pip-audit ; https://github.com/gitleaks/gitleaks ; https://github.com/aquasecurity/trivy ; https://github.com/zaproxy/zaproxy |
