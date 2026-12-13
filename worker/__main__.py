"""
Saving statement worker: runs on the PC that hosts the server, with that PC's Claude Code login (no API key).

Polls the server for jobs (`POST /api/v1/saving/budget/worker/next/`), asks Claude and posts the answer back
(`.../worker/<id>/result/`). Jobs: "read" (a statement the engine could not verify; a user is waiting) and
"analyze" (why the engine read it differently; for the engine report). The server builds every prompt and checks
every answer; the worker only carries them. Claude runs without tools, settings or project files, in an empty
folder: the statement text can not make it do anything.

Setup (once, from the repo root):
    py -3.14 -m venv worker\\.venv
    worker\\.venv\\Scripts\\pip install -r worker\\requirements.txt
    worker\\.env:  STATEMENT_WORKER_KEY=<same value as the server .env>   (SAVING_URL=http://localhost by default)
Run:  worker\\start.cmd  (no console; log: worker\\worker.log)   or   worker\\.venv\\Scripts\\python -m worker
"""

import asyncio
import json
import logging
import os
import subprocess
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

import httpx
from claude_agent_sdk import ClaudeAgentOptions, HookMatcher, ResultMessage, query

HERE = Path(__file__).resolve().parent
EMPTY_CWD = HERE / "empty_cwd"  # Claude sees no project file
log = logging.getLogger("saving.worker")


def _dotenv(path: Path) -> dict[str, str]:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                out[key.strip()] = value.strip()
    return out


ENV = {**_dotenv(HERE / ".env"), **os.environ}
URL = ENV.get("SAVING_URL", "http://localhost").rstrip("/") + "/api/v1/saving/budget/worker"
KEY = ENV.get("STATEMENT_WORKER_KEY", "")
NAME = ENV.get("STATEMENT_WORKER_NAME", "ev")
POLL_SECONDS = int(ENV.get("STATEMENT_WORKER_POLL_SECONDS", "15"))


async def _deny_all(input_data, tool_use_id, context):
    """Every tool is refused except the one that carries the structured answer (output_format)."""
    if input_data.get("tool_name") == "StructuredOutput":
        return {}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": "No tools in this job."}}


def options(job: dict) -> ClaudeAgentOptions:
    EMPTY_CWD.mkdir(exist_ok=True)
    return ClaudeAgentOptions(
        cwd=str(EMPTY_CWD),
        system_prompt=job["system"],
        tools=[], allowed_tools=[],
        setting_sources=[],  # no CLAUDE.md, no settings, no plugins
        max_turns=3,  # structured output takes a turn of its own
        model=job.get("model") or None,
        effort=job.get("effort") or None,
        output_format={"type": "json_schema", "schema": job["schema"]},
        hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[_deny_all])]},
        stderr=lambda line: log.warning("claude: %s", line.rstrip()[:300]) if line.strip() else None,
    )


async def ask(job: dict) -> tuple[dict | None, str, dict]:
    """-> (structured output or None, error, meta)."""
    started, result = time.monotonic(), None
    async for message in query(prompt=job["prompt"], options=options(job)):
        if isinstance(message, ResultMessage):
            result = message
    meta = {"model": job.get("model") or "", "duration_ms": int((time.monotonic() - started) * 1000),
            "cost_usd": result.total_cost_usd if result else None}
    if result is None:
        return None, "Claude cevap vermedi", meta
    if result.is_error:
        return None, f"Claude hata: {result.subtype} {'; '.join(result.errors or [])}"[:500], meta
    output = result.structured_output
    if output is None and result.result:
        try:
            output = json.loads(result.result)
        except ValueError:
            return None, "Claude JSON dışı cevap verdi", meta
    return output, "", meta


async def serve() -> None:
    headers = {"Authorization": f"Bearer {KEY}"}
    failing = False
    async with httpx.AsyncClient(timeout=30, headers=headers) as http:
        log.info("Ekstre işçisi '%s' başladı: %s", NAME, URL)
        while True:
            try:
                r = await http.post(f"{URL}/next/", json={"worker": NAME})
                r.raise_for_status()
                job = r.json().get("job")
                if failing:
                    log.info("Sunucuya yeniden bağlanıldı.")
                    failing = False
                if job:
                    try:
                        output, error, meta = await ask(job)
                    except Exception as exc:  # the server retries the job (up to 3 times) or keeps the engine's read
                        output, error, meta = None, f"{type(exc).__name__}: {exc}"[:500], {}
                    r = await http.post(f"{URL}/{job['id']}/result/",
                                        json={"kind": job["kind"], "output": output, "error": error, "meta": meta})
                    log.info("%s %s -> %s (%s ms)", job["kind"], job["id"], r.json().get("result", r.status_code),
                             meta.get("duration_ms"))
                    continue  # more jobs may be waiting
            except Exception as exc:
                if not failing:
                    log.warning("Sunucuya ulaşılamadı: %s", exc)
                    failing = True
            await asyncio.sleep(POLL_SECONDS)


def hide_child_windows() -> None:
    """Under pythonw, Claude Code must not open an empty console window (closing it would kill the job)."""
    if sys.platform != "win32":
        return
    import anyio

    flag = subprocess.CREATE_NO_WINDOW
    original_open = anyio.open_process

    async def open_process(*args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | flag
        return await original_open(*args, **kwargs)

    anyio.open_process = open_process
    original_init = subprocess.Popen.__init__

    def popen_init(self, *args, creationflags=0, **kwargs):
        original_init(self, *args, creationflags=creationflags | flag, **kwargs)

    subprocess.Popen.__init__ = popen_init


def main() -> None:
    hide_child_windows()
    handler = RotatingFileHandler(HERE / "worker.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    handlers = [handler]
    if sys.stderr and sys.stderr.isatty():
        handlers.append(logging.StreamHandler())
    for h in handlers:
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=handlers)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if len(KEY) < 32:
        log.error("STATEMENT_WORKER_KEY eksik ya da kısa (worker/.env); sunucu .env'dekiyle aynı olmalı.")
        sys.exit(1)
    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
