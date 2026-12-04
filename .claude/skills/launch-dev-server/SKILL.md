---
name: launch-dev-server
description: Use when starting or restarting the local FastAPI dev server, when the dev server has died, or before checking a change against the running API.
allowed-tools: Bash, Read
---

# Launch Dev Server

Start the local uvicorn server with `nohup`. Claude Code stops background processes it
started when a task or subagent finishes. A server started with `nohup` keeps running
after that cleanup.

Run each command below as its own Bash call. Don't chain them with `&&`.

```bash
lsof -ti:8000 | xargs kill -9 2>/dev/null
```

```bash
nohup uv run uvicorn email_extraction.api:app --reload --port 8000 > /tmp/travel-roboto-email-extraction-dev.log 2>&1 &
```

```bash
sleep 3 && curl -sf http://localhost:8000/health
```

- **If the health check passes:** report "Dev server running at http://localhost:8000
  (docs: /docs, log: /tmp/travel-roboto-email-extraction-dev.log)".
- **If it fails:** read `/tmp/travel-roboto-email-extraction-dev.log` and report the error. Don't retry
  in a loop.
