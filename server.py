"""Loopback-only local instructor monitor. The policy process has no HTTP tools."""
import asyncio
import json
import os
import secrets
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response, RedirectResponse, FileResponse
from pydantic import BaseModel, ConfigDict, Field
from isolate import ROOT, ClientError, available_agents, practice
from claude_status import AUTH_ERROR
from lab_io import preview
from cameras import VIEWS
from curriculum import CATALOG, TASKS
from scoring import NOTES, verdict

PORT = int(os.environ.get("PANDA_PORT", "3876"))
BASE = f"http://localhost:{PORT}"
MONITOR = ROOT / "monitor"
RUNTIME = ROOT / ".runtime"
NONCE = secrets.token_urlsafe(24)
ACCESS = secrets.token_urlsafe(32)
ENTRY = ROOT / "Panda Vision Lab.html"
if PORT != 3876:
    RUNTIME = RUNTIME / f"port-{PORT}"
    ENTRY = ROOT / f"Panda Vision Lab {PORT}.html"


class Layout(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    task: str
    seed: int | None = Field(default=None, ge=0, le=2147483647)


class Run(Layout):
    agent: Literal["codex", "claude"]
    prompt: str = Field(min_length=1, max_length=4000)


class Station:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.task = "pick"
        self.agent = "codex" if available_agents()["codex"] else "claude"
        self.model = None
        self.fixed_seed = None
        self.seed = None
        self.phase = "ready"
        self.worker = None
        self.cancel = threading.Event()
        self.tmp = None
        self.reply = self.error = ""

    async def prepare(self, layout):
        if layout.task not in TASKS:
            raise HTTPException(400, "Unknown task")
        seed = layout.seed if layout.seed is not None else secrets.randbits(31)
        tmp = tempfile.TemporaryDirectory(prefix="panda-view-", dir=RUNTIME)
        try:
            await asyncio.to_thread(preview, Path(tmp.name), layout.task, seed)
        except ClientError as exc:
            tmp.cleanup()
            raise HTTPException(503, str(exc)) from exc
        except BaseException:
            tmp.cleanup()
            raise
        if self.tmp:
            self.tmp.cleanup()
        self.tmp = tmp
        self.path = Path(tmp.name)
        self.task, self.seed, self.fixed_seed = layout.task, seed, layout.seed
        self.model = None
        self.phase = "ready"
        self.reply = self.error = ""

    def snapshot(self):
        raw = json.loads((self.path/"state.json").read_text())
        events = self.path/"events"
        history = events.read_text().splitlines() if events.exists() else []
        note = None
        if self.phase == "done":
            raw["success"], reason = verdict(self.task, raw, history, self.reply)
            note = NOTES[reason]
        raw.pop("reason", None)
        return dict(agent=self.agent, model=self.model, agents=available_agents(),
                    catalog=CATALOG, judge_note=note,
                    task=self.task, seed=self.seed, fixed_seed=self.fixed_seed, phase=self.phase,
                    events=history,
                    reply=self.reply, error=self.error, has_image=True,
                    age=max(0, time.time()-raw.pop("captured")), **raw)

    def ready(self):
        if self.phase != "ready":
            raise HTTPException(409, "먼저 초기화하세요. / Clear the previous run first.")

    async def run(self, prompt):
        def active():
            if self.phase == "starting":
                self.model = json.loads((self.path / "audit.json").read_text()).get("model")
                self.phase = "running"
        loop = asyncio.get_running_loop()
        try:
            reply = await asyncio.to_thread(practice, self.path, self.task, self.seed, prompt,
                                            self.cancel, lambda: loop.call_soon_threadsafe(active),
                                            agent=self.agent)
            if not self.cancel.is_set():
                self.reply, self.phase = reply, "done"
        except Exception as exc:
            if not self.cancel.is_set():
                self.phase = "failed"
                self.error = str(exc) if isinstance(exc, ClientError) else "실행 오류 / " + type(exc).__name__

    async def stop(self):
        self.cancel.set()
        self.phase = "stopped"
        if self.worker:
            await self.worker
            self.worker = None


station = Station()


@asynccontextmanager
async def lifespan(app):
    RUNTIME.mkdir(parents=True, exist_ok=True, mode=0o700)
    if station.tmp is None:
        await station.prepare(Layout(task="pick"))
    # The private launch link stays on disk only while this process is running.
    url = f"{BASE}/enter/{ACCESS}"
    (RUNTIME/"url").write_text(url + "\n")
    ENTRY.write_text(f'<!doctype html><meta charset="utf-8"><meta name="referrer" content="no-referrer">'
                     f'<meta http-equiv="refresh" content="0; url={url}"><title>Panda Vision Lab</title>'
                     f'<a href="{url}">Panda Vision Lab 실습 열기</a>')
    ENTRY.chmod(0o600)
    print(f"Open {ENTRY.name} in your browser", flush=True)
    try:
        yield
    finally:
        await station.stop()
        station.tmp.cleanup()
        ENTRY.unlink(missing_ok=True)
        (RUNTIME/"url").unlink(missing_ok=True)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.middleware("http")
async def guard(req: Request, call_next):
    host = req.headers.get("host")
    origin = req.headers.get("origin")
    if host != f"localhost:{PORT}" or (origin and origin != "http://" + host):
        return Response(status_code=403)
    if req.url.path not in ("/health", "/enter/"+ACCESS):
        if not secrets.compare_digest(req.cookies.get("panda", ""), ACCESS):
            return Response("Panda Vision Lab.html 파일을 열어 접속하세요. / Open the private Panda Vision Lab.html launcher.", status_code=403)
        if req.url.path.startswith("/api/") and not req.url.path.startswith("/api/image/"):
            if req.headers.get("x-lab-nonce") != NONCE:
                return Response(status_code=403)
    result = await call_next(req)
    result.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff", "Cross-Origin-Resource-Policy": "same-origin",
        "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"})
    return result


@app.get("/health")
async def health():
    return {"service": "panda-vision-lab", "ready": True}


@app.get("/enter/{key}")
async def enter(key: str):
    if not secrets.compare_digest(key, ACCESS):
        raise HTTPException(403)
    response = RedirectResponse("/", status_code=303)
    response.set_cookie("panda", ACCESS, httponly=True, samesite="lax")
    return response


@app.get("/")
async def home():
    return HTMLResponse((MONITOR/"index.html").read_text().replace("__NONCE__", NONCE))


@app.get("/api/state")
async def state():
    return station.snapshot()


@app.get("/api/image/{view}")
async def camera(view: str):
    if view not in VIEWS:
        raise HTTPException(404)
    return Response((station.path/(view+".png")).read_bytes(), media_type="image/png")


@app.post("/api/preview")
async def preview_task(layout: Layout):
    async with station.lock:
        station.ready()
        await station.prepare(layout)
    return station.snapshot()


@app.post("/api/start")
async def start(config: Run):
    async with station.lock:
        station.ready()
        if not available_agents()[config.agent]:
            raise HTTPException(409, AUTH_ERROR if config.agent == "claude" else
                                "Codex CLI와 OPENAI_API_KEY를 확인하세요. / Check Codex CLI and OPENAI_API_KEY.")
        if "@" in config.prompt or config.prompt.lstrip().startswith("/"):
            raise HTTPException(400, "일반 텍스트로 입력하세요. / Plain text only. No file mentions or slash commands.")
        if not config.prompt.strip():
            raise HTTPException(400, "지시문을 입력하세요. / Enter a prompt.")
        if config.task != station.task or config.seed != station.fixed_seed:
            await station.prepare(config)
        station.agent = config.agent
        (station.path/"live").touch()
        station.cancel = threading.Event()
        station.phase = "starting"
        station.worker = asyncio.create_task(station.run(config.prompt))
    return {"started": True}


@app.post("/api/stop")
async def stop():
    async with station.lock:
        await station.stop()
    return station.snapshot()


@app.post("/api/reset")
async def reset(reuse_seed: bool = False):
    async with station.lock:
        if station.phase in ("starting", "running"):
            raise HTTPException(409, "먼저 정지하세요. / Stop the active run first.")
        seed = station.seed if reuse_seed else station.fixed_seed
        await station.prepare(Layout(task=station.task, seed=seed))
    return station.snapshot()


@app.get("/{name}")
async def static(name: str):
    if name not in {"operator-ui.css", "monitor.js", "monitor.css"}:
        raise HTTPException(404)
    return FileResponse(MONITOR/name)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="localhost", port=PORT, access_log=False, proxy_headers=False)
