"""Full member collection for groups via a Telethon bot client.

Bot API cannot enumerate chat members; Telethon's ``iter_participants``
(Channels.GetParticipants) can, for supergroups and channels where the bot
is a member. A single lazily-created client is shared across calls and runs
on the caller's running event loop.

Collected records are plain dicts:
    {"id": int, "name": str, "username": str, "is_bot": bool}
"""

from __future__ import annotations

import asyncio
import os
import time
from typing import Any


API_ID = int(os.environ.get("SCRAPER_API_ID", "34523232") or 0)
API_HASH = os.environ.get("SCRAPER_API_HASH", "ac5bbe32bedded491198d9cb24b958de")
SESSION_NAME = os.environ.get("SCRAPER_SESSION_NAME", "member_scraper")

_PER_CALL_TIMEOUT = float(os.environ.get("SCRAPER_TIMEOUT", "120") or 120)
_PAGE_SIZE = int(os.environ.get("SCRAPER_PAGE_SIZE", "200") or 200)

_CLIENT: Any = None
_CLIENT_LOCK = asyncio.Lock()
_CLIENT_CREATED_AT = 0.0

# chat_id -> last successful scrape (monotonic); guards against hammering.
_LAST_SCRAPE: dict[int, float] = {}
SCRAPE_COOLDOWN = float(os.environ.get("SCRAPER_COOLDOWN", "300") or 300)


def scrape_available() -> bool:
    return bool(API_ID and API_HASH)


def last_scrape_age(chat_id: int) -> float | None:
    stamp = _LAST_SCRAPE.get(int(chat_id))
    if stamp is None:
        return None
    return time.monotonic() - stamp


def _peer_candidates(chat_id: int) -> list[Any]:
    from telethon.tl.types import PeerChannel

    candidates: list[Any] = [chat_id]
    if str(chat_id).startswith("-100"):
        candidates.append(int(str(chat_id)[4:]))
        candidates.append(PeerChannel(int(str(chat_id)[4:])))
    elif chat_id < 0:
        candidates.append(-chat_id)
    return candidates


async def _get_client(bot_token: str) -> Any:
    global _CLIENT, _CLIENT_CREATED_AT
    async with _CLIENT_LOCK:
        if _CLIENT is not None:
            return _CLIENT
        from telethon import TelegramClient

        client = TelegramClient(
            SESSION_NAME,
            API_ID,
            API_HASH,
            device_model="NaVaBot",
            system_version="Linux",
            app_version="member-scraper",
        )
        await client.start(bot_token=bot_token)
        _CLIENT = client
        _CLIENT_CREATED_AT = time.monotonic()
        return client


def _record_name(entity: Any) -> str:
    parts = []
    for attribute in ("first_name", "last_name"):
        value = str(getattr(entity, attribute, "") or "").strip()
        if value:
            parts.append(value)
    name = " ".join(parts).strip()
    if not name:
        username = str(getattr(entity, "username", "") or "").strip().lstrip("@")
        name = f"@{username}" if username else ""
    return name


async def collect_members(
    bot_token: str,
    chat_id: int,
    *,
    include_bots: bool = False,
    force: bool = False,
) -> list[dict[str, Any]]:
    """Enumerate every member of ``chat_id``; raises on failure.

    Honors a per-chat cooldown so repeated mass mentions do not re-scrape,
    unless ``force`` is set.
    """
    if not scrape_available():
        raise RuntimeError("member scraper is not configured (API_ID/API_HASH)")
    if not force:
        age = last_scrape_age(chat_id)
        if age is not None and age < SCRAPE_COOLDOWN:
            return []

    client = await asyncio.wait_for(
        _get_client(bot_token), timeout=_PER_CALL_TIMEOUT
    )

    records: list[dict[str, Any]] = []
    last_error: Exception | None = None
    for candidate in _peer_candidates(int(chat_id)):
        try:
            async for participant in client.iter_participants(
                candidate, limit=None
            ):
                user = getattr(participant, "user", participant)
                user_id = int(getattr(user, "id", 0) or 0)
                if user_id <= 0:
                    continue
                is_bot = bool(getattr(user, "bot", False))
                if is_bot and not include_bots:
                    continue
                records.append(
                    {
                        "id": user_id,
                        "name": _record_name(user)[:100],
                        "username": str(
                            getattr(user, "username", "") or ""
                        ).lstrip("@")[:32],
                        "is_bot": is_bot,
                    }
                )
            last_error = None
            break
        except Exception as exc:  # try next peer form
            last_error = exc
            continue
    if last_error is not None:
        raise last_error

    _LAST_SCRAPE[int(chat_id)] = time.monotonic()
    return records


async def shutdown() -> None:
    global _CLIENT
    async with _CLIENT_LOCK:
        if _CLIENT is not None:
            try:
                await _CLIENT.disconnect()
            except Exception:
                pass
            _CLIENT = None
