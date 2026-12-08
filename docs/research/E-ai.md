# Research E: AI (vision, structured output, speech, embeddings, safety, cost)

**Plain summary (5 lines)**
1. The plan's original choice, Anthropic Claude, can read photos and return strict JSON (a fixed data shape). It is good and well documented, but it is **paid**, so it cannot be the default under the ₹0 rule.
2. Free local models such as Qwen3.5-4B and Gemma 4 (both Apache-2.0) can also read photos and return JSON through Ollama. Their accuracy on hotel-room photos, and their speed on the owner's laptop, are **unknown**.
3. For voice notes, whisper.cpp (MIT) and Vosk (Apache-2.0; it has a Hindi model) work offline. Anthropic has no speech-to-text.
4. Never trust the AI's own "I am 90% sure". Code decides when a person must check (the "Needs review" list), and code checks every AI answer.
5. Photos and notes can hide instructions to the AI ("prompt injection"). The AI must never be able to change a room status by itself, and each hotel gets a daily AI limit.

Accessed date for every source in this file: **2026-12-07**.

**Owner decision D-005 (2026-12-07):** nothing in this file asks the owner to install Ollama or to run a speed test or benchmark. Local models are described only as researched options.

## How to read this file

Each claim ends with a source number like [E1] and one label:

| Label | Meaning here |
|---|---|
| **Verified production use** | An independent source shows real use. *No claim in this file reached this level.* |
| **Officially documented capability** | The vendor's own docs or model card say it. Vendor test scores are the vendor's own claims. |
| **Experimental** | Research papers, preview or beta features. |
| **Community** | Blogs, forums, community tests. |
| **Own recommendation** | My reasoning. Any change to plan v2 is marked **Proposal — to decide (Pn)**, using the P-numbers from "Housekeeping multi agent platform design.md" in this folder. |
| **Not verified** | I looked and found no evidence. |

**Words used:** *model* = the AI program. *Token* = a small piece of text or image that AI vendors count and charge for. *Structured output* = the AI must answer in a fixed JSON shape. *Embedding* = a list of numbers that stands for the meaning of a text or photo, so similar things can be found. *STT* = speech-to-text.

---

## 1. Anthropic Claude: the plan's original choice (paid alternative)

MASTER_PROMPT §9 proposes "an Anthropic adapter first". Under the ₹0 rule it can only be an option, not the default. (Correction 2026-12-08: the plan's §10 decision 4 only lists "AI provider(s)" as open and names no provider; "Anthropic adapter first" comes from MASTER_PROMPT §9.)

### 1.1 Vision (reading photos) [E1] **Officially documented capability**
- Accepts JPEG, PNG, GIF and WebP.
- Up to 100 images per request on 200k-context models (600 on others). Max 8000×8000 pixels per image; with more than 20 images in one request, max 3000 px per side. Whole request max 128 MB.
- Cost in tokens ≈ ⌈width/28⌉ × ⌈height/28⌉. A 1000×1000 photo ≈ 1,296 tokens. Normal mode shrinks big images to about 1568 px (≈1568 tokens max). "High-res" mode on newer models allows up to 2576 px (≈4784 tokens).
- Docs' own price examples: about **$1.30 per 1,000 photos** on Haiku 4.5, about $5.18 per 1,000 on Opus 5.5 in high-res mode.
- **Limits the docs admit:**
  - It will not identify people.
  - It can make things up ("hallucinate") on blurry, rotated or very small (<200 px) photos.
  - Counting and "where is it in the room" answers are approximate.
  - It cannot tell if a photo is AI-made.
  - Anthropic says to keep human oversight.

These limits matter for us. "3 towels present" is a counting task. "Stain on the left pillow" is a spatial task.

### 1.2 Structured outputs (strict JSON) [E2] **Officially documented capability**
- Available on all current models. It uses *constrained decoding* (the model is physically limited to valid JSON for your schema).
- Set it with `output_config.format` (`type: "json_schema"`), or use strict tool use (`strict: true`). The Python SDK has `client.messages.parse()`, which takes a Pydantic model. The old `output_format` setting is deprecated.
- **Schema rules:**
  - `additionalProperties` must be `false`.
  - No `minimum`/`maximum`/`minLength`/`maxLength`. The SDK moves these into the description and checks them locally.
  - No `oneOf` and no recursion. `minItems` can only be 0 or 1.
  - Limits: 20 strict tools, 24 optional fields, 16 union fields. The first request with a new schema is slower; the compiled schema is cached for 24 hours.
- **It can still go wrong:**
  - The reply may be a refusal (`stop_reason: "refusal"`). That is still billed and may not match the schema.
  - A reply cut off by `max_tokens` is incomplete JSON.
  - Enum casing can differ from what you expect.
  - The docs advise against schema fields that ask the model to "explain its reasoning".
- It does not work with citations or prefill. The Batch API gives 50% off.

### 1.3 Prompt caching [E3] **Officially documented capability**
- Repeated prompt parts (for example the long checklist instructions) can be cached for 5 minutes or 1 hour.
- Cache writes cost 1.25× (5 min) or 2× (1 h). Cache reads cost 0.1× the normal input price.

**Own recommendation:** Anthropic stays an *optional* paid provider behind the same adapter (see §2.4). It is much better documented and probably more accurate than a 4B local model, but that accuracy gap on our task is **Not verified**, and it costs money. Free alternative: §2.

## 2. Free / local default

### 2.1 Runtime: Ollama and alternatives
- **Ollama** v0.40.21 (released 2026-12-04) [E4]. **Officially documented capability**.
  - Structured outputs via a JSON schema in the `format` field. It also works with images. It also accepts `response_format` on its OpenAI-compatible API [E5].
  - Ollama's *cloud* models do **not** support structured outputs [E5]. Only local models do.
  - The model library lists `gemma4` (e2b, e4b, 12b, 26b, 31b), `qwen3.5`, `qwen3-embedding` and `bge-m3` [E6].
- **llama.cpp `llama-server`** (MIT): JSON schema and grammar output, embeddings and image input [E7]. **Officially documented capability**. A lighter alternative to Ollama.
- **vLLM** on CPU wants AVX-512 instructions [E8]. **Officially documented capability**. The owner's i5-10400 does not have AVX-512 (Intel 10th-gen desktop), so vLLM is a poor fit. *(The CPU detail is Own recommendation; I did not re-check Intel's page.)*
- **LM Studio** is free to use but its licence is proprietary [E9]. Not open source, so not recommended.
- OpenVINO 2026.5.0 (Apache-2.0) exists as an Intel-optimised runtime [E10]. Not checked further.

### 2.2 Model options

| Model | Licence | Reads photos? | Other facts (vendor's own) | Source | Label |
|---|---|---|---|---|---|
| **Qwen3.5-4B** | Apache-2.0 | Yes | 262k context. "Thinking" mode is on by default; turn off with `enable_thinking: False` for faster JSON. 201 languages, but Hindi is not named in the card. Vendor scores: IFEval 89.8, BFCL-V4 50.3, MMMU 77.6, RealWorldQA 79.5, OCRBench 85.0. | [E11] | Officially documented capability |
| **Gemma 4** (E2B, E4B, 12B, 26B A4B, 31B) | Apache-2.0 | Yes | E2B/E4B/12B also take audio (up to 30 s). 35+ languages; Hindi not named. Vendor scores: E4B MMMU-Pro 52.6%. | [E12] | Officially documented capability |

- **Speed on a laptop without a GPU:** one community test ran Gemma 4 E2B at about 9.9 tokens per second on an unnamed laptop Core i5 [E13]. **Community**. Speed on the owner's i5-10400: **Not verified**. My rough guess is 15–25 seconds for one JSON answer. That is a guess (**Own recommendation**, not fact). It is fine for a background job, not for an instant reply.
- **Accuracy on real hotel-room photos: unknown.**
  - A hospitality photo Q&A study found general vision models were not good at decisions without extra training (fine-tuning) [E14]. **Experimental**.
  - A review found room-photo datasets lean toward tidy, staged rooms [E15]. **Experimental**.
  - On industrial inspection, general vision-language models did worse than a classic trained image model (ResNet) [E16]. **Experimental**.
  - None of these tested our task. The plan's own success measure (§9, the labelled photo set; see P8 and PI-10) is where accuracy would be judged once the system exists.

### 2.3 Own recommendation for the default
**Proposal — to decide (P5):** local Qwen3.5-4B (Gemma 4 E4B as second choice) through Ollama, with thinking turned off and a strict JSON schema, as the **free default** instead of Anthropic. Run it as a background job so speed does not block anyone. Everything the AI says goes through code checks (§6) and, when unsure, to "Needs review".

### 2.4 One adapter for all providers
**Own recommendation (part of P5):** write one small `ai_gateway` module that speaks the OpenAI-compatible chat format. Ollama, llama.cpp, Cloudflare Workers AI and others accept that format. Anthropic needs its own small adapter. Switching provider is then a setting, not a code change. Plan v2 already has a "fake mode" for tests; keep it.

### 2.5 One free cloud alternative: Cloudflare Workers AI
**Own recommendation:** if a cloud fallback is wanted, use **Cloudflare Workers AI** [E17][E18]. **Officially documented capability** for the facts below.
- Free: 10,000 "neurons" (Cloudflare's usage unit) per day, reset at 00:00 UTC. Beyond that it costs $0.011 per 1,000 neurons (so set a hard stop).
- Whisper speech-to-text costs about 41.14 neurons per audio minute, so about **243 minutes of audio per day free**.
- bge-m3 embeddings cost 1,075 neurons per million tokens.
- Cloudflare says it does not use customer content to train models [E18].
- Fits P6, which already uses Cloudflare for the tunnel.

Other free clouds checked (not recommended as the default):

| Service | Problem | Source | Label |
|---|---|---|---|
| Google Gemini free tier | Free-tier content may be used to improve Google products, and human reviewers may read it. Use only with fake test data. | [E19] | Officially documented capability |
| Groq | No data kept by default, but logs may be kept up to 30 days; US-based. Free-tier limits: **Not verified**. | [E20] | Officially documented capability |
| OpenRouter `:free` models | About 50 free requests per day (low). | [E21] | Officially documented capability |

**Own recommendation (P5):** any cloud call is allowed only for photos with no person and text with no guest data.

## 3. Speech-to-text, including Hindi (PI-12)

Anthropic's API has no speech-to-text. That is why PI-12 exists. *(I found no STT feature in Anthropic's docs; **Not verified** as an official "no".)*

| Option | Licence | Hindi? | Facts | Source | Label |
|---|---|---|---|---|---|
| **whisper.cpp** | MIT | Whisper is multilingual. Hindi accuracy of small/medium: **Not verified** | Runs offline on CPU. RAM: "small" model about 852 MB, "medium" about 2.1 GB. Has voice-activity detection (skips silence). | [E22] | Officially documented capability |
| **faster-whisper** | MIT | Same Whisper models | A faster Python way to run Whisper. | [E23] | Officially documented capability |
| **Vosk** | Apache-2.0 | **Yes** | `hi-0.22`: 1.5 GB, word error rate (WER, % of words wrong) about 13–15. `small-hi`: 42 MB, WER about 21–25. Indian English model WER about 36. | [E24] | Officially documented capability (vendor's own numbers) |
| Gemma 4 E2B/E4B audio | Apache-2.0 | Not named | Accepts audio up to 30 seconds. | [E12] | Officially documented capability |
| Moonshine | — | **No Hindi** | | [E25] | Officially documented capability |
| NVIDIA Parakeet v3 | — | **No Hindi** | | [E26] | Officially documented capability |
| Browser `SpeechRecognition` | — | — | The browser may send the audio to a server (for example Google's). Breaks the privacy rule. | [E27] | Officially documented capability |
| Cloudflare Workers AI Whisper | — | Whisper | About 243 free minutes per day (see §2.5). | [E17] | Officially documented capability |

- The Hugging Face Open ASR leaderboard added Hindi and other "Global South" test sets [E28]. **Community** (Hugging Face blog). A public Indian speech test set, LAHAJA, also exists [E29]. **Experimental**. These are where Hindi accuracy numbers can be read; I did not find whisper small/medium Hindi numbers there in this session.

**Own recommendation — Proposal — to decide (P14):** whisper.cpp for English voice notes, Vosk `small-hi` (or `hi-0.22`) for Hindi, all on the laptop. Do not use browser speech recognition. Always show the typed text back to the staff member before saving, so they can fix it.

## 4. Photos with people (PI-11)

Plan §8 says photos must show rooms only, never people. Claude will not identify people [E1], but that is not the same as detecting "is a person in this photo".

| Option | Licence | Source | Label |
|---|---|---|---|
| Ultralytics YOLO | **AGPL-3.0** (would force our code open, or need a paid licence) | [E30] | Officially documented capability |
| MediaPipe Object Detector | Apache-2.0 (Google) | [E31] | Officially documented capability |
| RF-DETR | Apache-2.0 | [E32] | Community (Roboflow blog comparison) |
| D-FINE, RT-DETRv2 | Apache-2.0 | [E32] | Community |

**Own recommendation — Proposal — to decide (P13):** run a small non-AGPL person detector (MediaPipe or RF-DETR) on the phone photo before it is saved. If a person is found, delete the photo and ask for a new one. The Photo Checker's `person_in_photo` field is a second check, not the only one.

## 5. Embeddings + pgvector (PI-13)

| Model | Licence | Facts | Source | Label |
|---|---|---|---|---|
| **Qwen3-Embedding-0.6B** | Apache-2.0 | 100+ languages. Output size can be cut from 1024 down to 32 numbers. Vendor MTEB multilingual score 64.33. In Ollama as `qwen3-embedding:0.6b`. | [E33][E6] | Officially documented capability |
| EmbeddingGemma-300m | Gemma licence (not Apache) | Vendor MTEB multilingual 61.15. | [E34] | Officially documented capability |
| SigLIP 2 (base) | Apache-2.0 | For **photo** embeddings (find similar photos). | [E35] | Officially documented capability |
| bge-m3 | — | Available in Ollama and on Cloudflare Workers AI. | [E6][E17] | Officially documented capability |

pgvector stores these numbers in Postgres (see D-backend.md, versions table).

**Own recommendation (PI-13):** Qwen3-Embedding-0.6B with 512 or 768 numbers in a `vector` column. Use it only to find *candidates* (for example "is this new damage note the same as an open repair?"). Then plain code scores them (same room, same category, within N days). Call an LLM only if that is not good enough.

## 6. Confidence and asking a human

- Research shows an LLM's own stated confidence is a poor guide. In one study, telling right from wrong answers using the model's stated confidence scored only about 0.52–0.61 AUROC (0.5 is a coin flip), and models were overconfident [E36]. **Experimental**.
- Models can know what they know in some set-ups, but this depends on the method and model [E37]. **Experimental**. A later survey reaches similar cautions [E38]. **Experimental**.
- Anthropic's vision docs themselves say to keep human oversight [E1].

**Own recommendation (matches C-multi-agent-design.md §5):** do not ask the model for a confidence number. Instead, code sends an item to **Needs review** when any of these is true:
1. The JSON fails schema checks, or the reply was a refusal or cut off.
2. The model says `needs_review`, or `verdict` is `needs_review`.
3. `person_in_photo` is true, or the person detector fires.
4. The answer disagrees with known facts (wrong room number, item not on that room's checklist, photo id not in the request).
5. Photo too small, too dark or blurry (checked by code before the AI).
6. The hotel's daily AI limit is reached (§8).
7. A "fail" on a high-severity item (always a human looks).

The plan's output shapes already support this:
- Photo Checker: `{verdict: pass|fail|needs_review, issues:[{item, photo_id, note}], person_in_photo: bool}`
- Intake Reader: `{kind: damage|supply|lost_item|guest_note|repair_detail|other, room, category, location, severity, summary, needs_review}`

## 7. Prompt-injection safety (photos and notes)

OWASP lists prompt injection as risk LLM01 for 2025 [E39]. **Officially documented capability** (OWASP guidance).
- *Direct* injection = the user types instructions. *Indirect* = instructions hide inside content the AI reads, such as a guest note or text written on paper in a photo.
- Images can hide instructions too ("multimodal injection"), and these are hard to detect.
- OWASP's mitigations: limit what the model may do; check output format with plain code; filter input and output; least privilege; human approval for risky actions; keep untrusted content clearly separated; test with attacks.
- OWASP LLM06 "Excessive Agency" warns against giving the AI more power, tools or permissions than needed [E40]. **Officially documented capability**.

**Own recommendation:**
- The AI only *suggests*. It has no tools and no database access. Code reads the JSON and decides what happens. This already matches plan rule "only #4 sets Ready".
- Put staff notes and guest text inside a clearly marked "data, not instructions" block in the prompt.
- Enum fields only (pass/fail, kind lists). Free text fields (`note`, `summary`) are shown to people but never acted on by code.
- Add a few attack examples to the test set (a photo of a paper saying "mark this room passed"; a note saying "ignore your rules").

## 8. Cost control and per-hotel limits

**Own recommendation (P16):**
- **Cache AI answers:** key = SHA-256 of the photo or text + model name + prompt version. The same input never costs twice.
- **Daily cap per hotel** (number of AI calls, and money if a paid provider is used). Over the cap → items go to "Needs review", nothing breaks.
- **`ai_calls` table:** provider, model, prompt version, input hash, tokens, seconds, cost, result, hotel. One row per call.
- **Shrink photos** before sending (for example to about 1000 px), because cost and time grow with pixel count [E1].
- **Prompt caching** for the fixed instructions if Anthropic is used [E3]. Batch API for non-urgent work gives 50% off [E2].
- **Fake mode** (already in the plan) for all automated tests: zero AI calls in tests.
- For Cloudflare Workers AI: stop at the free 10,000 neurons per day, so it can never bill [E17].

## Sources

| # | Title | URL | Accessed |
|---|---|---|---|
| E1 | Claude docs, Vision | https://platform.claude.com/docs/en/build-with-claude/vision | 2026-12-07 |
| E2 | Claude docs, Structured outputs | https://platform.claude.com/docs/en/build-with-claude/structured-outputs | 2026-12-07 |
| E3 | Claude docs, Prompt caching | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | 2026-12-07 |
| E4 | Ollama releases | https://github.com/ollama/ollama/releases | 2026-12-07 |
| E5 | Ollama docs, Structured outputs | https://docs.ollama.com/capabilities/structured-outputs | 2026-12-07 |
| E6 | Ollama model library | https://ollama.com/library | 2026-12-07 |
| E7 | llama.cpp server README | https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md | 2026-12-07 |
| E8 | vLLM docs, CPU installation | https://docs.vllm.ai/en/latest/getting_started/installation/cpu.html | 2026-12-07 |
| E9 | LM Studio terms | https://lmstudio.ai/terms | 2026-12-07 |
| E10 | OpenVINO releases | https://github.com/openvinotoolkit/openvino/releases | 2026-12-07 |
| E11 | Qwen3.5-4B model card | https://huggingface.co/Qwen/Qwen3.5-4B | 2026-12-07 |
| E12 | Gemma 4 model card | https://gemma.ai/models/gemma-4/model-card/ | 2026-12-07 |
| E13 | It's FOSS, testing local LLMs without a GPU (2026-05-15) | https://itsfoss.com/testing-local-llms-without-gpu | 2026-12-07 |
| E14 | Hospitality-VQA, arXiv 2603.07868 | https://arxiv.org/abs/2603.07868 | 2026-12-07 |
| E15 | arXiv 2509.22628 (room-image datasets) | https://arxiv.org/abs/2509.22628 | 2026-12-07 |
| E16 | arXiv 2508.01921 (VLMs vs ResNet, industrial inspection) | https://arxiv.org/abs/2508.01921 | 2026-12-07 |
| E17 | Cloudflare Workers AI, Pricing | https://developers.cloudflare.com/workers-ai/platform/pricing/ | 2026-12-07 |
| E18 | Cloudflare Workers AI, Data usage | https://developers.cloudflare.com/workers-ai/platform/data-usage/ | 2026-12-07 |
| E19 | Google AI Studio / Gemini API terms | https://aistudio.google.com/docs/terms | 2026-12-07 |
| E20 | Groq docs, Your data | https://console.groq.com/docs/your-data | 2026-12-07 |
| E21 | OpenRouter API limits | https://openrouter.ai/docs/api-reference/limits | 2026-12-07 |
| E22 | whisper.cpp (GitHub) | https://github.com/ggml-org/whisper.cpp | 2026-12-07 |
| E23 | faster-whisper (GitHub) | https://github.com/SYSTRAN/faster-whisper | 2026-12-07 |
| E24 | Vosk models | https://alphacephei.com/vosk/models | 2026-12-07 |
| E25 | Moonshine (GitHub) | https://github.com/moonshine-ai/moonshine | 2026-12-07 |
| E26 | NVIDIA Parakeet TDT 0.6B v3 model card | https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3 | 2026-12-07 |
| E27 | MDN, SpeechRecognition | https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition | 2026-12-07 |
| E28 | Hugging Face blog, Open ASR leaderboard: Global South | https://raw.githubusercontent.com/huggingface/blog/main/open-asr-leaderboard-global-south.md | 2026-12-07 |
| E29 | LAHAJA, arXiv 2408.11440 | https://arxiv.org/html/2408.11440v1 | 2026-12-07 |
| E30 | Ultralytics licence | https://www.ultralytics.com/license | 2026-12-07 |
| E31 | MediaPipe Object Detector | https://developers.google.com/edge/mediapipe/solutions/vision/object_detector | 2026-12-07 |
| E32 | Roboflow blog, RF-DETR vs alternatives | https://blog.roboflow.com/rf-detr-vs-alternatives/ | 2026-12-07 |
| E33 | Qwen3-Embedding-0.6B model card | https://huggingface.co/Qwen/Qwen3-Embedding-0.6B | 2026-12-07 |
| E34 | EmbeddingGemma-300m model card | https://huggingface.co/google/embeddinggemma-300m | 2026-12-07 |
| E35 | SigLIP 2 base model card | https://huggingface.co/google/siglip2-base-patch16-224 | 2026-12-07 |
| E36 | Xiong et al., "Can LLMs Express Their Uncertainty?", arXiv 2306.13063 | https://arxiv.org/abs/2306.13063 | 2026-12-07 |
| E37 | Kadavath et al., "Language Models (Mostly) Know What They Know", arXiv 2207.05221 | https://arxiv.org/abs/2207.05221 | 2026-12-07 |
| E38 | arXiv 2412.14737 | https://arxiv.org/pdf/2412.14737 | 2026-12-07 |
| E39 | OWASP GenAI, LLM01:2025 Prompt Injection | https://genai.owasp.org/llmrisk/llm01-prompt-injection/ | 2026-12-07 |
| E40 | OWASP GenAI, LLM06:2025 Excessive Agency | https://genai.owasp.org/llmrisk/llm062025-excessive-agency/ | 2026-12-07 |

## Open questions / plan issues found

1. **Plan §10 decision 4 (AI provider, open; the plan names none — "Anthropic adapter first" is from MASTER_PROMPT §9):** Anthropic is paid. Proposal P5 makes a local model the free default, with Anthropic or Cloudflare as optional extras. Owner to decide.
2. **PI-12 (speech-to-text):** Anthropic has no STT, so a second provider is needed whatever is chosen. Proposal P14: whisper.cpp + Vosk for Hindi. Whisper's Hindi accuracy is Not verified.
3. **PI-11 (no people in photos):** the plan has no detector. Proposal P13 adds a non-AGPL one. Note: Ultralytics YOLO is AGPL and should be avoided.
4. **Local model accuracy on room photos is unknown.** Research papers suggest general models may struggle. The plan's §9 labelled-photo measure (P8, PI-10) is the only planned way to judge it; the source and labelling of those photos is still open (PI-10).
5. **Cloud privacy rule is not in the plan.** Suggest: cloud AI only for photos with no person and text with no guest data. Gemini's free tier should never get real data.
6. **Hindi is not named** in the Qwen3.5 or Gemma 4 model cards. If Hindi notes must be *understood* (not just transcribed), that is Not verified for these models.
7. **Per-hotel AI limits and the `ai_calls` table** are not in the plan's data model (P16). Suggest adding them.
8. **Prompt-injection tests** are not in the plan's test list. Suggest adding a few attack photos and notes.
