"""TideSync DJ — FastAPI application.

Exposes the ingress dashboard and the control/observability API. The DJ engine
runs as a background task started in the lifespan handler.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

import httpx
from fastapi.responses import Response

from config import load_config
from engine import DJEngine
from ha_client import HAClient
from library import Library
from ma import MAClient
from plan import ClaudePlanner
from user_memory import UserStore

logging.basicConfig(level=logging.DEBUG, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# Keep the app's own modules at DEBUG, but silence third-party libraries whose
# DEBUG output is noisy AND sensitive: the anthropic SDK + httpx/httpcore log
# full request payloads (the listener context we send Claude) and can surface
# request headers — i.e. the API key. Quieting them to WARNING keeps that data
# out of the add-on log, matching the "never logged" promise in the README.
for _noisy in ("websockets", "anthropic", "httpx", "httpcore", "urllib3"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
_LOGGER = logging.getLogger("tidesync")

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config()
    if not config.anthropic_api_key:
        _LOGGER.info("No anthropic_api_key configured: vibes are read with keyword rules only.")

    ma = MAClient(config.ma_ws_url, token=config.ma_token, username=config.ma_username,
                  password=config.ma_password)
    ha = HAClient()
    planner = ClaudePlanner(config.anthropic_api_key, config.claude_model)
    users = UserStore(config.data_dir)
    library = Library(config.data_dir / "library.db")
    engine = DJEngine(config, ma, ha, planner, users, library)

    app.state.engine = engine
    app.state.config = config
    app.state.http = httpx.AsyncClient(timeout=15.0)

    await engine.start()
    _LOGGER.info("TideSync DJ started (model=%s)", config.claude_model)
    try:
        yield
    finally:
        await engine.shutdown()
        await app.state.http.aclose()
        _LOGGER.info("TideSync DJ stopped")


app = FastAPI(title="TideSync DJ", lifespan=lifespan)


@app.exception_handler(Exception)
async def _json_errors(request: Request, exc: Exception):
    """Always return JSON, never Starlette's plain-text 500.

    The UI parses every response as JSON; a plain-text 500 would surface to the
    user as a useless generic failure (this is what hid the real "like" error).
    """
    _LOGGER.exception("Unhandled error on %s", request.url.path)
    return JSONResponse({"ok": False, "error": str(exc)}, status_code=500)


class VibeBody(BaseModel):
    prompt: str


class EnergyBody(BaseModel):
    direction: str  # "up" | "down"


class VolumeBody(BaseModel):
    level: int  # 0-100


class PlayerBody(BaseModel):
    player_id: str


class UserSelectBody(BaseModel):
    slug: str


class UserAddBody(BaseModel):
    name: str


class UserRenameBody(BaseModel):
    slug: str
    name: str


class UndoBlockBody(BaseModel):
    token: str = ""


class SeedRadioBody(BaseModel):
    uri: str
    label: str = ""


class SavePlaylistBody(BaseModel):
    name: str = ""


class PlayNextBody(BaseModel):
    uri: str
    option: str = "next"


class QueueRemoveBody(BaseModel):
    item_id: str


class QueuePlayNowBody(BaseModel):
    item_id: str


class QueueMoveBody(BaseModel):
    item_id: str
    to_index: int


def _engine(request: Request) -> DJEngine:
    return request.app.state.engine


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return TEMPLATES.TemplateResponse("index.html", {"request": request})


@app.get("/status")
async def status(request: Request):
    return await _engine(request).status()


@app.get("/dj/status")
async def dj_status(request: Request):
    return await _engine(request).dj_status()


@app.post("/vibe")
async def set_vibe(request: Request, body: VibeBody):
    result = await _engine(request).set_vibe(body.prompt)
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.get("/queue")
async def queue(request: Request):
    return await _engine(request).queue_view()


@app.get("/search")
async def search(request: Request, q: str = ""):
    query = q.strip()
    return {"tracks": await _engine(request).search(query) if query else []}


@app.get("/art/{image_id}")
async def art(request: Request, image_id: str):
    """Proxy album art from Music Assistant so it loads inside HA ingress (same origin, HTTPS)."""
    if not image_id.isalnum():
        return Response(status_code=404)
    config = request.app.state.config
    url = f"http://{config.ma_host}:{config.ma_port}/imageproxy/{image_id}"
    try:
        upstream = await request.app.state.http.get(url, params={"size": 256})
    except httpx.HTTPError:
        return Response(status_code=502)
    if upstream.status_code != 200:
        return Response(status_code=404)
    return Response(upstream.content, media_type=upstream.headers.get("content-type", "image/jpeg"),
                    headers={"Cache-Control": "public, max-age=86400"})


@app.post("/queue/play_next")
async def queue_play_next(request: Request, body: PlayNextBody):
    # Only the two options the UI offers; anything else falls back to "next".
    option = body.option if body.option in ("next", "add") else "next"
    ok = await _engine(request).enqueue_uri(body.uri, option)
    payload = {"ok": True} if ok else {"ok": False, "error": "Music Assistant wouldn't add that song."}
    return JSONResponse(payload, status_code=200 if ok else 502)


@app.post("/queue/play_now")
async def queue_play_now(request: Request, body: QueuePlayNowBody):
    ok = await _engine(request).play_queue_item(body.item_id)
    payload = {"ok": True} if ok else {
        "ok": False,
        "error": "Music Assistant wouldn't play that song. It may already have played.",
    }
    return JSONResponse(payload, status_code=200 if ok else 502)


@app.post("/queue/remove")
async def queue_remove(request: Request, body: QueueRemoveBody):
    ok = await _engine(request).remove_queue_item(body.item_id)
    payload = {"ok": True} if ok else {
        "ok": False,
        "error": "Music Assistant wouldn't remove that song. It may already have played.",
    }
    return JSONResponse(payload, status_code=200 if ok else 502)


@app.post("/queue/move")
async def queue_move(request: Request, body: QueueMoveBody):
    ok = await _engine(request).move_queue_item(body.item_id, body.to_index)
    payload = {"ok": True} if ok else {
        "ok": False,
        "error": "Music Assistant wouldn't move that song. It may already have played.",
    }
    return JSONResponse(payload, status_code=200 if ok else 502)


@app.post("/tick")
async def tick(request: Request):
    result = await _engine(request).tick(reason="manual")
    status_code = 200 if result.get("ok") else 502
    return JSONResponse(result, status_code=status_code)


@app.get("/players")
async def players(request: Request):
    return {"players": await _engine(request).list_players()}


@app.post("/players/select")
async def select_player(request: Request, body: PlayerBody):
    result = await _engine(request).select_player(body.player_id)
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.post("/volume")
async def volume(request: Request, body: VolumeBody):
    result = await _engine(request).set_volume(body.level)
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.post("/previous")
async def previous(request: Request):
    result = await _engine(request).previous_track()
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.get("/users/profiles")
async def user_profiles(request: Request):
    return {"people": _engine(request).user_taste_profiles()}


@app.post("/start_radio")
async def start_radio(request: Request):
    result = await _engine(request).start_radio()
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.post("/start_radio_seed")
async def start_radio_seed(request: Request, body: SeedRadioBody):
    result = await _engine(request).start_radio_from_seed(body.uri, body.label)
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.post("/start_radio_current")
async def start_radio_current(request: Request):
    result = await _engine(request).start_radio_from_current()
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.post("/playpause")
async def playpause(request: Request):
    """Toggle play/pause based on the live player state."""
    result = await _engine(request).toggle_playback()
    return JSONResponse(result)


@app.post("/stop")
async def stop(request: Request):
    """Stop playback, clear the queue, and park the auto-DJ until restarted."""
    result = await _engine(request).stop()
    return JSONResponse(result)


@app.post("/pause")
async def pause(request: Request):
    # Kept for back-compat; delegates to the toggle so a paused player resumes.
    result = await _engine(request).toggle_playback()
    return JSONResponse(result)


@app.post("/skip")
async def skip(request: Request):
    result = await _engine(request).skip()
    return JSONResponse(result)


@app.post("/like")
async def like(request: Request):
    result = await _engine(request).like_current()
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.post("/block")
async def block(request: Request):
    result = await _engine(request).block_current()
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.post("/block/undo")
async def undo_block(request: Request, body: UndoBlockBody):
    result = await _engine(request).undo_block(body.token)
    return JSONResponse(result, status_code=200 if result.get("ok") else 400)


@app.post("/nudge")
async def nudge(request: Request):
    result = await _engine(request).nudge()
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.post("/energy")
async def energy(request: Request, body: EnergyBody):
    result = await _engine(request).nudge_energy(body.direction)
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.get("/users")
async def users(request: Request):
    return {"people": _engine(request).list_users()}


@app.post("/users/select")
async def select_user(request: Request, body: UserSelectBody):
    result = await _engine(request).select_user(body.slug)
    return JSONResponse(result, status_code=200 if result.get("ok") else 400)


@app.post("/users/add")
async def add_user(request: Request, body: UserAddBody):
    result = _engine(request).add_user(body.name)
    return JSONResponse(result, status_code=200 if result.get("ok") else 400)


@app.post("/users/rename")
async def rename_user(request: Request, body: UserRenameBody):
    result = _engine(request).rename_user(body.slug, body.name)
    return JSONResponse(result, status_code=200 if result.get("ok") else 400)


@app.post("/users/delete")
async def delete_user(request: Request, body: UserSelectBody):
    result = _engine(request).delete_user(body.slug)
    return JSONResponse(result, status_code=200 if result.get("ok") else 400)


@app.post("/save_playlist")
async def save_playlist(request: Request, body: SavePlaylistBody):
    result = await _engine(request).save_session_playlist(body.name)
    return JSONResponse(result, status_code=200 if result.get("ok") else 502)


@app.get("/history")
async def history(request: Request):
    return {"decisions": list(_engine(request).decision_log)}
