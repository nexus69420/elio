"""Built-in style packs. A pack is the look a composition template draws with."""
from __future__ import annotations

from typing import Any

STYLES: dict[str, dict[str, Any]] = {
    "kinetic": {
        "name": "Kinetic type",
        "description": "Dark cinematic background, big bold type, one warm accent colour, numbered steps, "
                       "glowing cards and word-by-word captions.",
        "colors": {"bg1": "#0b0606", "bg2": "#2a0d08", "ink": "#ffffff", "muted": "#b9a9a4",
                   "accent": "#ff5a36", "card": "rgba(255,255,255,0.06)", "card_edge": "rgba(255,90,54,0.55)", "card_ink": "#ffffff"},
        "font_display": "'Arial Black', 'Helvetica Neue', Arial, sans-serif",
        "font_body": "'Helvetica Neue', Arial, sans-serif",
        "caption": {"bg": "rgba(0,0,0,0.55)", "ink": "#ffffff", "active": "#ff5a36"},
    },
    "blueprint": {
        "name": "Blueprint",
        "description": "Bright blue grid background, chunky yellow label boxes, white UI cards with checkmarks, "
                       "playful and fast.",
        "colors": {"bg1": "#1d6fe0", "bg2": "#3f8cf2", "ink": "#ffffff", "muted": "#dbe8ff",
                   "accent": "#ffd21f", "card": "rgba(255,255,255,0.96)", "card_edge": "#0f172a", "card_ink": "#0f172a"},
        "font_display": "'Arial Black', 'Helvetica Neue', Arial, sans-serif",
        "font_body": "'Helvetica Neue', Arial, sans-serif",
        "caption": {"bg": "#ffd21f", "ink": "#111111", "active": "#1d4ed8"},
    },
}

DEFAULT_STYLE = "kinetic"


def get_style(style_id: str) -> dict[str, Any]:
    return {"id": style_id if style_id in STYLES else DEFAULT_STYLE, **STYLES.get(style_id, STYLES[DEFAULT_STYLE])}


def list_styles() -> list[dict[str, str]]:
    return [{"id": key, "name": value["name"], "description": value["description"]} for key, value in STYLES.items()]
