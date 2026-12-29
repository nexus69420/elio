"""Looks: complete editing styles for a creator's own talking-head video.

A look decides where the speaker sits, what appears and on which word, and how the captions read. It draws the
same six layouts the storyboard offers (face, popin, split, pip, broll, explainer), each in its own way, so any
line can still be switched by hand. `stage.py` builds the page; each look lives in `styles_*.py`.
"""
from orchestrator.studio.looks.stage import LAYOUTS, Look, build_look_html
from orchestrator.studio.looks.styles_type import TYPE_LOOKS
from orchestrator.studio.looks.styles_scene import SCENE_LOOKS

LOOKS: dict[str, Look] = {look.id: look for look in [*TYPE_LOOKS, *SCENE_LOOKS]}

__all__ = ["LAYOUTS", "LOOKS", "Look", "build_look_html"]
