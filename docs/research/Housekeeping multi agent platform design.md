# Build Housekeeping as Workflows, Not Agents

*Research report for the hotel housekeeping POC (~/projects/housekeeping-platform). Sources accessed 2026-12-07. Builds on "Hotel housekeeping AI competitors.md". Where the two reports disagree, this one wins because its notes are newer.*

## Plain-language summary

- **Most of the 12 planned "agents" are better written as plain code.** Assigning rooms, setting priority, deciding when a room is ready, counting linen and building reports all follow fixed rules. They do not need an AI. Only three jobs need AI: checking room photos, reading messy notes or voice messages, and (optionally) writing a short summary for managers.
- **The safest design is one controller written in code, plus 2–3 narrow AI helpers.** The AI can only *suggest*. Code and humans *decide*. The AI never marks a room as Ready, never changes numbers and never changes stock. This matches the owner's own plan, §1 rule 1.
- **Postgres can do almost everything at ₹0.** That includes the job queue, live updates, the audit log and photo-matching search. Redis, Temporal, MinIO and Keycloak can wait. Removing them is a *proposal / to decide*.
- **A free local AI model (Ollama + Qwen3.5-4B) is probably good enough to start, but nobody has tested it on this laptop.** On a similar laptop CPU, one answer may take about 15–25 seconds. This is our own estimate, not a measurement (see the **[OWN]** estimate under "Free local AI models" → Speed). The plan's 30-second photo target is tight. Accuracy is unknown until it is tested on the 50-photo set.
- **No hotel has independently proven results from "AI agents" in housekeeping yet.** Vendors use the word "agent", but what actually runs today is rules plus single AI features. A small, measured, honest POC would stand out.
- **Every change to the owner's plan in this report is a proposal, not a decision.** They are all collected in the "Proposals to decide" table near the end.

**How to read the labels.** Every claim carries one of these tags:
- **[VP]** Verified production use: an independent source shows real use.
- **[OD]** Officially documented capability: the vendor's or project's own docs say it works. This does not prove real-world use.
- **[EXP]** Experimental project: a preview, beta, pilot or research.
- **[COM]** Personal or community project, or a blog, forum or vendor marketing post.
- **[OWN]** Own recommendation: my reasoning, not a sourced fact.
- **Not verified**: I looked and found no evidence.

GitHub stars are never used as proof.

**Bottom line.** The POC should be built as one event-driven workflow in Python with Postgres as its single shared memory. It needs only two required AI "workers" (a photo checker and a note reader), and both run on a free local model. Strong code-level guards handle duplicates, stale data, retries and approvals. Choosing a multi-agent framework is the least important decision. Measuring speed and accuracy on the real laptop and the real 50 photos matters most.

---

## 1. How housekeeping actually works, by hotel size

### The core loop is the same everywhere

A guest leaves and the room becomes **Dirty**. A housekeeper cleans it and marks it **Clean**. An inspector may check it and mark it **Inspected**. The front desk then sells or assigns it. Big hotel systems all follow this pattern, but the details differ:

- **Oracle OPERA Cloud** has housekeeping statuses including Clean, Dirty, Pickup, Inspected, Out of Order and Out of Service. **Inspected is optional** and switched on per hotel. **[OD]** ([OPERA 24.3](https://docs.oracle.com/en/industries/hospitality/opera-cloud/24.3/ocsuh/c_housekeeping_room_management.htm))
- **Out of Order (OOO) and Out of Service (OOS) are different.** An OOO room is removed from sellable inventory, for example after a burst pipe. An OOS room stays in inventory but should not be given out unless needed, for example because of a broken lamp. **[OD]** ([OPERA statuses](https://docs.oracle.com/cd/E81346_01/doc.183/e81527/c_housekeeping_room_statuses.htm)) Oracle's integration API (OHIP) updates them through separate calls. **[OD]** ([OHIP](https://docs.oracle.com/en/industries/hospitality/integration-platform/hsooo/t_workflow_updating_housekeeping_room_status.htm))
- **Mews** can switch rooms to Dirty automatically, for example at check-out. **[OD]** ([Mews connector API](https://docs.mews.com/connector-api/use-cases/housekeeping))
- **Cloudbeds** also treats Inspected as optional. **[OD]** ([Cloudbeds API](https://developers.cloudbeds.com/reference/post_posthousekeepingstatus-2)) It sets occupied rooms to Dirty automatically after 2 AM. **[OD]** ([Cloudbeds help](https://myfrontdesk.cloudbeds.com/hc//articles/25695101078427))

This means the PMS (property management system, the hotel's main booking software) may change a room's status *on its own*. The POC must accept those changes and record where each one came from. Otherwise it will fight the PMS. **[OWN]**

### Inspection is common but not universal

- Some hotels use **"self-inspecting" housekeepers**. Job ads exist for this role. **[COM]** ([ZipRecruiter](https://www.ziprecruiter.com/Jobs/Housekeeper-Self-Inspector/2))
- Spot-check rates come only from vendor guesses:
  - SafetyCulture says 20–30% of rooms, with no source. **[COM]** ([SafetyCulture](https://safetyculture.com/topics/hotel-management/hotel-housekeeping-standards))
  - OXmaint says 8–12%. **[COM]** ([OXmaint](https://oxmaint.com/industries/hospitality/housekeeping-quality-inspection-random-sampling-cmms-guide))
  - No independent industry figure was found: **Not verified**.
- The plan's rule R2 asks for a photo of every room. That is **not an industry norm**, so it should be a per-hotel setting. **[OWN]** *(proposal / to decide)*

### Arrivals drive priority

- OPERA has a **Queue Rooms** list. When a guest arrives early, the front desk queues the room so housekeeping cleans it first. **[OD]** ([OPERA 24.2](https://docs.oracle.com/en/industries/hospitality/opera-cloud/24.2/ocsuh/t_arrivals_in-house_adding_reservation_to_queue.htm), [OPERA 26.2 mobile](https://docs.oracle.com/en/industries/hospitality/opera-cloud/26.2/ocsuh/c_pwa_queue_rooms.htm))
- Room readiness is a real pain point. In a 2016 poll of 285 travellers, only 23% of mobile check-in users said their room was always ready. **[COM]**, small and old ([Hospitality Technology](https://www.hospitalitytech.com/hospitalitypulse-poll-23-travelers-using-mobile-check-never-found-their-room-ready-time-arrival))

### Cleaning, turndown and workload

- **A departure clean takes about 43 minutes.** **[COM]** ([CleanLink](https://www.cleanlink.com/news/article/Providing-The-Cleanliness-Hotel-Guests-Expect--23228)) Minutes per room depend on hotel size and star level. **[COM]** ([Hospitality Net 2019](https://www.hospitalitynet.org/opinion/4092044.html))
- **Many hotels now clean stayover rooms only on request** (opt-in daily cleaning). **[COM]** ([Hospitality Net 2021](https://www.hospitalitynet.org/news/4105699.html))
- **Turndown matters mainly in luxury hotels.** **[COM]** ([Mews blog](https://www.mews.com/en/blog/hotel-turndown-service)) In one survey, only 11% of guests wanted it. **[COM]** ([Lodging](https://lodgingmagazine.com/dont-turndown-what-guests-want/))
- **Workload is measured in different ways:**
  - Optii uses "credits" per task. **[OD]** ([Optii FAQ](https://help.optiisolutions.com/housekeeping-operations-understanding-credits-faqs))
  - Unifocus uses labour standards. **[OD]** ([Unifocus](https://www.unifocus.com/blog/what-is-labor-standards-based-scheduling-a-guide-for-hotel-operators))
  - Housekeepers typically clean about 15 rooms a day. A union study reported a 7.9% injury rate. **[COM]** union source ([UNITE HERE PDF](https://www.dir.ca.gov/dosh/doshreg/Controlling_Hazards_P_Vossenas.pdf))
- **Some places limit workload by law:**
  - Los Angeles city caps daily cleaning at 3,500 sq ft per worker in hotels with 60+ rooms. **[OD]** ([LAMC](https://codelibrary.amlegal.com/codes/los_angeles/latest/lamc/0-0-0-358736))
  - LA County has a similar rule for hotels with 40+ rooms from 1 April 2026. **[COM]**, law-firm summary ([Sheppard](https://www.sheppard.com/insights/blogs/wake-up-call-la-countys-hotel-worker-protection-ordinance-is-in-effect))
  - So the "workload limit" should be a setting (rooms, credits or square feet), not hard-coded. **[OWN]** *(proposal / to decide)*

### Maintenance, Do Not Disturb, linen and lost and found

- **Maintenance:** HotSOS (Amadeus) separates order types such as guest requests, maintenance and preventive work. **[OD]** ([HotSOS help](https://help.amadeus-hospitality.com/operations/service-optimization/content/service-orders.html))
- **DND (Do Not Disturb):** major chains require a welfare check after a DND sign has been up for 24–72 hours. **[COM]** ([One Mile at a Time](https://onemileatatime.com/hotels-are-changing-do-not-disturb-policies))
- **Linen:** the usual stock level ("par") is 4 sets per bed, plus an optional 5th. **[COM]** ([Lodging 2025](https://lodgingmagazine.com/how-many-linens-are-enough/))
- **Lost and found:**
  - Items are usually kept for 30–90 days. **[COM]** ([Roommaster](https://www.roommaster.com/blog/hotel-lost-found-procedure))
  - Small hotels use a logbook and a drawer; larger hotels go digital. **[COM]** ([Booking.com](https://www.booking.com/articles/hotel-lost-and-found.html))

### What changes with hotel size

Only the chain or portfolio row below is backed by a direct source:
- ALICE (Actabl) offers a multi-hotel view. **[OD]** ([Actabl](https://actabl.com/alice/))
- Arbor Lodging runs hotels under several brands. **[COM]** ([Hospitality Net](https://www.hospitalitynet.org/news/4105699.html))

The rest of the table is **[OWN]** inference from the sources above.

| Hotel size | Typical setup | What the POC must support |
|---|---|---|
| Small (under ~50 rooms, owner-run) | Clean/Dirty only, no inspector, paper or WhatsApp, logbook for lost items | Inspection off by default, simple phone screens, few roles |
| Medium (~50–200 rooms) | Supervisor or inspector, room boards, some PMS link | Inspection on, room assignment, maintenance tickets, PMS sync |
| Large (200+ rooms) | Inspectors, HotSOS-style task system, labour standards, unions | Workload limits, credits, audit trail, worker-data rules |
| Chains and management companies | Many hotels and brands, rolled-up reports | Per-hotel and per-brand rule sets, strict data separation between hotels |

### Workflow proposals from this section (all *proposal / to decide*, [OWN])

1. Store OOO and OOS as separate things.
2. Check what each PMS can do (a "capability check") before syncing.
3. Accept automatic Dirty changes from the PMS and record where each one came from.
4. Alert on mismatches between the POC and the PMS.
5. Make the workload limit type a setting.
6. Make the stayover cleaning policy a setting.
7. Add a DND welfare timer.
8. Decide who owns guest requests.
9. Add a shift handover summary.
10. Add a linen par level plus a discard log.
11. Send a "room ready" notice to the front desk.

These link to plan issues PI-03, PI-04, PI-07, PI-09, PI-15, PI-16 and PI-17.

---

## 2. The smallest sensible set of "agents"

### What the guidance says

- **Anthropic** separates *workflows* from *agents*. In a workflow, code fixes the steps. In an agent, an AI chooses the steps. Anthropic advises to "find the simplest solution possible". **[OD]** ([Building effective agents, 2024-12-19](https://www.anthropic.com/engineering/building-effective-agents))
- **Anthropic's multi-agent research system** used about **15x more tokens** than chat. It scored 90.2% higher on Anthropic's own internal test. Anthropic says multi-agent designs suit work that splits into independent parts, and are a poor fit when agents need to share context. **[OD]** ([Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)) Housekeeping shares context heavily: one room, one status, one shift.
- **Cognition** (makers of Devin) argues against multi-agent setups because context gets lost between agents. **[COM]** ([Cognition](https://cognition.com/blog/dont-build-multi-agents))
- **The MAST study** looked at 1,600+ multi-agent run records. It found 14 failure types in 3 groups, and said gains over single agents were "often minimal". **[EXP]** ([arXiv 2503.13657](https://arxiv.org/abs/2503.13657))
- **Microsoft:** "If you can write a function to handle the task, do that instead of using an AI agent." **[OD]** ([Microsoft Learn](https://learn.microsoft.com/en-us/agent-framework/overview/))
- OpenAI's and Google's equivalent guidance documents were not checked: **Not verified**.

### Re-classifying the 12 planned agents

Under the definitions above, **none of the 12 is a true agent**. Each one either follows fixed rules or makes one AI call with a fixed output. Plan §5 already says only #3, #5 and #11 need AI. **[OWN]** *(proposal / to decide: merge them as below and call them "modules" or "workers" instead of "agents")*

| Plan agent(s) | Becomes | Type |
|---|---|---|
| #1 Assignment, #2 Priority, #4 Readiness | **Room Flow** | Code |
| #3 Inspection | **Photo Checker** + code pre-check (photo count, blur, size) | AI (vision) + code |
| #5 Damage | **Intake Reader** → Maintenance | AI (text/voice) + code |
| #6 Maintenance | **Maintenance** | Code |
| #7 Linen, #8 Supplies, #9 Laundry | **Stock** (one ledger of stock movements) | Code |
| #10 Performance, #12 Analytics | **Reports** (+ optional **Summary Writer**) | Code (+ optional AI) |
| #11 Lost & Found | **Lost & Found** (code + embeddings for matching) | Code + embedding model |

**Final count:**
- 1 orchestrator, written in code.
- 5 code modules: Room Flow, Maintenance, Stock, Reports and Lost & Found.
- 2 required AI workers: Photo Checker and Intake Reader.
- 1 optional AI worker: Summary Writer.

**[OWN]**

### Twelve-field specs for the parts that matter (all [OWN])

| Field | Orchestrator | Room Flow | Photo Checker (AI) | Intake Reader (AI) | Summary Writer (AI, optional) |
|---|---|---|---|---|---|
| 1. Name | Orchestrator | Room Flow | Photo Checker | Intake Reader | Summary Writer |
| 2. Responsibility | Route each event to the right module, in order | Assign rooms, set priority, decide readiness | Look at room photos, suggest pass/fail | Turn notes or voice text into a structured ticket | Write a short shift or daily summary |
| 3. Input | Stored events (PMS, staff app, timers) | Room state, arrivals, staff roster, rules | Photos + room checklist | Text (or speech-to-text output) + room list | Numbers produced by Reports |
| 4. Output | Jobs in the queue | Assignments, priorities, status changes | `{verdict: pass\|fail\|needs_review, issues:[{item, photo_id, note}], person_in_photo: bool}` | `{kind: damage\|supply\|lost_item\|guest_note\|repair_detail\|other, room, category, location, severity, summary, needs_review: bool}` | Plain text |
| 5. Tools | Database, queue | Database | Local vision model only | Local text model only | Local text model only |
| 6. Permissions | Create jobs; no business writes | Write room status. **Only `check_readiness()` may set Ready** | Read photos; write only its own suggestion | Write only a draft ticket | Write only draft text |
| 7. Can / can't | Can't call AI directly or skip steps | Can't be overruled by AI output | Can't set Ready, change stock or see guest names | Can't create work orders without review rules | Can't add numbers that are not in its input |
| 8. Talks to | All modules, through the database | Orchestrator, PMS adapter | Orchestrator only | Orchestrator only | Orchestrator only |
| 9. Activation | Every new event | Events: check-out, Clean, inspection result, arrival queue | Housekeeper taps "finished" | New note or voice message | End of shift / day |
| 10. Verification | Hop counter and loop cap | Database constraints, version check | Code checks the schema; IDs and photo IDs must exist; human reviews fails and unsure cases | Code checks enums and that the room exists; low-confidence results go to a human | Code checks every number in the text appears in the input |
| 11. On failure | Retry with backoff, then dead-letter list | Transaction rolls back; alert | Timeout or model error → `needs_review`, **never pass** | Save raw text; mark `needs_review` | Skip the summary; show the plain report |
| 12. Human approval | Not needed | For overrides (with a reason) | Supervisor decides on fail or unsure | Supervisor confirms damage tickets | None; it is informational |

The other modules can be written up in a shorter form:
- **Maintenance** opens, assigns and closes tickets and can set OOO or OOS.
- **Stock** records every linen or supply movement in one ledger.
- **Reports** runs fixed SQL queries.
- **Lost & Found** logs items and uses embeddings (number fingerprints of text or images) to suggest matches. A human confirms every match.

Logging needs only two things. One `ai_calls` table records every AI request and answer. The jobs table doubles as the record of each "agent run". **[OWN]**

---

## 3. How to run the agents: options compared

Plain explanations of the terms used below:
- **Orchestration** means the thing that decides what runs next.
- **Durable execution** means a workflow that survives a crash and continues where it stopped.
- **HITL** (human-in-the-loop) means pausing for a person to approve.

### Patterns to use and to avoid ([OWN], based on the guidance in §2)

- **Use:**
  - A code router.
  - Specialist single AI calls.
  - A code verifier plus human review.
  - HITL stored as a database status.
  - Postgres as the shared memory and as the task queue.
  - Event-driven triggers.
  - Steps that run one after another inside a room but in parallel across rooms.
  - A priority column.
- **Avoid for now:**
  - An AI "supervisor" that picks which agent runs.
  - Planner/executor loops.
  - Agents messaging each other.
  - An AI deciding who to delegate to.

### Seven options

Versions were checked on GitHub or PyPI on 2026-12-07.

| Option | Licence, version | Strengths | Weaknesses | Evidence |
|---|---|---|---|---|
| **(a) Plain Python + Postgres** (+ Pydantic AI for typed AI calls) | Free | Simplest; every step visible; Ollama works through its OpenAI-style `/v1` endpoint | You write retries yourself | **[OD]** ([Pydantic AI + Ollama](https://pydantic.dev/docs/ai/models/ollama/)) |
| **(b) LangGraph** | MIT, 1.2.25 (2026-12-01) | Graphs, pause-for-human via `interrupt()` | `interrupt()` needs a checkpointer (saved state store); more concepts to learn | **[OD]** ([docs](https://docs.langchain.com/oss/python/langgraph/interrupts)). Klarna and others are named by the vendor only: **[COM]**, independent check **Not verified** ([Klarna](https://blog.langchain.com/customers-klarna), [LangChain blog](https://blog.langchain.com/is-langgraph-used-in-production)) |
| **(c) CrewAI** | MIT, 1.15.50 | Quick "crew" demos | Hides prompts; webhook-based human approval is **Enterprise only** (paid) | **[OD]** ([CrewAI HITL](https://docs.crewai.com/en/learn/human-in-the-loop)) |
| **(d) Microsoft Agent Framework** (AutoGen's successor) | MIT, python-1.26.0; 1.0 GA 2026-04-03 | Workflows plus agents, backed by Microsoft | Ollama package still beta | **[OD]** ([Microsoft devblog](https://devblogs.microsoft.com/agent-framework/microsoft-agent-framework-version-1-0/)). AutoGen is retired, so do not start on it. **[COM]** ([VentureBeat](https://venturebeat.com/orchestration/microsoft-retires-autogen-and-debuts-agent-framework-to-unify-and-govern)) |
| **(e) Pydantic AI** | MIT, v2.79.0 | Typed outputs, many model providers, plugs into 10 durable-execution engines | Not a full workflow engine by itself | **[OD]** ([durable execution](https://pydantic.dev/docs/ai/integrations/durable_execution/overview/)) |
| **(f1) Temporal** | MIT; server v1.33.0 (2026-12-01; an older note said 1.32.2) | Strongest durable workflows | Heavy: extra server and database; steep learning curve | **[OD]** ([deployment](https://docs.temporal.io/self-hosted-guide/deployment)). Replit case study is vendor-published: **[COM]** ([Temporal](https://temporal.io/resources/case-studies/replit-uses-temporal-to-power-replit-agent-reliably-at-scale)) |
| **(f2) DBOS** | MIT, 3.7.0 | Durable workflows stored **in your own Postgres**; no extra server | Newer, smaller community | **[OD]** ([DBOS architecture](https://docs.dbos.dev/architecture)) |
| **(f3) Hatchet** | MIT, py/2.0.2 | Queue plus durable runs | Needs its own server | **[OD]** ([self-hosting](https://docs.hatchet.run/self-hosting)) |

Also current, but not a better fit here: Procrastinate 3.12.0, OpenAI Agents SDK 0.26.2 and Google ADK 2.16.0.

**Learning curve, easiest first [OWN]:** (a) < (e) < DBOS < LangGraph ≈ MS Agent Framework < CrewAI (because it hides the prompts) < Temporal.

### Recommendation [OWN] *(proposal / to decide)*

1. **Start with (a) plain Python + Postgres, using Pydantic AI for the 2–3 AI calls.** This keeps every step readable for a solo builder.
2. **Add DBOS only if hand-written retries become painful.** It runs on the same Postgres, so it adds no new server.
3. **Skip CrewAI, AutoGen and Temporal for the POC.** Use LangGraph only if a real AI loop is ever needed, such as a manager chat assistant.

### MCP and A2A (agent connection standards)

- **MCP** (Model Context Protocol) lets an AI app call outside tools. **A2A** (Agent2Agent) lets agents from different vendors talk to each other.
- Current status:
  - MCP spec 2026-07-28; Python SDK 2.3.0 (MIT). **[OD]**
  - Both are now under the Linux Foundation's Agentic AI Foundation, formed 2025-12-09. **[OD]** ([Linux Foundation](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation))
  - A2A reached v1.0.0 on 2026-03-12. **[OD]** ([A2A releases](https://github.com/a2aproject/A2A/releases)) The Linux Foundation says 150+ organisations back it. **[COM]**, press release ([Linux Foundation](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year))
- **Neither is needed for the POC**, because all parts live in one program. A read-only MCP server for managers could come later. **[OWN]** *(proposal / to decide)*

---

## 4. The 15-step lifecycle and how to stop things going wrong

### The lifecycle [OWN]

| # | Step | What happens | Main guard |
|---|---|---|---|
| 1 | Receive | PMS webhook, staff app action or timer arrives | Store the raw event first, then reply "OK" |
| 2 | Validate | Check the shape, the hotel and the user | Reject bad input early |
| 3 | Dedupe | Skip events already seen | Unique key in the database |
| 4 | Classify | Code decides the event type | Fixed list of types |
| 5 | Plan | Code picks the next module(s) | Hop counter, so loops stop |
| 6 | Permissions | Check role and hotel | Row-level security |
| 7 | Run tools | Code first, then cache, then AI | AI output is only a suggestion |
| 8 | Verify | A *different* component checks the result | Schema, IDs and number checks |
| 9 | Human approval | Supervisor approves when needed | Approval is tied to the record version; approver ≠ requester |
| 10 | Apply | One database transaction: lock, write, outbox, audit | All or nothing |
| 11 | Notify | Live update to screens; outbox → PMS | Retry-safe sending |
| 12 | Retries | Failed jobs retry with backoff | Max attempts, then dead-letter list |
| 13 | Escalate | Stuck or dead jobs alert a human | Timers |
| 14 | Record | Audit log and AI-call log | Append-only |
| 15 | Learn | Weekly review | Agreement rate, override rate, dead jobs, cost per room |

### Failure-prevention guide

**Duplicates** (the same event processed twice):
- Use **idempotency keys**, a unique ID per request so a repeat is ignored. **[OD]** ([Stripe blog](https://stripe.com/blog/idempotency), [Stripe API](https://docs.stripe.com/api/idempotent_requests))
- The **transactional outbox** pattern saves outgoing messages in the same transaction as the change. The relay that sends them may still send twice, so receivers must handle repeats. **[COM]** ([microservices.io](https://microservices.io/patterns/data/transactional-outbox.html))
- `SKIP LOCKED` lets many workers take jobs without taking the same one. **[OD]** ([PostgreSQL](https://www.postgresql.org/docs/current/sql-select.html))
- AWS warns against retrying calls that are not safe to repeat. **[COM]** ([AWS Builders' Library](https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter))
- **Own design [OWN]:**
  - Add `UNIQUE(hotel_id, pms_source, external_event_id)` with `ON CONFLICT DO NOTHING`.
  - Keep a `processed_events` table.
  - Add a partial unique index that allows one open cleaning task per room per day.
  - Give every app action a `client_action_id`.

**Hallucination** (the AI makes things up):
- Structured outputs force the *shape* of the answer, not its *truth*. **[OD]** ([Claude docs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs))
- Models are overconfident when they rate their own certainty. In one study, confidence scores separated right from wrong answers only slightly better than chance (AUROC 0.522–0.605). **[EXP]** ([arXiv 2306.13063](https://arxiv.org/abs/2306.13063); see also [arXiv 2207.05221](https://arxiv.org/abs/2207.05221))
- **[OWN]:**
  - Check every enum value and ID against the database.
  - Give the AI an "insufficient data" way out.
  - Set thresholds using the 50-photo set, not the model's own confidence.

**Stale data** (acting on an old view of a room):
- Version counters detect conflicting edits. **[OD]** ([PowerSync](https://docs.powersync.com/handling-writes/custom-conflict-resolution))
- **[OWN]:**
  - Add a `version` number to each row and update with `WHERE version = expected`.
  - Lock the row (`SELECT ... FOR UPDATE`) during the readiness check.
  - Store the record version with each approval.
  - Build the AI cache key from input + model + prompt version.

**Loops** (modules triggering each other forever):
- Circuit breaker pattern: stop calling a failing service for a while. **[COM]** ([Martin Fowler](https://martinfowler.com/bliki/CircuitBreaker.html))
- **[OWN]:**
  - Allow 1 AI call plus 1 repair retry.
  - Pass `causation_id` and `hop_count` along with each event.
  - Cap re-cleaning at 2 rounds.
  - Set a per-hotel daily AI limit.
  - Add breakers for the AI service and the PMS.

**Self-approval and excessive power:**
- OWASP lists "excessive agency" as a top AI risk. **[OD]** ([OWASP LLM06](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/))
- Postgres row-level security needs `FORCE ROW LEVEL SECURITY`, or table owners bypass it. **[OD]** ([PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html))
- Separation of duty is a standard control. **[OD]** ([NIST](https://csrc.nist.gov/glossary/term/separation_of_duty))
- **[OWN]:**
  - Add a database rule that the approver must not be the requester.
  - For PI-07 (supervisor override): require a reason, flag the room "unreviewed", and report the override rate per person. *(proposal / to decide)*

**Retries:**
- Retries multiply. 5 layers × 3 retries each can create 243x the load. **[COM]** ([AWS Builders' Library](https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter))
- Google SRE describes how retries cause cascading failures. **[COM]** ([SRE book](https://sre.google/sre-book/addressing-cascading-failures/))
- A dead-letter queue holds messages that keep failing. **[OD]** ([AWS SQS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html))
- **[OWN]:**
  - Use one `jobs` table with `attempts`, `max_attempts`, `next_run_at`, `last_error`, `locked_until` and a `status` of pending, running, done or dead.
  - Before retrying a PMS write, read the PMS first, in case the first try actually worked.

**Human waits:**
- **[OWN]:** an `approvals` table plus an append-only `audit_log`. Waiting in a database row needs no workflow engine.
- Temporal is the heavy alternative. Its server is MIT. **[OD]** ([Temporal README](https://raw.githubusercontent.com/temporalio/temporal/main/README.md))

**Offline clashes (PI-05)** (two phones edit the same room while offline):
- PowerSync advises recording conflicts rather than silently picking a winner. **[OD]** ([PowerSync](https://docs.powersync.com/handling-writes/custom-conflict-resolution))
- "Last write wins" loses data. **[COM]** ([Kinda Technical](https://kindatechnical.com/mobile-app-fundamentals/conflict-resolution.html))
- **[OWN]:** use version numbers to *detect* clashes and timestamps only to *order* them. Show real clashes to a supervisor.

**Tracing** (seeing what happened):
- The OpenTelemetry standard for AI calls is still marked "Development". **[OD]** ([OTel GenAI](https://opentelemetry.io/docs/specs/semconv/gen-ai/))
- **Langfuse** is MIT except its "ee" folder. Server-side masking is a paid feature. **[OD]** ([GitHub](https://github.com/langfuse/langfuse), [licence](https://langfuse.com/self-hosting/license-key))
- **Phoenix** uses the Elastic License 2.0, which is not OSI open source. **[OD]** ([GitHub](https://github.com/Arize-ai/phoenix))
- **[OWN]:** for the POC, the `ai_calls` and `audit_log` tables are enough. Add Langfuse later if needed. *(proposal / to decide)*

---

## 5. Free stack, hosting, local AI, testing, security and privacy

### Backend stack (versions as of 2026-12-07)

- **Backend:** FastAPI 0.165.2, SQLAlchemy 2.1.10, Alembic 1.20.1, Pydantic 2.14.4, psycopg 3.3.9.
- **Frontend:** React 19.3.1, Vite 8.4.1, Tailwind 4.3.5, vite-plugin-pwa 2.0.0, Dexie 4.4.7 (offline storage in the browser).
- **Database:**
  - PostgreSQL 19.0 came out 2026-11-19, and 18.7 is the latest 18.x patch. **[OD]** ([PostgreSQL versions](https://www.postgresql.org/versions.rss))
  - pgvector v0.8.7 adds similarity search for Lost & Found.
- **Redis has changed licence.** Redis 8.12.1 is under RSAL/SSPL/AGPL. **[OD]** ([redis.io](https://redis.io/legal/licenses/)) The fully open fork is **Valkey 9.2.1** (BSD-3). If a cache is ever needed, Valkey is the free default. **[OWN]**
- **MinIO is no longer maintained** as open source. **[OD]** ([MinIO README](https://raw.githubusercontent.com/minio/minio/master/README.md); [InfoQ](https://www.infoq.com/news/2025/12/minio-s3-api-alternatives))
  - Free alternatives: Garage (AGPL), SeaweedFS and RustFS (Apache).
  - Cloud free tiers: Cloudflare R2 10 GB ([pricing](https://developers.cloudflare.com/r2/pricing/)), Backblaze B2 10 GB and Oracle 20 GB. **[OD]**
- **The job queue can live inside Postgres:**
  - Procrastinate ([docs](https://procrastinate.readthedocs.io/en/stable/discussions.html)).
  - PgQueuer 2.3.1, MIT ([PyPI](https://pypi.org/project/pgqueuer/)).
  - **[OD]** for both.
- **Live screen updates:**
  - Postgres `LISTEN/NOTIFY` feeds Server-Sent Events (SSE, a one-way live stream from server to browser). FastAPI supports SSE. **[OD]** ([FastAPI](https://fastapi.tiangolo.com/tutorial/server-sent-events/))
  - NOTIFY messages must be under 8,000 bytes and are **not stored** for listeners that are offline. **[OD]** ([PostgreSQL NOTIFY](https://www.postgresql.org/docs/current/sql-notify.html)) So phones must re-read state when they reconnect. **[OWN]**

**Recommended POC stack [OWN] *(proposal / to decide)*:**
- 3 containers: `db` (Postgres 18 + pgvector), `api` (FastAPI) and `worker` (Procrastinate or PgQueuer jobs).
- NOTIFY → SSE for live screens.
- Photos on local disk.
- **Drop for now:** Redis, Celery, Temporal, MinIO, Keycloak and sync engines. This changes plan §6, which lists Redis.

### Hosting at ₹0

| Option | Free limits | Catch | Label |
|---|---|---|---|
| Own laptop + **named** Cloudflare Tunnel | No cost | Laptop must stay on. Quick (unnamed) Tunnels **do not support SSE** ([Cloudflare](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/)) | [OD] |
| Supabase | 500 MB database, Mumbai region | Pauses after 1 week of inactivity ([pricing](https://supabase.com/pricing)) | [OD] |
| Neon | Free Postgres | Sleeps after 5 min; no Mumbai region ([pricing](https://neon.com/pricing)) | [OD] |
| Render | Free web service | Free Postgres expires after 30 days ([docs](https://render.com/docs/free)) | [OD] |
| Railway | $5 trial credit | Not permanently free ([docs](https://docs.railway.com/reference/pricing/free-trial)) | [OD] |
| Fly.io | — | Card required ([pricing](https://docs.fly.io/about/pricing)) | [OD] |
| Oracle Cloud Always Free (A1) | 2 OCPU / 12 GB RAM | Idle machines can be reclaimed ([Oracle](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)) | [OD] |
| Google Cloud e2-micro | Always free | US regions only ([Google](https://docs.cloud.google.com/free/docs/free-cloud-features)) | [OD] |

**[OWN]:** use the laptop plus a named Cloudflare Tunnel for the POC. Move to Oracle A1 only if the system must always be on. *(proposal / to decide, plan §10)*

### Phone app (PWA) limits

- **Background Sync** (sending queued actions when the signal returns) does **not** work on Safari, iOS or Firefox. **[OD]** ([caniuse](https://caniuse.com/background-sync); [Workbox](https://developer.chrome.com/docs/workbox/modules/workbox-background-sync))
  - So the app must also retry when it opens or regains focus. **[OWN]**
- **iOS push notifications** only work if the app is added to the Home Screen. **[OD]** ([WebKit](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/))
- RxDB's IndexedDB storage is a paid "Pro" feature. **[OD]** ([RxDB](https://rxdb.info/premium/)) Dexie (free) is the better default. **[OWN]**

### Login

- Keycloak needs about 1,250 MB of RAM. **[OD]** ([Keycloak sizing](https://www.keycloak.org/high-availability/multi-cluster/concepts-memory-and-cpu-sizing))
- authentik needs about 2 GB. **[OD]** ([authentik](https://docs.goauthentik.io/install-config/install/docker-compose/))
- On a laptop with about 5 GB free, both are heavy. **[OWN]:** use simple built-in login (hashed passwords plus session tokens) for the POC. *(proposal / to decide)*

### Free local AI models

Hardware:
- Intel i5-10400: 6 cores, AVX2 but no AVX-512.
- 23 GiB RAM, but often only about 5 GiB free.
- Intel UHD 630 integrated graphics, and no NVIDIA GPU.

**Runtimes:**
- **Ollama** v0.40.21 is the easiest. It can force JSON that matches a schema, including with images. **[OD]** ([releases](https://github.com/ollama/ollama/releases), [structured outputs](https://docs.ollama.com/capabilities/structured-outputs))
- **llama.cpp** `llama-server` (MIT) gives more control. **[OD]** ([server docs](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md))
- **OpenVINO** 2026.5.0 is the only realistic way to use the UHD 630. Treat it as a later speed-up. **[OD]** ([GitHub](https://github.com/openvinotoolkit/openvino))
- **vLLM** recommends AVX-512 for CPU use, so it is a poor fit here. **[OD]** ([vLLM CPU](https://docs.vllm.ai/en/latest/getting_started/installation/cpu.html))
- **LM Studio** is closed-source. **[OD]** ([terms](https://lmstudio.ai/terms))

**Models (Apache-2.0, free for business use):**
- **Qwen3.5-4B** handles text and images. **[OD]** ([model card](https://huggingface.co/Qwen/Qwen3.5-4B))
- **Gemma 4 E2B/E4B** handles text, images and up to 30 seconds of audio. **[OD]** ([model card](https://gemma.ai/models/gemma-4/model-card/))

**Speed:**
- On an *unnamed* laptop i5 with Ollama, measured speeds were: Gemma 4 E2B about 9.9 tokens/sec, Phi 4 Mini 6.9 tokens/sec and 7B models about 4.1 tokens/sec. **[COM]** ([It's FOSS, 2026-05-15](https://itsfoss.com/testing-local-llms-without-gpu))
- No published speed exists for the i5-10400 itself: **Not verified**.
- **[OWN] estimate:** about 15–25 seconds per JSON answer for a 2–4B model, plus time to read the image. That is tight for the 30-second photo target in plan §9. Models of 8B and up will likely miss it.

**Photo-checking accuracy is the biggest unknown:**
- Vision-language models were not "decision-aware" on a hotel inspection test without fine-tuning. **[EXP]** ([Hospitality-VQA, arXiv 2603.07868](https://arxiv.org/abs/2603.07868))
- Room image datasets lean toward tidy rooms. **[EXP]** ([arXiv 2509.22628](https://arxiv.org/pdf/2509.22628))
- On industrial inspection, these models did worse than a simple trained image classifier (ResNet). **[EXP]** ([arXiv 2508.01921](https://arxiv.org/abs/2508.01921))
- No source measures small models on "is the bed made / is there damage". The 80% target is **unknown until tested**.

**Detecting people in photos (PI-11):**
- Ultralytics YOLO is **AGPL**. That licence requires sharing source code if the software is offered as a service. **[OD]** ([Ultralytics licence](https://www.ultralytics.com/license))
- Free alternatives:
  - MediaPipe object detector **[OD]** ([Google](https://developers.google.com/edge/mediapipe/solutions/vision/object_detector)).
  - RF-DETR (Apache) **[COM]** ([Roboflow](https://blog.roboflow.com/rf-detr-vs-alternatives/)).
  - Moondream **[OD]** ([model card](https://huggingface.co/vikhyatk/moondream2)).

**Speech-to-text (PI-12):**
- **whisper.cpp** (MIT) runs on CPU. **[OD]** ([GitHub](https://github.com/ggml-org/whisper.cpp))
- **Vosk** has Hindi models with a word error rate of about 13–15%. **[OD]** ([Vosk models](https://alphacephei.com/vosk/models))
- Browser speech recognition may send audio to a remote server. That conflicts with privacy. **[OD]** ([MDN](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition))

**Embeddings (PI-13):**
- Qwen3-Embedding-0.6B for text. **[OD]** ([model card](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B))
- SigLIP 2 for images. **[OD]** ([model card](https://huggingface.co/google/siglip2-base-patch16-224))

**Free cloud AI (fallback only):**

| Service | Catch | Label |
|---|---|---|
| Google Gemini free tier | **Your content may be used to train Google's models** | [OD] ([terms](https://aistudio.google.com/docs/terms)) |
| Groq | Free tier with limits | [OD] ([data policy](https://console.groq.com/docs/your-data)) |
| OpenRouter free models | 50 requests a day | [OD] ([limits](https://openrouter.ai/docs/api-reference/limits)) |
| Cloudflare Workers AI | 10,000 "neurons" a day (about 243 minutes of Whisper) | [OD] ([pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)) |
| GitHub Models | Retired | [OD] ([GitHub docs](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models)) |

**Paid option note:**
- Anthropic's Claude models (named in the plan) are paid, and so is Claude prompt caching. **[OD]** ([Claude docs](https://platform.claude.com/docs/en/build-with-claude/prompt-caching))
- A paid model would likely be more accurate on photos. That is **Not verified** for this task.
- The free route is to keep the AI gateway "OpenAI-compatible". Then switching between local Ollama and any cloud model means changing only a URL. **[OWN]**

**Default AI plan [OWN] *(proposal / to decide, plan §10 decision 4)*:**

> **Owner decision D-005 (2026-12-07):** do not install Ollama and do not run a speed test or benchmark. The text below is kept as research only. It is not a step to do.

- Run Ollama with Qwen3.5-4B, thinking mode off, behind an OpenAI-compatible adapter. Keep the plan's "fake mode" for tests.
- Use a cloud fallback only for photos with no people and no guest details.
- **First step (blocked by D-005 — do not do it):** time `qwen3.5:4b` and `gemma4:e4b` on the i5-10400 with 10 room photos and 10 voice notes. Record seconds per photo and agreement with a human.

### Testing

**AI evaluation tools:**
- **promptfoo** (MIT). OpenAI has announced it will acquire it. **[OD]** ([GitHub](https://github.com/promptfoo/promptfoo), [OpenAI](https://openai.com/index/openai-to-acquire-promptfoo/))
- **DeepEval** (Apache). **[OD]** ([GitHub](https://github.com/confident-ai/deepeval))
- **Inspect AI** (MIT, UK AI Security Institute). **[OD]** ([GitHub](https://github.com/UKGovernmentBEIS/inspect_ai))
- Using an AI to grade an AI ("LLM-as-judge") has known biases. Prefer human labels. **[EXP]** ([arXiv 2306.05685](https://arxiv.org/abs/2306.05685))

**Other free test tools:**
- Schemathesis for API fuzzing ([GitHub](https://github.com/schemathesis/schemathesis)).
- Hypothesis stateful tests for status rules ([docs](https://hypothesis.readthedocs.io/en/latest/stateful.html)).
- Playwright offline mode for the phone app ([docs](https://playwright.dev/docs/api/class-browsercontext)).
- Locust (MIT) for load tests ([GitHub](https://github.com/locustio/locust)). k6 is AGPL ([GitHub](https://github.com/grafana/k6)).
- All **[OD]**.

**Fifty photos is a small test set.** The table shows the 95% "Wilson" confidence range, which is the likely true accuracy. **[OWN]**, standard statistics.

| Correct / total | Likely true accuracy (95%) |
|---|---|
| 40 / 50 (80%) | 67.0% – 88.8% |
| 45 / 50 (90%) | 78.6% – 95.7% |
| 80 / 100 | 71.1% – 86.7% |
| 160 / 200 | 73.9% – 85.0% |
| 320 / 400 | 75.8% – 83.6% |

So 40/50 does **not** prove 80%. About 61 photos give ±10 points, and about 246 give ±5. **[OWN] *(proposal / to decide, plan §9)*:**
- Treat 50 photos as a first screen, not proof.
- Have two people label each photo and measure how often they agree (Cohen's kappa).

### Security

**Free scanners:**
- Bandit and Semgrep CE check Python code.
- Trivy checks containers.
- gitleaks finds leaked secrets.
- pip-audit checks Python dependencies.
- OWASP ZAP tests the running app.
- All **[OD]**.

| Risk (OWASP) | Control | Test |
|---|---|---|
| Prompt injection (LLM01 / ASI01) ([OWASP](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)) | AI can only return a typed suggestion | Red-team set of 20–50 attack strings |
| Excessive agency (LLM06) | No AI path can reach `set_room_ready` | Automated test that walks every code path |
| Unsafe output handling | Escape all AI text before display | UI test with HTML/script input |
| Sensitive data disclosure | No guest names in AI requests | Check AI-call logs |
| Over-trust in AI (Agentic ASI09) ([OWASP Agentic](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agent)) | Always show the photo and issues next to the verdict | Review screen check |
| Unbounded cost or load | Per-hotel AI limits, timeouts | Load test |
| Cascading failures | Retry caps, breakers, dead-letter list | Replay recorded events |
| Broken object-level authorisation (API1) ([OWASP API](https://owasp.org/API-Security/)) | Row-level security with FORCE | Call each endpoint using a second hotel's IDs |

All controls and tests are **[OWN]**, mapped to the [OWASP LLM Top 10](https://genai.owasp.org/llm-top-10/).

### Privacy and worker fairness

**India (DPDP Act and Rules 2025):**
- Obligations phase in up to about 13 May 2027. **[OD]** ([PIB](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf))
- Penalties reach ₹250 crore (security failures) and ₹200 crore (breach-notice failures). Breaches must be reported within 72 hours. **[COM]**, law-firm summary ([Legal500](https://www.legal500.com/intelligence/india/privacy/a-closer-look-at-the-dpdp-rules-2025))
- Logs must be kept at least 1 year. **[COM]** ([Mondaq](https://www.mondaq.com/india/data-protection/1706890/a-closer-look-at-the-dpdp-rules-2025))
- Employment is a "legitimate use" under section 7. **[OD]** ([DPDP Act](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf))

**Europe (GDPR):**
- Employee consent is generally not valid because of the power imbalance. **[COM]** ([Hunton on WP29 Opinion 2/2017](https://www.hunton.com/privacy-and-cybersecurity-law-blog/article-29-working-party-releases-opinion-on-data-processing-at-work))
- The hotel is the "controller" (it decides) and the platform is the "processor" (it acts on the hotel's behalf). **[OWN]**

**EU AI Act:**
- Systems that allocate tasks or monitor workers are listed as high-risk (Annex III 4(b)). **[OD]** ([Annex III](https://artificialintelligenceact.eu/annex/3/))
- The deadline appears to move to 2 Dec 2027, but this is provisional. **[COM]** ([Gibson Dunn](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/))

**Data-handling rules [OWN] *(proposal / to decide; extends plan §8)*:**

| Data | Rule |
|---|---|
| Guest names | Never sent to any AI |
| Voice notes | Delete audio after transcription; keep text |
| Photos | Rooms only; detect and delete photos with people (PI-11); keep 90 days |
| Staff performance (PI-09) | No GPS; show the formula to staff; no automatic discipline |
| Logs | Keep at least 1 year |

**Why worker fairness matters here:**
- Housekeepers have pushed back on task-assignment apps:
  - HotSOS at a Philadelphia Marriott, 2018. **[VP]**, news report ([Inquirer](https://www.inquirer.com/philly/news/hotel-housekeepers-schedules-app-marriott-union-hotsos-20180702.html))
  - The Las Vegas union got GPS tracking turned off. **[COM]** ([Fortune](https://fortune.com/longform/unions-workplace-technology/))
  - US Senate testimony from UNITE HERE. **[OD]** ([Senate HELP](https://www.help.senate.gov/download/aramayo-testimonypdf))
  - 2026 reporting says an AI-driven app makes the job harder. **[COM]** ([Marketplace, 2026-05-14](https://www.marketplace.org/story/2026/05/14/hotel-housekeepers-say-aidriven-app-makes-job-tougher), [Proof News](https://proofnews.org/hotel-housekeepers))
- Academic work describes similar effects. **[EXP]** ([CMU research via NSF](https://par.nsf.gov/servlets/purl/10464185))
- Show workers how assignments are made, and let supervisors adjust them. **[OWN]**

### Competitors and test systems

**Vendors:**
- What vendors actually run today is rules plus single AI features.
- Mews' operations agents are still a vision. **[COM]** ([Mews press](https://www.mews.com/en/press/agentic-ai-mews-report))
- Yanolja's AI Concierge has 8 agents, including housekeeping, in preview at 1,000+ Indian hotels, with no published results. **[EXP]** ([PR Newswire](https://en.prnasia.com/releases/apac/yanolja-cloud-solution-introduces-ai-concierge-for-hotel-operations-544193.shtml))
- Quore + VSR added voice-to-task in June 2026. **[COM]** ([Hospitality Net](https://www.hospitalitynet.org/news/4132955/vsr-and-quore-integrate-agentic-ai-powered-voice-automation-into-hotel-operations))
- OPERA task sheets are rules-based. **[OD]** ([OPERA 25.4](https://docs.oracle.com/en/industries/hospitality/opera-cloud/25.4/ocsuh/c_tasksheets_task_sheets.htm))
- OPERA's mobile Task Companion is documented in 26.2. **[OD]** ([OPERA 26.2](https://docs.oracle.com/en/industries/hospitality/opera-cloud/26.2/ocsuh/t_task_companion_mobile_app_pwa.htm))
- Canary turns guest messages into tickets. **[OD]** ([Canary](https://www.canarytechnologies.com/products/hospitality-ai))
- OYO's Prism GM Agent does not cover housekeeping. **[COM]** ([MediaNama](https://www.medianama.com/2026/09/223-oyo-prism-ai-agent-hotel-operations/))

**Open source.** The earlier report's claim that there is "no open-source housekeeping product" is now **out of date**:
- **Kamra PMS** is a community project under Apache-2.0. It has a housekeeping phone screen, photo-on-finish, lost and found, laundry, an AI agent and 178 MCP tools. Production use is **Not verified**. **[COM]** ([GitHub](https://github.com/Kamra-PMS/kamra-pms))
- **QloApps** is OSL-3.0, v1.8.0. Its housekeeping module is a paid Webkul add-on. **[OD]** ([GitHub](https://github.com/Qloapps/QloApps), [Webkul](https://store.webkul.com/qloapps-housekeeping.html))
- **OCA hotel_housekeeping** is AGPL and Beta, for up to Odoo 16. **[OD]** ([Odoo Apps](https://apps.odoo.com/apps/modules/16.0/hotel_housekeeping))
- **HotelDruid** is AGPL, version 3.0.8. **[OD]** ([site](https://hoteldruid.com/))
- **HAIP** is Apache-licensed. **[COM]** ([GitHub](https://github.com/TelivityAI/haip))

**Verified production evidence:**
- Only HotSOS task assignment has independent evidence: Philadelphia Marriott (2018) and the Las Vegas Strip (2026). Most of it is worker complaints.
- CamCom's Vigil photo-inspection pilot had not started. **[COM]** ([report](https://completeaitraining.com/news/camcom-readies-vigil-ai-visual-inspection-tool-for-hotel/))
- Named-hotel results for AI assistants, predictive maintenance or demand-based staffing in housekeeping: **Not verified**.
- 91% of hotels still report manually. **[COM]** ([Hospitality Net 2026 index](https://www.hospitalitynet.org/report/4130590/the-2026-hotel-operations-index.html))

**Free PMS test systems (plan §10 decision 3):**

| PMS | Free test access | Label |
|---|---|---|
| Apaleo | Free developer sandbox + an MCP server | [OD] ([overview](https://apaleo.dev/guides/api/overview.html), [MCP](https://apaleo.dev/mcp/)) |
| Mews | Free self-service demo | [OD] ([docs](https://docs.mews.com/connector-api/operations/resources)) |
| Cloudbeds | Sandbox on request; API is a paid add-on on lower plans | [OD] ([sandbox](https://developers.cloudbeds.com/docs/request-your-sandbox), [API](https://www.cloudbeds.com/api/)) |
| Oracle OHIP | Billed even in sandbox | [OD] ([FAQ](https://docs.oracle.com/en/industries/hospitality/integration-platform/ohipu/c_faqs.htm)) |

**[OWN]:** start with Apaleo, then Mews, then Cloudbeds, and leave OHIP for last. Add a self-hosted QloApps or Kamra adapter for fully offline testing. *(proposal / to decide)*

---

## Proposals to decide

Nothing below is approved. Each item is **[OWN]** and changes or adds to the owner's plan.

| # | Proposal | Plan item affected |
|---|---|---|
| P1 | Merge the 12 agents into 1 orchestrator, 5 code modules and 2 required AI workers plus 1 optional; call them "modules" or "workers" | Plan §5, agent list |
| P2 | Plain Python + Postgres + Pydantic AI; DBOS only if needed; no CrewAI, AutoGen or Temporal | Orchestration choice |
| P3 | Drop Redis (use Postgres for the queue and live updates); Valkey if a cache is ever needed | Plan §6 |
| P4 | Drop MinIO and Keycloak for now; photos on local disk; simple built-in login | Plan §6 |
| P5 | Local Ollama + Qwen3.5-4B as the default AI instead of Anthropic; OpenAI-compatible adapter; cloud only as a privacy-safe fallback | Plan §10 decision 4 (open, names no provider); MASTER_PROMPT §9 (Anthropic adapter first). Note 2026-12-08: the plan's §10 decision 4 only lists "AI provider(s)" as open and names no provider; "Anthropic adapter first" comes from MASTER_PROMPT §9. |
| P6 | Laptop + named Cloudflare Tunnel for hosting; Oracle A1 if always-on is needed | Hosting |
| P7 | Apaleo sandbox first, plus a self-hosted QloApps or Kamra adapter | Plan §10 decision 3 |
| P8 | Treat the 50-photo test as a first screen; two labellers; aim for about 250 photos for a firm claim | Plan §9 |
| P9 | Override needs a reason, an "unreviewed" flag and an override-rate report; approver ≠ requester | PI-07 |
| P10 | Version numbers detect offline clashes; supervisor resolves real conflicts | PI-05 |
| P11 | Photo-per-room (R2) as a per-hotel setting | R2 |
| P12 | Workflow settings: OOO/OOS split, PMS capability check, PMS auto-dirty, mismatch alerts, workload limit type, stayover policy, DND timer, guest-request owner, handover summary, linen par + discard log, "room ready" notice | PI-03, 04, 09, 15, 16, 17 |
| P13 | People-in-photo detection with a non-AGPL model (MediaPipe or RF-DETR) | PI-11 |
| P14 | whisper.cpp for speech, Vosk for Hindi; no browser speech recognition | PI-12 |
| P15 | Staff metrics: no GPS, formula visible, no automatic discipline | PI-09, plan §8 |
| P16 | `ai_calls` and `audit_log` tables instead of a tracing product for the POC | Observability |
| P17 | Later: a read-only MCP server for managers | Future |

## What this means for the POC

The research points one way. Housekeeping is a shared-state, rule-heavy process. That is exactly where multi-agent AI systems add cost and failure modes without clear gains. The owner's own rule already sets the right boundary: AI never sets room status, numbers or stock. If that rule is kept strictly, the "agents" collapse into a small, testable workflow. Postgres guards it against duplicates, stale writes, loops and self-approval. AI is used only where reading a photo or a messy note truly needs it.

The real risks are not architectural. They are two numbers nobody has measured yet: how fast a 4B model answers on this i5-10400, and how often it agrees with a human on real room photos. Both can be measured in a day at ₹0. They should be measured before any framework, hosting or PMS decision is locked in.

> **Owner decision D-005 (2026-12-07):** do not install Ollama and do not run a speed test or benchmark. The text below is kept as research only. It is not a step to do. Any model test (including the 50-photo check) needs the owner's explicit approval first (PLAN_ISSUES PI-23). A POC that publishes those numbers honestly, including the confidence ranges, would have evidence that no competitor in the market has published.
