"""Launch a disposable, allow-listed MCP client with no conversation or workspace history."""
from pathlib import Path
import asyncio
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import threading

from claude_status import AUTH_ERROR, result_error
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / ".venv/bin/python"
TOOLS = {"observe", "read_depth", "get_robot_state", "move_to", "open_gripper", "close_gripper", "wait"}
ALLOWED = {"mcp__panda__" + name for name in TOOLS}


def runtime_env():
    return dict(LD_LIBRARY_PATH=str(ROOT/".venv/lib"), OPENBLAS_NUM_THREADS="1", LP_NUM_THREADS="2",
                OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")


def mcp_config(task, seed, display):
    env = dict(**runtime_env(), OPENAI_API_KEY="", ANTHROPIC_API_KEY="", PANDA_DISPLAY=str(display), PANDA_SEED=str(seed),
               PANDA_TASK=task, PANDA_CHECK_TOOLS="1")
    return {"mcpServers": {"panda": {"command": str(PYTHON), "args": [str(ROOT/"panda_mcp.py")], "env": env}}}


def check_init(event):
    servers = event.get("mcp_servers", [])
    names = set(event.get("tools", []))
    clean = not any(event.get(k) for k in ("plugins", "skills", "slash_commands"))
    return (clean and names == ALLOWED and len(servers) == 1 and
            servers[0].get("name") == "panda" and servers[0].get("status") == "connected")


class ClientError(Exception):
    pass


def terminate(process):
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=3)
        except ProcessLookupError:
            pass
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


SYSTEM = ("You control a simulated robot using only the supplied MCP tools. "
          "Follow the user's prompt. Respond in the user's language. Distinguish observations "
          "from assumptions. Do not claim results you did not observe.")
KEY_NAMES = {"codex": "OPENAI_API_KEY", "claude": "ANTHROPIC_API_KEY"}


def key_for(agent):
    name = KEY_NAMES[agent]
    values = dotenv_values(ROOT / ".env", interpolate=False)
    return (os.getenv(name) or values.get(name) or "").strip()


def available_agents():
    return {agent: bool(shutil.which(agent) and key_for(agent)) for agent in KEY_NAMES}


def practice(display, task, seed, prompt, cancel, on_ready, timeout=600, *, agent="codex"):
    if agent not in KEY_NAMES or not available_agents().get(agent):
        raise ClientError(AUTH_ERROR if agent == "claude" else
                          "CLI 설치 및 API 키를 확인하세요. / Check the CLI and API key.")
    if cancel.is_set():
        return ""
    executable, auth = shutil.which(agent), key_for(agent)
    if agent == "codex":
        from codex_client import run_codex
        return asyncio.run(run_codex(executable, auth, display, task, seed, prompt, cancel, on_ready, timeout))
    return run_claude(executable, auth, display, task, seed, prompt, cancel, on_ready, timeout)


def run_claude(executable, auth, display, task, seed, prompt, cancel, on_ready, timeout):
    # HOME, cwd, CLI settings and session data are new for every invocation.
    with tempfile.TemporaryDirectory(prefix="panda-", dir="/dev/shm") as home:
        cfg = Path(home)/".claude"
        cfg.mkdir(mode=0o700)
        config = Path(home)/"mcp.json"
        config.write_text(json.dumps(mcp_config(task, seed, display)))
        env = dict(PATH=os.environ["PATH"], HOME=home, ANTHROPIC_API_KEY=auth, CLAUDE_CONFIG_DIR=str(cfg), LANG="C.UTF-8",
                   CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", ENABLE_TOOL_SEARCH="false",
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", **runtime_env())
        builtin = ("agents-md", "privacy", "plugin-authoring", "verbs")
        settings = {"enabledPlugins": {f"cc-plugin-{name}@builtin": False for name in builtin}}
        command = [executable, "-p", "--no-session-persistence", "--disable-slash-commands",
                   "--setting-sources", "", "--settings", json.dumps(settings), "--strict-mcp-config", "--mcp-config", str(config),
                   "--tools", "", "--allowedTools", ",".join(sorted(ALLOWED)),
                   "--permission-mode", "dontAsk", "--output-format", "stream-json", "--verbose",
                   "--model", "sonnet", "--effort", "medium", "--max-turns", "48",
                   "--system-prompt", SYSTEM]
        if cancel.is_set():
            return ""
        p = subprocess.Popen(command, cwd=home, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        deadline = time.monotonic() + timeout
        finished = threading.Event()
        def monitor():
            while not finished.wait(.15):
                if cancel.is_set() or time.monotonic() > deadline:
                    terminate(p)
                    break
        watcher = threading.Thread(target=monitor, daemon=True)
        watcher.start()
        reply, initialized, assistant_error = None, False, ""
        try:
            p.stdin.write(prompt)
            p.stdin.close()
            for line in p.stdout:
                msg = json.loads(line)
                if msg.get("type") == "system" and msg.get("subtype") == "init":
                    audit = {k: msg.get(k) for k in ("tools", "mcp_servers", "plugins", "skills", "slash_commands", "model")}
                    audit["agent"] = "claude"
                    (display/"audit.json").write_text(json.dumps(audit, ensure_ascii=False))
                    if initialized or not check_init(msg):
                        raise ClientError("허용 도구 검사 실패 / Tool allow-list mismatch")
                    initialized = True
                    (display/"enabled").touch()
                    on_ready()
                if msg.get("type") == "assistant" and msg.get("error"):
                    assistant_error = msg["error"]
                if msg.get("type") == "result":
                    reason = result_error(msg, assistant_error)
                    if reason:
                        raise ClientError(reason)
                    reply = msg.get("result", "")
            if cancel.is_set():
                return ""
            if time.monotonic() > deadline:
                raise ClientError("제한 시간 초과 / Time limit exceeded")
            if p.wait() or not initialized or reply is None:
                raise ClientError("에이전트 연결 실패 / Agent connection failed")
            return reply
        finally:
            finished.set()
            watcher.join()
            terminate(p)
            p.stdout.close()
