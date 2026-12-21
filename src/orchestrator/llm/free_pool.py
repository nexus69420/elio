"""General-purpose free endpoints, verified against the catalog on 2026-12-21.

Keep this small: the opaque free router can select classifiers. The provider's
zero-price ceiling remains mandatory even if a catalog entry changes later.
"""
FREE_CHAT_MODELS = (
    "nvidia/nemotron-3.5-super-vl:free",
    "prime-intellect/intellect-4:free",
    "z-ai/glm-5.3:free",
)
