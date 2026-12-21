# Elio product plan

Updated 8 November 2026.

**Direction:** an everyday AI assistant that uses tools and specialized agents through a continuing chat to complete useful work across a person's apps and information.

The [vision](docs/VISION.md) explains the intended experience. The [PRD](docs/PRD.md) owns first-release requirements and separates confirmed choices from proposed boundaries. This plan tracks implementation: “exists” means present in source, not verified in a running environment. Checked items below are implemented; unchecked items remain planned.

**First-release direction, confirmed 8 November:** a personal assistant for the owner's daily life and work, starting with Gmail, Google Calendar, and planning the day. Prepare internal drafts freely; ask before sending, publishing, or changing connected services. This policy is a target, not a claim about current approval coverage.

Build in order: reliable foundation → read-only daily briefing and drafts → approved email/calendar actions. The last two checkpoints together complete the first daily-use release. GitHub remains a secondary capability and shared-policy test case.

## Current implementation baseline

| Area | Present in the code | Gap to the intended experience |
|------|---------------------|--------------------------------|
| Chat and tasks | Markdown chat, task-linked follow-ups, bounded history and recents | No independent conversation/message model; context is capped |
| Execution | Direct streamed chat or Celery/LangGraph plan/execute/review, selected by mode and conservative rules | Sequential specialists for tool work; no dependency-aware fan-out or semantic router |
| Progress | Activity snapshots over SSE, streamed final-answer tokens, polling fallback, traces, Inspect | No ordered event timeline or cancellation API |
| Approvals | PostgreSQL records, Redis notifications/polling, inline approve/modify/reject | Selected actions gated; built-in file writes ungated; final approval occurs after tools |
| Agents | Supervisor, research, analysis, writing, code, reviewer; profiles and presets | Everyday task categories, capability selection, and agent evaluations |
| Tools | Search, workspace files, Python execution, native GitHub subset, MCP | Structured results, consistent permissions, reliability, broader integrations |
| Connections | GitHub device-code sign-in; MCP demo/filesystem/GitHub/Slack configuration | Connection health/permissions and personal-admin connectors |
| Memory | Redis working memory and workspace-wide Chroma lessons | Conversation context and memory inspection/edit/forget controls |
| Models | Ollama, OpenAI-compatible, OpenRouter, Anthropic, stub; curated general-purpose free pool, bounded JSON repair and reply deadlines | Broader model evaluation and availability monitoring |
| Diagnostics | Audit, transcripts, estimated costs, OpenTelemetry/Jaeger | User-facing failure explanations and enforced budgets |
| Controls | Quick selects chat; Assist routes; Work/Deep and packs select the agent workflow | Deep shares the Work pipeline; no enforced depth or cost budgets |

## Milestone 1: reliable conversational foundation

**Outcome:** work through a task over multiple messages, see what Elio is doing, approve a proposed action, and reopen the conversation with its context intact.

### Conversation foundation

- [ ] Persist conversations and ordered user/assistant messages separately from task runs.
- [ ] Associate runs, approvals, and results with their conversation and initiating message.
- [x] Append follow-ups to the selected conversation; New chat starts a separate context.
- [x] Supply relevant history to the runtime with explicit context limits.
- [x] Reopen a conversation after refresh/restart without losing messages or completed outcomes.
- [x] Block follow-up submission while the selected run is active; allow drafting while it runs. Background work continues if New chat is selected.
- [x] Keep existing task records accessible when introducing conversations.

### Visible execution and control

- [ ] Display an ordered timeline of plans, steps, tool calls/results, approvals, and terminal outcomes.
- [x] Deliver live activity/answer snapshots and recover the current state after reconnecting. An ordered timeline remains planned.
- [ ] Support cancellation with an explicit terminal state. Prevent further actions once cancellation is acknowledged; show actions already completed or in flight.
- [x] Keep task listing read-only; determine failures from execution evidence rather than polling-time guesses.
- [ ] Define retry/recovery behavior so failures and duplicate job delivery do not silently repeat external writes.

### Consistent approvals

- [ ] Enforce approval before execution for writes covered by the user's policy, including built-in file writes.
- [ ] Show the target, action, and proposed arguments; validate edits and recheck permissions before execution.
- [ ] Preserve rejection and approval history. Final-answer approval must not substitute for permission to execute an earlier action.
- [ ] Resume pending approvals across API/worker boundaries and recover explicitly from interruption.
- [ ] Apply the PRD's draft/read/write policy consistently; ordinary replies and internal drafts should not require final-output approval by default.
- [ ] Provide startup/readiness checks and durable configuration/credential handling before daily mailbox use.

### Foundation acceptance criteria

Use fixture tools and the existing GitHub integration to exercise the shared approval and recovery contract. Live GitHub checks require deployment-owner registration and designated test resources. This is foundation validation; Gmail/calendar acceptance defines the first daily-use release.

This milestone is complete when:

1. Follow-ups correctly use earlier messages and tool results without requiring the user to restate context.
2. Refreshing/reopening restores messages, run status, completed results, and pending approvals.
3. A proposed issue write waits for approval; rejection causes no write; approval executes the displayed action once.
4. Progress and a clear result or actionable error are visible. Cancellation prevents subsequent actions once acknowledged.
5. Failure/restart checks cover persistence, approval resolution, external-write duplication, and recovery.
6. The journey passes integration checks with fixtures or explicitly designated test resources, followed by browser verification. The validation record identifies live dependencies and side effects.

## Milestone 2: Gmail, Google Calendar, and planning the day

**Outcome:** start the day with a sourced briefing, refine a realistic plan in chat, prepare replies, and approve selected follow-through. Requirements and detailed acceptance are in the [PRD](docs/PRD.md).

- [ ] Implement Google account connection for Gmail and Google Calendar; document deployment-owner consent setup and user-visible scopes.
- [ ] Connection health checks and understandable read/write permissions.
- [ ] Read a bounded, visible email window and the selected day's events in the user's timezone.
- [ ] Produce a sourced daily briefing and plan; expose missing coverage, conflicts, and retrieval time.
- [ ] Refine the plan and internal reply drafts with conversation context. No provider-side drafts without approval.
- [ ] Complete a read-only daily-assistant checkpoint before enabling connected writes.
- [ ] Send new emails/replies and create calendar events only after exact-action approval; revalidate edits, permissions, and conflicts.
- [ ] Reconcile uncertain outcomes and prevent duplicate writes across retries/restarts.
- [ ] Verify mailbox-data handling, credential protection, disconnect, retention, and deletion behavior.
- [ ] Rename, search, pin, and archive conversations.
- [ ] Separate explicit preferences from history; do not automatically store mailbox contents as semantic memory.
- [x] Direct streamed answers for simple requests; conservative routing retains the agent workflow for tools. Quick/Work modes make the choice explicit.
- [ ] Enforced step/time/cost budgets; intensity controls with actual runtime effects.
- [ ] Pass the PRD's fixture/browser/live acceptance journey and record the proposed five-day owner-use trial.

Start with the proposed one-account-per-service boundary. Bulk mailbox changes, moving/cancelling existing events, recurring events, and attachment sending are outside this release. Research/file attachments, meeting-note workflows, reusable custom agents, and broader memory controls remain expansion work rather than prerequisites for the daily loop.

## Milestone 3: work over time

**Outcome:** carry out agreed background and recurring work with visible history and user control.

- [ ] Reminders and scheduled/recurring tasks with timezone-aware scheduling.
- [ ] Persistent schedules, cancellation, missed-run behavior, and duplicate-run protection.
- [ ] Notifications that distinguish useful results, failures, and required user action.
- [ ] Background agents with bounded permissions and execution budgets.
- [ ] Project contexts and optional parallel specialists with dependency handling.

## Capability backlog

These extend the everyday-assistant direction; their ordering is not a release commitment.

| Area | Candidates |
|------|------------|
| Agents/workflows | Personal admin, researcher, writer, data analyst, meeting assistant, PR coworker, incident helper, docs writer, onboarding helper, security review |
| Connections | Gmail/Calendar/Drive, Notion, Linear/Jira, Discord, database readers, Sentry/Datadog, Figma, OpenAPI/webhooks |
| Tools | Browser interaction, repository/symbol search, Git/terminal actions, HTTP requests, explicit memory tools, structured questions to the user |
| Media/context | Images, voice input, richer files/artifacts, local folders as projects |
| Workspace | Command palette, keyboard navigation, onboarding, notifications, export/import, shareable transcripts |
| Quality | Step-level costs, proposed-action diffs, failure explanations, agent scorecards, connector/tool evaluations |
| Platform | Provider presets, model routing, secret handling, authentication/roles if expanding beyond one workspace |

## Working rules

- Update implementation status when behavior exists and its validation is recorded; mark partial integration explicitly.
- Reassess scope around complete user journeys rather than the number of tools/agents added.
- Preserve the single-workspace/local model path while hosted deployment and commercial scope remain undecided.
- Accounts, billing, collaboration, a marketplace, and native mobile clients have no committed release scope.
- Use the [development guide](docs/DEVELOPMENT.md) for current setup and verification limits.
