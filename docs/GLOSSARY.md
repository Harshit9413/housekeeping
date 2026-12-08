# Glossary

Date: 2026-12-07. Easy meanings for words used in our docs. A–Z.

| Term | Easy meaning |
|---|---|
| 48 dp | Minimum size of a button on a phone, so a finger can hit it easily. |
| Adapter (PMS adapter) | Code that translates between our app and one PMS. One per PMS. |
| Agent | A part of our app that does one job (for example: assign rooms). We have 12. |
| AGPL | A software licence that can force us to share all our code. We avoid it. |
| AI gateway | Our one door to the AI. It picks the model, limits use per hotel, logs cost, and has a fake mode for tests. |
| Alembic | Tool that changes the database tables step by step. |
| Apaleo / Cloudbeds / Mews / OPERA Cloud | Hotel PMS products we may link to. |
| API | The "door" our screens use to talk to the server. |
| Argon2id | A strong way to store passwords and PINs so they cannot be read back. |
| Arrival today | A new guest comes to this room today. |
| Audit log | A record of who changed what, when and why. |
| Backoff | Waiting a bit longer after each failed try (1, 2, 4, 8, 16 s). |
| Board | The supervisor's screen showing every room task and its step. |
| Catch-up poll | A timed check where we ask the PMS "what changed?", in case a message was lost. |
| Clash | Two people changed the same room while one phone was offline. |
| Clean | Room condition: cleaned, not yet checked by a supervisor. |
| Condition | How clean the room is (Dirty, Pickup, Clean, Inspected, OOO, OOS). Ours. |
| Deep clean | A planned big clean. |
| Departure clean | Full clean after a guest leaves. |
| Dexie | A library that saves data inside the phone's browser, for offline use. |
| Dirty | Room condition: needs cleaning. |
| DND (Do Not Disturb) | The guest does not want anyone to enter. |
| Docker Compose | A tool that starts all parts of the app with one command. |
| DPDP | India's Digital Personal Data Protection law. |
| Due out | The guest leaves today. |
| Early arrival | The next guest comes earlier than normal. |
| Echo | Our own change coming back to us from the PMS. We ignore it. |
| Embedding | A list of numbers that stands for the meaning of a text or photo, so similar things can be found. |
| End of Day | A nightly step in some PMSs (for example OPERA) that resets some flags. |
| Event | A short message that says "something happened". |
| EXIF | Hidden data inside a photo, such as location. We remove it. |
| FastAPI | The Python tool we use to build the API. |
| Flag | An extra note on a room (DND, VIP, late checkout...). |
| Hotel walls | Our name for keeping each hotel's data hidden from other hotels. |
| i18next | Library for screen text in many languages. |
| Idempotency key | A unique label on a message. If we see the same label twice, we do the work only once. |
| Inspected | Room condition: cleaned and checked by a supervisor. |
| Late checkout | The guest leaves later than normal. |
| LLM | Large language model: an AI that reads and writes text. |
| Mock PMS | A fake PMS we build for the demo and tests. |
| MUR (Make up room) | The guest asked for their room to be cleaned. |
| Needs review | The AI is not sure, or a code rule fired, so a person must check. |
| Occupancy | Who is in the room (Vacant, Occupied, Due out, Arrival today). Comes from the PMS. |
| Offline | The phone has no internet. Actions are saved and sent later. |
| OHIP | Oracle Hospitality Integration Platform: the way to link to OPERA. Costs money. |
| OOO (Out of order) | Room cannot be used and is removed from the rooms that can be sold. |
| OOS (Out of service) | Room can still be sold but is not given out for now. |
| Orchestrator | Plain code that runs the flow. The only part that starts agents. |
| Outbox | A table where an event is saved in the same database step as the change, so it is never lost. |
| Override | A supervisor changes an AI result, with a reason. |
| pgvector | Add-on for PostgreSQL to search by meaning (embeddings). |
| Pickup | Room condition and cleaning type: a light touch-up of a vacant room (X10). |
| PIN | A short number code for logging in on a shared phone. |
| PMS | Property Management System: the hotel's main booking system. |
| POC | Proof of concept: the first small test version. |
| PostgreSQL (Postgres) | Our database. |
| Pydantic | Python tool that checks data has the right shape. |
| PWA | Progressive Web App: a website that installs like a phone app and can work offline. |
| Queue | A waiting line of jobs for workers to pick up. |
| Readiness rules (R1–R6) | The fixed checks a room must pass before it is "Ready". |
| Ready | Board step: all readiness rules passed; the room can get a new guest. |
| Redis / Valkey | Fast memory stores for queues and cache. Redis 8 has a licence we avoid; Valkey is free. |
| Refused service | The guest said no to cleaning today. |
| Retry | Trying again after a failure. |
| Rework | A room that failed inspection and must be cleaned again. |
| RLS (row-level security) | The database itself hides rows from other hotels. |
| Sandbox | A test copy of a real system, safe to play with. |
| Serviced | Proposed end state for a stayover room (PI-03). |
| SQLAlchemy | Python tool to talk to the database. |
| SSE (server-sent events) | One-way live messages from the server to the screen. |
| Stayover | The guest stays another night; daily service. |
| testcontainers | Tool that starts a real database just for tests. |
| Tracing | Recording each step of work so we can see what happened later. |
| UTC | World standard time. We store all times in it. |
| Vacant | No guest in the room. |
| VD / VC / VI / OD / OC / OI | Short labels (Vacant Dirty, Vacant Clean...). Only labels; we do not store them. |
| VIP | Important guest. |
| Webhook | A message the PMS sends us when something happens. |
| Write-back | Sending the room condition from our app to the PMS. |
| X1, X2, ... / O1, O2 ... | Conflict and overlap IDs from docs/RESEARCH_SUMMARY.md. |
| PI-01, ... | Plan issue IDs from docs/PLAN_ISSUES.md. |
| P1–P17 | Proposals from the big research report. |
| A-Q, B-Q ... | Open questions from research files A, B ... |
| D-001, ... | Decisions in docs/DECISIONS.md. |
