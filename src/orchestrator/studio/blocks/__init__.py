"""Blocks library: the reusable pieces every style is built from.

Frame blocks own a line (the six classic layouts plus picture wall, chat reveal, bar chart, stack push,
quote card and terminal typer). Hit blocks land on one word (big word, counter, beat flash, lower third).
Style recipes pick blocks; the composer (footage.py) asks each block for its markup, CSS and tweens.
"""
from __future__ import annotations

from orchestrator.studio import schemas
from orchestrator.studio.blocks.base import Block, Ctx, Out
from orchestrator.studio.blocks.classic import CLASSIC
from orchestrator.studio.blocks.frames import FRAMES
from orchestrator.studio.blocks.hits import HITS

REGISTRY: dict[str, Block] = {b.id: b for b in [*CLASSIC, *FRAMES, *HITS]}
FRAME_IDS = tuple(b.id for b in [*CLASSIC, *FRAMES])
HIT_IDS = tuple(b.id for b in HITS)

# The schema's lists are the contract the API validates against; the registry must match them.
assert FRAME_IDS == schemas.LAYOUTS, (FRAME_IDS, schemas.LAYOUTS)
assert HIT_IDS == schemas.HITS, (HIT_IDS, schemas.HITS)
assert tuple(b for b in FRAME_IDS if REGISTRY[b].faceless) == schemas.FACELESS_LAYOUTS


def get_block(block_id: str) -> Block:
    return REGISTRY[block_id]


def catalog() -> list[dict]:
    return [b.public() for b in REGISTRY.values()]


__all__ = ["Block", "Ctx", "Out", "REGISTRY", "FRAME_IDS", "HIT_IDS", "get_block", "catalog"]
