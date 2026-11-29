"""Engine behaviour against a fake Music Assistant: picking, refills, feedback, likes."""
from types import SimpleNamespace

import pytest

import engine as engine_module
from engine import AHEAD_TARGET, OPENING, DJEngine, track_view
from library import Library
from ma import MAError, MATimeout, MAUnavailable
from plan import ClaudePlanner, heuristic_plan
from user_memory import UserStore

KEYS = ["A minor", "E minor", "C major", "G major", "D minor", "F major"]


def _track(i, provider="fs--1", analysed=True):
    item = {
        "item_id": str(i), "uri": f"library://track/{i}", "name": f"Song {i}",
        "artists": [{"name": f"Artist {i % 15}"}], "album": {"name": "Album"}, "duration": 200,
        "provider_mappings": [{"provider_instance": provider, "item_id": f"f{i}"}],
    }
    if analysed:
        item["audio_metadata"] = {"bpm": 90 + (i * 7) % 60, "musical_key": KEYS[i % len(KEYS)]}
    return item


class FakeMA:
    """Just enough of Music Assistant: a library, a sonic index and one queue."""

    connected = True

    def __init__(self, n=80, text_search=True, *, provider="fs--1", sonic_provider=None,
                 analysed_count=None):
        self.provider = provider
        self.sonic_provider = sonic_provider or provider
        self.analysed_count = n if analysed_count is None else analysed_count
        self.tracks = [_track(i, provider=provider, analysed=i <= self.analysed_count)
                       for i in range(1, n + 1)]
        self.text_search = text_search
        self.queue: list[dict] = []
        self.index = None
        self.state = "idle"
        self.calls: list[tuple[str, dict]] = []
        self.listeners = []

    def subscribe(self, listener):
        self.listeners.append(listener)
        return lambda: None

    async def close(self):
        pass

    async def try_cmd(self, command, default=None, **args):
        try:
            return await self.cmd(command, **args)
        except MAError:
            return default

    async def cmd(self, command, timeout=60, **args):
        args = {k: v for k, v in args.items() if v is not None}
        self.calls.append((command, args))
        if command == "music/tracks/library_items":
            return self.tracks[args.get("offset", 0): args.get("offset", 0) + args["limit"]]
        if command == "sonic_similarity/text_search":
            if not self.text_search:
                raise MAError(command, 999, "Invalid or unsupported command.")
            n = self.analysed_count
            if not n:
                return {"analyzed": False, "items": []}
            flip = "calm" in args["query"]
            items = [{"provider": self.sonic_provider, "item_id": f"f{i}",
                      "distance": ((n - i) if flip else i) / n} for i in range(1, n + 1)]
            return {"analyzed": True, "items": sorted(items, key=lambda x: x["distance"])[: args["limit"]]}
        if command == "sonic_similarity/similar":
            seed = int(args["item_ids"][0][1:])
            near = [i for i in range(1, self.analysed_count + 1) if i != seed]
            near.sort(key=lambda i: abs(i - seed))
            return {"analyzed": True, "items": [{"provider": self.sonic_provider, "item_id": f"f{i}", "distance": 0.1}
                                                for i in near[: args["limit"]]]}
        if command == "music/tracks/get":
            return None
        if command == "players/all":
            return [{"player_id": "p1", "display_name": "Den", "available": True, "enabled": True},
                    {"player_id": "p2", "display_name": "Off", "available": False, "enabled": True}]
        if command == "players/get":
            return {"volume_level": 30, "playback_state": self.state}
        if command == "player_queues/get":
            current = self.queue[self.index] if self.index is not None and self.queue else None
            return {"queue_id": "p1", "items": len(self.queue), "current_index": self.index,
                    "state": self.state, "current_item": current}
        if command == "player_queues/items":
            return self.queue[args.get("offset", 0): args.get("offset", 0) + args.get("limit", 500)]
        if command == "player_queues/play_media":
            media = args["media"] if isinstance(args["media"], list) else [args["media"]]
            by_uri = {t["uri"]: t for t in self.tracks}
            items = [{"queue_item_id": f"q{len(self.calls)}-{n}", "media_item": by_uri[u]}
                     for n, u in enumerate(media)]
            if args["option"] == "replace":
                self.queue, self.index, self.state = items, 0, "playing"
            elif args["option"] == "replace_next":
                self.queue = self.queue[: (self.index or 0) + 1] + items
            else:
                self.queue += items
            return None
        if command == "player_queues/next":
            self.index = min((self.index or 0) + 1, len(self.queue) - 1)
            return None
        if command == "player_queues/play_index":
            index = args["index"]
            if isinstance(index, str):  # MA also accepts a queue_item_id
                found = next((i for i, it in enumerate(self.queue) if it["queue_item_id"] == index), None)
                if found is None:
                    raise MAError(command, 999, f"Unknown queue item {index}")
                index = found
            self.index, self.state = int(index), "playing"
            return None
        if command in ("player_queues/play", "player_queues/resume"):
            self.state = "playing"
            self.index = self.index or 0
            return None
        if command == "player_queues/pause":
            self.state = "paused"
            return None
        if command in ("player_queues/stop", "player_queues/clear"):
            self.queue, self.index, self.state = [], None, "idle"
            return None
        if command == "music/playlists/create_playlist":
            return {"item_id": 7, "name": args["name"]}
        return None

    def upcoming_uris(self):
        return [it["media_item"]["uri"] for it in self.queue[(self.index or 0) + 1:]]


@pytest.fixture
async def rig(tmp_path):
    ma = FakeMA()
    lib = Library(tmp_path / "lib.db")
    await lib.sync_all(ma)
    config = SimpleNamespace(data_dir=tmp_path, ma_host="ma.local", ma_port=8095, dj_tick_interval=30,
                             vibe_input_text_entity=None, ha_action_entity="")
    engine = DJEngine(config, ma, ha=None, planner=ClaudePlanner("", "x"), users=UserStore(tmp_path),
                      library=lib)
    yield engine, ma, lib
    lib.close()


async def test_start_radio_queues_real_library_tracks_and_plays(rig):
    engine, ma, lib = rig
    result = await engine.start_radio()
    assert result["ok"], result
    assert len(ma.queue) == OPENING and ma.state == "playing"
    uris = [it["media_item"]["uri"] for it in ma.queue]
    assert len(set(uris)) == OPENING and all(lib.id_for_uri(u) for u in uris)
    # one call for the whole block, not one per track
    assert sum(1 for c, _ in ma.calls if c == "player_queues/play_media") == 1
    assert engine.player_id == "p1"  # the unavailable player was not chosen


async def test_top_up_only_when_low_and_never_repeats(rig):
    engine, ma, _ = rig
    await engine.start_radio()
    assert (await engine.tick())["enqueued"] == 0  # plenty queued
    ma.index = len(ma.queue) - 2  # one track left
    before = {it["media_item"]["uri"] for it in ma.queue}
    result = await engine.tick()
    assert result["ok"] and len(ma.upcoming_uris()) == AHEAD_TARGET
    assert not before & set(ma.upcoming_uris()[1:])


async def test_set_vibe_replaces_upcoming_but_keeps_current_song(rig):
    engine, ma, _ = rig
    await engine.start_radio()
    playing = ma.queue[0]["media_item"]["uri"]
    result = await engine.set_vibe("calm evening")
    assert result["ok"] and engine.plan.base_energy < 5
    assert ma.queue[0]["media_item"]["uri"] == playing and ma.state == "playing"
    assert len(ma.upcoming_uris()) == AHEAD_TARGET
    assert engine._users.active.moods  # remembered for this listener


async def test_energy_nudge_shifts_targets_without_cutting_playback(rig):
    engine, ma, _ = rig
    await engine.start_radio()
    base = engine.plan.base_energy
    playing = ma.queue[0]["media_item"]["uri"]
    result = await engine.nudge_energy("up")
    assert result["ok"] and result["energy_bias"] == 1 and engine.plan.base_energy == base + 1
    assert ma.queue[0]["media_item"]["uri"] == playing
    assert not any(c == "player_queues/next" for c, _ in ma.calls)


async def test_seed_radio_starts_with_seed_and_stays_near_it(rig):
    engine, ma, lib = rig
    result = await engine.start_radio_from_seed("library://track/40", "Artist - Song 40")
    assert result["ok"], result
    assert ma.queue[0]["media_item"]["uri"] == "library://track/40"
    picked = [lib.id_for_uri(u) for u in ma.upcoming_uris()]
    assert len(picked) == OPENING - 1 and 40 not in picked
    assert sum(abs(i - 40) for i in picked) / len(picked) < 25  # neighbours, not random


async def test_blocked_tracks_are_never_picked(rig):
    engine, ma, _ = rig
    person = engine._users.active
    for i in range(1, 41):
        person.add_block(f"Song {i}", f"library://track/{i}")
    await engine.start_radio()
    ids = {int(it["media_item"]["item_id"]) for it in ma.queue}
    assert ids and min(ids) > 40


async def test_skip_records_feedback_once_and_lowers_ranking(rig):
    engine, ma, lib = rig
    await engine.start_radio()
    skipped = int(ma.queue[0]["media_item"]["item_id"])
    assert (await engine.skip())["ok"]
    assert engine.stats["skips"] == 1
    # the playback report for the same track must not count a second skip
    await engine._on_event("media_item_played", {"data": {
        "uri": f"library://track/{skipped}", "is_playing": False, "fully_played": False,
        "seconds_played": 10, "duration": 200}})
    engine._record_feedback({"uri": f"library://track/{skipped}"}, skipped=True)
    assert engine.stats["skips"] == 1
    assert lib.skip_penalties([skipped])[skipped] > 0


async def test_full_play_event_counts_as_played(rig):
    engine, ma, lib = rig
    await engine.start_radio()
    await engine._on_event("media_item_played", {"data": {
        "uri": "library://track/5", "media_type": "track", "is_playing": False, "fully_played": True,
        "seconds_played": 200, "duration": 200}})
    assert engine.stats["tracks_played"] == 1
    assert lib.rows([5])[5]["last_played"] > 0


async def test_like_toggles_and_syncs_to_music_assistant(rig):
    engine, ma, _ = rig
    await engine.start_radio()
    current = ma.queue[0]["media_item"]
    current["provider"] = "library"
    assert (await engine.like_current())["liked"] is True
    assert ("music/favorites/add_item", {"item": current["uri"]}) in ma.calls
    assert (await engine.like_current())["liked"] is False
    assert ("music/favorites/remove_item",
            {"media_type": "track", "library_item_id": current["item_id"]}) in ma.calls


async def test_block_skips_and_undo_restores_everything(rig, tmp_path):
    engine, ma, lib = rig
    await engine.start_radio()
    current = ma.queue[0]["media_item"]
    tid = int(current["item_id"])
    person = engine._users.active
    person.add_block("Other - Song", "library://track/999")  # an unrelated block stays as it was
    lib.record_play(tid, skipped=False)  # earlier history of this track must come back unchanged
    blocks_before = [vars(b).copy() for b in person.blocks]
    feedback_before = lib.feedback(tid)

    result = await engine.block_current()
    assert result["ok"] and result["days"] == 21 and result["undo"]
    assert ma.index == 1 and engine.stats["skips"] == 1
    assert current["uri"] in person.blocked_uris()
    assert lib.feedback(tid)["skips"] == 1

    assert not (await engine.undo_block("wrong token"))["ok"]
    undone = await engine.undo_block(result["undo"])
    assert undone == {"ok": True, "unblocked": result["blocked"], "resumed": True}
    assert [vars(b) for b in engine._users.active.blocks] == blocks_before
    assert lib.feedback(tid) == feedback_before and engine.stats["skips"] == 0
    assert ma.index == 0 and ma.queue[0]["media_item"]["uri"] == current["uri"]  # the song is back
    # saved to disk too, and only once
    assert current["uri"] not in UserStore(tmp_path).get(person.slug).blocked_uris()
    assert not (await engine.undo_block(result["undo"]))["ok"]


async def test_undoing_a_repeat_block_keeps_the_earlier_one(rig, monkeypatch):
    engine, ma, lib = rig
    await engine.start_radio()
    current = ma.queue[0]["media_item"]
    person = engine._users.active
    person.add_block("Earlier label", current["uri"])
    earlier = vars(person.blocks[0]).copy()
    result = await engine.block_current()
    assert person.blocks[0].count == 2 and result["days"] == 60
    assert lib.feedback(int(current["item_id"]))["skips"] == 1
    assert (await engine.undo_block())["ok"]  # no token: the latest block
    assert [vars(b) for b in engine._users.active.blocks] == [earlier]
    assert lib.feedback(int(current["item_id"])) is None
    # and too late is too late
    result = await engine.block_current()
    monkeypatch.setattr(engine_module, "UNDO_WINDOW", -1)
    assert not (await engine.undo_block(result["undo"]))["ok"]
    assert current["uri"] in engine._users.active.blocked_uris()


async def test_block_undo_endpoint(rig):
    import httpx

    import main
    engine, ma, _ = rig
    await engine.start_radio()
    main.app.state.engine = engine
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://dj") as client:
        blocked = (await client.post("/block")).json()
        assert blocked["ok"] and ma.index == 1
        undone = await client.post("/block/undo", json={"token": blocked["undo"]})
        assert undone.status_code == 200 and undone.json()["unblocked"] == blocked["blocked"]
        again = await client.post("/block/undo", json={"token": blocked["undo"]})
        assert again.status_code == 400 and not again.json()["ok"]
    assert ma.index == 0


async def test_works_without_sound_search(tmp_path):
    ma = FakeMA()
    lib = Library(tmp_path / "lib.db")
    await lib.sync_all(ma)
    ma.text_search = False
    config = SimpleNamespace(data_dir=tmp_path, ma_host="x", ma_port=1, dj_tick_interval=30,
                             vibe_input_text_entity=None, ha_action_entity="")
    engine = DJEngine(config, ma, None, ClaudePlanner("", "x"), UserStore(tmp_path), lib)
    result = await engine.set_vibe("anything")
    assert result["ok"] and len(ma.queue) == OPENING
    assert any("unavailable" in n for n in result["decision"]["sources"]["notes"])
    lib.close()


async def test_clear_error_when_nothing_is_analysed(tmp_path):
    ma = FakeMA(text_search=False)
    lib = Library(tmp_path / "lib.db")
    await lib.sync_listing(ma)
    lib.db.execute("UPDATE tracks SET analysed=0")
    config = SimpleNamespace(data_dir=tmp_path, ma_host="x", ma_port=1, dj_tick_interval=30,
                             vibe_input_text_entity=None, ha_action_entity="")
    engine = DJEngine(config, ma, None, ClaudePlanner("", "x"), UserStore(tmp_path), lib)
    result = await engine.start_radio()
    assert not result["ok"] and "still being prepared" in result["error"]
    assert "None of your 80 songs are ready yet" in result["error"]
    assert engine._dj_stopped and not ma.queue
    dj = await engine.dj_status()
    assert "None of your 80 songs are ready yet" in dj["set_plan"]["arc_note"]
    lib.close()


async def test_status_and_queue_views_have_dashboard_fields(rig):
    engine, ma, _ = rig
    await engine.start_radio()
    status = await engine.status()
    for key in ("now_playing", "current_uri", "player_state", "items_remaining", "people", "stats", "library", "model"):
        assert key in status
    assert status["current_uri"] == ma.queue[0]["media_item"]["uri"]
    assert status["items_remaining"] == OPENING - 1 and status["library"]["analysed"] == 80
    library = status["library"]
    assert library["in_sound_index"] == 80 and library["ma_coverage"]["state"] == "unknown"
    view = await engine.queue_view()
    assert len(view["items"]) == OPENING and view["current_index"] == 0
    dj = await engine.dj_status()
    assert dj["latest_decision"]["enqueued"] == OPENING and len(dj["energy_arc"]) == OPENING
    assert dj["energy_arc"][0]["now_playing"] is True


async def test_save_playlist_uses_session_tracks(rig):
    engine, ma, _ = rig
    await engine.start_radio()
    result = await engine.save_session_playlist("My set")
    assert result == {"ok": True, "playlist": "My set", "track_count": OPENING}
    add = next(a for c, a in ma.calls if c == "music/playlists/add_playlist_tracks")
    assert add["db_playlist_id"] == "7" and len(add["uris"]) == OPENING


def test_track_view_builds_proxied_art_url():
    item = {"queue_item_id": "q1", "image": {"proxy_id": "abc123"},
            "media_item": {"name": "N", "uri": "library://track/1", "artists": [{"name": "A"}]}}
    assert track_view(item) == {"name": "N", "artist": "A", "uri": "library://track/1",
                                "image": "art/abc123", "duration": None, "item_id": "q1"}


async def test_art_skips_disabled_providers_and_falls_back_to_the_full_track(rig):
    """A queue item's only image can belong to a disabled provider; MA then 404s on it."""
    engine, ma, _ = rig
    real = ma.cmd
    dead = {"provider": "subsonic--1", "proxy_id": "dead"}
    local = {"provider": "fs--1", "proxy_id": "local"}

    async def cmd(command, timeout=60, **args):
        if command == "providers":
            return [{"instance_id": "fs--1", "available": True}]
        if command == "music/tracks/get":
            ma.calls.append((command, args))
            return {"metadata": {"images": [dead]}, "album": {"metadata": {"images": [local]}}}
        return await real(command, timeout=timeout, **args)

    ma.cmd = cmd
    item = {"image": dead, "media_item": {"uri": "library://track/5", "item_id": "5",
                                          "provider": "library", "media_type": "track"}}
    live = await engine._live_providers()
    assert live == {"fs--1"}
    assert await engine._art(item, live) == "art/local"
    assert await engine._art(item, live) == "art/local"  # cached: one lookup only
    assert sum(c == "music/tracks/get" for c, _ in ma.calls) == 1
    assert await engine._art({**item, "image": local}, live) == "art/local"


def test_heuristic_plan_reads_energy_words():
    assert heuristic_plan("chill sunday morning").base_energy < 4
    assert heuristic_plan("workout").base_energy > 7
    assert heuristic_plan("pregame warm up").arc == "build"
    assert heuristic_plan("", slot="late_night").queries == []


async def test_keep_scan_running_restarts_only_a_stopped_scan_with_work_left(rig):
    engine, ma, _ = rig
    state = {"status": "success", "pending": 50}
    real = ma.cmd

    async def cmd(command, timeout=60, **args):
        if command == "audio_analysis/coverage":
            ma.calls.append((command, args))
            return {"analyzed": 5, "pending": state["pending"]}
        if command == "tasks/get":
            return {"status": state["status"]}
        return await real(command, timeout=timeout, **args)

    ma.cmd = cmd
    runs = lambda: sum(1 for c, _ in ma.calls if c == "tasks/run")  # noqa: E731
    await engine._keep_scan_running()
    assert runs() == 0  # option is off by default
    engine._config.keep_analysis_running = True
    await engine._keep_scan_running()
    assert runs() == 1
    state["status"] = "running"
    await engine._keep_scan_running()
    state.update(status="success", pending=0)
    await engine._keep_scan_running()
    assert runs() == 1


def _patch_coverage(ma, reply):
    """Answer audio_analysis/coverage with ``reply(domain)`` (a dict, or an exception to raise)."""
    real = ma.cmd

    async def cmd(command, timeout=60, **args):
        if command == "audio_analysis/coverage":
            ma.calls.append((command, args))
            answer = reply(args["aa_domain"])
            if isinstance(answer, Exception):
                raise answer
            return answer
        return await real(command, timeout=timeout, **args)

    ma.cmd = cmd


def _coverage_calls(ma):
    return sum(1 for c, _ in ma.calls if c == "audio_analysis/coverage")


async def test_coverage_without_admin_degrades_gracefully(rig, caplog):
    engine, ma, _ = rig
    # what MA 2.10.12 actually sends: the code plus translated details
    denied = MAError("audio_analysis/coverage", 22, "You do not have permission to perform this action.")
    _patch_coverage(ma, lambda domain: denied)
    with caplog.at_level("INFO", logger="tidesync.engine"):
        await engine._read_coverage()
        await engine._read_coverage()  # paused: not asked again for a while
        engine._coverage_skip_until.clear()
        await engine._read_coverage()  # asked again, but not logged again
    assert _coverage_calls(ma) == 2
    assert len([r for r in caplog.records if "analysis progress" in r.getMessage()]) == 1
    coverage = (await engine.status())["library"]["ma_coverage"]
    assert coverage["available"] is False and coverage["state"] == "unavailable"
    assert coverage["reason"] == "needs_admin" and "admin" in coverage["message"]
    assert coverage["eta_seconds"] is None and engine._expected_analysed() is None
    # the DJ itself keeps working
    assert (await engine.start_radio())["ok"]


async def test_coverage_is_recorded_and_reported(rig):
    engine, ma, _ = rig
    counts = {"sonic_analysis": {"analyzed": 1609, "pending": 271_844},
              "smart_fades": {"analyzed": 1650, "pending": 271_800}}
    _patch_coverage(ma, lambda domain: {**counts[domain], "stale_version": 0, "analysis_version": 1})
    await engine._read_coverage()
    assert engine._expected_analysed() == 1650 and engine._pending() == 271_844
    coverage = (await engine.status())["library"]["ma_coverage"]
    assert coverage["available"] and coverage["state"] == "measuring" and coverage["eta_seconds"] is None
    assert (coverage["analysed"], coverage["pending"]) == (1609, 271_844)
    assert set(coverage["domains"]) == {"sonic_analysis", "smart_fades"}


async def test_coverage_for_a_disabled_provider_is_per_domain(rig):
    engine, ma, _ = rig
    _patch_coverage(ma, lambda domain: MAError("x", 1, "The provider is currently unavailable.")
                    if domain == "smart_fades" else {"analyzed": 10, "pending": 5})
    await engine._read_coverage()
    coverage = (await engine.status())["library"]["ma_coverage"]
    assert coverage["available"] and coverage["domains"]["sonic_analysis"]["analysed"] == 10
    assert engine._coverage_errors == {"smart_fades": "not_enabled"}
    assert engine._expected_analysed() == 10
    await engine._read_coverage()  # the disabled one is not asked again for a while
    assert [a["aa_domain"] for c, a in ma.calls if c == "audio_analysis/coverage"] == [
        "sonic_analysis", "smart_fades", "sonic_analysis"]


def test_coarse_durations():
    from engine import coarse_duration
    assert coarse_duration(3 * 3600) == "less than a day"
    assert coarse_duration(5 * 86400) == "about 5 days"
    assert coarse_duration(30 * 86400) == "about 4 weeks"
    assert coarse_duration(200 * 86400) == "about 7 months"


def test_ma_error_kinds():
    # by code: MA translates ``details`` on the wire, so the code is what counts
    assert MAError("x", 12, "Invalid or unsupported command.").unsupported
    assert MAError("x", 22, "You do not have permission to perform this action.").not_permitted
    assert MAError("x", 20, "Authentication is required.").not_permitted
    assert MAError("x", 1, "The provider is currently unavailable.").provider_unavailable
    assert not MAError("x", 1, "The provider is currently unavailable.").not_permitted
    assert not MAError("x", 22, "anything").provider_unavailable
    # by text, for servers that send no useful code
    assert MAError("x", 999, "Invalid command: sonic_similarity/text_search").unsupported
    assert MAError("x", 999, "This command requires the system:manage scope").not_permitted
    assert MAError("x", None, "smart_fades is not available").provider_unavailable


async def test_coverage_marks_every_domain_when_ma_is_down(rig):
    from ma import MAUnavailable
    engine, ma, _ = rig
    _patch_coverage(ma, lambda domain: {"analyzed": 10, "pending": 5})
    await engine._read_coverage()
    assert engine._coverage_errors == {}
    _patch_coverage(ma, lambda domain: MAUnavailable("not connected"))
    await engine._read_coverage()
    assert engine._coverage_errors == {"sonic_analysis": "error", "smart_fades": "error"}
    coverage = (await engine.status())["library"]["ma_coverage"]
    assert coverage["available"] is False and coverage["eta_seconds"] is None


async def test_sync_pass_uses_ma_count_and_catches_up_quickly(rig, monkeypatch):
    engine, ma, lib = rig
    _patch_coverage(ma, lambda domain: {"analyzed": 5000, "pending": 100})
    seen, sleeps = {}, []

    async def sync_features(ma_, limit=2000, *, expected=None, **kw):
        seen["expected"] = expected
        return {"filled": 3000, "checked": 9000, "more": True, "caught_up": False, "seconds": 180.0}

    class Stop(Exception):
        pass

    async def sleep(seconds):
        sleeps.append(seconds)
        raise Stop

    monkeypatch.setattr(lib, "sync_features", sync_features)
    monkeypatch.setattr("engine.asyncio.sleep", sleep)
    with pytest.raises(Stop):
        await engine._sync_loop()
    assert seen["expected"] == 5000
    assert sleeps == [engine_module.CATCH_UP_EVERY]
    status = (await engine.status())["library"]["sync"]
    assert status["state"] == "idle" and status["features"]["more"] is True


async def test_a_mix_is_explained_and_steered_by_listening(rig):
    engine, ma, lib = rig
    result = await engine.start_radio_from_seed("library://track/40", "Artist 10 - Song 40")
    assert result["ok"], result
    dj = await engine.dj_status()
    assert dj["set_plan"]["arc_note"].startswith("Playing songs that sound like Artist 10 - Song 40.")
    assert (await engine.status())["mix"] == "Artist 10 - Song 40"
    assert dj["plan"]["source"] == "seed" and dj["plan"]["queries"] == []
    assert all("in sound" in t["reason"] or "same mood" in t["reason"]
               for t in result["decision"]["tracks"])
    finished, skipped = lib.id_for_uri(ma.upcoming_uris()[0]), lib.id_for_uri(ma.upcoming_uris()[1])
    engine._record_feedback({"uri": f"library://track/{finished}"}, skipped=False)
    engine._record_feedback({"uri": f"library://track/{skipped}"}, skipped=True)
    assert list(engine._finished) == [finished] and list(engine._skipped) == [skipped]
    ma.calls.clear()
    assert (await engine._refill("test", 4, replace=False))["ok"]
    asked = [a["item_ids"] for c, a in ma.calls if c == "sonic_similarity/similar"]
    # this fake has no sound index, so both anchors fall back to Traits: the seed, then the finished song
    assert asked[:2] == [["f40"], [f"f{finished}"]]
    # a song that was skipped and then played to the end is an anchor again, not a skip
    engine._last_feedback = ("", 0.0)
    engine._record_feedback({"uri": f"library://track/{skipped}"}, skipped=False)
    assert skipped in engine._finished and skipped not in engine._skipped


async def test_history_follows_the_queue_order_not_track_ids(rig):
    engine, ma, lib = rig
    queued = [70, 12, 55]  # the queue's play order; the last one is what new picks follow
    history = engine._history(30, queued)
    assert [int(t.id) for t in history] == [30, 70, 12, 55]


async def test_following_what_plays_stays_near_its_energy(rig):
    engine, ma, lib = rig
    await engine.start_radio()
    current = lib.id_for_uri(ma.queue[0]["media_item"]["uri"])
    lib.db.execute("UPDATE tracks SET energy=2.0 WHERE id=?", (current,))
    ma.calls.clear()
    result = await engine._refill("test", 4, replace=False)
    assert result["ok"]
    assert all(t["reason"].endswith(("aiming energy 2", "aiming energy 3", "aiming energy 1"))
               for t in result["decision"]["tracks"])


async def test_two_skips_in_a_row_replan_the_djs_picks(rig):
    engine, ma, lib = rig
    await engine.start_radio_from_seed("library://track/40", "Artist 10 - Song 40")
    first_plan = ma.upcoming_uris()
    assert (await engine.skip())["ok"]
    await engine._after_skip()  # what the skip schedules: one skip only tops up
    assert ma.upcoming_uris() == first_plan[1:]
    assert (await engine.skip())["ok"]
    await engine._after_skip()
    replanned = ma.upcoming_uris()
    assert engine._skip_streak == 0 and len(replanned) == AHEAD_TARGET
    assert not set(replanned) & set(first_plan[:2])  # skipped songs are not brought back
    assert any(c == "player_queues/play_media" and a["option"] == "replace_next" for c, a in ma.calls)


async def test_skips_never_throw_out_songs_the_listener_queued(rig):
    engine, ma, lib = rig
    await engine.start_radio_from_seed("library://track/40", "Artist 10 - Song 40")
    await engine.enqueue_uri("library://track/77", option="add")  # the listener's own pick
    engine._record_feedback({"uri": ma.queue[0]["media_item"]["uri"]}, skipped=True)
    engine._last_feedback = ("", 0.0)
    engine._record_feedback({"uri": ma.queue[1]["media_item"]["uri"]}, skipped=True)
    assert engine._skip_streak == 2
    ma.calls.clear()
    await engine._after_skip()
    assert "library://track/77" in ma.upcoming_uris()
    assert not any(a.get("option") == "replace_next" for c, a in ma.calls if c == "player_queues/play_media")
# -- opensubsonic / Navidrome-only library ----------------------------------

NAVI = "opensubsonic--HJ4HE6ox"


def _make_engine(tmp_path, ma, lib):
    config = SimpleNamespace(data_dir=tmp_path, ma_host="ma.local", ma_port=8095, dj_tick_interval=30,
                             vibe_input_text_entity=None, ha_action_entity="")
    return DJEngine(config, ma, ha=None, planner=ClaudePlanner("", "x"), users=UserStore(tmp_path),
                    library=lib)


async def test_opensubsonic_only_seeds_and_playback(tmp_path):
    # MA returns bare "opensubsonic" in sonic_similarity results while mappings use the instance id
    ma = FakeMA(n=80, provider=NAVI, sonic_provider="opensubsonic", analysed_count=50)
    lib = Library(tmp_path / "lib.db")
    await lib.sync_all(ma)
    engine = _make_engine(tmp_path, ma, lib)

    # Clear sonic_item_id on track 25 so seeding must fall back to the opensubsonic mapping
    lib.db.execute("UPDATE tracks SET sonic_provider=NULL, sonic_item_id=NULL WHERE id=25")
    lib.db.commit()

    result = await engine.start_radio_from_seed("library://track/25", "Artist - Song 25")
    assert result["ok"], result
    similar_calls = [a for c, a in ma.calls if c == "sonic_similarity/similar"]
    assert any(a.get("item_ids") == ["f25"] and a.get("seed_provider") == NAVI for a in similar_calls)
    picked = [lib.id_for_uri(u) for u in ma.upcoming_uris()]
    assert len(picked) == OPENING - 1 and 25 not in picked
    assert all(tid <= 50 for tid in picked)
    lib.close()


async def test_opensubsonic_coverage_shows_real_ratio_without_false_done_or_eta(tmp_path):
    ma = FakeMA(n=80, provider=NAVI, analysed_count=20)
    lib = Library(tmp_path / "lib.db")
    await lib.sync_all(ma)
    engine = _make_engine(tmp_path, ma, lib)

    # MA's coverage reports 0 pending because there are no filesystem tracks
    _patch_coverage(ma, lambda domain: {"analyzed": 20, "pending": 0})
    await engine._read_coverage()
    library = (await engine.status())["library"]
    cov = library["ma_coverage"]
    assert (library["analysed"], library["total"]) == (20, 80)
    assert cov["available"] is True
    assert cov["state"] == "external"  # must not claim "complete"
    assert cov["analysed"] == 20
    assert cov["pending"] == 60
    assert cov["eta_seconds"] is None and cov["rate_per_hour"] is None

    # Once every track in the mirror is analysed, it really is complete
    for i in range(21, 81):
        lib._apply_audio_metadata(i, {"bpm": 120.0, "musical_key": "A minor"})
    lib.db.commit()
    _patch_coverage(ma, lambda domain: {"analyzed": 80, "pending": 0})
    await engine._read_coverage()
    done_cov = (await engine.status())["library"]["ma_coverage"]
    assert done_cov["state"] == "complete" and done_cov["pending"] == 0 and done_cov["eta_seconds"] == 0
    lib.close()


async def test_opensubsonic_zero_analysed_has_clear_message_without_eta(tmp_path):
    ma = FakeMA(n=80, provider=NAVI, analysed_count=0)
    lib = Library(tmp_path / "lib.db")
    await lib.sync_all(ma)
    engine = _make_engine(tmp_path, ma, lib)
    _patch_coverage(ma, lambda domain: {"analyzed": 0, "pending": 0})
    await engine._read_coverage()

    cov = (await engine.status())["library"]["ma_coverage"]
    assert cov["state"] == "external" and cov["pending"] == 80 and cov["eta_seconds"] is None
    result = await engine.start_radio()
    assert not result["ok"]
    assert "None of your 80 songs are ready yet" in result["error"]
    assert "current pace" not in result["error"]
    lib.close()


async def test_transitioning_and_dual_mapped_coverage(tmp_path):
    fs = "filesystem_smb--eDoxPtVW"
    ma = FakeMA(n=80, provider=NAVI, analysed_count=20)
    lib = Library(tmp_path / "lib.db")
    # 75 opensubsonic-only tracks (55 unanalysed) + 5 leftover SMB tracks (2 unanalysed)
    tracks = [
        _track(i, provider=NAVI, analysed=i <= 20) if i <= 75
        else _track(i, provider=fs, analysed=i <= 78)
        for i in range(1, 81)
    ]
    lib.upsert_tracks(tracks)
    lib.db.commit()
    engine = _make_engine(tmp_path, ma, lib)

    # Record >24h of samples where MA only counts the 2 SMB tracks as pending
    import time
    now = int(time.time())
    t0 = now - 30 * 3600
    for domain in ("sonic_analysis", "smart_fades"):
        lib.record_coverage(domain, 10, 15, now=t0)
        lib.record_coverage(domain, 23, 2, now=now)
    cov = (await engine.status())["library"]["ma_coverage"]
    assert cov["state"] == "external" and cov["pending"] == 57 and cov["eta_seconds"] is None

    # Dual-mapped library (every track has BOTH SMB and opensubsonic): MA's ETA is preserved
    dual = [
        {**_track(i, provider=fs, analysed=i <= 23),
         "provider_mappings": [
             {"provider_instance": fs, "item_id": f"Music/{i}.flac"},
             {"provider_instance": NAVI, "item_id": f"nav{i}"},
         ]}
        for i in range(1, 81)
    ]
    lib.upsert_tracks(dual)
    lib.db.commit()
    for domain in ("sonic_analysis", "smart_fades"):
        lib.set_meta(f"coverage:{domain}", "[]")
        lib.record_coverage(domain, 10, 70, now=t0)
        lib.record_coverage(domain, 23, 57, now=now)
    dual_cov = (await engine.status())["library"]["ma_coverage"]
    assert dual_cov["state"] == "analysing" and dual_cov["pending"] == 57
    assert dual_cov["eta_seconds"] is not None and dual_cov["eta_seconds"] > 0
    lib.close()


async def test_style_tagger_sync_and_reasons(rig):
    import base64

    from styles import StylesUnavailable

    engine, ma, lib = rig
    folk = bytes([2] * 10 + [200, 180] + [2] * 388)

    class Tagger:
        down = False

        async def labels(self):
            return [f"Genre---Style {i}" for i in range(400)]

        async def tracks(self, after, limit=2000):
            if self.down:
                raise StylesUnavailable("unreachable")
            items = [{"seq": i, "path": f"Music/{i}.flac", "navidrome_ids": [f"nd{i}"],
                      "styles": base64.b64encode(folk).decode()} for i in range(1, 81) if i > after][:limit]
            return {"items": items, "next": items[-1]["seq"] if items else after}

        async def status(self):
            return {"files": 80, "done": 80, "pending": 0, "eta_hours": None}

        async def similar(self, path, limit=300):
            return []

        async def close(self):
            pass

    # the library knows these songs through Navidrome too (opensubsonic mappings)
    lib.db.executemany("INSERT INTO mappings(provider, item_id, track_id) VALUES('opensubsonic--t', ?, ?)",
                       [(f"nd{i}", i) for i in range(1, 81)])
    engine._styles = Tagger()
    assert await engine._sync_styles() is False  # everything fitted in one pass
    view = engine._library_view()
    assert view["with_styles"] == 0 or view["with_styles"] == 80  # stats may be cached for a moment
    assert engine._styles_status["last"]["synced"] == 80 and engine._styles_status["error"] is None
    result = await engine.start_radio_from_seed("library://track/40", "Artist 10 - Song 40")
    assert result["ok"] and all(t["reason"].startswith("Style 10 / Style 11") for t in result["decision"]["tracks"])
    engine._styles.down = True
    assert await engine._sync_styles() is False
    assert engine._styles_status == {"configured": True, "error": "unreachable"}


async def test_sync_loop_updates_counts_when_rebuild_times_out(tmp_path, monkeypatch, caplog):
    ma = FakeMA(n=50, analysed_count=0)
    lib = Library(tmp_path / "lib.db")
    await lib.sync_listing(ma)
    assert lib.stats()["analysed"] == 0
    engine = _make_engine(tmp_path, ma, lib)
    # Sound index lags MA's coverage -> rebuild=True will be requested
    engine._ma_index = {"similar_index_size": 5, "sound_index_size": 5, "text_search": True}

    order = []
    real_cmd = ma.cmd

    async def cmd(command, timeout=60, **args):
        order.append(command)
        if command == "audio_analysis/coverage":
            return {"analyzed": 50, "pending": 0}
        if command == "music/tracks/get":
            tid = int(args["item_id"])
            if tid <= 30:
                return {"audio_metadata": {"bpm": 120.0, "musical_key": "A minor"}}
            return {"audio_metadata": None}
        if command == "sonic_similarity/rebuild_index":
            raise MATimeout("sonic_similarity/rebuild_index timed out after 600s")
        if command == "sonic_similarity/text_search":
            high = "high" in args["query"]
            items = [{"provider": "fs--1", "item_id": f"f{i}", "distance": (i / 20) if high else (1 - i / 20)}
                     for i in range(1, 6)]
            return {"analyzed": True, "items": items}
        if command == "sonic_similarity/status":
            return {"index_size": 50, "clap_index_size": 5, "text_search_enabled": True}
        return await real_cmd(command, timeout=timeout, **args)

    ma.cmd = cmd

    class Stop(Exception):
        pass

    async def sleep(_seconds):
        raise Stop

    monkeypatch.setattr("engine.asyncio.sleep", sleep)
    monkeypatch.setattr("library.PROBE_COUNT", 0)
    monkeypatch.setattr("library.SWEEP_BUDGET", 50)
    with caplog.at_level("WARNING", logger="tidesync.library"), pytest.raises(Stop):
        await engine._sync_loop()

    assert engine._sync_status["state"] == "idle"
    assert engine._last_rebuild > float("-inf")
    assert lib.stats()["measured"] == 30 and lib.stats()["analysed"] == 30
    assert lib.stats()["in_sound_index"] == 5
    # Tracks 1..5 got CLAP-derived energy despite rebuild timing out; 6..30 got tempo energy
    assert lib.rows([1, 6])[1]["energy_source"] == "derived"
    assert lib.rows([1, 6])[6]["energy_source"] == "tempo"
    # Coverage & feature sync ran before the heavy sound-index rebuild
    assert order.index("audio_analysis/coverage") < order.index("sonic_similarity/rebuild_index")
    assert order.index("music/tracks/get") < order.index("sonic_similarity/rebuild_index")
    assert any("still running in Music Assistant" in r.getMessage() for r in caplog.records)
    lib.close()


async def test_sync_loop_updates_ready_count_when_text_search_times_out(tmp_path, monkeypatch):
    ma = FakeMA(n=50, analysed_count=0)
    lib = Library(tmp_path / "lib.db")
    await lib.sync_listing(ma)
    engine = _make_engine(tmp_path, ma, lib)
    engine._ma_index = {"similar_index_size": 5, "sound_index_size": 5, "text_search": True}

    real_cmd = ma.cmd

    async def cmd(command, timeout=60, **args):
        if command == "audio_analysis/coverage":
            return {"analyzed": 50, "pending": 0}
        if command == "music/tracks/get":
            tid = int(args["item_id"])
            if tid <= 35:
                return {"audio_metadata": {"bpm": 115.0, "musical_key": "C major"}}
            return {"audio_metadata": None}
        if command == "sonic_similarity/rebuild_index":
            raise MATimeout("sonic_similarity/rebuild_index timed out after 600s")
        if command == "sonic_similarity/text_search":
            raise MATimeout("sonic_similarity/text_search timed out after 300s")
        if command == "sonic_similarity/status":
            raise MATimeout("sonic_similarity/status timed out after 60s")
        return await real_cmd(command, timeout=timeout, **args)

    ma.cmd = cmd

    class Stop(Exception):
        pass

    async def sleep(_seconds):
        raise Stop

    monkeypatch.setattr("engine.asyncio.sleep", sleep)
    monkeypatch.setattr("library.PROBE_COUNT", 0)
    monkeypatch.setattr("library.SWEEP_BUDGET", 50)
    with pytest.raises(Stop):
        await engine._sync_loop()

    assert engine._sync_status["state"] == "idle"
    stats = lib.stats()
    assert stats["measured"] == 35 and stats["analysed"] == 35
    assert stats["in_sound_index"] == 0  # text_search timed out -> sound energy skipped
    assert lib.rows([1])[1]["energy_source"] == "tempo"
    assert engine._ma_index == {"similar_index_size": 5, "sound_index_size": 5, "text_search": True}
    lib.close()


async def test_sync_loop_still_fails_on_real_disconnect(tmp_path, monkeypatch, caplog):
    ma = FakeMA(n=5, analysed_count=0)
    lib = Library(tmp_path / "lib.db")
    await lib.sync_listing(ma)
    engine = _make_engine(tmp_path, ma, lib)

    async def cmd(command, timeout=60, **args):
        raise MAUnavailable("Connection to Music Assistant lost")

    ma.cmd = cmd

    class Stop(Exception):
        pass

    async def sleep(_seconds):
        raise Stop

    monkeypatch.setattr("engine.asyncio.sleep", sleep)
    with caplog.at_level("WARNING", logger="tidesync.engine"), pytest.raises(Stop):
        await engine._sync_loop()

    assert engine._sync_status["state"] == "error"
    assert "Connection to Music Assistant lost" in engine._sync_status["error"]
    assert any("Library sync failed" in r.getMessage() for r in caplog.records)
    lib.close()


async def test_start_radio_from_current_keeps_playing_and_seeds_upcoming(rig):
    engine, ma, lib = rig
    await engine.start_radio()
    await engine.set_vibe("calm evening")
    await engine.nudge_energy("up")
    engine.stats["tracks_played"] = 3
    before_added = engine.stats["added"]
    playing_uri = ma.queue[0]["media_item"]["uri"]
    playing_id = lib.id_for_uri(playing_uri)
    ma.calls.clear()

    result = await engine.start_radio_from_current()
    assert result["ok"], result
    assert ma.queue[0]["media_item"]["uri"] == playing_uri and ma.state == "playing"
    play_media_calls = [a for c, a in ma.calls if c == "player_queues/play_media"]
    assert len(play_media_calls) == 1 and play_media_calls[0]["option"] == "replace_next"
    upcoming = [lib.id_for_uri(u) for u in ma.upcoming_uris()]
    assert len(upcoming) == AHEAD_TARGET and playing_id not in upcoming
    assert sum(abs(i - playing_id) for i in upcoming) / len(upcoming) < 25

    status = await engine.status()
    assert status["current_uri"] == playing_uri
    assert status["mix"] == result["track"] and status["mix"] is not None
    assert status["vibe"] is None and status["energy_bias"] == 0
    # Session stats are preserved (not reset)
    assert engine.stats["tracks_played"] == 3
    assert engine.stats["added"] == before_added + AHEAD_TARGET


async def test_start_radio_from_current_errors_on_missing_or_unmirrored_track(rig):
    engine, ma, _ = rig
    assert not (await engine.start_radio_from_current())["ok"]

    engine.player_id = "p1"
    ma.queue = [{"queue_item_id": "qx", "media_item": {"uri": "library://track/99999", "name": "Ghost"}}]
    ma.index, ma.state = 0, "playing"
    result = await engine.start_radio_from_current()
    assert not result["ok"]
    assert "library mirror" in result["error"]


async def test_start_radio_from_current_busy_guard(rig):
    engine, ma, _ = rig
    await engine.start_radio()
    async with engine._refill_lock:
        result = await engine.start_radio_from_current()
    assert not result["ok"] and result.get("busy") is True


async def test_queue_edits_and_play_now_handle_ma_errors(rig):
    import httpx

    import main

    engine, ma, _ = rig
    await engine.start_radio()
    target = ma.queue[2]
    assert await engine.play_queue_item(target["queue_item_id"]) is True
    assert ma.index == 2
    assert (await engine.status())["current_uri"] == target["media_item"]["uri"]

    # Patch MA to reject queue edit commands (like a track that already finished playing)
    real_cmd = ma.cmd

    async def failing_cmd(command, timeout=60, **args):
        if command in ("player_queues/delete_item", "player_queues/move_item",
                       "player_queues/play_media", "player_queues/play_index"):
            raise MAError(command, 999, "The data provided is invalid")
        return await real_cmd(command, timeout=timeout, **args)

    ma.cmd = failing_cmd
    assert await engine.remove_queue_item("stale-id") is False
    assert await engine.move_queue_item(ma.queue[3]["queue_item_id"], 2) is False
    assert await engine.enqueue_uri("library://track/1", "next") is False
    assert await engine.play_queue_item("stale-id") is False

    main.app.state.engine = engine
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://dj") as client:
        r_del = await client.post("/queue/remove", json={"item_id": "stale-id"})
        assert r_del.status_code == 502 and r_del.json()["ok"] is False and r_del.json()["error"]
        r_play = await client.post("/queue/play_now", json={"item_id": "stale-id"})
        assert r_play.status_code == 502 and r_play.json()["ok"] is False and r_play.json()["error"]
        r_move = await client.post("/queue/move", json={"item_id": ma.queue[3]["queue_item_id"], "to_index": 2})
        assert r_move.status_code == 502 and r_move.json()["ok"] is False and r_move.json()["error"]
        r_enq = await client.post("/queue/play_next", json={"uri": "library://track/1", "option": "next"})
        assert r_enq.status_code == 502 and r_enq.json()["ok"] is False and r_enq.json()["error"]

        # Restore working MA and verify POST /start_radio_current works over HTTP
        ma.cmd = real_cmd
        r_cur = await client.post("/start_radio_current")
        assert r_cur.status_code == 200 and r_cur.json()["ok"] is True
