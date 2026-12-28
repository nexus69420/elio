"""Publisher agent: sends approved reels to connected accounts, now or at a scheduled time."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from orchestrator.schemas import utc_now
from orchestrator.studio import social
from orchestrator.studio import store as store_mod
from orchestrator.studio.crew import studio_crew
from orchestrator.studio.schemas import Post, PublishRequest, Reel

NAMES = {"youtube": "YouTube", "instagram": "Instagram"}


def parse_when(value: str) -> datetime | None:
    if not value:
        return None
    when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("Scheduled time needs a timezone (ISO 8601 with Z or an offset).")
    return when.astimezone(timezone.utc)


def build_posts(reel: Reel, req: PublishRequest) -> list[Post]:
    board = reel.storyboard
    settings_ = studio_crew.get("publisher")["settings"]
    when = parse_when(req.scheduled_at)
    kit = reel.post_kit or {}
    tags = list(kit.get("hashtags") or (board.hashtags if board else []))
    base_caption = kit.get("caption") or (board.caption if board else "")
    caption = req.caption.strip() or (base_caption + ("\n\n" + " ".join(f"#{t}" for t in tags) if tags else ""))
    title = req.title.strip() or kit.get("title") or (board.title if board else reel.prompt[:80])
    if settings_.get("add_shorts_tag", True) and "#shorts" not in title.lower():
        title = f"{title[:90]} #Shorts"
    posts = []
    for platform in dict.fromkeys(req.platforms):
        if platform not in social.PLATFORMS:
            raise ValueError(f"Unknown platform {platform!r}")
        if not social.connected(platform):
            raise ValueError(f"Connect {NAMES[platform]} on the Connections page first.")
        posts.append(Post(platform=platform, title=title, caption=caption,
                          scheduled_at=when.isoformat().replace("+00:00", "Z") if when else "",
                          privacy=(req.youtube_privacy or settings_.get("youtube_privacy", "private"))
                          if platform == "youtube" else ""))
    return posts


def _save_post(reel: Reel, post: Post) -> Reel:
    post.updated_at = utc_now()
    reel.posts = [post if p.id == post.id else p for p in reel.posts]
    return store_mod.reel_store.save(reel)


async def publish_post(reel_id: str, post_id: str) -> Post | None:
    store = store_mod.reel_store
    reel = store.get(reel_id)
    post = next((p for p in reel.posts if p.id == post_id), None) if reel else None
    if reel is None or post is None or post.status not in {"scheduled", "failed"}:
        return post
    post.status, post.error = "posting", ""
    reel = _save_post(reel, post)
    try:
        if not studio_crew.active("publisher"):
            raise social.SocialError("The Publisher agent is switched off on the Agents page.")
        video = Path(reel.video_path)
        if not video.is_file():
            raise social.SocialError("The rendered video file is missing.")
        tags = list((reel.post_kit or {}).get("hashtags") or (reel.storyboard.hashtags if reel.storyboard else []))
        result = await social.publish(post.platform, video, title=post.title, caption=post.caption,
                                      tags=tags, privacy=post.privacy or "private")
        post.status, post.remote_id, post.url = "posted", result["remote_id"], result["url"]
    except Exception as exc:  # noqa: BLE001
        post.status, post.error = "failed", str(exc)[:1000]
    reel = store.get(reel_id) or reel
    _save_post(reel, post)
    return post
