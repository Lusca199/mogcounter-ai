"""Dashboard web e API JSON do MogCounter AI (Patch 1.00 · Season 1)."""

from contextlib import asynccontextmanager
import datetime
import os
import re
from urllib.parse import urlparse

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates

import database
from utils.tiers import CARD_FINISHES, CARD_OPACITIES, TAGLINE_MAX_LEN, get_aura_tier
from version import SEASON, SEASON_LABEL, VERSION

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_UNSAFE_URL_CHARS_RE = re.compile(r"[\s\"'()<>\\`\x00-\x1f\x7f]")
_LOCAL_BG_BLOB_RE = re.compile(r"^/api/card/[0-9A-Za-z_\-]+/bg(\?v=[0-9]+)?$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")

_EVENT_LABELS = {
    "mog": "Mog",
    "reversal": "Reversal",
    "shield_blocked": "Escudo",
    "bounty": "Bounty coletado",
    "bounty_placed": "Bounty criado",
    "duel": "Duelo",
    "transfer": "Transferência",
    "cassino": "Cassino",
    "daily": "Daily",
    "shop_buy": "Loja",
    "rollem_luck": "Rollem sorte",
    "rollem_bad": "Rollem azar",
}

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _sanitize_hex_color(value: str | None, fallback: str) -> str:
    candidate = (value or "").strip()
    if _HEX_COLOR_RE.match(candidate):
        return candidate.lower()
    return fallback.lower() if _HEX_COLOR_RE.match((fallback or "").strip()) else "#f59e0b"


def _sanitize_https_url(value: str | None) -> str:
    candidate = (value or "").strip()
    if not candidate or len(candidate) > 512:
        return ""
    if _UNSAFE_URL_CHARS_RE.search(candidate):
        return ""
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return ""
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        return ""
    return candidate


def _sanitize_bg_url(value: str | None) -> str:
    candidate = (value or "").strip()
    if _LOCAL_BG_BLOB_RE.match(candidate):
        return candidate
    return _sanitize_https_url(candidate)


def _sanitize_tagline(value: str | None) -> str:
    if not value:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub(" ", str(value))
    collapsed = " ".join(cleaned.split())
    return collapsed[:TAGLINE_MAX_LEN].strip()


def _format_event_time(value) -> str:
    if isinstance(value, str):
        try:
            value = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value
    if isinstance(value, datetime.datetime):
        return value.strftime("%d/%m %H:%M")
    if isinstance(value, datetime.date):
        return value.strftime("%d/%m")
    return "—"


def _event_label(event_type: str | None) -> str:
    key = (event_type or "").strip().lower()
    return _EVENT_LABELS.get(key, key.replace("_", " ").capitalize() or "Evento")


def _extract_initials(name: str | None) -> str:
    tokens = [t for t in re.split(r"[\s_\-.]+", (name or "").strip()) if t]
    if not tokens:
        return "?"
    if len(tokens) == 1:
        return tokens[0][:2].upper()
    return (tokens[0][0] + tokens[1][0]).upper()


def _serialize_event(event: dict) -> dict:
    created_at = event.get("created_at")
    if isinstance(created_at, (datetime.datetime, datetime.date)):
        iso_ts = created_at.isoformat()
    else:
        iso_ts = str(created_at) if created_at is not None else None
    event_type = event.get("event_type") or ""
    return {
        "id": event.get("id"),
        "created_at": iso_ts,
        "time_label": _format_event_time(created_at),
        "event_type": event_type,
        "event_label": _event_label(event_type),
        "actor_id": event.get("actor_id"),
        "actor_name": event.get("actor_name"),
        "target_id": event.get("target_id"),
        "target_name": event.get("target_name"),
        "delta": int(event.get("delta") or 0),
        "details": event.get("details") or "",
    }


def _enrich_player(row: dict) -> dict:
    tier = get_aura_tier(int(row.get("aura") or 0))
    return {
        **row,
        "avatar_url": _sanitize_https_url(row.get("avatar_url")),
        "tier": {
            "key": tier["key"],
            "name": tier["name"],
            "title": tier["title"],
            "color_hex": tier["color_hex"],
            "flavor": tier["flavor"],
        },
    }


def _serialize_card_data(user_id: str, card: dict, avatar_url: str = "") -> dict:
    raw_tier = card.get("tier") or get_aura_tier(int(card.get("aura") or 0))
    tier = {
        "key": raw_tier["key"],
        "name": raw_tier["name"],
        "title": raw_tier["title"],
        "color_hex": raw_tier["color_hex"],
        "flavor": raw_tier["flavor"],
    }
    raw_custom = (card.get("custom_color") if card.get("custom_color") is not None else card.get("card_color")) or ""
    raw_custom = str(raw_custom).strip()
    custom_color = raw_custom.lower() if _HEX_COLOR_RE.match(raw_custom) else ""
    effective_color = custom_color or tier["color_hex"].lower()

    finish = card.get("finish") if card.get("finish") in CARD_FINISHES else "matte"
    bg_opacity = card.get("bg_opacity") if card.get("bg_opacity") in CARD_OPACITIES else "subtle"
    bg_opacity_value = CARD_OPACITIES[bg_opacity]
    tagline = _sanitize_tagline(card.get("tagline"))
    bg_url = _sanitize_bg_url(card.get("bg_url"))
    safe_avatar = _sanitize_https_url(avatar_url) or _sanitize_https_url(card.get("avatar_url"))

    return {
        "found": bool(card.get("found")),
        "user_id": str(card.get("user_id") or user_id),
        "user_name": card.get("user_name") or card.get("name") or "Desconhecido",
        "aura": int(card.get("aura") or 0),
        "rank": card.get("rank", "?"),
        "mogs_given": int(card.get("mogs_given") or 0),
        "mogs_received": int(card.get("mogs_received") or 0),
        "duels_won": int(card.get("duels_won") or 0),
        "duels_lost": int(card.get("duels_lost") or 0),
        "win_streak": int(card.get("win_streak") or 0),
        "best_streak": int(card.get("best_streak") or 0),
        "peak_aura": int(card.get("peak_aura") or 0),
        "bounty": int(card.get("bounty") or 0),
        "shield_active": bool(card.get("shield_active")),
        "daily_streak": int(card.get("daily_streak") or 0),
        "card_color": effective_color,
        "custom_color": custom_color,
        "bg_url": bg_url,
        "has_bg_blob": bool(card.get("has_bg_blob")),
        "finish": finish,
        "finish_label": CARD_FINISHES[finish]["label"],
        "bg_opacity": bg_opacity,
        "bg_opacity_value": bg_opacity_value,
        "tagline": tagline,
        "finishes_catalog": CARD_FINISHES,
        "opacities_catalog": CARD_OPACITIES,
        "avatar_url": safe_avatar,
        "tier": tier,
        "recent_events": [_serialize_event(ev) for ev in (card.get("recent_events") or [])],
    }


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Reutiliza o pool compartilhado se já iniciado pelo bot, ou cria se rodar standalone
    await database.init_db()
    yield


app = FastAPI(title="MogCounter AI Dashboard", version=VERSION, lifespan=lifespan)
templates = Jinja2Templates(directory=os.path.join(_BASE_DIR, "templates"))
templates.env.filters["fmt_time"] = _format_event_time
templates.env.filters["event_label"] = _event_label
templates.env.filters["initials"] = _extract_initials


@app.get("/health", response_class=JSONResponse)
async def health():
    return {
        "status": "ok",
        "db_connected": database.pool is not None,
        "version": VERSION,
        "season": SEASON,
    }


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    overview = await database.get_server_overview()
    raw_leaderboard = await database.get_leaderboard(limit=25)
    raw_bounties = await database.get_active_bounties(limit=10)
    raw_ledger = await database.get_recent_ledger(limit=15)

    leaderboard = [_enrich_player(row) for row in raw_leaderboard]
    bounties = [_enrich_player(row) for row in raw_bounties]
    ledger = [_serialize_event(ev) for ev in raw_ledger]

    return templates.TemplateResponse(
        request=request,
        name="leaderboard.html",
        context={
            "request": request,
            "overview": overview,
            "leaderboard": leaderboard,
            "bounties": bounties,
            "ledger": ledger,
            "db_connected": database.pool is not None,
            "app_version": VERSION,
            "current_season": SEASON,
            "season_label": SEASON_LABEL,
        },
    )


@app.get("/card/{user_id}", response_class=HTMLResponse)
async def get_card(request: Request, user_id: str, avatar: str | None = None):
    raw_card = await database.get_user_card_data(user_id)
    card = _serialize_card_data(user_id, raw_card, avatar_url=avatar or "")
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            **card,
            "db_connected": database.pool is not None,
            "app_version": VERSION,
            "current_season": SEASON,
            "season_label": SEASON_LABEL,
        },
    )


@app.get("/api/leaderboard", response_class=JSONResponse)
async def api_leaderboard(limit: int = Query(default=25, ge=1, le=100)):
    overview = await database.get_server_overview()
    players = [_enrich_player(row) for row in await database.get_leaderboard(limit=limit)]
    bounties = [_enrich_player(row) for row in await database.get_active_bounties(limit=10)]
    return {
        "players": players,
        "bounties": bounties,
        "overview": overview,
        "db_connected": database.pool is not None,
    }


@app.get("/api/card/{user_id}", response_class=JSONResponse)
async def api_card(user_id: str, avatar: str | None = None):
    raw_card = await database.get_user_card_data(user_id)
    payload = _serialize_card_data(user_id, raw_card, avatar_url=avatar or "")
    payload["db_connected"] = database.pool is not None
    return payload


@app.get("/api/card/{user_id}/bg")
async def api_card_bg(user_id: str):
    getter = getattr(database, "get_card_bg_blob", None)
    if getter is None:
        return JSONResponse({"detail": "Background not found"}, status_code=404)
    blob_res = await getter(user_id)
    if not blob_res:
        return JSONResponse({"detail": "Background not found"}, status_code=404)
    blob_bytes, mime = blob_res
    if not blob_bytes:
        return JSONResponse({"detail": "Background not found"}, status_code=404)
    return Response(
        content=blob_bytes,
        media_type=mime or "image/webp",
        headers={
            "Cache-Control": "public, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.get("/api/ledger", response_class=JSONResponse)
async def api_ledger(
    user_id: str | None = None,
    limit: int = Query(default=15, ge=1, le=100),
):
    events = [_serialize_event(ev) for ev in await database.get_recent_ledger(user_id=user_id, limit=limit)]
    return {
        "events": events,
        "db_connected": database.pool is not None,
    }
