"""Run the HyperFrames CLI (check / render) for a reel project, and report missing prerequisites."""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from orchestrator import config

MIN_NODE = (22, 19)
CHROME_MAC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def _pinned_browser() -> str:
    """The headless browser HyperFrames downloaded for itself, newest first; "" before its first download."""
    shells = Path.home().glob(".cache/hyperframes/chrome/chrome-headless-shell/*/*/chrome-headless-shell")
    return str(max(shells, key=lambda p: [int(n) for n in re.findall(r"\d+", p.parts[-3])], default=""))


class RenderError(RuntimeError):
    pass


def hyperframes_argv() -> list[str]:
    return shlex.split(config.settings.hyperframes_cmd or "npx --yes hyperframes@0.10.57")


def render_env() -> dict[str, str]:
    s = config.settings
    env = dict(os.environ)
    # Installed Google Chrome leaves the bottom 88px of some reels black, so it is only used until the pinned one exists.
    browser = s.hyperframes_browser_path or _pinned_browser() or (CHROME_MAC if Path(CHROME_MAC).exists() else "")
    if browser:
        env["HYPERFRAMES_BROWSER_PATH"] = browser
    if s.hyperframes_ffmpeg_path:
        env["HYPERFRAMES_FFMPEG_PATH"] = s.hyperframes_ffmpeg_path
    if s.hyperframes_ffprobe_path:
        env["HYPERFRAMES_FFPROBE_PATH"] = s.hyperframes_ffprobe_path
    env.setdefault("HYPERFRAMES_TELEMETRY", "0")
    env.setdefault("CI", "1")  # non-interactive CLI behaviour
    return env


def _node_version() -> tuple[int, int] | None:
    node = shutil.which("node")
    if not node:
        return None
    try:
        out = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10).stdout
    except Exception:  # noqa: BLE001
        return None
    match = re.match(r"v(\d+)\.(\d+)", out.strip())
    return (int(match[1]), int(match[2])) if match else None


def doctor() -> dict[str, Any]:
    """What Studio needs on this machine, and what is missing (no network calls)."""
    s = config.settings
    argv = hyperframes_argv()
    node = _node_version()
    ffmpeg = s.hyperframes_ffmpeg_path or shutil.which("ffmpeg") or ""
    ffprobe = s.hyperframes_ffprobe_path or shutil.which("ffprobe") or ""
    browser = render_env().get("HYPERFRAMES_BROWSER_PATH", "")
    from orchestrator.studio.voice import resolve_provider
    from orchestrator.studio.agent_builder import agent_available

    checks = {
        "node": {"ok": bool(node and node >= MIN_NODE),
                 "detail": f"v{node[0]}.{node[1]}" if node else "not found",
                 "fix": "Install Node.js 22.19 or newer (nodejs.org LTS installer)."},
        "hyperframes_cli": {"ok": bool(shutil.which(argv[0])), "detail": " ".join(argv),
                            "fix": "Comes with Node.js (npx). Set HYPERFRAMES_CMD to override."},
        "ffmpeg": {"ok": bool(ffmpeg), "detail": ffmpeg or "not found",
                   "fix": "Install FFmpeg (includes ffprobe), or set HYPERFRAMES_FFMPEG_PATH."},
        "ffprobe": {"ok": bool(ffprobe), "detail": ffprobe or "not found",
                    "fix": "Ships with FFmpeg; or set HYPERFRAMES_FFPROBE_PATH."},
        "browser": {"ok": True, "detail": browser or "HyperFrames will download Chrome on first render",
                    "fix": "Google Chrome can leave a black strip under some reels. Run `npx hyperframes@0.10.57 browser "
                           "ensure` to get the browser HyperFrames is tested with." if browser == CHROME_MAC else ""},
    }
    try:
        voice = resolve_provider()
        checks["voice"] = {"ok": True, "detail": voice, "fix": "" if voice != "none" else
                           "No speech engine found; reels render silent with captions."}
    except RuntimeError as exc:
        checks["voice"] = {"ok": False, "detail": str(exc), "fix": "Set STUDIO_VOICE=auto or none."}
    agent_ok, agent_detail = agent_available()
    checks["agent_sdk"] = {"ok": agent_ok, "detail": agent_detail, "optional": True,
                           "fix": "" if agent_ok else "Set ANTHROPIC_API_KEY to let Claude build richer scenes."}
    render_ready = all(checks[k]["ok"] for k in ("node", "hyperframes_cli", "ffmpeg", "ffprobe"))
    return {"render_ready": render_ready, "checks": checks}


def _run(args: list[str], cwd: Path, timeout: int) -> subprocess.CompletedProcess:
    argv = hyperframes_argv() + args
    try:
        return subprocess.run(argv, cwd=cwd, env=render_env(), capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise RenderError(f"HyperFrames CLI not found ({argv[0]}). Install Node.js 22.19+.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RenderError(f"HyperFrames `{args[0]}` timed out after {timeout}s.") from exc


def _tail(proc: subprocess.CompletedProcess, lines: int = 25) -> str:
    text = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    return "\n".join(text.splitlines()[-lines:])


def check(project: Path) -> tuple[bool, str]:
    proc = _run(["check"], project, timeout=300)
    return proc.returncode == 0, _tail(proc, 40)


def render(project: Path, output: Path, quality: str = "") -> Path:
    s = config.settings
    output.parent.mkdir(parents=True, exist_ok=True)
    proc = _run(["render", "-o", str(output), "-q", quality or s.studio_render_quality], project,
                timeout=s.studio_render_timeout_sec)
    if proc.returncode != 0 or not output.exists():
        raise RenderError("Render failed:\n" + _tail(proc))
    return output
