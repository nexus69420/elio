"""YouTube and Instagram accounts: sign-in (OAuth) and posting.

Each creator brings their own developer app (a Google Cloud OAuth client; a Meta app), because both
platforms tie upload permission to an app the owner controls:

- YouTube: Data API v3 `videos.insert` (resumable upload), scopes youtube.upload + youtube.readonly.
  Until Google audits the API project, uploads are locked to private.
- Instagram: Graph API with Facebook Login for Business, for an Instagram professional account linked to
  a Facebook Page. Reels are sent from this machine with Meta's resumable upload (rupload.facebook.com),
  so no public video URL is needed. Meta apps in Development mode work for the app's own admins.

Tokens are kept in Redis next to Elio's other runtime settings and never returned to the browser.
"""
from __future__ import annotations

import asyncio
import json
import secrets
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlencode

import httpx
import redis

from orchestrator.config import settings

REDIS_KEY = "orchestrator:social"
STATE_PREFIX = "orchestrator:social_state:"
STATE_TTL = 600
GRAPH_VERSION = "v26.0"

YT_SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
IG_SCOPES = "instagram_basic,instagram_content_publish,pages_show_list,pages_read_engagement,business_management"
PLATFORMS = ("youtube", "instagram")


class SocialError(RuntimeError):
    pass


def _r() -> redis.Redis:
    return redis.Redis.from_url(settings.redis_url, decode_responses=True)


def _load() -> dict[str, Any]:
    raw = _r().get(REDIS_KEY)
    try:
        return json.loads(raw) if raw else {}
    except ValueError:
        return {}


def _save(data: dict[str, Any]) -> None:
    _r().set(REDIS_KEY, json.dumps(data))


def redirect_uri(platform: str) -> str:
    return f"{settings.orchestrator_public_url.rstrip('/')}/oauth/social/{platform}/callback"


def _mask(value: str) -> str:
    return f"{value[:6]}…{value[-4:]}" if len(value) > 12 else ("set" if value else "")


SETUP = {
    "youtube": [
        "Open console.cloud.google.com and create a project (or pick one).",
        "APIs & Services → Library → enable “YouTube Data API v3”.",
        "OAuth consent screen: External, add your Google account as a test user.",
        "Credentials → Create OAuth client ID → Web application, and add the redirect URI shown here.",
        "Paste the client ID and secret below, save, then Connect.",
    ],
    "instagram": [
        "Your Instagram account must be a Business or Creator account linked to a Facebook Page.",
        "Open developers.facebook.com → My Apps → Create app → type Business.",
        "Add the “Facebook Login for Business” product and put the redirect URI shown here in Valid OAuth "
        "Redirect URIs (Meta may require it to start with http://localhost rather than 127.0.0.1).",
        "Keep the app in Development mode: you, as its admin, can post to your own account without app review.",
        "Paste the App ID and App secret below, save, then Connect.",
    ],
}


def public_view() -> dict[str, Any]:
    data = _load()
    out: dict[str, Any] = {}
    for platform in PLATFORMS:
        cfg = data.get(platform, {})
        account = cfg.get("account") or {}
        out[platform] = {
            "configured": bool(cfg.get("client_id") and cfg.get("client_secret")),
            "connected": bool(cfg.get("token")),
            "client_id": cfg.get("client_id", ""),
            "client_secret": _mask(cfg.get("client_secret", "")),
            "account": account,
            "connected_at": cfg.get("connected_at", ""),
            "redirect_uri": redirect_uri(platform),
            "setup": SETUP[platform],
            "notes": ("Uploads from an unaudited Google API project stay private until Google approves it."
                      if platform == "youtube" else
                      "Instagram allows up to 50 API posts per account per 24 hours and has no native "
                      "scheduling; Elio holds scheduled posts and sends them on time."),
        }
    return out


def set_app(platform: str, client_id: str, client_secret: str) -> dict[str, Any]:
    if platform not in PLATFORMS:
        raise SocialError("Unknown platform")
    data = _load()
    cfg = data.get(platform, {})
    if client_id.strip():
        cfg["client_id"] = client_id.strip()
    if client_secret.strip():
        cfg["client_secret"] = client_secret.strip()
    data[platform] = cfg
    _save(data)
    return public_view()


def disconnect(platform: str) -> dict[str, Any]:
    data = _load()
    cfg = data.get(platform, {})
    for key in ("token", "account", "connected_at"):
        cfg.pop(key, None)
    data[platform] = cfg
    _save(data)
    return public_view()


def start(platform: str) -> str:
    """Return the provider sign-in URL for the browser."""
    cfg = _load().get(platform, {})
    if not (cfg.get("client_id") and cfg.get("client_secret")):
        raise SocialError("Add your app's client ID and secret first.")
    state = secrets.token_urlsafe(24)
    _r().setex(f"{STATE_PREFIX}{state}", STATE_TTL, platform)
    if platform == "youtube":
        return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
            "client_id": cfg["client_id"], "redirect_uri": redirect_uri(platform), "response_type": "code",
            "scope": YT_SCOPES, "access_type": "offline", "prompt": "consent", "state": state,
            "include_granted_scopes": "true",
        })
    if platform == "instagram":
        return f"https://www.facebook.com/{GRAPH_VERSION}/dialog/oauth?" + urlencode({
            "client_id": cfg["client_id"], "redirect_uri": redirect_uri(platform), "response_type": "code",
            "scope": IG_SCOPES, "state": state,
        })
    raise SocialError("Unknown platform")


async def finish(platform: str, code: str, state: str) -> None:
    r = _r()
    key = f"{STATE_PREFIX}{state}"
    if r.get(key) != platform:
        raise SocialError("Sign-in expired or did not start here. Try Connect again.")
    r.delete(key)
    data = _load()
    cfg = data.get(platform, {})
    async with httpx.AsyncClient(timeout=30) as client:
        if platform == "youtube":
            token = await _google_token(client, cfg, {"code": code, "grant_type": "authorization_code",
                                                     "redirect_uri": redirect_uri(platform)})
            cfg["token"] = token
            account = await _youtube_channel(client, token["access_token"])
        else:
            token = await _meta_user_token(client, cfg, code)
            cfg["token"] = token
            account = await _instagram_account(client, token["access_token"])
    cfg["account"] = account
    cfg["connected_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    data[platform] = cfg
    _save(data)


def _raise_for(resp: httpx.Response, what: str) -> dict[str, Any]:
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if resp.status_code >= 400:
        err = body.get("error")
        message = (err.get("message") if isinstance(err, dict) else None) or body.get("error_description") \
            or (err if isinstance(err, str) else "") or resp.text[:200]
        raise SocialError(f"{what} failed ({resp.status_code}): {str(message)[:300]}")
    return body


# ---------------------------------------------------------------- YouTube

async def _google_token(client: httpx.AsyncClient, cfg: dict, extra: dict) -> dict[str, Any]:
    resp = await client.post("https://oauth2.googleapis.com/token", data={
        "client_id": cfg["client_id"], "client_secret": cfg["client_secret"], **extra})
    body = _raise_for(resp, "Google sign-in")
    token = {"access_token": body["access_token"], "expires_at": time.time() + int(body.get("expires_in", 3600)) - 60}
    token["refresh_token"] = body.get("refresh_token") or (cfg.get("token") or {}).get("refresh_token", "")
    return token


async def _youtube_access(client: httpx.AsyncClient) -> str:
    data = _load()
    cfg = data.get("youtube", {})
    token = cfg.get("token") or {}
    if not token:
        raise SocialError("YouTube is not connected.")
    if token.get("expires_at", 0) > time.time():
        return token["access_token"]
    if not token.get("refresh_token"):
        raise SocialError("YouTube sign-in expired. Connect again.")
    cfg["token"] = await _google_token(client, cfg, {"grant_type": "refresh_token",
                                                     "refresh_token": token["refresh_token"]})
    data["youtube"] = cfg
    _save(data)
    return cfg["token"]["access_token"]


async def _youtube_channel(client: httpx.AsyncClient, access: str) -> dict[str, Any]:
    resp = await client.get("https://www.googleapis.com/youtube/v3/channels",
                            params={"part": "snippet", "mine": "true"},
                            headers={"Authorization": f"Bearer {access}"})
    items = _raise_for(resp, "Reading your channel").get("items") or []
    if not items:
        raise SocialError("This Google account has no YouTube channel.")
    snippet = items[0]["snippet"]
    return {"id": items[0]["id"], "name": snippet.get("title", ""),
            "avatar": ((snippet.get("thumbnails") or {}).get("default") or {}).get("url", "")}


async def upload_youtube(video: Path, *, title: str, description: str, tags: list[str],
                         privacy: str = "private") -> dict[str, str]:
    meta = {
        "snippet": {"title": title[:100], "description": description[:5000], "tags": tags[:15],
                    "categoryId": "22"},
        "status": {"privacyStatus": privacy if privacy in {"private", "unlisted", "public"} else "private",
                   "selfDeclaredMadeForKids": False},
    }
    size = video.stat().st_size
    async with httpx.AsyncClient(timeout=httpx.Timeout(60, read=600, write=600)) as client:
        access = await _youtube_access(client)
        init = await client.post(
            "https://www.googleapis.com/upload/youtube/v3/videos",
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers={"Authorization": f"Bearer {access}", "X-Upload-Content-Type": "video/mp4",
                     "X-Upload-Content-Length": str(size)},
            json=meta,
        )
        _raise_for(init, "Starting the YouTube upload")
        location = init.headers.get("Location")
        if not location:
            raise SocialError("YouTube did not return an upload address.")
        done = await client.put(location, content=video.read_bytes(),
                                headers={"Authorization": f"Bearer {access}", "Content-Type": "video/mp4"})
        body = _raise_for(done, "Uploading to YouTube")
    video_id = body.get("id", "")
    return {"remote_id": video_id, "url": f"https://youtube.com/shorts/{video_id}" if video_id else ""}


# ---------------------------------------------------------------- Instagram

def _graph(path: str) -> str:
    return f"https://graph.facebook.com/{GRAPH_VERSION}/{path.lstrip('/')}"


async def _meta_user_token(client: httpx.AsyncClient, cfg: dict, code: str) -> dict[str, Any]:
    short = _raise_for(await client.get(_graph("oauth/access_token"), params={
        "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
        "redirect_uri": redirect_uri("instagram"), "code": code}), "Facebook sign-in")
    long = _raise_for(await client.get(_graph("oauth/access_token"), params={
        "grant_type": "fb_exchange_token", "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
        "fb_exchange_token": short["access_token"]}), "Getting a long-lived token")
    return {"access_token": long["access_token"],
            "expires_at": time.time() + int(long.get("expires_in", 60 * 86400))}


async def _instagram_account(client: httpx.AsyncClient, access: str) -> dict[str, Any]:
    body = _raise_for(await client.get(_graph("me/accounts"), params={
        "fields": "name,instagram_business_account{id,username,profile_picture_url}", "access_token": access}),
        "Reading your Facebook Pages")
    for page in body.get("data") or []:
        ig = page.get("instagram_business_account")
        if ig:
            return {"id": ig["id"], "name": "@" + ig.get("username", ""), "page": page.get("name", ""),
                    "avatar": ig.get("profile_picture_url", "")}
    raise SocialError("No Instagram professional account is linked to a Facebook Page you manage. "
                      "Link one in Instagram settings (Account type and tools → Page), then connect again.")


async def upload_instagram(video: Path, *, caption: str, poll_seconds: float = 5.0,
                           max_wait: float = 600.0) -> dict[str, str]:
    cfg = _load().get("instagram", {})
    token = (cfg.get("token") or {}).get("access_token")
    ig_id = (cfg.get("account") or {}).get("id")
    if not token or not ig_id:
        raise SocialError("Instagram is not connected.")
    if (cfg.get("token") or {}).get("expires_at", 0) < time.time():
        raise SocialError("Instagram sign-in expired (60 days). Connect again.")
    async with httpx.AsyncClient(timeout=httpx.Timeout(60, read=600, write=600)) as client:
        container = _raise_for(await client.post(_graph(f"{ig_id}/media"), data={
            "media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200],
            "share_to_feed": "true", "access_token": token}), "Creating the Instagram reel")
        container_id = container["id"]
        upload_url = container.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{GRAPH_VERSION}/{container_id}"
        size = video.stat().st_size
        _raise_for(await client.post(upload_url, content=video.read_bytes(), headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)}), "Uploading the video")
        waited = 0.0
        while True:
            status = _raise_for(await client.get(_graph(container_id), params={
                "fields": "status_code,status", "access_token": token}), "Checking the upload")
            code = status.get("status_code")
            if code == "FINISHED":
                break
            if code in {"ERROR", "EXPIRED"}:
                raise SocialError(f"Instagram could not process the video: {status.get('status', code)}")
            if waited >= max_wait:
                raise SocialError("Instagram is still processing the video; try posting again later.")
            await asyncio.sleep(poll_seconds)
            waited += poll_seconds
        media = _raise_for(await client.post(_graph(f"{ig_id}/media_publish"), data={
            "creation_id": container_id, "access_token": token}), "Publishing the reel")
        media_id = media.get("id", "")
        link = _raise_for(await client.get(_graph(media_id), params={
            "fields": "permalink", "access_token": token}), "Reading the reel link") if media_id else {}
    return {"remote_id": media_id, "url": link.get("permalink", "")}


async def publish(platform: str, video: Path, *, title: str, caption: str, tags: list[str],
                  privacy: str = "private") -> dict[str, str]:
    if platform == "youtube":
        return await upload_youtube(video, title=title, description=caption, tags=tags, privacy=privacy)
    if platform == "instagram":
        return await upload_instagram(video, caption=caption)
    raise SocialError(f"Unknown platform {platform!r}")


def connected(platform: str) -> bool:
    return bool(_load().get(platform, {}).get("token"))


def account_of(platform: str) -> Optional[dict[str, Any]]:
    return _load().get(platform, {}).get("account")
