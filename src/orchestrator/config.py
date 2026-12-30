from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # llm provider: ollama | openai | anthropic (stub via ORCHESTRATOR_STUB_LLM)
    llm_provider: str = "ollama"
    ollama_host: str = "http://127.0.0.1:11434"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    anthropic_api_key: str = ""
    openrouter_api_key: str = ""
    openrouter_supervisor_model: str = "openrouter/free"
    openrouter_specialist_model: str = "openrouter/free"
    openrouter_free_only: bool = True
    openrouter_request_timeout: float = 120
    # auto keeps legacy provider behavior; OpenRouter defaults to no embeddings.
    embedding_provider: str = "auto"  # auto | none | ollama | openai
    supervisor_model: str = "qwen2.5:7b"
    specialist_model: str = "qwen2.5:3b"
    embed_model: str = "nomic-embed-text"
    # When provider != ollama, these defaults apply unless overridden
    openai_supervisor_model: str = "gpt-4o-mini"
    openai_specialist_model: str = "gpt-4o-mini"
    openai_embed_model: str = "text-embedding-3-small"
    anthropic_supervisor_model: str = "claude-3-5-haiku-latest"
    anthropic_specialist_model: str = "claude-3-5-haiku-latest"

    # When set, /v1/* requires Authorization: Bearer <token> or X-API-Key
    orchestrator_api_token: str = ""

    orchestrator_stub_llm: bool = False
    orchestrator_auto_approve: bool = False
    hitl_force_final: bool = True
    max_specialist_retries: int = 2
    review_pass_threshold: float = 0.6
    plan_confidence_threshold: float = 0.55
    code_exec_timeout_sec: int = 8
    search_max_results: int = 5

    database_url: str = "postgresql+psycopg://orchestrator:orchestrator@127.0.0.1:5432/orchestrator"
    redis_url: str = "redis://127.0.0.1:6379/0"
    celery_broker_url: str = "redis://127.0.0.1:6379/1"
    celery_result_backend: str = "redis://127.0.0.1:6379/2"

    otel_service_name: str = "agent-orchestration"
    otel_exporter_otlp_endpoint: str = "http://127.0.0.1:4318"
    otel_enabled: bool = True

    # Optional LangSmith (free Developer tier) — off by default
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "agent-orchestration"

    code_sandbox: str = "local"  # local | e2b
    e2b_api_key: str = ""

    # JSON list: [{"name":"demo","command":"python","args":["mcp_servers/demo_server.py"]}]
    mcp_servers: str = ""
    mcp_enabled: bool = True

    # GitHub OAuth (Connect with GitHub) — optional; can also be set in Mission Control
    github_oauth_client_id: str = ""
    github_oauth_client_secret: str = ""
    orchestrator_public_url: str = "http://127.0.0.1:8000"
    # The public page that tells ElevenLabs which app is asking to sign in.
    elevenlabs_client_id: str = "https://nexus69420.github.io/elio-connect/client.json"
    elevenlabs_model: str = "eleven_v4"  # eleven_flash_v2_5 costs half as much
    frontend_public_url: str = "http://127.0.0.1:5173"

    data_dir: Path = Path("./data")
    workspace_dir: Path = Path("./data/workspace")
    chroma_dir: Path = Path("./data/chroma")

    # Studio: code-made short video (see docs/STUDIO_PLAN.md)
    studio_dir: Path = Path("./data/studio")
    # Command that runs the HyperFrames CLI; split on spaces.
    hyperframes_cmd: str = "npx --yes hyperframes@0.10.57"
    # Optional overrides passed to HyperFrames (installed Chrome, ffmpeg/ffprobe binaries)
    hyperframes_browser_path: str = ""
    hyperframes_ffmpeg_path: str = ""
    hyperframes_ffprobe_path: str = ""
    studio_render_quality: str = "draft"  # draft | looks | delivery
    studio_render_timeout_sec: int = 900
    # Voice: auto (macOS say if present, else silent) | say | none
    studio_voice: str = "auto"
    studio_say_voice: str = "Samantha"
    studio_say_rate: int = 190
    # Scene builder: template | agent_sdk | auto (agent_sdk when an Anthropic key is set)
    studio_scene_builder: str = "auto"
    studio_agent_model: str = ""
    studio_agent_max_turns: int = 40
    studio_agent_max_budget_usd: float = 2.0
    # Editor: transcription model for uploaded footage/voice (faster-whisper: tiny | base | small | medium).
    # auto = small for English; for other languages medium when it is already on this computer, since small garbles them
    studio_whisper_model: str = "auto"
    # Final renders use this quality; prototypes use studio_render_quality
    studio_final_quality: str = "looks"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        self.studio_dir.mkdir(parents=True, exist_ok=True)

    def resolve_chat_model(self, role: str = "supervisor") -> str:
        provider = (self.llm_provider or "ollama").lower()
        if provider == "openai":
            return self.openai_supervisor_model if role == "supervisor" else self.openai_specialist_model
        if provider == "anthropic":
            return self.anthropic_supervisor_model if role == "supervisor" else self.anthropic_specialist_model
        return self.supervisor_model if role == "supervisor" else self.specialist_model

    def resolve_embed_model(self) -> str:
        if (self.llm_provider or "ollama").lower() == "openai":
            return self.openai_embed_model
        return self.embed_model


settings = Settings()
