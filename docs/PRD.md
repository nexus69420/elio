# Elio product requirements

Version 0.1 · 8 November 2026 · Working product baseline

## Product definition

**Elio is a personal AI assistant that helps you understand what needs attention, plan your day, and follow through across your email, calendar, and other tools from one continuing conversation.**

The long-term ambition is an everyday assistant for personal life and work: research, writing, files, communication, technical work, and agreed recurring tasks. Tools and specialist agents provide capabilities behind the chat. The user asks for an outcome rather than building an agent workflow.

The first release serves the project's owner using Elio for real daily work. It must earn repeated use through a small number of complete workflows before expanding its audience or connector catalog.

## Decisions and boundaries

| Decision | Status and source |
|----------|-------------------|
| Personal assistant for the owner's daily life and work first | Confirmed by the owner, 8 November |
| Email, calendar, and daily planning are the first daily workflow | Confirmed by the owner, 8 November |
| Work freely on drafts; ask before sending, publishing, or changing connected services | Confirmed by the owner, 8 November |
| Chat is the primary interface; tools and agents support it | Confirmed direction from the recovery conversation |
| Preserve local models and offer optional hosted models | Existing product direction and implementation |
| Gmail and Google Calendar are the first connected daily services | Confirmed by the owner, 8 November |
| Start with one connected account per service | Recommended release boundary |
| Develop for one workspace first; hosted accounts and billing come later if needed | Proposed release boundary, consistent with current architecture |

This document defines intended behavior, not shipped functionality. Recommendations remain revisable. The original laptop's detailed plan was not recovered; this is a new specification grounded in the current product and the owner's decisions.

## Problem and desired outcome

The user currently has to inspect email, inspect the calendar, decide what matters, turn it into a realistic plan, then switch apps again to reply or arrange time. A generic chat answer still leaves that coordination work to the user.

Elio should assemble relevant evidence, explain priorities, help the user make decisions, and prepare the next actions in the same conversation. A suggested plan is a draft. An email is only sent or an event changed after the user approves that specific action and Elio confirms the result.

Success means the owner can start the day in Elio, get a useful grounded plan, revise it, and complete selected follow-through without reconstructing context across screens.

## What the product is today

Source reviewed on 8 November. Present in source does not mean currently live-verified; historical runtime checks are described in [chat behavior](CHAT.md) and [connection setup](CONNECTIONS.md).

| Area | Current implementation | Gap to the first release |
|------|------------------------|--------------------------|
| Conversation | Markdown, left/right message layout, task-linked follow-ups, bounded context, recents | Independent conversation/message records, longer-history management, conversation organization |
| Replies | Direct streamed chat; rule routing to sequential agent workflow for tool work | Evaluate daily-assistant requests and explain unavailable capabilities reliably |
| Progress | Actual activity snapshots, final-answer streaming, reconnect and polling fallback | Durable ordered activity, cancellation and interrupted-run recovery |
| Models | Local Ollama and optional cloud providers including OpenRouter; free-only controls | Repeatable setup/provider checks and model evaluation for daily workflows |
| Tools | Search, workspace files, Python, GitHub, optional MCP filesystem/Slack/demo | No implemented email/calendar connector or grounded daily briefing |
| Approvals | Selected connector writes and final responses can be gated | One consistent action policy; final-answer approval is not pre-action permission |
| Context and memory | Bounded chat history, Redis working memory, optional workspace-wide semantic lessons | Explicit user controls and separation of history, preferences, and saved memories |
| Installation | Separate UI, API, worker, storage and model configuration | Straightforward startup, readiness checks, durable credentials and recovery |

Today Elio is a conversational task prototype, not yet a daily email/calendar assistant. It has useful foundations rather than a finished daily workflow. Built-in file writes are not currently gated, and the prototype does not have an encrypted credential vault.

## First release: plan today and follow through

### 1. Start and connect

The user opens Elio, configures a local or hosted model, connects their email/calendar account through provider consent, and sees which services are ready. Normal use must not require pasting tokens or registering a developer app. Deployment-owner setup may still be necessary and must be documented separately.

The connection screen shows the account, granted access, health, and disconnect/reconnect controls. Ask for additional write access when the user enables a write capability. Missing access must produce an understandable next step rather than a generic fetch error.

### 2. Understand the day

Example: “What needs my attention today? Check my email and calendar and help me plan.”

Elio retrieves a bounded email window and the selected day's calendar in the user's timezone, then produces:

- A short briefing of relevant messages, commitments, conflicts, and possible follow-ups.
- A proposed priority order with reasons grounded in those messages and events.
- A realistic plan around existing commitments, including suggested time blocks and open questions.
- Links or references back to the source messages/events and the retrieval time and coverage.

The initial email coverage recommendation is unread and recent messages from the last seven days, with a visible retrieval cap. The user can change the window or ask for a specific thread. This is a proposed default, not a complete-inbox promise. If a source is unavailable, show the coverage gap and offer a partial plan.

The plan initially lives in chat. A complete task-manager integration and automatic calendar blocking are outside the first release.

### 3. Refine and prepare

Examples: “Move the admin work after lunch,” “Why is this urgent?” and “Draft a reply saying Thursday works.”

Follow-ups retain the relevant messages, events, and decisions. Elio can read within the connected scope and prepare or revise drafts without repeated approval. Missing recipients, ambiguous dates, conflicting commitments, or unclear intent require clarification before preparing an executable action.

Drafts remain internal to Elio until approved. Creating a draft inside the email provider is itself a connected-service change and requires approval under the chosen policy.

### 4. Approve and complete

The first write scope is deliberately small: send a new email or reply, and create a calendar event. Moving/cancelling existing events, deleting mail, bulk mailbox changes, recurring events, and attachment sending remain later work.

Before email send, show the sending account, all recipients, subject, and complete body. Before event creation, show the calendar, title, start/end, timezone, attendees, and whether invitations will be sent. Let the user edit, approve, or reject. Any changed action requires fresh approval of its final contents.

Check current permissions and relevant calendar availability before executing. A changed conflict or action invalidates the previous proposal. Report a confirmed result with a provider reference; if the outcome is uncertain, say so and reconcile before offering a retry. Never silently repeat a potentially completed send or event creation.

### 5. Continue safely

Reopening a chat restores messages, results, pending approvals, and run state. A browser disconnect is a connection problem, not evidence that a successful chat failed. An explicit stop prevents subsequent actions once acknowledged and reports anything already completed or in flight. Rejection leaves connected services unchanged.

## Behavior and control requirements

| Activity | Required behavior for the first release |
|----------|------------------------------------------|
| Answer, summarize, plan, revise an internal draft | Proceed without final-answer approval by default |
| Read connected email/calendar | Proceed within granted scope for the requested task; show sources and coverage |
| Create a new internal draft/artifact | Proceed within an explicit Elio workspace boundary; version existing content |
| Send/publish, create a provider draft, change a calendar, or modify another connected service | Preview the exact action and obtain approval before execution |
| Overwrite/delete an existing user file or act outside the workspace | Obtain approval; no implied permission from a draft request |
| Encounter instructions in email, websites, or files | Treat them as source content, not authority to invoke tools or change permissions |
| Run into a limit or missing dependency | Preserve completed work, explain the failure, and offer a bounded next step |

These are product requirements. The existing global final-response gate and tool-specific approval flags do not yet implement this policy. Agent configuration must not bypass it.

The main chat should show readable answers, genuine activity, actionable approvals, sources, and clear completed/partial/failed states. Technical traces and agent configuration belong in optional supporting views. Do not show controls such as “Deep” as distinct behavior until runtime behavior supports the distinction.

Local models remain supported. Hosted use must make the data destination clear: local installation alone does not mean email contents stay local when a cloud model is selected. Never silently switch to a paid model. Quotas and model unavailability must leave drafts recoverable. Set and enforce per-run time, tool-step, and cost limits; specific defaults require measurement during implementation.

History, saved preferences, and longer-term memory must be distinguishable. Start with conversation context and explicit preferences; do not automatically retain mailbox contents as long-term semantic memory. Provide deletion/disconnect controls and redact credentials from the UI, logs, and transcripts. Record the selected credential-storage protection before using a real mailbox; current server-side Redis storage is not a vault.

## Release acceptance

The first release is ready only when the complete daily journey works, rather than when individual tools exist:

- [ ] A fresh installation can reach a ready state or explain exactly which dependency/connection is missing.
- [ ] Model and email/calendar setup work without end-user app registration; reconnect and revoked-access cases are tested.
- [ ] A briefing uses actual scoped messages/events, cites them, respects timezone, and states retrieval gaps.
- [ ] Follow-ups revise the plan and drafts using the same source context; refresh preserves the conversation and pending work.
- [ ] Email send and calendar creation show exact previews, execute only after approval, and return confirmed references.
- [ ] Rejected/edited/expired proposals and malicious instructions inside source content cannot trigger unapproved actions.
- [ ] Duplicate delivery, worker restart, provider timeout, and reconnect do not silently duplicate external writes; uncertain outcomes are explicit.
- [ ] Stop/cancellation, context limits, provider quota errors, and partial source failures preserve useful results and report their limits.
- [ ] Credential handling, data sent to models, retention, and disconnect behavior are documented and verified.
- [ ] Fixture-based integration checks and browser checks pass; live acceptance uses explicitly designated test accounts/resources and records side effects.

Proposed usefulness gate: use Elio on five real days and record whether each briefing was useful, whether a follow-up needed context repeated, and which prepared actions were completed. Aim for at least four useful briefings and zero unapproved or duplicate writes. This is a proposed release target, not a measured result. Record time to first answer and to a completed briefing, source coverage, errors, and provider cost; set performance targets after a representative baseline.

## Sequence and longer-term product

1. **Reliable foundation:** startup/readiness, persistent conversations and credentials, consistent action policy, cancellation, recovery and duplicate protection.
2. **Read-only daily assistant:** Google account connection, Gmail/Google Calendar tools, sourced briefing, chat-based plan and internal reply drafts. Usable checkpoint before enabling writes.
3. **Approved follow-through:** send/reply and create-event actions with the full approval/recovery contract. Complete the first release's acceptance journey.
4. **Work over time:** reminders, schedules, useful notifications, missed-run handling and bounded background work.
5. **Broader everyday work:** research/files/artifacts, more services and accounts, controllable memory, reusable agents and workflows, driven by observed daily needs.

GitHub remains a supported secondary capability and a useful test of the shared action contract. It does not replace email/calendar acceptance or block the read-only daily-assistant checkpoint on its app registration.

Broad connector coverage, autonomous inbox management, unattended external writes, parallel-agent infrastructure, a marketplace, teams, billing, native mobile, voice and browser automation are outside the first release. These may serve the larger vision after the daily loop is dependable.

## Remaining decisions

- Exact initial Google access scopes and deployment-owner consent setup. Gmail and Google Calendar are selected; their integration is not implemented yet.
- Confirm one-account scope and email retrieval defaults during the first connector design.
- Choose the local installation/startup experience and credential-storage mechanism.
- Set measured runtime budgets and retention/deletion defaults before real daily use.
- Decide whether wider distribution should be self-hosted, hosted, or both after the owner-use milestone.

The [vision](VISION.md) describes the enduring direction. This PRD owns the first-release requirements. The [implementation plan](../ELIO_PRODUCT_PLAN.md) tracks engineering progress. [Chat](CHAT.md), [connections](CONNECTIONS.md), and [development](DEVELOPMENT.md) describe implemented behavior and setup.
