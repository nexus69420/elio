# Connecting GitHub and models

## GitHub: one-time code

Open **Connections → Connect GitHub**, copy the short code, open GitHub, enter it, and authorize Elio. The connection completes automatically. Codes expire; Cancel stops the pending connection. No app registration, callback setup, client secret, or personal token is required from the user.

The deployment owner must register one Elio OAuth App on GitHub, enable **Device Flow**, and configure its public client ID:

```dotenv
GITHUB_OAUTH_CLIENT_ID=your-elio-client-id
```

Restart the API with that setting. The code does not ship another application's client ID or impersonate an existing client. Without an Elio client ID, the UI explains that sign-in is unavailable and disables the button.

Device sessions and access tokens stay on the server. Polling honors GitHub's interval and slow-down responses. Cancelling, expiry, and denial end the session. Disconnect removes local GitHub credentials and tools and invalidates pending device sessions. It does not delete the GitHub account's authorization grant; users can revoke that grant in GitHub's authorized-app settings. If the app is configured to issue expiring tokens, users must reconnect when the token expires; automatic refresh is not implemented yet.

Legacy OAuth callback and PAT APIs remain for compatibility, but the standard UI uses device sign-in.

[GitHub device authorization documentation](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps#device-flow)

## OpenRouter: hosted models

In **Settings**, choose **OpenRouter (free hosted models)** and select **Connect OpenRouter**. Sign in and approve on OpenRouter; Elio returns to Settings with a user-owned key. The browser sign-in uses S256 PKCE and one-use state. Alternatively, enter an OpenRouter key under Advanced and Save.

- Free-only chat is enabled by default. It permits `openrouter/free` and `:free` model IDs, also applying a zero input/output price ceiling to provider routing. Paid model overrides are rejected before sending a request.
- The default option is labeled **Elio free pool**. The saved `openrouter/free` value is a compatibility alias that Elio expands into a small ordered list of general-purpose `:free` models, rather than calling the opaque router that can select classifiers. The pool is NVIDIA Nemotron 3.5 Super VL, INTELLECT-4, and GLM-5.3. Their zero text prices and structured-response/reasoning parameters were checked against the public catalog on 21 December 2026; catalog presence does not verify inference. The pool disables reasoning for responsiveness. Custom model IDs are used as selected.
- Other free model IDs are discovered from OpenRouter. Availability and quotas can change; the zero-price ceiling remains in force for every fallback. Catalog availability is not proof of successful inference. See [chat behavior](CHAT.md) for deadlines and retry limits.
- Paid models require explicitly disabling free-only chat and saving settings. There is no automatic paid-model fallback on a quota error. Cost rollups use OpenRouter's reported usage cost when available; check OpenRouter billing for final charges.
- Each account's OpenRouter rate limits apply. Elio can make multiple calls per task; a task is not one provider request.
- Disconnect clears Elio's saved key. The key can also be revoked from the user's OpenRouter account.

The default callback is `http://127.0.0.1:8000/oauth/openrouter/callback`. Configure `ORCHESTRATOR_PUBLIC_URL` and `FRONTEND_PUBLIC_URL` for the actual installation. The browser must reach the API callback. Compose already sets the frontend return URL to port 5174; adjust both API and worker service environment blocks for another origin, as described in [development setup](DEVELOPMENT.md).

[OpenRouter sign-in documentation](https://openrouter.ai/docs/guides/overview/auth/oauth) · [Provider price limits](https://openrouter.ai/docs/guides/routing/provider-selection) · [Usage limits](https://openrouter.ai/docs/api/reference/limits)

## Local models and memory

Ollama remains supported with the existing supervisor, specialist, and embedding model settings. Provider selection does not install model weights.

Semantic memory now has a separate setting:

| Setting | Behavior |
|---------|----------|
| Provider default | Ollama embeddings for Ollama/Anthropic; OpenAI embeddings for OpenAI; off for OpenRouter |
| Off | Task history and outputs remain available; semantic lessons are not retrieved or saved |
| Local Ollama | Uses the configured local host and embedding model |
| OpenAI | Uses the configured OpenAI-compatible endpoint/key and embedding model; charges may apply |

OpenRouter sign-in starts with semantic memory off, so no Ollama installation or embedding API is required. Switching out of stub uses the effective runtime provider for collection selection. Existing Chroma data is left on disk; provider-qualified collection names keep different embedding sources separate.

For environment configuration:

```dotenv
LLM_PROVIDER=openrouter
ORCHESTRATOR_STUB_LLM=0
OPENROUTER_API_KEY=
OPENROUTER_SUPERVISOR_MODEL=openrouter/free
OPENROUTER_SPECIALIST_MODEL=openrouter/free
OPENROUTER_FREE_ONLY=1
EMBEDDING_PROVIDER=auto
```

Saved Settings override environment defaults. Never commit real credentials. Connector/model configuration is workspace-wide in this single-workspace prototype. Redis stores credentials server-side; protect the API with `ORCHESTRATOR_API_TOKEN` when appropriate. Compose now enables append-only Redis persistence with a dedicated volume. This does not add an encrypted secrets vault.

## Verification scope

Automated checks cover device polling/rate control, denial/expiry, cancellation, actor binding, disconnect races, PKCE exchange/replay, redacted settings, free-only guards (including agent overrides), model discovery filtering, and a complete mocked OpenRouter task without Ollama. Real GitHub authorization requires the deployment's client ID and human consent. Live OpenRouter inference requires a user account/key and remains a separate acceptance check.
