"""The one door to the AI (AI photo check). Every call writes one ai_calls row; the call never raises.
The row is saved in its own step, so the cost stays logged even if the caller's job is undone.

fake (HK_AI_MODE unset or "fake", the default): no AI call; the caller's made-up answer is checked like a real one.
live: runs the `claude` command line (`claude -p`, owner's choice: no Anthropic SDK) with the photos on stdin.
  It uses the login of the machine it runs on and costs money per call. The claude command is NOT in the
  Docker image, so live mode only works where the worker runs outside Docker (or after adding the command).
  ponytail: live mode was tried once by hand (2026-12-14, one drawn bed photo, claude 2.1.346); no automatic live test.
The answer must match schema_model (Pydantic; extra fields are ignored), else None: a person checks by eye.
"""

import base64
import json
import os
import subprocess
import tempfile
import time

from pydantic import BaseModel
from sqlalchemy import text

from db import hotel_tx

TIMEOUT = 60  # seconds per call
BUDGET = "0.50"  # US dollars, the most one call may spend (claude --max-budget-usd)


def call(hotel_id, agent: str, prompt: str, images: list[bytes], schema_model: type[BaseModel],
         fake: dict) -> BaseModel | None:  # fmt: skip
    mode = "live" if os.environ.get("HK_AI_MODE") == "live" else "fake"
    model = os.environ.get("HK_AI_MODEL", "claude-opus-5-5")
    start = time.monotonic()
    usage, error, answer = {}, None, None
    try:
        raw, usage = _live(prompt, images, schema_model, model) if mode == "live" else (fake, {})
        answer = schema_model.model_validate(raw)
    except Exception as e:  # any failure = no answer; the code name only (a message may hold photo text)
        error = type(e).__name__
    with hotel_tx(hotel_id) as c:
        c.execute(text("INSERT INTO ai_calls (hotel_id, agent, model, mode, status, tokens_in, tokens_out, cost_usd, ms, error, "
                       "created_by, updated_by) VALUES (:h, :a, :m, :mo, :s, :ti, :to, :cost, :ms, :e, :a, :a)"),
                  {"h": hotel_id, "a": agent, "m": model, "mo": mode, "s": "error" if error else "ok",
                   "ti": usage.get("input_tokens"), "to": usage.get("output_tokens"), "cost": usage.get("cost_usd"),
                   "ms": int((time.monotonic() - start) * 1000), "e": error})  # fmt: skip
    return answer


class AiError(Exception):
    """The claude command answered, but not with a usable result."""


def _live(prompt: str, images: list[bytes], schema_model: type[BaseModel], model: str) -> tuple[dict, dict]:
    content = [{"type": "text", "text": prompt}] + [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(i).decode()}}
        for i in images
    ]
    line = json.dumps({"type": "user", "message": {"role": "user", "content": content}})
    cmd = [os.environ.get("HK_AI_CLAUDE_CMD", "claude"), "-p", "--input-format", "stream-json",
           "--output-format", "stream-json", "--verbose", "--json-schema", json.dumps(schema_model.model_json_schema()),
           "--model", model, "--tools", "", "--strict-mcp-config", "--no-session-persistence", "--safe-mode",
           "--disable-slash-commands", "--max-budget-usd", BUDGET]  # fmt: skip
    # Kept apart from the worker: no DB password or secrets in its env, no project CLAUDE.md, no user hooks or plugins
    # (--safe-mode). HOME stays so the normal claude login is found.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ}
    with tempfile.TemporaryDirectory() as cwd:
        out = subprocess.run(cmd, input=line, capture_output=True, text=True, timeout=TIMEOUT, check=True, cwd=cwd, env=env).stdout
    results = [m for m in map(json.loads, filter(str.strip, out.splitlines())) if m.get("type") == "result"]
    if not results or results[-1].get("is_error"):
        raise AiError
    r = results[-1]
    u = r.get("usage") or {}
    # claude counts cached prompt tokens apart from new ones; all of them are input the call used
    tin = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")) if u else None
    usage = {"input_tokens": tin, "output_tokens": u.get("output_tokens"), "cost_usd": r.get("total_cost_usd")}
    return r.get("structured_output") or json.loads(r["result"]), usage
