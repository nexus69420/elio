# Chat behavior

User messages appear on the right; assistant replies appear on the left. Replies and prose approvals render Markdown, including lists, emphasis, code blocks, links, and tables. Raw HTML is skipped and model-supplied remote images are not loaded.

Follow-ups create task records linked by `parent_task_id` in the existing JSON payload, so existing databases need no column migration. The conversation API returns up to 20 turns. The runtime supplies up to 11 preceding turns, capped at 6,000 characters per user message and 10,000 per completed assistant reply. Failed or rejected replies do not become assistant context. New chat clears the parent. Recents shows the latest turn of each loaded chain, and the `chat` URL parameter restores the selected conversation after refresh.

While a reply is running, the composer permits drafting and blocks sending into that same conversation. The API also rejects follow-ups to active parents. This is not an idempotency guarantee against concurrent duplicate submissions from multiple clients. Starting a new chat leaves background work running; cancellation is not implemented.

## Routing and bounded requests

`execution_mode` accepts `auto`, `chat`, or `work`. Quick selects chat without tools. Assist selects Auto, using conservative keyword/path rules to send explicit tool, connected-app, research, or execution requests to the existing workflow. A “no tools” instruction selects chat; an explicit Work/Deep mode or agent pack takes precedence. Affirmative continuations of tool work stay on that workflow. This is a first rule-based router, not a semantic classifier. Use Work for a tool request it misclassifies. The direct assistant is told it has no tools and must not claim to have performed external actions.

Direct chat passes history as actual user/assistant messages. It respects supervisor enablement, explicit model overrides, custom instructions and format preferences; default planner instructions are excluded. Existing explicit/global final-approval settings still apply. There is no new automatic approval of replies or tool actions.

OpenRouter calls have a 45-second total deadline (`OPENROUTER_REQUEST_TIMEOUT`) and a 4,096-token output cap. Direct generation has a 75-second overall budget excluding time waiting for approval. An empty/unusable stream may retry once if no text has been displayed. Partial replies, authentication, credit and rate-limit errors do not automatically retry. Structured workflow responses get at most two attempts to return a JSON object with the required fields. This does not add external-write retries or idempotency guarantees.

## Activity and streaming

`GET /v1/tasks/{task_id}/events` is an authenticated SSE endpoint. The browser uses fetch streaming so it can send the existing API-key and actor headers. It reconnects with a full current snapshot; ordinary task polling remains a fallback. Disconnecting the browser does not cancel the worker.

The worker publishes public activity and final-answer text through Redis. Animated dots accompany actual stages such as Thinking, Working, Searching the web, Running code, Reading, Reviewing, and Writing. Labels are not randomly rotated. Brief stages may pass between snapshots; this is current activity, not a durable event timeline.

Final synthesis streams token deltas through the OpenAI-compatible/OpenRouter SSE, Anthropic SSE, or Ollama NDJSON paths. Provider reasoning and internal JSON planning/review messages are not displayed as answer text. The stub remains deterministic and does not simulate provider typing. A streamed answer stays marked Draft until required approval completes. Rejection, truncation, and interrupted streams are not presented as completed replies. Activity/partial-answer snapshots expire after one day; completed messages remain in task persistence.

Direct chat starts streaming as soon as the model supplies answer text, without planning, specialist, review, embedding, or title-polishing calls. Tool workflows still stream only their final synthesis. Neither path makes provider inference itself faster. Free-only guards apply to both paths.

## Verification

`tests/test_chat_streaming.py` covers pre-completion text publication, reasoning exclusion, usage accounting, interrupted/truncated streams, provider framing, event authentication, lineage persistence, active-parent rejection, and history reaching the model. The existing graph integration test also exercises streamed synthesis.

Browser checks used both the previous live OpenRouter result and an isolated synthetic provider: Markdown emphasis, left/right alignment, animated dots, partial replies, completed state, follow-up ordering, and refresh recovery. Earlier live free-router follow-ups failed during planning, motivating the direct path and curated pool. On 26 October a real direct-chat smoke test streamed first text at 1.33 seconds and its full three-step reply at 1.58 seconds with one model call and $0 reported cost. A live follow-up preserved context and returned three shorter bullets. A separate structured-response request passed. These are small smoke checks, not a latency benchmark or proof that every model/workflow is reliable.

`tests/test_direct_chat.py` additionally covers route selection, a one-call direct path, role-preserving history, no planner call, bounded empty-response/JSON retries, no retry after partial output or rate limits, deadlines, and preserved final approval/rejection.
