# Changelog

## 2.5.0

Easier ways to find a song or start a mix from what is playing or up next.

### Added

- **"Mix from this song" on Now Playing.** A button right under the player
  controls builds a new mix around the song currently playing without
  interrupting it, replacing what comes next with songs that sound like it.
- **Search on Now Playing (phones).** On phones, a search bar sits above the
  vibe picker on Now Playing so you can find a song to play or start a mix from
  without switching tabs. Tablets and laptops keep the search bar in the Up Next
  column next to Now Playing.
- **Tap any song in Up Next for options.** Tapping a queued song opens a menu to
  play it now, start a mix from it, or remove it from Up Next. Dragging the
  handle and the × button work as before.

### Changed

- **Tapping a search result opens options.** Instead of silently queueing the
  song next, tapping any search result opens a menu with **Start a mix from this
  song**, **Play next** (or **Play now** while stopped), and **Add to the end of
  Up Next**. Songs Music Assistant hasn't listened to yet explain why a mix
  can't start from them while still letting you play them.

### Fixed

- **Queue edits no longer fail with a server error when Music Assistant rejects
  them.** Removing, moving, adding or jumping to a song that has already played
  now shows a plain message instead of an unhandled error.

## 2.4.1

### Fixed

- **Library sync no longer fails when Music Assistant's sound index rebuild is slow.**
  On large libraries (hundreds of thousands of analysed tracks), rebuilding Music
  Assistant's sound index can take several minutes. A timeout on the rebuild or
  sound-index search no longer aborts the sync or retries the slow command a
  second time: TideSync now updates the ready-song count and tempo/key features
  first, waits longer for the rebuild, and continues with the current index if it
  is still running. Slow sound searches while picking songs also fall back
  gracefully instead of failing the pick.

## 2.4.0

Mixes that stay in their genre, with help from an optional genre model.

### Added

- **Optional style tagger.** A small companion program (the `styles_tagger`
  folder in this repository) runs on another machine that can read your music
  files. It measures from the audio how much each song resembles 400 music
  styles, using MTG's Discogs-EffNet model. Set the new **Style tagger address**
  option to use it. TideSync then:
  - pushes down songs in a mix whose measured style differs from the starting
    song's, so a slow R&B or K-pop ballad no longer follows a folk ballad just
    because both are soft and gentle,
  - adds the tagger's own sound neighbours, so songs that both Music Assistant's
    sound index and the tagger find similar come first,
  - reaches songs Music Assistant hasn't analysed yet, as long as the tagger has
    measured them,
  - shows each pick's main styles ("Folk / Country") under **Why these songs**.
  Similarity still comes only from the audio, never from names or tags. Without
  the tagger nothing changes.

## 2.3.0

### Added

- **Works with Navidrome (OpenSubsonic) libraries.** Libraries backed by
  Navidrome without a local or network file share now work end to end: songs
  from Navidrome can seed "start a new mix" and similar-track searches, and
  TideSync picks up externally analysed songs as they arrive in Music Assistant.

### Fixed

- **Accurate library progress without local file shares.** Music Assistant's
  built-in analysis progress only counts local and network files as remaining,
  so a Navidrome-only library could look "finished" while most songs were not
  ready yet. The "Getting your library ready" card now shows the real count of
  ready songs out of your full library without a misleading time estimate.

## 2.2.0

Mixes that stay in the sound of the song you started them from.

### Changed

- **"Start a new mix from this song" finds songs that sound like it.** The DJ
  used Music Assistant's quick 18-number summary of each song (tempo, energy,
  loudness and so on) to find similar songs. That summary can't tell a quiet folk
  ballad from a slow rap or dance track, so a mix from a gentle acoustic song
  could wander into hip-hop and EDM. It now uses Music Assistant's sound index
  (CLAP), which compares how whole songs sound. The summary is only a fallback
  for songs that index doesn't hold yet.
- **Sounding right beats matching keys.** The DJ weighed musical key and tempo
  so heavily that it stacked several songs in one key in a row, even when they
  didn't fit. In a mix, how close a song sounds to the one you picked now counts
  most, and key is only a tie-breaker. Vibe sets keep their energy arc, with key
  turned down there too.
- **No random filler in a mix.** Songs chosen at random by energy or because you
  haven't heard them in a while no longer slip in between close matches. They
  only join when the close matches run out.
- **A mix follows your listening.** Songs that play to the end steer the next
  picks a little; the song you started from still leads. A song you skip pushes
  down songs that sound like it, and after two skips in a row the DJ re-plans the
  songs it has queued. Songs you queued yourself are never thrown out.
- **With no vibe set, the DJ follows what is playing** and stays near its
  energy, instead of the time of day's.
- **Artists are spaced further apart in a mix** (about 12 songs), and a
  "feat." credit counts as the same artist.
- **No second version of a song.** Acoustic, live and remastered versions, and
  compilation copies, of a song already played this session are skipped.
- **The vibe pill shows the running mix** ("mix: Artist - Song") instead of
  "no vibe set".

### Fixed

- The DJ now continues from the last song actually in the queue. It sometimes
  judged the next song's fit against a different queued song.
- If the song you start a mix from hasn't been analysed yet, the DJ follows
  other analysed songs by the same artist instead of playing unrelated music.

## 2.1.2

### Fixed

- **Album art loads again.** Each song in Music Assistant's queue carries one
  cover image, taken from whichever music source comes first. When that source is
  turned off in Music Assistant (for example a Subsonic server you've moved away
  from), Music Assistant can't fetch the cover and every image came up broken.
  TideSync now skips covers from sources that are turned off and looks up the
  song's other covers, such as art embedded in your local files. A cover that
  still fails to load shows the ♫ placeholder instead of a broken image.

## 2.1.1

### Fixed

- **No more full sound-index rebuild every half hour.** 2.0.2 asked Music
  Assistant to rebuild its sound index before every library sync. That is cheap
  on a few thousand songs but heavy on a large analysed library. It now asks only
  when the index holds fewer songs than Music Assistant has analysed, and at most
  every 6 hours; Music Assistant's own hourly refresh does the rest.

## 2.1.0

A simpler dashboard for phones and tablets, and far more songs to choose from
while Music Assistant is still analysing a large library.

### Changed

- **Many more songs to choose from.** The DJ used to pick only from tracks in
  Music Assistant's sound index (35 of about 1,600 analysed on one library). It
  now finds every track Music Assistant has measured, following its background
  scan through each music folder, and catches up within minutes when thousands
  of results arrive at once.
- **Vibes reach the whole ready library.** Sound searches are topped up with
  ready tracks outside the sound index, chosen by energy and by similar tracks.
- **Energy from tempo.** A track with a tempo but no sound-based energy gets an
  estimate from its tempo, replaced when a better value arrives.
- **An honest time estimate.** The "time to go" follows Music Assistant's own
  pace. Results copied in all at once count as ready but do not make the
  estimate look days long, and nothing is estimated before a day of readings
  (Music Assistant analyses in a nightly job).
- **Three tabs on phones:** Now Playing, Up Next (with search at the top) and
  Settings. Tablets keep two columns and laptops three.
- **2.0.2's quick controls are part of Now Playing.** The vibe buttons, energy
  buttons and Start button that 2.0.2 added now sit in the Now Playing layout
  described here, so the third tab is called Settings again (2.0.2 named it DJ
  Controls).
- **Start from Now Playing.** When the DJ is stopped, Now Playing shows one
  "Start the music" button and a "Playing in" speaker choice, instead of a
  "Stopped" screen with controls that did nothing. Stop sits next to the
  speaker while music plays.
- **No pop-up on every start.** A progress banner on Now Playing replaces the
  "What the DJ is doing" window opening by itself on each start and top-up. The
  window still opens from "What's the DJ doing?" or the banner's Details.
- **Plainer words.** "Try something different" (was Nudge DJ), "Why these songs"
  (was DJ Decision Log), "What the DJ knows about each listener" (was Learned
  taste profiles), and Calmer/Hotter on the energy buttons. The model name moved
  from the header to Settings > Advanced. The playlist text no longer talks
  about exporting to a music service.
- **Like and Block are apart.** They sit at opposite ends of the controls, with
  play/pause in the middle.
- **Bigger touch targets and text.** Every button and field is at least 44 px,
  fields use 16 px text so iPhones don't zoom in on them, and no text is smaller
  than 13 px.

### Added

- **"Getting your library ready" card** on Now Playing: how many songs are ready
  out of the whole library, a progress bar, and roughly how long the rest will
  take ("about 4 months"). The DJ only picks from ready songs. The card can be
  hidden for the session and goes away when the library is done.
- **Analysis progress.** `/status` reports Music Assistant's own progress for
  each kind of analysis, with a rate and time left worked out from readings kept
  across restarts. There is no estimate until about a day of readings, because
  Music Assistant analyses in a nightly job. Without an admin token this is
  skipped quietly (logged once) and everything else keeps working.
- **One-tap vibes:** Focus, Workout, Dinner, Wind down, Party and Sleep. Your own
  words still work, and a vibe starts the music if it is stopped.
- **Undo for blocks.** The message after a block has an Undo button (new
  `POST /block/undo`). It puts the listener's blocks back exactly as they were,
  removes the recorded skip and plays the song again.
- **Edit listeners in the app.** Edit (or pressing and holding a name) opens a
  small sheet to rename or remove people, and Add opens one to add a person.
  These replace browser pop-ups that did not work on phones.
- **One-tap search results.** Tapping a result plays it next; its menu adds it
  to the end of Up Next or starts a new mix from it.

### Fixed

- The block message said "30 days". A first block lasts three weeks and gets
  longer each time; the message now says how long.
- The like message said "track" instead of the song's name.
- Removed the "No Anthropic API key" banner left over from 1.x (Claude has been
  optional since 2.0.0).

## 2.0.2

### Improved

- **Phone & tablet UX.** Added a quick **Start Radio** CTA directly on Now
  Playing when playback is stopped, made the vibe badge tappable to jump to Set
  Vibe, added quick **Energy − / +** buttons beside Like & Block on Now Playing,
  and added 1-tap preset vibe chips (*Chill*, *Focus*, *Upbeat*, *Dinner*,
  *Party*, *Late Night*).
- **Tablet 2-column layout.** Placed **DJ Controls** above **Up Next** in the
  right column on 2-column tablet viewports (`700px–959px`) so Start Radio, Set
  Vibe and Listener controls stay immediately reachable without scrolling past
  the queue.
- **Touch targets & listener editing on touchscreens.** Enforced ≥ 44 px touch
  targets across transport, volume, chips and queue buttons on coarse-pointer
  devices, and added long-press (plus an explicit `✎` edit button) to rename or
  remove listeners without needing a mouse right-click.
- **Automatic sonic similarity index refresh.** `Library.sync_analysed` now
  triggers `sonic_similarity/rebuild_index` before syncing analyzed tracks so
  newly analyzed tracks are immediately searchable via Music Assistant's
  USearch/CLAP index even while background tasks are busy.

## 2.0.1

### Fixed

- **Laptop & 3-column layout.** Replaced fixed pixel max-widths on the first two
  columns with proportional `fr` tracks so the third column (Settings) is no
  longer crushed into a narrow strip on laptop screens.
- **Compact Settings panel with collapsible sections.** Playback, Set Vibe and
  Listening stay visible above the fold with side-by-side controls, while
  Session Stats, DJ Decision Log and Advanced are collapsed by default with live
  summary badges.
- **Now Playing sizing.** Tightened the Now Playing card on laptop viewports so
  the Search panel below it has room for results, and fixed volume slider width
  and header wrapping.

## 2.0.0

A rewrite for local libraries. Settings from 1.x still load; likes, blocks and
people are kept. The old taste profile and tempo cache are no longer used.

### Changed

- **Every pick is a real library track.** Candidates come from Music Assistant's
  sonic search and similar-track index instead of track names suggested by Claude.
- **Sequencing is done in code** from measured tempo, key and energy: an energy
  curve per set, smooth transitions and artist spacing.
- **Rolling queue.** About 8 tracks are kept queued and re-planned on each top-up,
  replacing 30-track blocks.
- **Claude is optional.** It only turns a vibe into descriptions of sound. The
  default model is now `claude-opus-5-5`.
- **Skips are learned** from Music Assistant's playback reports.
- **Energy up/down** re-plans what is next without cutting the current song.
- Album art is served through the add-on, so it shows for local files.

### Added

- `keep_analysis_running` option: restarts Music Assistant's analysis scan until
  the library is done.
- Library and analysis coverage in the status views.

### Fixed

- Save Playlist failed for local tracks.
- Un-liking a track did not remove the favourite in Music Assistant.
- The vibe helper entity overwrote vibes set in the dashboard.

### Removed

- AcousticBrainz, MusicBrainz and GetSongBPM lookups; YouTube Music seeding;
  the weather mood inputs; and the `playlist_provider`, `sonic_features`,
  `getsongbpm_api_key`, `harmonic_sort` and `candidate_grounding` options.

## 1.5.1

### Docs

- Expanded **Security & privacy** in the README to spell out exactly what is (and
  isn't) sent to Claude, that secrets never leave the add-on, and what the other
  lookup services (GetSongBPM, AcousticBrainz/MusicBrainz, YouTube Music)
  receive. Added a note that **listener names are just labels and need not be
  real names**, and documented the new `/dj/status` endpoint.

## 1.5.0

### See what the DJ is doing — and no more skipping from a double Start Radio

- **"What the DJ is doing" popup.** A status modal over the main screen shows a
  live **start-up loading bar** (Planning the set → Choosing tracks → Queueing
  N/30), the session's **energy arc** (the planned phases with the current one
  highlighted, plus the energy/tempo curve built so far), and the **DJ's read**
  (its note, vibe interpretation, and why each recent track was picked). It
  auto-opens when a session starts and is reopenable any time via the new
  *"What's the DJ doing?"* button. Backed by a new `GET /dj/status` endpoint.
- **Fixed tracks skipping after a double Start Radio.** Clicking Start Radio again
  while the first set was still building used to clear and refill the queue on top
  of the in-flight enqueue — two fill loops thrashing the queue, yanking the
  current track after ~⅓ of a song. Rebuilds (Start Radio / Set Vibe / Nudge /
  person switch / seed) are now mutually exclusive: a second one while one is in
  flight is ignored ("a session is already starting") instead of overlapping, and
  the Start Radio button disables itself while a session is starting.

## 1.4.0

### Picks that always exist, ordered from real tracks

- **Candidate grounding.** Instead of inventing "Artist – Track" names and hoping
  they resolve, the DJ now generates a larger pool of candidates, resolves them
  against the real catalogue first, then has Claude **select and order the final
  set by id from tracks that actually exist** — with measured BPM/key in hand for
  the sequencing. No more unplayable picks, and transitions are informed by real
  tempo/key. Toggle with **`candidate_grounding`** (on by default). It adds a
  second Claude call per refill; turn it off to halve per-decision cost.

### A one-off "vibe" no longer haunts you

- Setting a vibe (e.g. "chill, put me to sleep") was being stored as a
  time-of-day *mood* with no expiry, so a single request kept colouring every
  later session — and switching listeners re-applied it as the active vibe.
  Now: moods **expire after 10 days**, switching listeners **never force-applies a
  past vibe** (recent moods only inform softly via context), and the taste-profile
  learner **won't bake a one-off request into your durable profile**. Nothing was
  ever hard-coded — this was the mood-learning loop being too sticky.

### Reliability

- `decide()` output ceiling raised 4096 → 8192 tokens so a high-effort set of 30+
  tracks can't truncate mid-list.

## 1.3.0

### More cohesive, better-sequenced sets

The DJ used to pick tracks purely from names and genres — it never saw the
*shape* of what it had already played, so sets felt grouped by type rather than
deliberately sequenced. This release grounds the sequencing:

- **Energy-arc feedback.** Claude now commits a 1–10 energy to every track it
  queues, and the next decision is shown the curve it actually built (recent
  history + now playing). It continues that curve smoothly instead of re-guessing
  from scratch each block. Sequencing also runs at higher reasoning effort.
- **Real BPM & key (free, optional).** When a track carries an ISRC, TideSync
  looks up its tempo and musical key (→ Camelot code) from free sources
  (AcousticBrainz, with MusicBrainz resolving the id; an optional GetSongBPM key
  adds a fallback) and caches them on disk so each track is fetched at most once.
  These feed into the energy arc so transitions are tempo/key-aware. Coverage is
  best on catalogue tracks and thinner on brand-new releases; missing data simply
  falls back to Claude's judgement. Toggle with **`sonic_features`** (on by
  default).
- **Optional harmonic sort** (**`harmonic_sort`**, off by default): reorders each
  resolved block by Camelot/tempo adjacency for the smoothest possible blends,
  with Claude's order as the tiebreaker.

No audio is ever downloaded or analysed — features come purely from metadata
lookup by ISRC.

## 1.2.1

Internal hardening and cleanup (no change to how you use the add-on):

- **Play/pause** is now correct even on Music Assistant builds whose
  `player_queues/all` returns plain queue ids instead of full objects — it
  reads the player's state as a fallback so a press never restarts a playing
  track.
- Removed the unused `skip_penalty_seconds` option and other dead skip-penalty
  code left over from an earlier design.
- The connection's internal "is the Docker gateway reachable?" probe no longer
  briefly blocks the event loop on (re)connect.
- The dashboard pauses its background polling while its browser tab is hidden,
  and refreshes immediately when you return to it.
- Added an automated test suite and CI so regressions in transport, stats,
  resolution, and per-person memory get caught before release.

## 1.2.0

### Seamless speaker switching
- Switching the speaker mid-song now **transfers the queue in place** instead of
  restarting the track. The native Music Assistant transfer was being called with
  the wrong argument name and always fell back to clearing + re-queuing (which
  reset the song to 0:00); it now preserves the exact playback position.

### More reliable play/pause
- Play/pause is now driven through Music Assistant's **queue-level transport** and
  targets the queue that's actually playing (not just the selected player, which
  could differ for groups or when you switched players in MA).
- It now **resumes a queue MA had let go idle** after a long pause — previously a
  press did nothing because the player-level toggle can't resume from idle.

### Session stats that reflect reality
- A new listening session now also begins on **Set Vibe**, and a session
  **auto-ends after 2 hours** with no playback — so the numbers reflect your
  current sitting instead of accumulating for days.
- **"songs heard"** (formerly "tracks added") and **"artists"** now count what
  *actually played*, not what was queued. Tracks Music Assistant accepts but then
  can't stream (e.g. region-locked versions) no longer inflate the counts, and a
  saved session playlist contains only songs that were really heard.

### Track resolution
- Track search now returns the first **usable** candidate (one with a playable
  URI) and, all else equal, prefers your **configured provider** — instead of
  blindly taking the top hit. (Rare playback failures from stale Tidal catalog
  IDs are a provider-side issue; Music Assistant skips and the DJ refills.)

## 1.1.1

### Clearer energy controls
- The two energy-adjuster buttons beside **Set Vibe** now use a small flame
  (less energy) and a large flame (more energy) instead of two near-identical
  trend-line squiggles that gave no sense of direction.

## 1.0.0

First stable release. Highlights since 0.6:

- **Responsive Material dashboard** — phone tabs, tablet 2-column, desktop
  3-column; resizable left panel with album art that fits the viewport and an
  integrated Search.
- **Reliable transport** — atomic play/pause with instant (optimistic) UI, plus
  a new **Stop** button that halts playback, clears the queue, and parks the
  auto-DJ until you restart it.
- **Seed & Play** — a public YouTube Music playlist seeds the taste profile and
  starts a queue that mixes the playlist's own tracks among fresh discoveries.
- **No repeated tracks within a session.**
- Start-radio-from-a-seed-song, Up Next queue (remove / drag-reorder),
  per-person memory, and save-session-as-a-Tidal-playlist.

See the per-version notes below for the full detail.

## 0.8.6

### Stop button
- New **Stop** button (under Start Radio) halts playback, clears the queue, and
  parks the auto-DJ so it won't add any more songs. It stays parked until you
  explicitly restart — Start Radio, Set Vibe, Nudge, a person switch, or seeding
  all resume it. While stopped, Now Playing shows "Stopped".
- Backed by a new `/stop` endpoint and MA's `players/cmd/stop`; the parked state
  gates every auto-fill path (queue-low events, the poll loop, and manual ticks).

## 0.8.5

### No repeated tracks within a session
- Every decision now filters out tracks already heard or queued this session (the
  existing `session_uris` set is fed into the enqueue block list alongside the
  person's blocks), so the DJ never replays a song until the add-on restarts —
  even across Start Radio / Nudge / vibe changes.
- `enqueue_queries` also dedupes within a single batch, so two queries that
  resolve to the same track (e.g. a seeded playlist song Claude also picked) only
  queue once.

## 0.8.4

### Playlist songs actually play in the seeded queue
- Seeding now weaves a shuffled sample of the playlist's own tracks (up to 15,
  resolved to Tidal via Music Assistant search) **among** Claude's discovery
  picks in the opening queue — so you hear songs from the playlist you uploaded,
  not just music "in their style". A familiar track leads off the set, and the
  rest are spread evenly through the discoveries.

## 0.8.3

### Seed now starts a queue
- The **Seed Taste from YouTube Music** button (now "Seed & Play") seeds the
  taste profile from the playlist *and* immediately starts a fresh queue built
  from that just-updated taste — one action to learn the playlist and start
  music that reflects it. The taste seed still counts as successful if playback
  can't start (e.g. no MA player); the message reports playback separately.

## 0.8.2

### Reliable play/pause
- The transport button now toggles via MA's atomic `players/cmd/play_pause`
  instead of reading the state and sending the opposite command. The old path
  raced MA's eventually-consistent player state — a stale read could pause an
  already-paused player, so **resume appeared to do nothing**. The atomic toggle
  also resumes a paused queue more reliably than a bare play.
- The icon now flips **optimistically** on click for instant feedback, then
  reconciles after MA settles (the 5s status poll is the backstop), so it no
  longer takes seconds to switch from pause to play.

### Left-panel layout + heart icon
- On tablet/desktop the left column no longer overflows on short screens: the
  album art resizes to fit the viewport (square, capped at 440px), and Search is
  part of the same column with only its results list scrolling internally —
  rather than the whole column scrolling as one.
- Fixed the lopsided **like** heart: the SVG path is now symmetric (centered in
  its viewBox).

## 0.7.5

### Start radio from a seed song
- Each search result now has a third **Start radio** button alongside *Add to
  end* and *Play next*. It clears the queue, plays the hand-picked song
  immediately, and asks the Claude DJ brain to build a ~30-track station that
  flows from that seed (matching its genre, energy and era; never repeating the
  seed or queuing blocked tracks).
- Reuses the existing rebuild path (connection guard → player check → clear →
  re-baseline), so as the queue later drains the normal auto-DJ tick continues
  the station with no extra wiring.

## 0.7.4

### Touch-friendly UI
- Bigger tap targets (≥44px) for the queue remove button, **drag handle**, and
  the people switcher.
- Drag-to-reorder now **auto-scrolls** when you hold a track near the top/bottom
  edge, so a long queue is fully reorderable on a phone; an interrupted drag now
  resets cleanly.
- Press feedback on every control (taps no longer feel dead); the grey tap-flash
  is suppressed and Like/Block no longer "stick" tinted after a tap on touch.
- Search field uses a proper search keyboard (no autocorrect mangling titles,
  with a "Search" enter key).
- Scroll panels no longer rubber-band the whole page / trigger pull-to-refresh.

## 0.7.3

### Security hardening
- Pin third-party loggers (`anthropic`, `httpx`, `httpcore`, `urllib3`,
  `ytmusicapi`) to `WARNING` so their DEBUG request dumps can no longer write the
  Claude request payload — or auth headers — into the add-on log. The app's own
  modules still log at DEBUG.
- Constrain the `/queue/play_next` `option` field to `next`/`add`.

### Docs
- README + DOCS updated for the responsive UI, Search, and the Up Next queue
  (remove / reorder), and the API table now lists the search/queue endpoints.

## 0.7.2

- Fix: the pause button now correctly turns into a **play** button when
  playback is paused (and back again on resume).

## 0.7.1

- On tablet/desktop, **Search now lives in the left column** beneath the player
  (using the previously empty space); the right side holds Up Next + Settings.
  Mobile keeps Search as its own tab.

## 0.7.0

### Responsive Material UI
- The dashboard now resizes to the screen: a bottom tab bar on phones
  (Now Playing / Up Next / Search / Settings), a 2-column tablet layout, and a
  3-column desktop layout. Self-contained — no external fonts or icons.
- Album art is shown in full (square frame, no cropping).
- The people / **Listening** switcher moved into Settings.

### Up Next queue panel
- See what's coming up, **remove** a track, or **drag to reorder** the queue.

### Search & "play next"
- Search for a song and add it as **next up** — it plays right after the
  current track without interrupting it or the rest of the queue (or append it
  to the end of the queue).

## 0.6.0

### Per-person memory (Markdown)
- Each person gets a human-readable memory file at `/data/users/<name>.md`
  recording their **likes**, **30-day blocks**, learned **moods by time of
  day**, and a personal taste summary.
- Fresh installs are seeded with three people: **Mom**, **Dad**, **Kids**.
  Add more from the UI (＋). No accounts/auth — just whose preferences are live.
- Likes now log to the active person's memory in addition to favoriting in
  Tidal via MA.

### Listener toggle
- Name buttons in the left panel switch whose preferences drive the DJ.
  Switching a person **rebuilds the queue immediately** for them.

### Start Radio with no vibe
- If no vibe is set, the opening set is inferred from that person's
  mood-for-this-time-of-day history plus their recent likes.

### Block button (new)
- 🚫 **Block** removes the current song for **30 days** for the active person,
  **stops it immediately**, and prevents it from being re-queued. Auto-expires
  after 30 days — nothing is ever permanently blocked.

### Skip behavior — no more false skips
- Removed time-based skip detection entirely (clearing the queue / vibe
  rebuilds were being mis-counted as skips, permanently blacklisting artists).
- A skip is now recorded **only** when you press the TideSync ⏭ button, and it
  is a soft, session-only signal — never persisted, never blocks a track.

### Vibe change & Nudge DJ now actually do something
- **Set Vibe** clears the queue and rebuilds a fresh set, cutting to it now
  (previously it only changed appended tracks, so it appeared to "revert").
- **Nudge DJ** clears the queue and rebuilds with the live vibe (previously a
  no-op when the queue was already full).

### Likes fix
- The dashboard swallowed server errors (`postJSON` blindly parsed JSON), so a
  failed like only ever showed "Like failed." All POSTs now surface the real
  error, and a catch-all handler guarantees JSON responses instead of a
  plain-text 500.

## 0.5.0

### Queue depth & Claude call reduction
- Claude now picks **30 tracks** per decision (was 2–3); `max_tokens` raised to 4096
- Refill threshold raised to 5 remaining (was 2) — Claude is only called when:
  - **Start Radio** (initial 30-track set)
  - **Skip detected** (immediate re-evaluation with skip context)
  - **Nudge DJ** button
  - **Vibe changes** (via input_text entity or Set Vibe button)
  - **Queue low** (< 5 tracks remaining → refill with 30 more)

### Playback controls
- **Pause** (⏸) and **Skip** (⏭) buttons on the dashboard
- Skip routes through the engine so it's tracked and triggers a Claude re-evaluation

### Now Playing
- **Album art** displayed from Tidal/MA metadata
- Cleaner layout: art + title + controls side-by-side

### Engine
- `media_item_played` event now used as skip detection trigger
- Vibe change via input_text entity triggers an immediate tick
- `skip_penalty_seconds` default raised from 30 s → 60 s

## 0.4.7

- **Fix 30-second disconnect (hairpin NAT)**: when `ma_host` is a private LAN
  IP, the add-on now probes `172.30.32.1` (the HA OS Docker bridge gateway)
  first. MA uses host-networking so it listens there too, and this path avoids
  the Docker hairpin NAT that HA OS evicts after ~30 s.
- **Fix items_remaining calculation**: the `queue_updated` event carries
  `items` (total count) and `current_index` — compute remaining directly
  from these instead of making a round-trip `get_queue()` call that can hit
  a closing socket.
- **Add `media_item_played` event handling**: MA fires this when a new track
  starts; use it as the primary skip-detection trigger.
- **Raise skip_penalty_seconds default** from 30 s → 60 s so skips after a
  longer listen are still recorded.

## 0.4.6

- Suppress websockets library DEBUG noise so app-level logs are visible.
- Log every MA event type received (DEBUG) so we can confirm which event
  names MA actually sends and fix the queue_updated listener if needed.

## 0.4.5

- Fix auth deadlock introduced in 0.4.4: `_command` now gates on socket-open
  (`_is_open`) rather than fully-authenticated (`is_connected`), so the auth
  handshake can proceed without timing out.
- Enable DEBUG logging temporarily to capture raw `queue_updated` event
  payloads and skip-detection inputs for diagnosing skip detection.

## 0.4.4

- **Log real WS close codes** — disconnect log now shows the WebSocket close
  code and reason (e.g. 1006 / 1011) so the root cause of drops is identifiable.
- **Commands wait for reconnect** — if a command fires during a brief socket
  drop, it waits up to 5 s for the reconnect to complete before failing. Fixes
  Start Radio losing tracks mid-sequence when the socket drops between search and
  play_media calls.
- **Skip detection hardened** — if `current_item` is absent in a queue response
  (typical during a reconnect gap), skip detection no longer misreads the gap as
  a track change and incorrectly records a skip.
- `_authenticated` asyncio.Event added to `MusicAssistantClient`; cleared on
  disconnect, set on successful auth — used by the command wait mechanism above.

## 0.4.3

- Keep the Music Assistant connection alive: send a lightweight `info` command
  every 15s so the authenticated socket isn't reset after ~30s idle (the cause
  of the periodic "disconnect" flicker). Faster reconnect (2s).
- Don't flash a scary "can't reach host/port" message on a transient drop of an
  already-connected socket — only a real failure-to-open sets it.
- Dashboard: a clear "Connecting…" / "Connected" indicator in the header (amber
  pulsing dot while connecting, green when connected); the player dropdown shows
  "Connecting…" instead of "No players found" until the connection is up.

## 0.4.2

Fixes Start Radio / Nudge DJ / Seed all failing with
"AsyncMessages.create() got an unexpected keyword argument 'output_config'":

- Pass `output_config` / `thinking` via the SDK's `extra_body` instead of as
  typed keyword arguments, so requests work regardless of the installed
  anthropic SDK version. (Verified against anthropic 0.69.0.)
- Gate `effort` and adaptive `thinking` by model: they're only sent for Opus
  4.x and Sonnet 4.6. Haiku 4.5 (which rejects `effort`) now uses structured
  outputs only — fixing decisions for the default-cheap model choice.
- Seeding now reports a clear error if the taste analysis fails instead of a
  bare 500 / "Seed failed".

## 0.4.1

- Surface socket-level connection failures (wrong host/port, connection refused)
  in `last_error` so the dashboard banner shows the real reason instead of the
  generic "confirm host/port" text.

## 0.4.0

The add-on connected to the Music Assistant socket but every command was
silently rejected, because **Music Assistant 2.8+ requires authentication** on
its WebSocket API. Fixes (validated live against MA 2.8.9):

- Authenticate after the handshake: `ma_username`/`ma_password` (builtin login)
  or an optional `ma_token`. Clear errors surface to the dashboard banner.
- `ma_connected` now reflects the authenticated socket, not whether a queue is
  active — so the UI no longer appears broken until something plays.
- List idle players too: MA reports players as `available: false` until woken,
  and they were being filtered out ("No players found"). Start Radio wakes them.
- Normalize the host field: a pasted `http://host:port` URL is reduced to the
  bare host (the port comes from `ma_port`).
- All Music Assistant command names were validated against the live server —
  every one is correct.

## 0.3.1

Build fixes (the 0.3.0 image failed to build on Home Assistant):

- Use a valid base image tag: `…/{arch}-base-python:3.12-alpine3.21` (the bare
  `:3.12` tag does not exist).
- Drop the unused `music-assistant-client` dependency — the MA client uses raw
  `websockets` — removing a large, compile-prone dependency tree.
- Use plain `uvicorn` instead of `uvicorn[standard]` to avoid musl-compiling
  `uvloop`/`httptools`/`watchfiles`.
- Add a temporary `build-base`/`libffi-dev` layer as a fallback for any C
  extension, removed after install.

## 0.3.0

- **Like in Tidal**: favorite the current track from the dashboard (`/like`),
  via Music Assistant's favorites (syncs to the Tidal provider).
- **Save session as a Tidal playlist**: create a Tidal playlist from every track
  heard this session (`/save_playlist`). New `tidal_provider` option (default
  `tidal`) selects the MA provider used for likes/playlists.
- The engine now tracks the ordered set of session track URIs for playlist save.

## 0.2.0

- **Player selection**: list Music Assistant players and choose which one the DJ
  targets (`/players`, `/players/select`, dashboard dropdown).
- **Start Radio**: one-click start — Claude picks an opening set from your taste
  profile + vibe + time of day, plays it on the selected player, then keeps the
  queue topped up (`/start_radio`).
- **Seed taste from YouTube Music**: bootstrap the taste profile from a public
  YouTube Music playlist via `ytmusicapi` (`/seed`). Playback still runs through
  Tidal in Music Assistant — the playlist only shapes what the DJ picks.
- Default model changed to `claude-sonnet-4-6`; dropped the `hassio_api`
  privilege; added config-form translations, DOCS.md, and onboarding banners.

## 0.1.0

Initial release.

- Home Assistant add-on scaffold (S6-overlay v3, ingress UI panel).
- Music Assistant WebSocket client (queue, history, search, enqueue, skip).
- Claude DJ brain using the Anthropic SDK with structured outputs, adaptive
  thinking, and prompt caching on the system + taste-profile prefix.
- Background DJ engine: queue-low + polling triggers, skip detection,
  time-of-day awareness, decision log, session stats.
- Persistent taste profile stored under `/data`, bootstrapped from the MA
  library and refreshed every 20 decisions.
- HA Supervisor integration: reads options from `/data/options.json`, fires
  `tidesync_dj_decision` events, optional `input_text` vibe polling.
- Dark-themed ingress dashboard.
