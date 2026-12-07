# Research C: Multi-agent design

**Plain summary (5 lines)**
1. Anthropic's own guide says: start with the simplest thing that works. Use fixed code paths ("workflows") before free-running AI "agents".
2. Most of our 12 "agents" follow fixed rules, so they should be plain code. Only reading photos and messy notes needs AI. Merging them is a proposal (P1).
3. The "Orchestrator" should be code, not an AI. It reads events from a table (the "outbox") and hands each job to one worker. Duplicate events must do nothing.
4. An AI's own "I am 90% sure" is not reliable. Code checks the AI's answer, and anything unsure goes to "Needs review" for a person.
5. 50 test photos is a small sample. 40 right out of 50 only shows accuracy is somewhere between about 67% and 89%. Proposal P8 suggests two labellers and more photos later.

Accessed date for every source in this file: **2026-12-07**.

## How to read this file

Each claim ends with a source number like [C1] and one label:

| Label | Meaning here |
|---|---|
| **Verified production use** | An independent source shows real use. *No claim in this file reached this level.* |
| **Officially documented capability** | The maker's own docs or the publisher's own page say it. It does not prove real-world use. |
| **Experimental** | Research paper, preview or beta. |
| **Community** | Blogs, forums, vendor marketing, press. Useful, but not official. |
| **Own recommendation** | My reasoning, not a sourced fact. Any change to plan v2 is marked **Proposal — to decide (Pn)**, using the P-numbers from the report "Housekeeping multi agent platform design.md" in this folder. |
| **Not verified** | I looked and found no evidence. |

GitHub stars are never used as proof.

---

## 1. Anthropic, "Building effective agents" (read in full)

Source: [C1], published 2024-12-19. The page now carries a note that tooling has moved on since, and it points to Anthropic's newer "Managed Agents" guidance. The core advice below is still on the page. Label for this whole section: **Officially documented capability** (it is guidance from a model maker, not proof of production results).

**Two kinds of system.**
- A **workflow** is a system where AI models and tools follow "predefined code paths" (steps written in code, in a fixed order). [C1]
- An **agent** is, in the guide's words, "just LLMs using tools based on environmental feedback in a loop". The AI decides its own next step. [C1]
- The guide's main advice: find "the simplest solution possible, and only increasing complexity when needed". [C1]

**Frameworks.** The guide warns that frameworks "often create extra layers of abstraction that can obscure the underlying prompts". It suggests starting with direct API calls. [C1]

**The patterns in the guide, and how they map to our plan:**

| Pattern (from [C1]) | What it means | Fit for our plan (Own recommendation) |
|---|---|---|
| Prompt chaining | Step 1's output feeds step 2, with code checks between steps. | Good for voice note → text → structured intake form. |
| Routing | Sort the input, then send it to the right handler. | Good. Our router should be **code** (event type → handler), not an AI. |
| Parallelisation | Run several calls at once, or the same call several times and vote. | Optional. Voting costs 2–3x the AI time. Skip it on a CPU laptop. |
| Orchestrator-workers | A central AI splits the task at run time. In the guide, "subtasks aren't pre-defined, but determined by the orchestrator based on the specific input". | **Not our case.** Our subtasks are known in advance (checkout → clean → inspect → ready). So our "orchestrator" should be code. See §2. |
| Evaluator-optimizer | One call writes, another grades, and it loops. Useful "when we have clear evaluation criteria, and when iterative refinement provides measurable value". | Not needed for the POC. Our checks (rules R1–R6) are code. |
| Autonomous agent | The AI loops with tools until it is done. | Not needed for the POC. If one is ever added, the guide says to "include stopping conditions (such as a maximum number of iterations)". |

**Other advice in the guide that applies to us** [C1]:
- Get "ground truth" (real facts) from the environment at each step. For us: read the room's real status from the database, not from the AI's memory.
- Pause for a person at checkpoints. This matches plan rule 2 (a person approves sensitive actions).
- Test in a sandbox (a safe test copy) before real use.
- Design tools so mistakes are hard ("poka-yoke"). The guide's words: "Change the arguments so that it is harder to make mistakes". Its example: in a coding agent, requiring full file paths removed a whole class of errors.

**Own recommendation:** this guide supports the plan's rule 1 ("AI reads only messy input"). Our flows are fixed and known, so they are workflows, not agents.

## 2. Orchestrator-worker: why our orchestrator should be code

**What other sources say:**
- Anthropic's multi-agent research system: agents use about **4x** the tokens (units of text the AI reads and writes, which cost time or money) of a normal chat. Multi-agent systems use about **15x**. It scored 90.2% better than a single agent on Anthropic's own internal research test. Anthropic says the design fits badly when all agents must share the same context. [C2] **Officially documented capability** (vendor's own test, not independent).
- Cognition (makers of the Devin coding tool) argue against splitting one task across many agents, because they lose shared context and make clashing choices. [C3] **Community**.
- A study of multi-agent failures (MAST) found 14 failure modes in 3 groups: bad design or specs, agents misaligned with each other, and weak checking or ending. Gains over single agents were "often minimal". [C4] **Experimental** (research paper).
- Microsoft's agent framework docs say, in effect: if you can write a normal function for the task, do that instead of using an agent. [C5] **Officially documented capability**.

**How this maps to plan v2** (Own recommendation):
- Plan v2 already says agents never call each other, and only the Orchestrator starts them. That is good. It avoids most MAST "agents misaligned" failures.
- But 9 of the 12 jobs (assigning rooms, priority, readiness, linen counts, reports and others) follow fixed rules. They need no AI.
- **Proposal — to decide (P1):** 1 Orchestrator (code) + 5 code modules + 2 AI workers (Photo Checker, Intake Reader) + 1 optional Summary Writer. Code checks the Summary Writer's numbers against the input numbers.
- **Proposal — to decide (P2):** plain Python + Postgres, with Pydantic AI (a library for typed AI calls) for the 2–3 AI calls. Add DBOS (durable workflows stored in Postgres) only if hand-written retries become painful.

**Frameworks checked (versions from GitHub or PyPI on 2026-12-07):**

| Option | Licence, version | Note | Label |
|---|---|---|---|
| Plain Python + Pydantic AI | MIT, v2.79.0 | Works with local Ollama models [C6] | Officially documented capability |
| LangGraph | MIT, 1.2.25 (2026-12-01) | Pause-for-human (`interrupt()`) needs a saved state store. Its docs warn that side effects (things like DB writes) must be safe to repeat, because a step re-runs when resumed. [C7] | Officially documented capability |
| CrewAI | MIT, 1.15.50 | Webhook-based human approval is Enterprise (paid) only [C8] | Officially documented capability |
| Microsoft Agent Framework | MIT, python-1.26.0 | AutoGen's successor. AutoGen is retired. [C9] | Officially documented capability |
| DBOS | MIT, 3.7.0 | Durable workflows using only Postgres [C10] | Officially documented capability |
| Temporal, Hatchet | MIT | Each needs its own extra server [C11][C12] | Officially documented capability |
| OpenAI Agents SDK 0.26.2, Google ADK 2.16.0 | — | Current, but no better fit here | Officially documented capability (version only) |

**MCP and A2A** (standards for AI apps to call tools, and for agents to talk to each other). MCP spec version 2026-07-28. A2A reached v1.0.0. Both now sit under the Linux Foundation's Agentic AI Foundation. [C13][C14] **Officially documented capability**. Neither is needed while everything lives in one program. **Proposal — to decide (P17):** a read-only MCP server for managers, later.

## 3. Event-driven design with an outbox

**Terms:**
- **Event** = a record that something happened ("room 304 checked out").
- **Outbox** = a table where the app writes events *in the same database transaction* as the data change. A transaction is a group of writes that all succeed or all fail. So an event is never lost and never sent for a change that did not happen.
- **Idempotent** = doing it twice has the same effect as doing it once.

**What the sources say:**
- The transactional outbox pattern: save the event in the same transaction, then a "relay" (a small loop) publishes it. The relay **may publish an event more than once**, so every consumer must ignore duplicates. [C15] **Community** (well-known pattern site, not a standard).
- Postgres `SELECT … FOR UPDATE SKIP LOCKED` lets several workers take jobs from one table without taking the same job twice. [C16] **Officially documented capability**.
- Postgres `NOTIFY` (a "ping" to listeners) is sent only after commit, payloads must be under 8000 bytes, and it is not stored for listeners who are offline. So it is a wake-up call, not a store. [C17] **Officially documented capability**.
- Stripe's idempotency keys: the client sends a unique key (V4 UUID, up to 255 characters). Stripe keeps keys for at least 24 hours. Reusing a key with different data gives an error. [C18][C19] **Officially documented capability** (Stripe's own system).
- Retries: if 5 layers each retry 3 times, one failure can turn into 243 calls (3^5). Use capped backoff (waiting longer each time, up to a limit) with jitter (a random extra delay). [C20] **Officially documented capability** (AWS guidance). Google SRE adds: set a retry budget and pass deadlines down the chain. [C21] **Officially documented capability**.
- Circuit breaker: after repeated failures, stop calling a broken service for a while. [C22] **Community** (Fowler's widely cited article). Dead-letter queue: park messages that keep failing so they do not block others. [C23] **Officially documented capability** (AWS SQS docs).

**Own recommendation (design sketch, not sourced facts):**
- Store PMS webhook events with `UNIQUE(hotel_id, pms_source, external_event_id)` and insert with `ON CONFLICT DO NOTHING`. A second copy of the same event then does nothing.
- Each consumer records `processed_events(consumer_name, event_id)` in the same transaction as its work.
- A partial unique index (a rule enforced by the database) allows only one open cleaning task per room per day.
- Phone actions carry a `client_action_id` so a resend after a weak signal is ignored.
- Rooms have a `version` number. Updates use `WHERE version = <expected>`, so a stale screen cannot overwrite newer data. This supports **Proposal — to decide (P10)** for offline clashes (PI-05).
- Readiness (#4) locks the room row (`FOR UPDATE`) while it checks the rules.
- Every event carries `causation_id` (which event caused it) and `hop_count`. Stop at a small limit to prevent loops.
- A jobs table with `attempts`, `max_attempts`, `next_run_at`, `last_error`, `locked_until`, and `status` (pending / running / done / dead). "Dead" is our dead-letter queue.
- Only **one** retry layer (the job queue). AI and PMS clients do not retry on their own. This avoids the 243x problem.
- Before retrying a PMS write, read the PMS status first. The first attempt may have worked.
- One circuit breaker per outside service (PMS, any cloud AI).

## 4. When NOT to use an LLM

**Sources:**
- Anthropic: use the simplest solution, and add AI only when it clearly helps. [C1] **Officially documented capability**.
- Microsoft: if a normal function can do it, write the function. [C5] **Officially documented capability**.
- OWASP LLM06 "Excessive Agency": giving an AI too many powers, too many permissions or too much freedom to act is a top risk. Fixes include least privilege and a human approving high-impact actions. [C24] **Officially documented capability** (OWASP is a security standards group).
- NIST "separation of duty": no single person (or system) should both request and approve a sensitive action. [C25] **Officially documented capability**.

**Own recommendation: do not use AI for these jobs**
- Setting "Ready". Plan rule 3 already says only #4 (code) does this.
- Anything with numbers: linen counts, stock, staff workload, report totals.
- Assigning rooms and setting priority (fixed rules plus room credits).
- Status changes from PMS events (checkout → Dirty). See PI-02.
- Approvals. A person approves, and the approver must not be the requester. That is the approvals table, plus **Proposal — to decide (P9)** for overrides.
- Matching lost items. Use embeddings plus code scoring first (PI-13).

**Use AI only for:** reading photos, reading free text and voice notes, and (optionally) writing a manager summary that code checks.

## 5. Confidence and "ask a human"

- Asking a model "how sure are you?" gives poorly calibrated answers (the stated confidence does not match how often it is right). Models are usually overconfident. In one study the ability to separate right from wrong answers was barely better than a coin flip (AUROC 0.52–0.61, where 0.5 = chance). [C26] **Experimental**.
- Larger models can be fairly calibrated on some multiple-choice tasks, but this does not carry over to every task. [C27] **Experimental**.
- **Own recommendation:** do not trust the AI's own confidence number. Send an item to "Needs review" when *code* finds a reason: the schema check failed, a required photo is missing, the verdict is `needs_review`, a person was detected, the answer clashes with other data, or the hotel's AI limit is reached. Plan v2's threshold can stay, but it should not be the only gate.

## 6. Evaluation (testing the AI)

**Sources:**
- Using an AI to grade another AI ("LLM-as-judge") has known biases: it favours the first answer shown, longer answers, and its own style. [C28] **Experimental**.
- Free evaluation tools: promptfoo (MIT) [C29], DeepEval (Apache-2.0) [C30], Inspect AI (MIT, UK AI Security Institute) [C31]. **Officially documented capability** (their own repos).
- Chip Huyen's *AI Engineering* has chapters on evaluation methods, on AI as a judge and its limits, and on designing an evaluation pipeline. [C32] Table of contents only, see §7.

**Own recommendation (standard statistics, my own arithmetic):**
- Plan v2 §9 target: 80% agreement with a person on 50 photos. With 40 of 50 correct, the 95% "Wilson" range (the likely true accuracy) is **67.0% – 88.8%**. So 40/50 does not prove 80%.
- About 61 photos give a range of ±10 points. About 246 give ±5 points.
- Two people should label each photo, and we measure how much they agree with each other (Cohen's kappa, an agreement score that removes agreement by chance). If people disagree, the AI cannot be expected to agree with "the" answer.
- **Proposal — to decide (P8):** treat the 50 photos as a first screen, not proof. Aim for about 250 photos before claiming a number.
- Keep a fixed test set with labels in the repo. Re-run it whenever the prompt or model changes, and store the result next to `prompt_version`.
- Prefer human labels over LLM-as-judge.
- Photo source and licence: see PI-10.

## 7. The four books

**I did not read any of these books.** I used only publisher pages, the authors' own table-of-contents files or blogs. Nothing below claims a book says something beyond its chapter titles or the publisher's description. No long quotes.

| Book | What I could confirm, and from where | How it relates to us (Own recommendation) |
|---|---|---|
| Chip Huyen, *AI Engineering* (O'Reilly; ISBN 9781098166298) | The O'Reilly page returned an error (403) when fetched. The chapter list comes from **the author's own GitHub ToC file** [C32]. Chapters: 1 Intro; 2 Understanding Foundation Models; 3 Evaluation Methodology (incl. AI as a Judge and its limits); 4 Evaluate AI Systems (Evaluation Criteria, Design Your Evaluation Pipeline); 5 Prompt Engineering; 6 RAG and Agents (incl. Agent Failure Modes and Evaluation); 7 Finetuning; 8 Dataset Engineering; 9 Inference Optimization; 10 AI Engineering Architecture and User Feedback (incl. "Put in Guardrails", Feedback Design). **Officially documented capability** (author's ToC). | Chapters 3–4 match our evaluation plan (§6). Chapter 10's guardrails and user feedback match "Needs review" and supervisor corrections. |
| Martin Kleppmann, *Designing Data-Intensive Applications* (DDIA) | **1st edition** (O'Reilly, 2017), from **the publisher page** [C33]: Part I Foundations (reliability, data models, storage, encoding), Part II Distributed Data (replication, partitioning, transactions, consistency and consensus), Part III Derived Data (batch, streams, the future). **2nd edition** by Kleppmann and Chris Riccomini (O'Reilly, March 2026, about 670 pages), from **the author's blog** and the O'Reilly page [C34][C35]. Confirmed chapter titles: Ch 1 "Trade-Offs in Data Systems Architecture", Ch 13 "A Philosophy of Streaming Systems". The full 2nd-edition chapter list: **Not verified**. O'Reilly listings give different dates. **Officially documented capability**. | Transactions, derived data and streams are the background for the outbox, idempotency and audit log (§3). |
| Michael Nygard, *Release It!*, 2nd ed. (Pragmatic Bookshelf, Jan 2018; ISBN 9781680502398) | From **the publisher page** [C36]. Stability antipatterns (things that break systems) include integration points, cascading failures and unbounded result sets. Stability patterns include timeouts, circuit breaker, bulkheads, steady state, fail fast, let it crash, handshaking, test harnesses, decoupling middleware, shed load, back pressure and governor. **Officially documented capability**. | The PMS and cloud AI are "integration points". Timeouts, one circuit breaker per service, and per-hotel AI limits (a kind of "governor") come from this family of ideas. |
| Robert C. Martin, *Clean Architecture* (Pearson, 2017; ISBN 9780134494166) | From **the publisher page** (InformIT) [C37]. Parts: I Introduction; II Programming Paradigms; III Design Principles (SRP, OCP, LSP, ISP, DIP); IV Component Principles; V Architecture (chapters incl. Boundaries, Business Rules, Screaming Architecture, Humble Objects, The Test Boundary); VI Details (The Database Is a Detail, The Web Is a Detail, Frameworks Are Details). **Officially documented capability**. | Keep the readiness rules (R1–R6) as plain functions with no web or database code inside, so they are easy to test. Wrap the AI, PMS and storage behind small adapters (a "boundary"). |

## 8. Failure modes to design against (Own recommendation, based on [C4], [C20], [C21], [C24])

| Failure | Guard |
|---|---|
| Same event arrives twice | Unique key + `ON CONFLICT DO NOTHING`; `processed_events` |
| Two people change the same room | `version` check; supervisor resolves real clashes (P10) |
| Retry storm | One retry layer, capped backoff + jitter, dead jobs parked |
| Event loop (A causes B causes A …) | `causation_id` + `hop_count` limit |
| AI makes up an answer | Forced JSON schema; code checks; "Needs review" |
| AI given too much power | AI never writes status, stock or numbers; approvals need a different person |
| AI cost runs away | Per-hotel daily cap; over the cap → "Needs review" (see E-ai.md) |
| Nobody can tell what happened | `agent_runs`, `ai_calls` and append-only `audit_log` tables (**Proposal — to decide (P16)**) |

## Sources

| # | Title | URL | Accessed |
|---|---|---|---|
| C1 | Anthropic, "Building effective agents" (2024-12-19) | https://www.anthropic.com/engineering/building-effective-agents | 2026-12-07 |
| C2 | Anthropic, "How we built our multi-agent research system" (2025-06-13) | https://www.anthropic.com/engineering/multi-agent-research-system | 2026-12-07 |
| C3 | Cognition, "Don't Build Multi-Agents" | https://cognition.com/blog/dont-build-multi-agents | 2026-12-07 |
| C4 | "Why Do Multi-Agent LLM Systems Fail?" (MAST), arXiv 2503.13657 | https://arxiv.org/abs/2503.13657 | 2026-12-07 |
| C5 | Microsoft Learn, Agent Framework overview | https://learn.microsoft.com/en-us/agent-framework/overview/ | 2026-12-07 |
| C6 | Pydantic AI, Ollama models | https://pydantic.dev/docs/ai/models/ollama/ | 2026-12-07 |
| C7 | LangGraph docs, Interrupts | https://docs.langchain.com/oss/python/langgraph/interrupts | 2026-12-07 |
| C8 | CrewAI docs, Human-in-the-loop | https://docs.crewai.com/en/learn/human-in-the-loop | 2026-12-07 |
| C9 | Microsoft devblog, Agent Framework 1.0 | https://devblogs.microsoft.com/agent-framework/microsoft-agent-framework-version-1-0/ | 2026-12-07 |
| C10 | DBOS architecture | https://docs.dbos.dev/architecture | 2026-12-07 |
| C11 | Temporal self-hosted deployment | https://docs.temporal.io/self-hosted-guide/deployment | 2026-12-07 |
| C12 | Hatchet self-hosting | https://docs.hatchet.run/self-hosting | 2026-12-07 |
| C13 | Linux Foundation, Agentic AI Foundation announcement | https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation | 2026-12-07 |
| C14 | A2A releases | https://github.com/a2aproject/A2A/releases | 2026-12-07 |
| C15 | microservices.io, Transactional outbox | https://microservices.io/patterns/data/transactional-outbox.html | 2026-12-07 |
| C16 | PostgreSQL docs, SELECT (locking clause, SKIP LOCKED) | https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE | 2026-12-07 |
| C17 | PostgreSQL docs, NOTIFY | https://www.postgresql.org/docs/current/sql-notify.html | 2026-12-07 |
| C18 | Stripe blog, "Designing robust and predictable APIs with idempotency" | https://stripe.com/blog/idempotency | 2026-12-07 |
| C19 | Stripe API docs, Idempotent requests | https://docs.stripe.com/api/idempotent_requests | 2026-12-07 |
| C20 | AWS Builders' Library, "Timeouts, retries and backoff with jitter" | https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter | 2026-12-07 |
| C21 | Google SRE book, "Addressing Cascading Failures" | https://sre.google/sre-book/addressing-cascading-failures/ | 2026-12-07 |
| C22 | Martin Fowler, "CircuitBreaker" (2014-03-06) | https://martinfowler.com/bliki/CircuitBreaker.html | 2026-12-07 |
| C23 | AWS SQS, Dead-letter queues | https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html | 2026-12-07 |
| C24 | OWASP GenAI, LLM06:2025 Excessive Agency | https://genai.owasp.org/llmrisk/llm062025-excessive-agency/ | 2026-12-07 |
| C25 | NIST glossary, Separation of duty | https://csrc.nist.gov/glossary/term/separation_of_duty | 2026-12-07 |
| C26 | Xiong et al., "Can LLMs Express Their Uncertainty?", arXiv 2306.13063 | https://arxiv.org/abs/2306.13063 | 2026-12-07 |
| C27 | Kadavath et al., "Language Models (Mostly) Know What They Know", arXiv 2207.05221 | https://arxiv.org/abs/2207.05221 | 2026-12-07 |
| C28 | Zheng et al., "Judging LLM-as-a-Judge", arXiv 2306.05685 | https://arxiv.org/abs/2306.05685 | 2026-12-07 |
| C29 | promptfoo (GitHub) | https://github.com/promptfoo/promptfoo | 2026-12-07 |
| C30 | DeepEval (GitHub) | https://github.com/confident-ai/deepeval | 2026-12-07 |
| C31 | Inspect AI (GitHub) | https://github.com/UKGovernmentBEIS/inspect_ai | 2026-12-07 |
| C32 | Chip Huyen, AI Engineering ToC (author's repo) | https://github.com/chiphuyen/aie-book/blob/main/ToC.md | 2026-12-07 |
| C33 | O'Reilly, DDIA 1st edition | https://www.oreilly.com/library/view/designing-data-intensive-applications/9781491903063 | 2026-12-07 |
| C34 | Martin Kleppmann blog, DDIA 2nd edition (2026-03-24) | https://martin.kleppmann.com/2026/03/24/designing-data-intensive-applications-2e.html | 2026-12-07 |
| C35 | O'Reilly, DDIA 2nd edition | https://www.oreilly.com/library/view/designing-data-intensive-applications/9781098119058/ | 2026-12-07 |
| C36 | Pragmatic Bookshelf, Release It! 2nd ed. | https://pragprog.com/titles/mnee2/release-it-second-edition/ | 2026-12-07 |
| C37 | InformIT (Pearson), Clean Architecture | https://www.informit.com/store/clean-architecture-a-craftsman's-guide-to-software-structure-9780134494166 | 2026-12-07 |

## Open questions / plan issues found

1. **"Agent" is the wrong word for most of the 12.** Anthropic's own definitions [C1] make 9–10 of them workflows (fixed code). Renaming and merging them is P1. Owner to decide.
2. **The "Orchestrator" in plan v2 is not Anthropic's "orchestrator-workers" pattern.** In [C1] the orchestrator is an AI that picks subtasks at run time. Ours should be code with fixed routes. The plan should say "Orchestrator (code)" to avoid confusion.
3. **The confidence threshold (plan §5) relies on the AI's own score,** which research shows is unreliable [C26]. Suggest adding code-based reasons for "Needs review" (§5 above). Owner to decide.
4. **The 50-photo target cannot prove 80%** (range 67–89% at 40/50). P8 suggests treating it as a screen. It is linked to PI-10 (who labels the photos and where they come from).
5. **Who sets non-ready statuses** (PI-02) affects event design. This file assumes the Orchestrator (code) sets them from PMS events, as PI-02 proposes.
6. **Override approval** (PI-07) and **closing a repair without evidence** (PI-08) both need "approver ≠ requester" [C25]. The plan does not yet say this.
7. **DDIA 2nd edition full chapter list:** Not verified. *AI Engineering* chapter list comes from the author's repo, because the publisher page could not be fetched.
