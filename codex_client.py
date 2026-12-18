"""A temporary Codex thread with no attached environment. Bridge only Panda MCP calls."""
import asyncio
import json
import os
from pathlib import Path
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from isolate import ClientError, SYSTEM, TOOLS, mcp_config

OFF = ("apps", "hooks", "memories", "shell_tool", "shell_snapshot", "unified_exec",
       "goals", "image_generation", "view_image", "multi_agent", "multi_agent_v2",
       "sleep_tool", "tool_suggest", "code_mode")
BLOCKED = "격리 검사 실패 / Isolation check failed"


def check_thread(info):
    """Require an empty, nonpersistent thread without local or remote workspace access."""
    thread = info["thread"]
    sandbox = info["sandbox"]
    return (thread.get("ephemeral") is True and thread.get("environments") == [] and
            thread.get("turns") == [] and not any(thread.get(k) for k in
                ("forkedFromId", "parentThreadId", "path", "attachedToThreadId")) and
            not info.get("instructionSources") and not info.get("runtimeWorkspaceRoots") and
            info.get("approvalPolicy") == "never" and sandbox.get("type") == "readOnly" and
            not sandbox.get("networkAccess"))


def validate_request(params, thread_id, turn_id):
    if (params.get("tool") not in TOOLS or params.get("namespace") or
            params.get("threadId") != thread_id or params.get("turnId") != turn_id or
            not isinstance(params.get("arguments"), dict)):
        raise ClientError(BLOCKED)


def convert_part(block):
    if block.type == "text":
        return {"type": "inputText", "text": block.text}
    if block.type == "image" and block.mimeType == "image/png":
        return {"type": "inputImage", "imageUrl": "data:image/png;base64," + block.data}
    raise ClientError(BLOCKED)


class AppServer:
    def __init__(self, process):
        self.process = process
        self.counter = 0

    async def send(self, **obj):
        self.process.stdin.write(json.dumps(obj, ensure_ascii=False).encode() + b"\n")
        await self.process.stdin.drain()

    async def read(self):
        line = await self.process.stdout.readline()
        if not line:
            raise ClientError("Codex 연결 종료 / Codex disconnected")
        return json.loads(line)

    async def request(self, method, **params):
        self.counter += 1
        await self.send(id=self.counter, method=method, params=params)
        while True:
            msg = await self.read()
            if "id" not in msg:
                continue
            if "method" in msg or msg["id"] != self.counter:
                raise ClientError(BLOCKED)
            if "error" in msg:
                raise ClientError(f"Codex {method} 오류 / request failed ({msg['error'].get('code')})")
            return msg["result"]

    async def begin(self, work, specs):
        await self.request("initialize", clientInfo={"name":"panda_vision_lab","title":"Panda Vision Lab","version":"1.0"},
                           capabilities={"experimentalApi":True})
        await self.send(method="initialized", params={})
        info = await self.request("thread/start", cwd=str(work), environments=[], selectedCapabilityRoots=[],
                                  approvalPolicy="never", sandbox="read-only", ephemeral=True,
                                  baseInstructions=SYSTEM, dynamicTools=specs)
        if not check_thread(info):
            raise ClientError(BLOCKED + " · thread")
        self.thread_id = info["thread"]["id"]
        servers = await self.request("mcpServerStatus/list", threadId=self.thread_id)
        if servers.get("data") != [] or servers.get("nextCursor"):
            raise ClientError(BLOCKED + " · servers")
        return info["model"]

    async def play(self, session, prompt):
        result = await self.request("turn/start", threadId=self.thread_id, environments=[],
                                    effort="medium", input=[{"type":"text","text":prompt}])
        turn = result["turn"]["id"]
        final, calls = "", 0
        while True:
            msg = await self.read()
            method, params = msg.get("method"), msg.get("params", {})
            if "id" in msg:
                if method != "item/tool/call":
                    raise ClientError(BLOCKED + " · unexpected request")
                validate_request(params, self.thread_id, turn)
                calls += 1
                if calls > 192:
                    raise ClientError("도구 호출 한도 도달 / Tool limit reached")
                result = await session.call_tool(params["tool"], params["arguments"])
                await self.send(id=msg["id"], result={"success":not result.isError,
                    "contentItems":[convert_part(b) for b in result.content]})
            elif method in ("item/started", "item/completed"):
                item = params["item"]
                if item["type"] not in {"userMessage","agentMessage","reasoning","dynamicToolCall",
                                        "plan","contextCompaction"}:
                    raise ClientError(BLOCKED + " · " + item["type"][:48])
                if item["type"] == "agentMessage" and method == "item/completed":
                    final = item.get("text", "")
            elif method == "turn/completed" and params["turn"]["id"] == turn:
                if params["turn"]["status"] != "completed":
                    raise ClientError("Codex 실행 실패 / Turn " + params["turn"]["status"])
                return final


async def bridge(client, config, display, work, prompt, on_ready):
    params = StdioServerParameters(**config, cwd=str(work))
    async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        tools = await session.list_tools()
        if (len(tools.tools) != len(TOOLS) or {t.name for t in tools.tools} != TOOLS or tools.nextCursor
                or (await session.list_prompts()).prompts or (await session.list_resources()).resources
                or (await session.list_resource_templates()).resourceTemplates):
            raise ClientError(BLOCKED + " · Panda MCP")
        specs = [dict(type="function", name=t.name, description=t.description or "",
                      inputSchema=t.inputSchema, deferLoading=False) for t in tools.tools]
        model = await client.begin(work, specs)
        audit = {"agent":"codex","model":model,"tools":sorted(t.name for t in tools.tools),
                 "ephemeral":True,"environments":[],"instructionSources":[],"otherServers":[]}
        (display/"audit.json").write_text(json.dumps(audit))
        (display/"enabled").touch()
        on_ready()
        return await client.play(session, prompt)


async def run_codex(executable, auth, display, task, seed, prompt, cancel, on_ready, timeout):
    with tempfile.TemporaryDirectory(prefix="panda-codex-", dir="/dev/shm") as home:
        cfg, work = Path(home)/".codex", Path(home)/"room"
        cfg.mkdir(mode=0o700)
        work.mkdir(mode=0o700)
        env = dict(PATH=os.environ["PATH"], HOME=home, CODEX_HOME=str(cfg), LANG="C.UTF-8")
        # Use stdin and a disposable CLI home, never the operator's login.
        login = await asyncio.create_subprocess_exec(
            executable, "login", "--with-api-key", cwd=work, env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL)
        try:
            await asyncio.wait_for(login.communicate((auth + "\n").encode()), 30)
        except asyncio.TimeoutError:
            login.kill()
            await login.wait()
            raise ClientError("Codex API key setup timed out.") from None
        if login.returncode:
            raise ClientError("Check Codex CLI and OPENAI_API_KEY.")
        args = [executable, "app-server", "--strict-config", "--enable", "skip_host_skill_discovery",
                "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0",
                "-c", 'history.persistence="none"']
        for feature in OFF:
            args.extend(["--disable", feature])
        process = await asyncio.create_subprocess_exec(*args, cwd=work, env=env, start_new_session=True,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            limit=12*1024*1024)
        spec = mcp_config(task, seed, display)["mcpServers"]["panda"]
        run = asyncio.create_task(bridge(AppServer(process), spec, display, work, prompt, on_ready))
        deadline = asyncio.get_running_loop().time() + timeout
        try:
            while not run.done():
                if cancel.is_set():
                    return ""
                if asyncio.get_running_loop().time() >= deadline:
                    raise ClientError("제한 시간 초과 / Time limit exceeded")
                await asyncio.wait({run},timeout=.15)
            return run.result()
        except BaseExceptionGroup as group:
            error = group
            while isinstance(error, BaseExceptionGroup):
                error = error.exceptions[0]
            if isinstance(error, ClientError):
                raise error from None
            raise ClientError("Codex 도구 연결 오류 / " + type(error).__name__) from None
        finally:
            if not run.done():
                run.cancel()
                await asyncio.gather(run, return_exceptions=True)
            if process.returncode is None:
                try:
                    process.terminate()
                    await asyncio.wait_for(process.wait(), 3)
                except ProcessLookupError:
                    pass
                except TimeoutError:
                    process.kill()
                    await process.wait()
