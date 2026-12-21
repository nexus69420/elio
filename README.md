# Elio

**An everyday AI assistant, built around chat.**

Elio is being built as one place to ask for help with daily work and life: research a question, draft a document, organize information, work across your apps, or follow through on a recurring task. Tools and specialized agents provide the capabilities behind the conversation.

Describe the outcome, let Elio choose the appropriate tools and agents, follow its progress, approve actions when needed, and come back later to continue the work.

> Early prototype. The current app links task turns into conversations, with formatted replies, live activity, and final-answer streaming. Reminders, recurring tasks, and many capabilities below are planned.

## Where Elio is going

- **Everyday help:** research, writing, planning, information management, and personal admin alongside technical work.
- **Connected work:** use files, email, calendars, messaging, documents, and other apps from one conversation.
- **Appropriate capabilities:** answer simple questions directly and bring in specialists for work that needs them.
- **Work that continues:** preserve context, handle follow-ups, provide manageable memory, and support reminders and recurring work.
- **Visible actions:** show progress, tool results, proposed changes, approvals, and clear outcomes or failures.
- **Model choice:** retain local execution and local models while allowing optional cloud providers.

The target includes requests such as “research this and draft a brief,” “turn these meeting notes into actions,” and “summarize my inbox every morning.” Email access and scheduling are not implemented yet.

The first release is for the owner's daily use: Gmail, Google Calendar, and planning the day. Elio should prepare drafts freely and ask before sending, publishing, or changing connected services. Gmail and calendar integration are planned, not implemented.

Read the [product requirements and release scope](docs/PRD.md), [product vision](docs/VISION.md), [implementation roadmap](ELIO_PRODUCT_PLAN.md), and [GitHub/model connection guide](docs/CONNECTIONS.md).

See [chat behavior and streaming](docs/CHAT.md) for conversation limits, draft approvals, event handling, and verification scope.

## What exists today

The repository contains a single-workspace prototype with:

- React pages for Chat, Tasks, Connections, Agents, and Settings. Chat renders Markdown, right-aligned user messages, left-aligned replies, and actual worker activity with animated dots.
- Persistent follow-up chains with bounded conversation context, and final-answer token streaming over authenticated SSE.
- FastAPI task APIs, Celery background jobs, and PostgreSQL task persistence.
- A direct streaming path for simple chat, with mode/rule routing to LangGraph for memory retrieval, planning, sequential specialists, review, synthesis, approval, and persistence.
- Editable agent profiles and packs for research briefs, code review, and job applications.
- Web search, workspace files, Python execution, native GitHub tools, and MCP integration with demo, filesystem, GitHub, and Slack servers.
- GitHub device-code sign-in, model settings, persisted approvals, task history, audit records, transcripts, cost estimates, and tracing.
- Ollama, OpenAI-compatible, OpenRouter, Anthropic, and stub model paths.
- OpenRouter account sign-in, free-only chat guards, and optional semantic memory without a local model.

These are capabilities present in source, not a claim that every integration has been validated end to end.

### Current limits

Each submission still creates a task, linked to its preceding turn for conversation history. The model sees up to 11 earlier turns with per-message character limits; the UI displays up to 20 turns. Internal planning/specialist/review outputs are not streamed into the reply; only final synthesis is streamed, marked as a draft until approval. There is no task cancellation API. Quick uses direct chat; Assist routes conservatively; Work/Deep and agent packs use the workflow. Deep does not yet add different reasoning depth or cost budgets.

Approval gates cover selected connector actions and final output. Built-in workspace file writes are currently ungated, so “ask before acting” is not a universal approval policy. Consistent action approvals are part of the first milestone.

## Run locally

See the [development guide](docs/DEVELOPMENT.md) for prerequisites, host/Windows setup, separate terminal commands, and verification.

For the container development stack, install Docker Compose and configure `.env`:

```bash
cp .env.example .env
```

With the default Ollama provider, install Ollama on the host and pull the configured models:

```bash
ollama pull qwen2.5:7b
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

Start the stack:

```bash
docker compose up -d
```

- UI: [localhost:5174](http://localhost:5174)
- API docs: [localhost:8000/docs](http://localhost:8000/docs)
- Jaeger: [localhost:16686](http://localhost:16686)

Compose publishes UI port 5174 and sets its sign-in return URL accordingly. Host UI development uses port 5173. For another origin, change `FRONTEND_PUBLIC_URL` in both API and worker environment blocks.

## Stack and repository

| Area | Implementation |
|------|----------------|
| API and persistence | FastAPI, SQLAlchemy, PostgreSQL |
| Task execution | LangGraph, Celery, Redis |
| Memory | Redis working memory, Chroma semantic lessons |
| UI | React, TypeScript, Vite |
| Tools and apps | Built-in tools, native GitHub, MCP |
| Diagnostics | OpenTelemetry, Jaeger, transcripts, audit, cost estimates |

- `src/orchestrator/`: API, runtime, agents, tools, memory, and tracing.
- `web/`: chat workspace and supporting pages.
- `mcp_servers/`: connector servers.
- `tests/` and `evals/`: existing checks and stub evaluation cases.

Elio began as agent orchestration, became Mission Control, and evolved into a chat-first workspace. The next milestone is a reliable conversational foundation, followed by a sourced Gmail/calendar daily briefing and approved follow-through. See the PRD for acceptance criteria and proposed release boundaries.
