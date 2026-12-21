from __future__ import annotations

import asyncio

from orchestrator.activity import activity_store
from orchestrator.graph import nodes
from orchestrator.llm.errors import ModelResponseError
from orchestrator.schemas import ApprovalLevel, ApprovalRequest, TaskStatus
from orchestrator.runtime_agents import DEFAULT_SUPERVISOR_INSTRUCTIONS

SYSTEM = """You are Elio, a helpful conversational assistant. Answer the latest user message directly.
Use the previous conversation to resolve follow-ups. Match the user's requested format and be concise.
This chat path has no tools: do not claim to browse, access accounts, run code, or change files.
If the request needs those capabilities, explain the limitation and suggest Work mode.
Return the answer itself in Markdown, never an internal JSON plan or a description of agent roles.
"""


async def direct_reply(task_id: str, messages: list[dict[str, str]], force_hitl: bool) -> dict:
    profile = nodes.runtime_agents.get_agent("supervisor")
    if not profile.get("enabled", True):
        raise RuntimeError("The supervisor is disabled. Enable it in Agents to reply.")
    system = SYSTEM
    if profile.get("instructions") and profile["instructions"] != DEFAULT_SUPERVISOR_INSTRUCTIONS:
        system += "\nOperator preferences:\n" + profile["instructions"] + "\nAnswer directly, without an execution plan."
    if profile.get("output_contract"):
        system += "\nOutput format: " + profile["output_contract"]
    nodes._bind_context(task_id, "assistant")
    nodes._save_task_progress(task_id, status=TaskStatus.synthesizing)
    span = nodes.trace_store.start_span(task_id=task_id, name="chat", agent="assistant")
    try:
        # At most two attempts, and never restart a reply the user has already seen.
        async with asyncio.timeout(75):
            for attempt in range(2):
                try:
                    response = await nodes.llm_client.chat(
                        messages=[{"role": "system", "content": system}, *messages], stream=True,
                        model=nodes.runtime_agents.model_for("supervisor"),
                    )
                    break
                except ModelResponseError:
                    if attempt or activity_store.get(task_id).get("answer", "").strip():
                        raise
            else:
                raise AssertionError("unreachable")
        answer = response["content"]
        nodes.trace_store.end_span(span, input_tokens=response.get("input_tokens", 0), output_tokens=response.get("output_tokens", 0))
    except TimeoutError as exc:
        nodes.trace_store.end_span(span, status="error", attributes={"error": "Reply time limit reached"})
        raise RuntimeError("The reply reached its time limit. Try again or choose another model.") from exc
    except Exception as exc:
        nodes.trace_store.end_span(span, status="error", attributes={"error": str(exc)})
        raise

    if force_hitl or nodes.settings.hitl_force_final or nodes.runtime_agents.get_agent("supervisor").get("requires_hitl"):
        request = ApprovalRequest(task_id=task_id, level=ApprovalLevel.approve_action,
            reason="Final reply approval requested", proposed_action=answer,
            context={"kind": "chat_reply"})
        nodes.approval_queue.enqueue(request)
        nodes._save_task_progress(task_id, status=TaskStatus.awaiting_approval)
        resolved = await nodes.approval_queue.wait(request.id)
        if resolved.status.value == "rejected":
            return {"status": TaskStatus.rejected.value, "error": "Reply was not approved", "deliverable": answer}
        if resolved.status.value == "modified":
            answer = resolved.proposed_action
        elif resolved.status.value == "taken_over":
            answer = resolved.human_output
    nodes._save_task_progress(task_id, status=TaskStatus.completed, deliverable=answer)
    return {"status": TaskStatus.completed.value, "deliverable": answer}
