"""Conservative, zero-model-call routing for the initial chat fast path."""
import re

_TOOLS = re.compile(
    r"https?://|(?:^|\s)(?:/|~/|[A-Z]:\\)\S+|"
    r"\b(search|browse|surf|research|latest|current|look up|fetch|download|upload|"
    r"github|slack|repository|repo|workspace|attachment|attached|"
    r"read (?:the |my |this )?file|save|delete|send|email|calendar|"
    r"run|execute|debug|deploy|install|commit|push|create (?:a )?file|"
    r"write (?:a |the |to )?file|multi.agent)\b", re.IGNORECASE,
)
_CONTINUE = re.compile(r"^(?:yes|ok(?:ay)?|do it|go ahead|continue|proceed|apply it)[.! ]*$", re.IGNORECASE)
_NO_TOOLS = re.compile(r"\b(no tools|without tools|do not browse|don't browse|do not use tools)\b", re.IGNORECASE)


def execution_path(prompt: str, mode: str = "auto", *, preset_id: str = "", previous_path: str = "") -> str:
    if mode == "work" or preset_id:
        return "work"
    if mode == "chat":
        return "chat"
    if _NO_TOOLS.search(prompt):
        return "chat"
    if _TOOLS.search(prompt) or (previous_path == "work" and _CONTINUE.fullmatch(prompt.strip())):
        return "work"
    return "chat"
