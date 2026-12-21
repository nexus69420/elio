"""Scene builder backed by the Claude Agent SDK (Claude Code as a library).

The agent starts from the working template composition and improves it inside the reel's project folder.
It may only read/write files in that folder and run HyperFrames check/snapshot/lint/docs commands.
If it fails, overspends, or leaves the project failing `check`, the template version is restored.
"""
from __future__ import annotations

import asyncio
import os
import shlex
import shutil
from pathlib import Path
from typing import Any

from orchestrator import config
from orchestrator.studio.schemas import Reel

FILE_TOOLS = {"Read", "Write", "Edit", "MultiEdit", "Glob", "Grep"}
HF_SUBCOMMANDS = {"check", "snapshot", "lint", "docs", "inspect", "validate"}
BLOCKED_TOOLS = ["WebFetch", "WebSearch", "Task", "NotebookEdit", "TodoWrite"]


def _api_key() -> str:
    try:
        from orchestrator.runtime_llm import runtime_llm

        return (runtime_llm.get().get("anthropic_api_key") or "").strip()
    except Exception:  # noqa: BLE001
        return (config.settings.anthropic_api_key or "").strip()


def agent_available() -> tuple[bool, str]:
    try:
        import claude_agent_sdk  # noqa: F401
    except ImportError:
        return False, "claude-agent-sdk is not installed"
    if not _api_key():
        return False, "no Anthropic API key (Settings or ANTHROPIC_API_KEY)"
    return True, "ready"


def wants_agent() -> bool:
    from orchestrator.studio.crew import studio_crew

    choice = (config.settings.studio_scene_builder or "auto").lower()
    if choice == "template" or not studio_crew.active("scene_builder"):
        return False
    available, detail = agent_available()
    if choice == "agent_sdk" and not available:
        raise RuntimeError(f"STUDIO_SCENE_BUILDER=agent_sdk but the Agent SDK is not ready: {detail}")
    return available


def _inside(project: Path, raw: Any) -> bool:
    if not raw:
        return True  # Glob/Grep without a path default to cwd (the project)
    try:
        target = (project / str(raw)).resolve() if not os.path.isabs(str(raw)) else Path(str(raw)).resolve()
    except Exception:  # noqa: BLE001
        return False
    return target == project or project in target.parents


def bash_allowed(command: str, hf_argv: list[str]) -> bool:
    """Only HyperFrames inspection commands, or harmless listing, with no shell chaining."""
    if any(token in command for token in (";", "&&", "||", "|", "`", "$(", ">", "<")):
        return False
    try:
        argv = shlex.split(command)
    except ValueError:
        return False
    if argv[:len(hf_argv)] == hf_argv and len(argv) > len(hf_argv):
        return argv[len(hf_argv)] in HF_SUBCOMMANDS
    if argv and argv[0] in {"npx", "hyperframes"}:
        rest = [a for a in argv[1:] if not a.startswith("-")]
        if argv[0] == "npx" and rest and rest[0].startswith("hyperframes"):
            rest = rest[1:]
        return bool(rest) and rest[0] in HF_SUBCOMMANDS
    return bool(argv) and argv[0] in {"ls", "pwd"} and all(".." not in a for a in argv[1:])


def make_permission_callback(project: Path, hf_argv: list[str]):
    from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

    async def can_use_tool(tool_name: str, tool_input: dict[str, Any], _context):
        if tool_name in FILE_TOOLS:
            path = tool_input.get("file_path") or tool_input.get("path") or tool_input.get("notebook_path")
            if _inside(project, path):
                return PermissionResultAllow()
            return PermissionResultDeny(message="Only files inside this reel project may be used.")
        if tool_name == "Bash":
            if bash_allowed(str(tool_input.get("command", "")), hf_argv):
                return PermissionResultAllow()
            return PermissionResultDeny(message="Only HyperFrames check/snapshot/lint/docs commands are allowed.")
        return PermissionResultDeny(message=f"{tool_name} is not available in Elio Studio.")

    return can_use_tool


def build_prompt(reel: Reel, hf_cmd: str, direction: str = "") -> str:
    if not direction:
        from orchestrator.studio.crew import SCENE_BUILDER_DIRECTION

        direction = SCENE_BUILDER_DIRECTION
    return f"""You are the motion designer for a vertical short video (1080x1920) in this folder.
Read CLAUDE.md, storyboard.json, timings.json, style.json and index.html first.

index.html is a working baseline made from a template. Turn it into a polished, high-retention reel in the
"{reel.style}" style:
- Keep every scene's on-screen words, scene start/duration, the caption elements and their timings,
  and the <audio id="voice"> element exactly as they are.
{direction.strip()}
- Use only inline HTML/CSS/SVG and the GSAP already loaded. No other network assets, no external fonts.
- Keep all text inside the platforms' safe area described in CLAUDE.md (`check` warns with outside_safe_zone).

When you are done editing, run `{hf_cmd} check` and fix every error. Then run
`{hf_cmd} snapshot --at 1,5,10` (adjust to the length), open the PNGs it writes, and fix overflowing or
overlapping text. Finish with a passing check and a two-line summary of what you changed."""


async def _prompt_stream(text: str):
    yield {"type": "user", "message": {"role": "user", "content": text}}


async def build_with_agent(project: Path, reel: Reel) -> dict[str, Any]:
    """Run the agent; returns {"ok", "notes", "cost_usd"}. Restores the template on failure."""
    from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, TextBlock, query

    from orchestrator.studio import render as render_mod

    from orchestrator.studio.crew import studio_crew

    s = config.settings
    builder = studio_crew.get("scene_builder")
    budget = float(builder["settings"].get("max_budget_usd") or s.studio_agent_max_budget_usd)
    hf_argv = render_mod.hyperframes_argv()
    hf_cmd = " ".join(hf_argv)
    index = project / "index.html"
    backup = project / "index.template.html"
    shutil.copyfile(index, backup)

    env = {**render_mod.render_env(), "ANTHROPIC_API_KEY": _api_key()}
    options = ClaudeAgentOptions(
        cwd=str(project),
        permission_mode="default",
        allowed_tools=[],
        disallowed_tools=BLOCKED_TOOLS,
        can_use_tool=make_permission_callback(project, hf_argv),
        setting_sources=[],
        max_turns=s.studio_agent_max_turns,
        max_budget_usd=max(0.1, min(budget, 20.0)),
        model=builder["model"] or s.studio_agent_model or None,
        env=env,
    )
    notes: list[str] = []
    cost = 0.0
    error = ""
    try:
        async with asyncio.timeout(s.studio_render_timeout_sec):
            async for message in query(prompt=_prompt_stream(build_prompt(reel, hf_cmd, builder["instructions"])), options=options):
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock) and block.text.strip():
                            notes.append(block.text.strip())
                elif isinstance(message, ResultMessage):
                    cost = float(message.total_cost_usd or 0.0)
                    if message.is_error:
                        error = f"agent stopped: {message.subtype}"
    except Exception as exc:  # noqa: BLE001
        error = f"agent failed: {str(exc)[:300]}"

    summary = notes[-1][:600] if notes else ""
    if not error:
        ok, output = render_mod.check(project)
        if not ok:
            error = "agent's composition failed `hyperframes check`:\n" + output[-800:]
    if error:
        shutil.copyfile(backup, index)
        return {"ok": False, "notes": f"Kept the template version ({error})", "cost_usd": cost}
    return {"ok": True, "notes": summary, "cost_usd": cost}
