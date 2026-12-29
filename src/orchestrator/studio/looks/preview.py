"""Every look on the creator's own footage: one still each, shown as the pictures in the editor's Style panel."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from orchestrator.studio import media, render
from orchestrator.studio.schemas import Reel


def draw(project: Path, reel: Reel, *, source_duration: float) -> int:
    """Write looks/<id>.jpg for each look. The opening line is laid out by each style's own plan. Returns how many worked."""
    from orchestrator.studio.edit import plan_lines
    from orchestrator.studio.editor_pipeline import apply_recipe_defaults
    from orchestrator.studio.looks import LOOKS, build_look_html
    from orchestrator.studio.recipes import get_recipe

    out = project / "looks"
    out.mkdir(exist_ok=True)
    done = 0
    for look_id, look in LOOKS.items():
        target = out / f"{look_id}.jpg"
        if target.exists():
            done += 1
            continue
        recipe = get_recipe(look_id)
        trial = reel.model_copy(deep=True)
        trial.style = look_id
        lines = plan_lines(trial.edit.words, "talking_head", [], recipe)
        # the moment that shows the style best: the first of its own frames that lasts a second
        shown = next((n for n, ln in enumerate(lines) if ln.layout in ("popin", "split")
                      and trial.edit.words[ln.last].end - trial.edit.words[ln.first].start > 1), 0)
        trial.edit.lines = lines
        apply_recipe_defaults(trial.edit, recipe, generated_voice=False)
        page, tl = build_look_html(trial, look, source_duration=source_duration)
        span = tl.line_spans[shown] or next((s for s in tl.line_spans if s), (0, 1))
        at = f"{max(span[0] + 0.3, span[1] - 0.35):.2f}"
        with tempfile.TemporaryDirectory(dir=project) as folder:
            root = Path(folder)
            for name in ("media", "sfx"):
                if (project / name).exists():
                    os.symlink(project / name, root / name)
            (root / "index.html").write_text(page)
            (root / "meta.json").write_text(json.dumps({"id": "look", "name": look_id}))
            subprocess.run([*render.hyperframes_argv(), "snapshot", ".", "--at", at, "--no-end", "-o", "snaps"], cwd=root,
                           env=render.render_env(), capture_output=True, text=True, timeout=180)
            shot = next(iter(sorted(root.glob("snaps/*.png"))), None)
            if shot is None:
                continue
            media._run([media._tool("ffmpeg"), "-v", "error", "-y", "-i", str(shot), "-vf", "scale=360:-2", "-q:v", "4", str(root / "s.jpg")])
            shutil.move(root / "s.jpg", target)
            done += 1
    return done
