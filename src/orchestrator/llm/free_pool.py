"""General-purpose free endpoints, verified against the catalog on 2026-12-29.

Keep this small: the opaque free router can select classifiers. The provider's
zero-price ceiling remains mandatory even if a catalog entry changes later.

OpenRouter takes at most three, and moves to the next when one is busy. Every entry must support
response_format and let reasoning be switched off (the client does, to keep replies fast): a model
that insists on reasoning answers 400, which makes it no fallback at all.
"""
FREE_CHAT_MODELS = (
    "nvidia/nemotron-3.5-super-vl:free",
    "particle-ai/particle-1:free",
    "google/gemma-4-31b-it:free",
)
