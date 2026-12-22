# POUNCer — Architecture & Developer Guide

POUNCer is a Windows desktop tool that follows
your N1MM Logger+ radio frequency and shows live Reverse Beacon Network (RBN)
spots for the band you are on — filtered to a chosen skimmer (default
`S53WW`) and to calls you still need. Clicking/tapping a spot QSYs the radio in
N1MM and types the callsign into the Entry Window **without transmitting**.

- Runtime: Python 3.10+ (developed on 3.14), `tkinter` GUI, bundled Rust spot processing with a standard-library Python fallback.
- Target: Windows (uses `ctypes` for window focus + `SendInput` keystrokes).
- Distributed as a single `dist\POUNCer.exe` (PyInstaller, `--onefile --noconsole`).
- Every network connection, port and message format (N1MM UDP, RBN / cluster
  telnet, HTTP backup, team, phone API, downloads): **[docs/NETWORK.md](docs/NETWORK.md)**
  with the diagram `docs/network-diagram.svg`.

---

## 1. Feature summary

| Area | Behaviour |
| --- | --- |
| Spot source | Telnet to `telnet.reversebeacon.net:7000` (CW/RTTY) and/or `:7001` (FT8/FT4), logging in with your callsign; Telnet #1 - #5 (`[telnet1]`..`[telnet5]`, default #1 = `azure.s53m.com:8000`: skimmer AND people's spots, SSB spots too); RBN over HTTP; HamQTH as the stand-in while every telnet is down. |
| Spot filter | Keep only spots whose spotting node name starts with `[rbn] spotter` (e.g. `S53WW`), and only modes in `follow_modes`. |
| Band following | Reads N1MM `<RadioInfo>` UDP broadcasts (port 12060); shows only spots on the band N1MM is currently on. |
| Action on click/tap | `radio_setfrequency` to N1MM (UDP 13064) + simulated keystrokes to enter the call. Never sends a TX command. |
| Worked filter | Reads N1MM's open SQLite log (`.s3db`) and hides calls already worked on the same band + mode (current contest only). |
| TX / log buttons | Optional `[ui] fkeys` buttons (main window, phone page): F1-F12 transmit the N1MM message; `Enter` logs the QSO. |
| Views | Main sortable table and a **phone view** (local web server), also opened in the PC's browser as the touch view (**Open in browser**). |
| Sorting | Click column headings; default SNR descending (strongest first). |

---

## 2. Data flow

```
                        ┌───────────────────────────────────────────────┐
   RBN telnet feed      │                    POUNCerApp (Tk thread)     │
   :7000 / :7001        │                                               │
        │               │   spot_queue ─► _drain_spots ─► self.spots{}  │
        ▼               │                                  │            │
 ┌─────────────┐        │                                  ▼            │
 │ RBNClient   │        │            _visible_spots()  (band+mode+worked)│
 │ (thread)    │        │                     │                         │
 │ parse_spot  │        │        ┌────────────┼─────────────┐           │
 └─────────────┘        │        ▼            ▼             ▼           │
                        │   Tree table                 Web payload      │
                        │                                  │            │
                        │                                  ▼            │
                        │                             WebServer (thread) │
                        │                                  ▲            │
                        │   _act_on_spot ◄── _drain_web ───┘ web_queue  │
                        └───────┬───────────────────────────────────────┘
                                │ QSY (UDP 13064) + SendInput keystrokes
                                ▼
                        ┌───────────────┐        ┌────────────────────┐
                        │ N1MM Logger+  │───────►│ RadioInfo UDP      │
                        │  (Entry Wnd)  │ 12060  │ ─► RadioListener   │
                        └───────────────┘        │    (thread)        │
                                                 └────────────────────┘
```

All spot selection funnels through one place — `PouncerApp._visible_spots()` —
so the table and the phone view always show the same set.

---

## 3. Threading model

The GUI is single-threaded (Tk). Background work never touches Tk directly; it
communicates through thread-safe `queue.Queue`s drained by the 500 ms tick.

| Thread | Owner | Purpose | Hands off to GUI via |
| --- | --- | --- | --- |
| Main / Tk | `PouncerApp` | All UI, `_tick` every `REFRESH_MS` (500 ms) | — |
| `n1mm-rx` | `RadioListener` | Receive `RadioInfo` UDP → `RadioState` | `RadioState` (locked snapshot) |
| `pouncer-rbn` | `RBNClient` (one per port) | Read RBN telnet → queue | `spot_queue` |
| `pouncer-web` | `WebServer` | Serve HTTP | `_web_cache` (read) / `_web_queue` (write) |

`_tick()` order each 500 ms: drain status → drain spots → ensure RBN clients →
`worked.maybe_reload()` → prune → update labels → rebuild table if dirty →
drain web actions → refresh the cached web payload.

- **Web → GUI:** the HTTP handler pushes a tagged tuple onto `_web_queue`:
  `("qsy", call, freq, mode)`, `("key", key)` or `("reconnect",)`; the tick pops it and calls
  `_act_on_spot` / `_press_key`. This is why the web handler never runs Tk code.
- **Web ← GUI:** the tick builds the JSON payload on the Tk thread and caches it;
  the handler just returns the cached dict (no Tk access from the HTTP thread).

---

## 4. Module reference

| File | Responsibility |
| --- | --- |
| `pouncer/__init__.py` | Package metadata (`__version__`). |
| `pouncer/__main__.py` | `argparse` CLI (`--config`, `--verbose`), logging setup, launches `PouncerApp`. |
| `pouncer_main.py` | Top-level launcher used as the PyInstaller entry point (keeps package context so relative imports work when frozen). |
| `pouncer/bands.py` | Band plan `BANDS` and conversions: `band_from_khz`, `tens_of_hz_to_khz`, `khz_to_tens_of_hz`. |
| `pouncer/config.py` | `Config` dataclass, `load_config`, `parse_modes`. |
| `pouncer/rbn.py` | `TelnetFilter`, `Spot`, `parse_spot`, `ports_for_modes`, `MODES`, `RBNClient` (thread, auto-reconnect w/ backoff). |
| `pouncer/n1mm.py` | `parse_radio_info`, `RadioState`, `RadioListener` (UDP rx), `N1MMController` (UDP tx: QSY only). |
| `pouncer/cty.py` | `CtyDB` (CTY country file → continent/country), `load_cty` (`[rbn] cty` or N1MM's `SupportFiles\wl_cty.dat`). |
| `pouncer/worked.py` | `WorkedLog` (worked-call set from the active `.s3db`, plus log-open state and `request_recheck`), `inspect_active`, `read_active`, `find_active_db`, `band_label`, `normalize_mode`. |
| `pouncer/win32.py` | `force_foreground`, `wipe_callsign` (Alt+W), `clear_focused_edit` (after N1MM `{WIPE}` via `send_radio_command` + Alt+W; WM_SETTEXT "" on the focused EDIT of the Entry Window's thread - after Alt+W the callsign box), `type_text` (unicode `SendInput`), `send_fkey` (F1-F12 - transmits in N1MM), `send_enter` (logs the QSO), `is_n1mm_running` (process scan). |
| `pouncer/web.py` | `WebServer` + mobile page + `/api/spots`, `/api/qsy`; `local_ipv4s`. Grid render is keyed: `tiles` Map (`calmKey` = call + MHz, `#n` for duplicates) → {el, cls, title, html, tight}; per refresh only changed className / title / innerHTML are written, tiles are moved with `insertBefore` only when out of place, missing keys removed; `el._spot` holds the latest spot for `attachPress` (tap / hold); `tight` re-measured when the html or `cols x innerWidth` changes. Page-side test options (localStorage, set on `/help`): `pouncer.freqfrom` - `sorted(spots, radioKhz)` orders by frequency from the radio up, wrapping; `pouncer.calm` - `arrange()` keeps `calmOrder` (key call + MHz) between full re-sorts (every 15 s, not within 3 s of `lastTouch`; at once when sort / toggles / band / radio change), appends new keys (`.fresh`), and `refresh()` skips redraws within 3 s of a touch. SO2R QSY: radio A via UDP `radio_setfrequency`; radio B (`_types_qsy`, `[n1mm] radio_b_qsy = type`) by `_qsy` typing the kHz + Enter into the focused Entry Window B (UDP radio 2 moved A). After the QSY `_wait_for_qsy` polls `RadioState` until the radio reports the spot frequency (±0.15 kHz, max `qsy_wait_ms`) + `qsy_settle_ms`, then wipe / type; `_check_call` reads the focused box (`win32.focused_edit_text`, WM_GETTEXT) and retypes once if N1MM cleared it. After a tap / tune for the other radio `_return_focus` puts the cursor back: `win32.focus_snapshot` (foreground window, `GetGUIThreadInfo` focus control, `EM_GETSEL`) before, `restore_focus` (`SetForegroundWindow`, `AttachThreadInput` + `SetFocus`, `EM_SETSEL`) after - only if it was another window of N1MM's process (`[n1mm] return_focus`). SO2R header: payload `freqs` {radio: kHz} → A over B; `rbands` {radio: band} → band menu with a row per radio. Band menu = view only: `views` {radio: {band, from}} in localStorage `pouncer.view`; `refresh()` sends `band=`; `_web_spots(radio, band)` marks `_web_views[(radio, band)]` and returns `_web_view_cache` (built in `_tick` via `_build_web_payload(radio, view_band)`, `pending` until then); payload `radio_band` / `view`; the view is dropped when the radio's band differs from `from`. |
| `pouncer/app.py` | `PouncerApp`: GUI, filters, tick loop, table, web wiring, **Open in browser** (`_open_browser`), `_act_on_spot`. (v0.7.128) A tap runs as steps: `_tap_steps` is a generator that yields the seconds to wait (`yield from _wait_for_qsy_steps` / `_check_call_steps` / `_guard_call_steps`); `_run_steps` drives it with `root.after` (no `time.sleep` in the Tk thread - the window keeps drawing while N1MM tunes), a new tap `close()`s the one still running; `_drive()` runs the same steps sleeping (tests, the station test thread; the sync `_wait_for_qsy` etc. wrap it). `_tap_async` set only in the real app. Phone lists: `_web_due()` - built every tick while a phone asked (`_web_spots` sets `_web_asked`) < `WEB_IDLE_S` 20 s ago, else every `WEB_IDLE_EVERY_S` 5 s. CW speed pop-up placed like the alert pop-up (`update_idletasks` before topmost / alpha, `_check_wpm_place` 150 ms later). |
| `pouncer/runhist.py` | `RunHistory`: background, disk-cached run/S&P share per call from the public contest-log archive (`SH6/logs_XX.sqlite` shard, XX = crc32(CALL)&0xff → submitted logs of the last 6 years (`YEARS_BACK`), same contest+mode, else same mode any contest, up to `MAX_LOGS` = 6, downloaded in parallel (reconstructed only if none, flagged `rec`) from raw.githubusercontent.com → `run_share` + `on_air_hours` (pauses > 30 min = off): QSO on the same kHz (±0.3) as one of the last 2 on that band). `get()` never blocks (None until known); `WORKERS = 8` threads, one download per shard (per-shard lock). Page: ⚡ toggle = sort by `run` ascending, unknown last. Per band: `run_share_by_band`, `summarize` (run % overall or None for logs without real frequencies - hours still from `qso_count`/`on_air_hours`; `bands` {band: run %} with ≥ `MIN_BAND_QSOS`); `get(call, contest, mode, band)` returns the band's run % (`"band"` set) when known. `constant_exchange` (v0.7.226): the sent exchange (Cabrillo `QSO:` field 7) of the newest log that has one - `get()`'s `"exchange"`, set even when too few QSOs for a run % (`worked.py`'s `exchange_hint` for an `Exchange1` multiplier, e.g. KVP's licence-year number). Warm table column `bands` (JSON). Supplementary SQLite cache via `historydb.py`, batched updates and one-time legacy JSON import. `maintenance.py` coordinates Friday SH6 sampling, automatic full refresh on change, manual controls and daily retention via `logclean.py`. |
| `server/warmlist.py` | Warm-up list builder (`.github/workflows/build-warmup.yml`, Thursdays 19:17 UTC or manual), `--set cw` (CQWW/cw, ARRL/arrl_international_dx_cw_contest, CQWPX/cw → `warm.sqlite`) or `--set ssb` (CQWW/ph, ARRL/arrl_international_dx_phone_contest, CQWPX/ph, mode `PH` → `warm-ssb.sqlite`): partial clone + sparse checkout (+ `RECONSTRUCTED_LOGS/`) for the last N years; per (call, contest, mode) like `_lookup`: newest `MAX_LOGS` submitted logs else reconstructed, `MIN_QSOS` → `warm.sqlite` table `warm(call, contest, mode, run, hours, rec, logs, newest)` + `info`. Published as release assets `warmup/warm.sqlite` and `warmup/warm-ssb.sqlite`. POUNCer: `RunHistory.warm_up()` starts one background `_warm_one` per list (CW, SSB): loads `cache/warm.sqlite` / `cache/warm-ssb.sqlite`, checks for updates each Friday or on overdue startup, validates the schema and SQLite integrity before replacement and replaces superseded statistics; `_set_warm` → `warm_status` "CW n + SSB m stations known in advance (downloaded ...)" (+ "SSB list: ..." if one is missing); after a download writes `cache/warm-up.txt` / `warm-up-ssb.txt`. Keys `CALL|CONTEST|CW` vs `CALL|CONTEST|PH` keep CW and SSB apart (spot mode SSB/USB/LSB → PH). `run_share` skips band-only frequencies (`BAND_ONLY_KHZ`: logs without CAT). `[ui] warmup`. |
| `server/runlist.py` | Run list server (Docker, `server/README.md`): `build` = partial clone + sparse checkout of `<CONTEST>/{cw,ph,...}/<last N years>` of the archive, `run_share` per log → `runlist.sqlite` (call, contest, mode, year, run, qsos); `serve` = `/runs`, `/run`, `/status` on 8077. POUNCer's `RunHistory(run_list=...)` loads a local `runlist.sqlite` at start (newest year per call/contest/mode; `[ui] run_list`, default next to config.ini), and `RunHistory(server=...)` loads `/runs` once per (contest, mode); workers wait for it (≤15 s) before per-call GitHub lookups. |
| own call | `WorkedLog.station_call` = `SELECT Call FROM Station` of the open log (Change Your Station Data) → `PouncerApp.own_call()` (fallback `[rbn] callsign` / ini) → `home_cont` property (cty continent, re-evaluated when the call changes) and `_visible_spots` drops `same_station(dxcall, own)` (exact, or same longest part: S55OO/P, 9A/S55OO). |
| CQ time | `rbn.OnFreqTracker` (in `PouncerApp._on_freq`): per (call, band) [freq, first, last]; a spot within 0.5 kHz and 20 min of the last = same stay, else a new start; beacons ignored; `cq_min` in `/api/spots`. |
| backup skimmers / fade / alert | `rbn.SpotterFilter` (given to `RBNClient` instead of the prefix): primary prefix always; after `quiet_s` without a primary spot also `backups` or skimmers whose continent (cty) = home continent; switches back on the next primary spot. `_visible_spots` keeps one spot per (call, band), newest. Payload `age` per spot + `fade_s` → `.stale`; page `checkAlerts()` beeps (WebAudio, unlocked on first tap) / vibrates once per call+band for ⚡ + mult ≥ 1, two toggles in the band sheet: `pouncer.alertpop` (toast) and `pouncer.alertsound` (beep + vibrate); an old `pouncer.alerts = 0` turns both off. |
| `pouncer/lights.py` | Connection lights for the Tk window: pure functions `rbn_light` (v0.7.204: the SPOTS light - `working=app._spot_source_working()` makes it green "SPOTS via <source>"), `n1mm_light`, `log_light`, `team_light`, `web_light`, `warm_light`, `hamfiles_light` (v0.7.193: cty.dat + MASTER.DTA loaded; one missing = wait, both = bad) → (`ok`/`wait`/`bad`/`off`, label); `COLORS`. App `_update_lights` (each tick, redraws only on change) puts a ● + label per light in a `FlowFrame` under the team bar. |
| (v0.7.130 - v0.7.199) app-only settings | Gone in v0.7.200 with the autostart settings: no setting starts a program any more, so the web page may show / change every setting (still only from the PC itself unless `[web] remote_settings`). |
| `pouncer/autostarter.py` + `autostarter_main.py`, `N1MMautostarter.spec` | (v0.7.133) **N1MMautostarter.exe**, a separate Windows exe built in the same workflow and attached to each release. `load` / `save` `N1MMautostarter.ini` (`[autostart]` keys like POUNCer + `[autostarter] n1mm_port`, `n1mm_settle`, `close_when_done`); `Runner` (thread): plan via `autostart.plan`; N1MM first (`n1mm_first`, not running) → launch, `autostart.N1mmWait` until up; the rest via `autostart.Autostart` (`n1mm_up` = `N1mmUp`). Up = `N1mmBeacon` (UDP, `SO_EXCLUSIVEADDRUSE`, only while waiting, closed after the first RadioInfo / AppInfo) or the N1MM process running `n1mm_settle` s. `App` (1.1.0, v0.7.197): a small Tk window - the programs as a list with a light each (`row_states` from `Runner.progress()`), Start / Stop, **Edit** (4 rows, + Add program up to 8, More options), Light / Dark (`[autostarter] look`), 5 s countdown, `--setup`; icon A (`theme.set_icon(root, "autostarter")`). `import_from_pouncer` (1.2.0, v0.7.200): no N1MMautostarter.ini yet → copy the `[autostart]` list of a POUNCer config.ini in the same folder (read only). The only program starter since POUNCer v0.7.200. Imports only `autostart`, `win32`, `theme`, `tray`. (v0.7.242) **Tray**: `pouncer/tray.py` `TrayIcon(icon_path, tip, on_event)` - stdlib ctypes `Shell_NotifyIconW` on a thread of its own (hidden window + its own `GetMessageW` loop, `TaskbarCreated` re-adds the icon after an Explorer restart); left click / double click -> `on_event("show")`, right click -> `TrackPopupMenu` Show / Exit; `show()` False off Windows or on failure. `App._setup_tray` binds `<Unmap>`: iconic -> `tray.show()` + `withdraw()`; events go through `_tray_q` (polled by `root.after` in `_tray_poll`, Tk only on its own thread) -> `_from_tray` (hide icon, `deiconify`, `lift`, `focus_force`) / `_close`. Tests: `tests/test_tray.py` (a real icon on Windows, skipped without a notification area). |
| `pouncer/clusterserver.py` | (v0.7.141) `ClusterServer(port, host, node, version)`: TCP accept thread, a thread per client (`login:` -> call, `sh/dx` = `HISTORY` 30 lines, `bye`; other commands = the prompt), `publish(spot)` from `app._drain_spots` (both loops) - never `Spot.source == "n1mm"` (set by `rbn.spot_from_n1mm`), the same call / freq / spotter once per `DUP_S`; `echo(call, freq)` = served within `ECHO_S` 600 s (±0.3 kHz) -> `app._on_n1mm_spot` returns at once (our spot back from N1MM's telnet: not N1MM's, doesn't hold the SSB cluster). `dx_line()` DXSpider format, `strip_telnet()`. App: `_apply_cluster_server()` (start / stop / port, from `_start_services` and `_save_setting` `cluster.*`), firewall rule `POUNCer cluster TCP`, traffic group SERVER. (v0.7.142) Relay: `upstream=(host, port)` (`app._cluster_upstream()`: `[cluster] upstream` else `[ssb]` host:port, None with `relay = false`) -> after login `_relay(c)` thread per client: connects, sends the call at the cluster's login / call prompt (or after 5 s), passes raw bytes to the client (`_Client.send_raw`, `mid_line` so our own lines start on a new line), client lines after login go to the cluster (`c.up_ok`); `_lines_from_cluster` -> `c.recent` (call, f10) and `on_upstream_line` = `app._on_relay_line` -> `parse_dx` -> `_on_n1mm_spot(pkt, via="relay")` (the N1MM SSB handover path); `publish` skips clients with `_had_it` (±0.3 kHz, 300 s); unreachable / lost -> `*** POUNCer:` note, retry `retry_s` 60 s / 10 s. `relay_connected()` -> `_on_n1mm_spot(via="n1mm")` returns at once. Traffic source `relay` -> SERVER. (v0.7.162) **Spotted filter** `rbn.SpottedFilter(entity_of)` `configure(mode, calls, dxcc, zones, conts)` / `accept(dxcall)` (unknown country = not in it; empty list = all); app `spotted_filter`, `_apply_spotted` (`[spotted]`, `spotted.*` saves), `_set_spotted_filter` / menu Spotted (`_spd_var`); dropped in `_drain_spots` (both loops) before `_merged_dup`. (v0.7.159) **Spotters filter**: `SpotterFilter.configure(mode, calls, dxcc, zones, conts)` (`MODES` calls/dxcc/zones/cont/ww; `entity_of` = `app._entity` for DXCC names, `_area`), `people_accept` (calls -> those calls' continent) and `PeopleFilter` (Cluster client, HamQTH spots, N1MM broadcast). App `_apply_filter` from `[filter]` + `[rbn] spotter` (also on `filter.*` / `rbn.spotter` saves), buttons `_flt_buttons` -> `_set_spotter_filter`, `_filter_tip` (hover key 'flt:<mode>'). (v0.7.158) `pouncer/ctyupdate.py` `CtyUpdater(cache_dir, n1mm_path, url, check_days 5, update_n1mm, on_new)`: thread, hourly `due()` (cache/cty-check.txt = last check time) -> `check()` If-Modified-Since on the newer of the two copies; 200 -> `CtyDB.from_text` >= `MIN_ENTITIES` 300 countries -> cache/wl_cty.dat (+ N1MM's), `on_new` -> web queue 'cty' -> `self.cty` reloaded, `_cty_cache` cleared. At start the newer of N1MM's and the cache copy is loaded (`newest`). (v0.7.156) `pouncer/hamqth.py` `HamQTHFeed(kind 'rbn'|'spots')`: polls `/api/v2/rbn` (rows -> `rbn_spots`, a Spot per skimmer, new = `age` <= `NEW_S` 30 s after the first poll) / `/api/v2/spots` (`cluster_spot`, each once by key), every >= 15 s (20 s). App `_ensure_hamqth` (from `_ensure_rbn_clients`): `_hq_state` per kind - `_skimmer_telnet_ok()` / `_cluster_telnet_ok()` false for `HQ_AFTER_S` 60 s -> feed in `_hq_feeds` until ok `HQ_BACK_S` 60 s; button 'hamqth' (`rbn.hamqth_backup`). CI `tests/ci_hamqth_check.py` -> screenshots/hamqth-check.txt. (v0.7.155) **Relay = output switch, no connection of its own**: `ClusterServer(relay=, send_upstream=)`: `publish` only while `relay()`; a client's line after login -> `send_upstream` = `app._relay_send` -> `_upstream_client()` (the first Telnet #1 - #5 connected, `RBNClient.connected()`) `.send_line()`; that client's non-spot lines -> `RBNClient.on_line` = `app._relay_back` -> `ClusterServer.to_clients`. The old per-client upstream relay (v0.7.142-154: `_relay`, kick wait, `share`, skimmer hold-back) is gone; `relay_connected()` stays False. (v0.7.154) Telnet-bck (`rbn_telnet_backup`, CONN_KEYS 'telnetbck'): `_telnet_backup_due()` - RBN on, Telnet off, `_rbn_healthy()` false for `BACKUP_AFTER_S` 60 s -> `_ensure_rbn_clients` starts the Telnet client (`_bck_active`) until healthy for `BACKUP_BACK_S` 60 s. (v0.7.153) `CONN_KEYS` MyCall (`ui.self_spot_alert`) / Relay (`cluster.relay`) buttons on the Spots line: `_set_source` -> `_toggle_conn`, `_conn_tip`; shown blue from their own settings in `_update_source_buttons`. (v0.7.151) **Sources** `cfg.rbn_source` = `parse_sources()` set 'rbn,telnet,http,cluster' (`config.has_source`; old `source` + cluster migrated): `_ensure_rbn_clients` -> RBN client (no backup, no fallback) only with rbn, `_ensure_telnet_clients` (v0.7.213: Telnet #1 - #5, each skimmer + people's spots - see the Telnet row below), `_ensure_http_feed` (on/off only). `RBNClient._consume`: '-#' = skimmer, else person (`_person_spot`, source 'cluster'). `_merged_dup` (call, f10, spotter) within `MERGE_S` 60 s. `_set_source` toggles; `_source_tip` / `_source_hover` = button tooltips; `rbn_status` 'standby ...' (HTTP only) / 'off ...' (none). Relay `pass_people` = a Telnet on. Team `src` = the set; a slave's click = the key to toggle. (v0.7.149) `_lines_from_cluster` forwards line by line: skimmer `DX de ..-#` lines are dropped (not in `c.recent`, still to `on_upstream_line`), a trailing prompt goes on at once, a half `DX de` line waits. `RBNHttpFeed.began` (not `_started`: a Thread attribute). `RBNClient` checks `hold` / shared after connecting and in the read loop. (v0.7.148) `[rbn] source = http`: `_ensure_http_feed` -> `_http_as_source` (feed at once, `RBNClient.set_hold(True)` = standby, `_http_down()` = no `last_ok` for `HTTP_DOWN_S` 120 s -> hold off = RBN telnet meanwhile); `_rbn_healthy` also counts the shared login (`via N1MM`); lights `rbn_light` 'via n1mm' / 'standby'. (v0.7.147) One login: `on_relay_state(host, port, call, up)` (first relay up / last down per call, `_relay_state`) -> `app._on_relay_state` -> `RBNClient.share(host, port, call)` on the CW clients and the SSB client: `_is_shared()` = same node (`_server()`: backup while `on_backup`) and same login -> its socket closes, `run()` waits; `app._on_relay_line` -> `RBNClient.feed_shared(line)` -> `_consume` (CW clients). Leaving client: `shutdown()` wakes the relay at once. Runs hover: `app.run_explain()` -> row item `run_tip` -> `RowList._hover` tooltip. |
| `pouncer/winfw.py` | (v0.7.140) `firewall_rule_exists(name)` (netsh show rule), `rules_command(rules)` / `add_firewall_rules(rules)` (one elevated cmd via ShellExecuteW runas: delete + add per (name, proto, port), private + domain). App: `_fw_rules()`, `_check_firewall()` (thread at start → `_fw_ok`, `("fw",)` → `_update_fw_menu`), `_allow_firewall()`. Team password: `team.derive_key/seal/unseal/accepted` (`#PCS1 ts mac`, 300 s), `Team(key=)`, `auth_seen`, `auth_problem()`; app `_team_password()` writes `[team] key` (hex), `_team_note(role)` → check item *Team* (password problems, or no POUNCer heard 30 s while expected → firewall?). Updates: `update.expected_hashes / check_hashes / download_verified` (GitHub digest + `SHA256SUMS.txt` must agree; notes only for old releases), `list_releases()`, `install_release()`; app `_switch_version()`. `web.windows_adapters()` (GetIpAddrTable + GetIfEntry) first in `adapter_ipv4s()`, ipconfig as fallback. |
| `pouncer/qr.py` | (v0.7.139) `qr_matrix(text)`: QR encoder, byte mode, level M, versions 1-6 (up to 106 bytes), standard library only - the same as N1MMPingPong's `pingpong_qr.py`. Used by `app._show_phone_qr()` (Tools > Phone page > QR code…, a click on the top bar address): one canvas-drawn code per `web.phone_addresses()` entry (`[("LAN", ip), ("ZeroTier", ip)]`, a fixed `[web] host` alone), click = open in the browser. `tests/test_qr.py` `DecodeTests`: OpenCV must read every code back to its URL - required in the workflow's `qr-check` job (`POUNCER_QR_DECODE=1`), which the build waits for. |
| `pouncer/rowlist.py` | (v0.7.135) `RowList`: the clean layout's spot list, drawn on a canvas (Treeview styles only whole rows): `COLUMNS` (key, heading, width, anchor, app sort column), `visible_columns(items)` drops Mode / Type when all CW / CQ, `layout(cols, width)` = fixed widths + the rest spread (Call 2 shares). Same interface as `TileList` (`set_items(items, selected)`, `move`, Space, click = `on_tap(i)`), plus `on_sort(col)` from a heading click and `set_sort`. Items from `app._row_item` (freq, call, snr, wpm, mult, run, rare, age, spotter, mode, type + flags dx / worked / offline / stale / onfreq / busted / own / tried). App: `_clean()` (= not `detailed_var`, `[ui] layout`), `_list_kind()` tiles / rows / tree (the compact window keeps the tree), `_show_tiles()` packs it, `_apply_layout()` (freq font 30 / 20, address right / left, rate + info lines out, web line out, `rate_short` on the sort flow, band chips rebuilt in the sort flow - `_band_chip_short` - or the lights row), `_update_problem()` = `checks.problem(items)` as one label at the end of the lights row (click = `_toggle_check_details`), off lights hidden (`FlowFrame.set_visible`). `_rebuild` fills the tree only when it is shown. `tests/ci_screenshots.py`: the build's Windows screenshots (artifact `screenshots`). |
| `pouncer/netwatch.py` | (v0.7.129) `NetWatch`: thread, `probe_once()` = TCP connect to `PROBES` (1.1.1.1 / 8.8.8.8 / 9.9.9.9 :53, nothing sent, 4 s), every 30 s, 10 s after a failed round; down after `fails_needed` 2 rounds (`down_since` = the first failed one), `alive()` (app `_drain_spots`, a spot from the internet queue) or a good probe = up (`back_after`, `back_at`); `on_change(up)` → app `_web_queue` `("net", up)` → `_on_net_change` in the Tk thread: `_dirty`, status line, and when up `kick()` on every `RBNClient` (RBN, SSB cluster, self-spot feed: `_wake` event cuts the backoff wait, `_pause`). `_update_net_bar` (each tick): red `net_bar` while down, green 8 s after; `_prune` cuts at `down_since - max_age` while down; `_rebuild` tags rows that arrived before `down_since` `offline` (grey), tiles faded; payload `net` → phone meta warning. `RBNClient` logs a connection error the 1st and every 10th time in a row, "connected again after N failed tries". `[ui] internet_check`. |
| `pouncer/update.py` | `Updater` (exe only, `sys.frozen`): `maybe_check()` from `_tick` (start + every 6 h) → thread: GET api.github.com …/releases/latest, `is_newer(tag, __version__)`, asset `POUNCer.exe`, `expected_sha256` (asset `digest`, else the hash in the notes; none = refuse), download, verify, `_install`: write `.new`, rename running exe → `.old` (Windows allows renaming a running exe), `.new` → exe (rolls back on error). `cleanup_old()` at start. `keep_current()` (in `_install`) copies the running exe to `versions/POUNCer-<ver>.exe`, keeps the last `KEEP_VERSIONS`=3; `previous_versions()`, `rollback(path)` (Help > Versions > Go back). Team `update` message (master only) → app `_start_team_update` → check → `_check_auto_restart` restarts when `ready`. Built macOS (non-Windows frozen) = `notify_only`: checks, state `available` (blue light, "vX available on GitHub"), never downloads. `restart()`: `_shutdown`, then Popen the exe with `PYINSTALLER_RESET_ENVIRONMENT=1`, detached, `os._exit`. Light: `lights.update_light`; app adds the **Restart -> vX** button when `ready`. |
| `pouncer/rbn.py` (history) | 2 s after login `RBNClient._ask_history` sends `sh/dx/100 spotter=<primary>-#` (AR-Cluster), and `sh/dx/<history>` if no history line came within 5 s; `parse_history` reads the SH/DX lines (`freq call dd-Mon-yyyy hhmmZ comment <spotter>`), `received` = the spot's own UTC time. Socket timeout 1 s for the timing. `[rbn] history`. |
| Telnet #1 - #5 (`app.py`, v0.7.213) | `config.telnet_conf(cfg, n)` = (host, port, login, commands) of `[telnetN]` (missing: #1 from `[rbn] backup_*`, #2 from `[ssb] host/port/login/commands`); sources `telnet` / `telnet2` / `telnet3` / `telnet4` / `telnet5` (`config.TELNETS`, old `cluster` = `telnet2` via `SOURCE_ALIASES`). `_ensure_telnet_clients` (each `_ensure_rbn_clients`): per ticked one with a server (`_telnet_wanted`, never on a team slave) an `RBNClient(name="telnet"/"telnet2"/"telnet3"/"telnet4"/"telnet5")` with `people = PeopleFilter` (skimmer + people's spots), in `_telnet_clients[n]`; the same (host, port) as RBN or an earlier Telnet = not opened (`_telnet_same[n]`); RBN off = the first one's status feeds the SPOTS light. `telnet_clients(app)` (module function) for the relay upstream, HamQTH, net-back kick; `lights.telnet_light(app._telnet_states())`. SSB = `_effective_modes(radio)` on these people's spots. |
| `pouncer/settings.py` | Settings page: `SETTINGS` (ini key → Config attr, kind, live), `current(cfg)`, `parse`, `set_ini_value` (rewrites one `key = value` line in its section, adds key/section if missing, keeps comments; atomic replace), `save`. App `_save_setting`, `_web_restart` → queue → `updater.restart`. Web `/settings`, `/api/settings`, `/api/settings/set`, `/api/restart`; edits only from 127.0.0.1 unless `[web] remote_settings`. `Config.config_path` = the ini read. |
| `pouncer/settings_window.py` | (v0.7.115: changes are `pending` until `save_all()` - Save button / Ctrl+S, `discard()`, `close()` asks; StringVar traces mark rows; app `_save_setting` logs `setting changed: label (key): old -> new`.) Exe settings window: `SettingsWindow(root, get_items, save, restart, config_path)` - Toplevel (v0.7.190: page Listbox left + one Canvas sheet with every page, laid out by `settings.PAGES` (page → parts → keys; `settings.current` returns them in that order with `group` = page, `part`; the /settings page uses the same h2 / h3), search box filters rows with `grid_remove` (`matches`), `open(page, part)` / `show` scroll there, `_lit` lights the page in view, help = one line cut with `font.measure` + more / less), Checkbutton / readonly Combobox / Entry per kind; saves via the app's `_save_setting` (same as `/api/settings/set`) on change / Enter / FocusOut (unchanged values skipped), status per row, Restart button after a ↻ setting. App `_build_menu`: File (config folder, Reconnect log, `_restart_now`, Exit), View (set_call / hide_worked checkbuttons, Clear, Summary, phone page), Settings (All settings… + one entry per page), Help (help page, update check, GitHub, About). Spot list (`_rebuild`): one text tag (worked > mult > strong) and one background (onfreq > dx), ⚡ / ? in the call column, selection kept by (call, band); `<space>` → `_on_tree_key` taps it. |
| `pouncer/winstate.py` | Main window memory: `load` / `save` `cache/window.json`, `fit_geometry` (saved "WxH+X+Y" limited to the screen, title bar kept on it), `column_widths`, `sort_choice`. App `_restore_window` (after `_build_ui`), `_save_window` (close via `WM_DELETE_WINDOW` → `_on_close`, File > Exit, `_restart_now`, `_restart_for_update`; keeps the normal geometry while maximised; no-op once the window is gone). Compact mode: `_apply_compact` (View menu `compact_var`) hides `_header` / `_outer` / `fkey_row` / `_bottom`, packs `_compact_bar` (A/B button + `_update_compact_bar` frequencies) before `_tree_frame`, `displaycolumns` = `COMPACT_COLUMNS`, `COMPACT_GEOMETRY`, topmost; saved as `compact`, `compact_geometry`, `topmost` (normal geometry kept in `_normal_geom`). |
| SCP check | `ScpList.start()` thread: `load_and_update` (load our copy, then `update()` at once) and again every `refresh_days`; `_conditional_get` sends If-Modified-Since (copy mtime) / If-None-Match (`MASTER.SCP.etag`), 304 → "up to date"; a 200 body is saved with mtime = Last-Modified and its ETag. |
| `pouncer/scp.py` | Super Check Partial: `parse`, `base_calls` (portable / prefix forms → home call), `ScpList(cache_dir, n1mm_ini, url, refresh_days, update_n1mm)`: `start()` thread loads `cache/MASTER.SCP` else N1MM's `SupportFiles/MASTER.SCP`, downloads when missing / older than `refresh_days` (needs ≥ `MIN_CALLS`, else the old list stays), optionally copies into N1MM's SupportFiles; `busted(call)` (False while no list). App: `self.scp`, payload `busted`, Tk call column "?". |
| min SNR | Default `min_snr = 0` (off). `_visible_spots` drops spots with `snr < cfg.min_snr` (not `snr None`; not `_mults(s)` with `min_snr_keep_mults`), counts `_snr_hidden` (window) / `_last_weak` (payload `snr_hidden`). Window: Spinbox `_min_snr_box` → `_on_min_snr` → `_set_min_snr` (clamp 0–60, `_dirty`, save `ui.min_snr` after 1 s); `_update_labels` syncs the box. Phone: hold the SNR sort key `#snrsort` 1.3 s (`.holding` fill, `dataset.held` skips the sort click) → `#snrsheet` (presets, ±1); `.snrbadge` ≥N under SNR when on → `/api/minsnr` (`set_min_snr_handler`) → `_web_queue` `("minsnr", db)`; payload `min_snr`. |
| open contest | `n1mm.parse_app_info` (AppInfo: dbname + contestnr; contactinfo / contactreplace / lookupinfo: contestnr) → `RadioState.set_app` / `app()` (a contact packet keeps AppInfo's dbname). `WorkedLog.app_info = state.app`; `_apply_app` overrides the ini's (or `[worked] db`'s, same file only) path / contest, `source` N1MM / ini; a new app stamp forces the next `maybe_reload` at once; `_wanted_nr` (named) vs `contest_nr` (counted): no number → `SELECT ContestNR ... ORDER BY TS DESC LIMIT 1` (source "latest QSO"), never all contests. `contest_source` on the Log line; check line warns (App Info) when not N1MM. |
| `pouncer/bandopen.py` | `BandActivity(continent, home)`: `add(spot)` from `on_raw` hooks (RBNClient `_consume` live lines before the skimmer filter, `RBNHttpFeed.poll_once`, SSB cluster) - only spotters on the home continent (cached per skimmer), per contest band deque (t, call, far); `summary()` → {band: spots, calls, dx (unique other-continent calls), state}; `state_of`: open ≥ `OPEN_DX` 5, local, closed; `dx_pct` (DX of all calls), `share_color(pct)` (hue 28° orange → 125° green, HLS L 0.40 S 0.75, text by luminance); window 10 min. Chips `_band_chip_color`; payload `bandopen` adds `bg` / `fg` for the phone dots. Chip click `_on_band_chip` → `_view_band` / `_view_from`; `_sorted_visible` uses `_visible_spots(band=_view_band_now())`, which drops the view when the radio's band changes (e.g. after a spot tap QSYs there). Team: master puts `summary()` in `hi` (`get_bands`), slave `master_bands()`. App `_band_open`, `_update_band_lights` (`bands_frame` FlowFrame of tk.Labels, frame on the radio's band, `[ui] band_lights` live), payload `bandopen` → phone `.bopen` dots in the band sheet. |
| `pouncer/diag.py` | `setup_file_log(cache_dir)` (rotating `cache/pouncer.log`, 1 MB x 3, added in `__main__`), `redact_ini` (password / token / secret / api_key values → `***`), `build_zip(out, config, cache, facts)` (facts.txt, config.ini redacted, logs, cwspeed / warm-up / window files) for Help > Troubleshooting > Save diagnostics (`PouncerApp._save_diagnostics`, `_diag_facts`). App logs every tap (`tap CALL: status`), phone tap, QSY failure and which Entry Window got the call (`_enter_text`). |
| `pouncer/autostart.py` | `split_command` (quoted path + args), `folder_entries` (`FOLDER_TYPES`, name order), `plan(apps, folder, folder_delay)` → [{path, args, delay, from}], `Autostart(items, running, launch, sleep, on_status)` thread: `running()` read once before the list (so the same exe listed n times starts n copies, but not again if it already ran), then per item sleep(delay) → skip missing / .exe in that snapshot → `os.startfile(path, arguments, cwd)`; `results`. Used only by N1MMautostarter.exe since v0.7.200 (POUNCer's own autostart - `_start_autostart`, the File > Autostart menu, `[autostart]` settings - was removed; `config.legacy_autostart` only counts an old list for one log line). N1MM first: `is_n1mm` / `n1mm_first(items)`; when program 1 is N1MMLogger.net.exe, not running and `wait_n1mm`, `run()` starts only the UDP listener, `_launch_n1mm` after app1's delay, `_n1mm_wait_tick` each second asks `N1mmWait.check(now, RadioState.last_update(), app()['t'], running)` (first RadioInfo / AppInfo since the launch + 3 s settle; gives up after `n1mm_timeout`, or 45 s with no N1MM process), then `_n1mm_wait_done` → `_start_services()` (web, team, RBN, clock, CW speed, SCP, the `_tick` that reads the log) and `_run_autostart(rest)`. File > Autostart > Don't wait for N1MM = `_stop_waiting_n1mm`. Programs 1-8 (`APPS = 8`), item `wait` (`appN_wait_n1mm`): the runner waits (`n1mm_up` = RadioInfo < 30 s or AppInfo < 2 min, at most `wait_s`) before that item. |
| `pouncer/theme.py` | The window's look: `apply(root)` sets the named fonts (Segoe UI 10), ttk `clam` and the styles `Sort.TButton` / `SortOn.TButton`, `Accent.TButton`, `FKey.TButton`, `Log.TButton`, `Treeview` (rowheight 26, `SELECT`), `Treeview.Heading`, `Muted.TLabel`; colours `BG`, `TOP_BG`, `BAR_BG`, `STRIPE`, `READY_COLORS`. App layout: `_top` bar (`freq_big`, `freq_sub` via `_update_top_bar`; `ready_badge` + `team_label` badges), `check_label` packed after `_top` only when not READY or `_check_details`, `lights_frame` with `bands_frame` as its last chip, muted `_wrap_label(..., muted=True)` info lines, `stripe` tag on odd rows without a background tag, status bar `_bottom`. |
| `pouncer/richlabel.py` | `RichLabel` (read-only `tk.Text` that looks like a label): `configure(text=...)` with `**bold**` segments (tag `b`), `cget("text")` = plain text, word wrap, height = display lines (`count -update -displaylines`). App `_wrap_label` (lazy import) for the N1MM / RBN / Log / phone / status lines; `_bold_count`, `_bold_team` bold numbers / role / IP only in the window (the phone gets plain `_team_text`). |
| `pouncer/checks.py` | Pre-contest check: `build(facts)` → items {name, state ok/warn/bad/off, text} (N1MM age < 30 s, log, call, SPOTS (was RBN) ok/telnet/telnet2/telnet3/http/hamqth/team - `app._spot_source_working()` (v0.7.203: any one source with a spot line in `SOURCE_QUIET_S` 120 s is enough), cty loaded + age > `CTY_OLD_DAYS` 60, SCP + age > 30, web, clock ±5 s / ±60 s), `worst`, `segments` ((text, state) per item, head = worst), `line` (READY / CHECK / NOT READY). `ClockCheck` thread every 30 min: `ntp_offset(host)` (SNTP, ((t2−t1)+(t3−t4))/2) for `NTP_SERVERS` pool.ntp.org, time.windows.com; else HEAD `CLOCK_URL` with Date + Age + 0.5 − mid-request time (`source` "web", double slack); text "PC n s fast / slow". App `_check_facts` / `_update_check_line` (each `_update_labels`; `check_label` = a read-only Text packed after `team_label`, one tag per state (`theme.CHECK` text colour) so each item has its own colour, height = wrapped rows (`_fit_check_line`, max 4); `[ui] check_line` live), payload `checks` {state, items warn/bad} → phone `#chktag` (tap = toast). Tried marks: `TapLog._by_station` + `tried(call, band, within_s)`; app `_tried` / `_tried_fields` → call column `↻3m×2`, payload `tried`/`tries` → tile `.tried`. |
| `pouncer/cwspeed.py` | N1MM's CW speed: `pick(cands)` (the only spin box `updown`, else the only number box, value 5 – 99), `learn(before, after, direction)` (the one box that moved by 1 – 10 the right way). `SpeedReader(windows, number_boxes, window_text, is_window, report_path, describe)` thread: polls each radio's Entry Window (1 s; 0.25 s for 2.5 s after `expect(nr, ±1)`, which the app calls before PgUp / PgDn), forgets the box when the Entry Window changes / dies, `wpm` {radio: WPM}, `changes` queue (nr, old, new), report to `cache/cwspeed.txt`. win32: `number_boxes` (EnumChildWindows, EDIT with digits; `updown` = parent has one other, non-EDIT child), `window_text` (SendMessageTimeout WM_GETTEXT), `child_summary`, `make_no_activate`. App: `_drain_wpm` in `_tick` → `_show_wpm_popup` (one overrideredirect Toplevel made at start, WS_EX_NOACTIVATE / TRANSPARENT / TOOLWINDOW, shown by moving + alpha, never re-mapped; hidden after 1.5 s), `_wpm_text` in the N1MM line, compact bar, payload `wpm` {radio: WPM} + `wpm_popup`; page `#wpmval` + `toast(..., 1500)` on a change. Options `[n1mm] cw_speed`, `cw_speed_popup`. |
| `pouncer/rbnhttp.py` | RBN over HTTP backup: `to_spot` (JSON spot → `Spot`, type CQ unless given), `RBNHttpFeed(url, spotter_filter, queue)` thread: first `lookbackSeconds`, then `cursor`; `hasMore` → next page at once; errors back off 10 → 120 s. App `_ensure_http_feed` (each tick via `_ensure_rbn_clients`): `_rbn_healthy` = telnet status logged in and a line < 120 s ago; start after 60 s unhealthy, stop after 60 s healthy; off for team slaves / empty URL. |
| `pouncer/summary.py` | Contest summary. `TapLog` (cache/taps.jsonl, 14 days) gets `record(call, khz)` from `_act_on_spot`; `read_qsos(db, contest_nr, mult_types)` reads DXLOG TS/Call/Band/mults read-only; `build(qsos, taps, mult_types)` → QSOs from POUNCer (tap same call core + band, −60 s…+15 min), first-of-mult per band (WPX per contest), per band / per hour, best 60 min, on-time (gaps < 30 min). App `_summary` → `WebServer.set_summary_provider` → `/api/summary`; page `SUMMARY_HTML` at `/summary`. |
| `pouncer/teamsettings.py` | (v0.7.194) Team settings log: `report(cfg)` = every setting as text, `private()` ones (kind file, host / login / pass / token / secret / commands / folder) only "(set)" / ""; `valid()` checks a received one; `SettingsLog(cache).add(call, ip, ver, values, why)` appends to `team-settings.jsonl` (full set first, then `changed` {key: [old, new]}, nothing when equal; oldest half dropped past 1 MB). App: `_settings_report_loop` (30 s after the team starts, then every `REPORT_S` = 600 s), `_send_settings_report` (master → `_note_team_settings` itself, slave → `team.send_cfg`), a Save sets `_settings_report_at` (+5 s) and `_tick_body` sends it (`_maybe_send_settings_report`); `diag.EXTRA_FILES` includes the file. `test_teamsettings.py`. |
| `pouncer/team.py` | `Team`: UDP on 12079 - broadcast out of every adapter (a socket bound to each local IPv4, `local_ipv4s_all`, refreshed every 60 s) + unicast to known and `[team] peers` IPs; spots / rh unicast only; (`{t: hi|spot|rh, id, ...}` JSON), announce every 2 s, peers alive 6 s; `elect()` = earliest `started` among alive + healthy (master with RBN down > 60 s is unhealthy). (v0.7.166) `rank` (sent as `started`) = the start time, or after `claim()` (SLAVE badge click / *Team > Become team master*, app `_become_master`) one second before the earliest alive peer; `auto_master` (`[team] master`, `_toggle_team_master`) → `_auto_claim` in the announce loop claims once on each change from no peers to peers (start, network back). App: slaves (and anyone in its first 3 s) run no RBN clients; the master's `_drain_spots` sends each own spot to the team; slaves feed received spots through `_team_queue`; `RunHistory.on_learn` → `send_runhist`, received → `merge`; a joining slave GETs the master's `/api/runhist` (`snapshot`). `hi` carries `ver`; `version_mismatch()` lists (ip, ver) of alive peers on another version → amber Team light, orange team bar, ⚠ on the phone (`_version_note`). (v0.7.194) `cfg` message: a slave's settings (`send_cfg`, master only `on_cfg`, `teamsettings.valid`). |
| `pouncer/traffic.py` | Traffic tap for the console: `_sink` None while closed (hooks check it before formatting), `start` / `stop` / `emit` / `drain` / `squeeze`, `group_of(source)`. |
| `pouncer/console.py` | `TrafficConsole(root, notes=, info=, shown=)`: (v0.7.203) `shown(src, line)` = `app._console_shown`: `_console_spot` reads the line of any source (telnet `DX de`, HTTP JSON via `rbnhttp.to_spot`, HamQTH text, N1MM `<spot>`); True = `spotter_filter.matches` (accept without side effects; people: `people_accept`) and `spotted_filter.accept`, not a dropped beacon -> tag `shown` (yellow, bold), or `"backup"` (v0.7.206: a skimmer not `chosen` - taken while `backup_active()`) -> tag `backup` (orange); `SpotterFilter.backup_off` ([rbn] backup_off, set in `_apply_filter`) = never the backups; False lines are re-asked for `SHOWN_WAIT_S` (`_pending`, `recheck()`). (v0.7.143) hover over a switch / chip -> `_show_tip` Toplevel with `tip_text(g)` = `app._console_info(g)` (description + live settings, never a key) + `notes` + counts; Tools > Traffic console - source switches, filter, Pause / Clear / Reset counters, dot per source (`states()`), new-lines-below bar, error-safe `_tick`. (v0.7.218 / 221) `spot_key(text, src)` / `pb_note`: a `server >` line puts `PT hh:mm:ss +Ns` on the spot lines of its station (`_waiting_pb`, `_recent_pb`, `PB_LINK_S` 120 s, `PB_KHZ` 1.0); `spot_key` also recognizes HamQTH's bare line and the HTTP feed's JSON for the HTTP group (v0.7.234) - without `src` naming that group it only ever matched telnet `DX de ...`, so those sources never got a colour or a PT note at all; `_console_shown` returns `traffic.Excl('EXCL WARC')` (a str that is False) and `_note_excl` writes it when the line's 5 s look-again ends. `pouncer/unpublished.py`: `UnpublishedLog` - `seen` (feed threads) / `published` (`publish_selected`) / `note` (collector evaluation, PSK hold) / `flush` (every 10 s, `flush_unpublished`) → cache/nonPublishedSpots.log. |
| `pouncer/skimwatch.py` | `SkimmerWatch(calls, quiet_s)`: `seen(spotter)`, `quiet(feed_alive)` → listed skimmers silent while the feed works (check line "Skimmer"). |
| `pouncer/stationtest.py` | `run(...)` / `report()`: N1MM > Station test - QSY 0.1 kHz up / back per radio with N1MM's response time, test call into the empty box, read back, cleared. |
| `pouncer/tiles.py` | `TileList`: the window's spot list as canvas cards (View > Spot list as tiles). |
| `pouncer/alerts.py` | `AlertWatch` (rare CQ + new mult, warm-up), `SelfSpotWatch` (my call spotted by a person: `is_skimmer`, `base_call`, `is_self`), `beep`. |
| `pouncer/pskr.py` | (v0.7.145: `app._check_overlap` also asks for a CW spot where `digital_mode(khz)`; `_relabel_overlap` relabels SSB or CW; CW keys never go into `_overlap_since`, so `_check_alerts` doesn't hold them) `PskChecker`: minimal MQTT 3.1.1 client (CONNECT / SUBSCRIBE / UNSUBSCRIBE / PINGREQ, QoS 0) to mqtt.pskreporter.info:1883; `ask(call, khz)` watches `pskr/filter/v2/+/+/<CALL>/#` for `WATCH_S` 120 (≤ `MAX_CALLS` 8; `add_report` drops the watch at the first FT8 / FT4 report near `khz`), `digital(call, khz)` = FT8 / FT4 report within `NEAR_KHZ` 3.5 in `KEEP_S` 300. App: `rbn.digital_sure` (FT8 / FT4 window below the SSB segment → FT8) vs `digital_overlap` (7074 - 7077, 1840 - 1843 inside it → SSB; 40 / 160 m only); `_check_overlap` in the drains asks (in an SSB contest too), `_relabel_overlap` sets the mode when confirmed; `_check_alerts` holds such a spot `ALERT_HOLD_S` 30 s (`_overlap_since`); `_phone_radio`: USB in a sure window = not phone, in an overlap window = phone only in an SSB contest. |
| (v0.7.117 - 213) self-spot feed | Removed in v0.7.214 (with the MyCall button and `[ssb] self_spot_*`): spots of my call come with the Telnet #1 - #5 spots, N1MM's spot packets and the team master (`_note_self_spot`). |
| (v0.7.121 - 126) SPOTTED path | Own-call spots never become rows: `_drain_spots` → `_is_my_call` (→ `_is_my_callsign(call)`, v0.7.233: a bare-string comparator the traffic console also uses) → `_note_self_spot` (if < 15 min old); also kept off port 10000 unless `[rbn] serve_own_spots` (Settings > Spots > Sources, "Allow my own spots") - `_console_shown` returns `Excl("EXCL SELF")` for the same call while it is off, both main and team-slave queues. (Watched calls, v0.7.123, were removed in v0.7.131.) Master: `team.send_self` → slaves `{t: self}` → `_note_self_spot(from_team=True)` (the master decides whose call). `_drain_self_spots`: own call off this PC's bands (`_on_my_band` / `_my_bands`, `self_spot_band_only`) = log + status only; else `_show_alert(ms=SELF_SPOT_MS 3000)` + `_show_spotted_bar`. `_show_alert` applies the place at once (`update_idletasks` before topmost / alpha - Windows applied it at idle and the pop-up stayed off screen) and `_check_alert_place` 150 ms later re-places it; both log where it really is. `test_own_spots.py`. |
| `pouncer/flow.py` | `flow_positions`: pure flow-layout geometry (items left to right, wrapping onto rows) for `app.FlowFrame`, which holds the main window's sort / option / key / action controls. |

---

## 5. N1MM Logger+ integration

**Setup (once, in N1MM):** `Config → Config Ports… → Broadcast Data` → tick
**Radio**, destination `127.0.0.1:12060`.

### Radio info (receive, UDP 12060)

`RadioListener` binds `listen_ip:listen_port` (default `0.0.0.0:12060`), parses
`<RadioInfo>` XML with `parse_radio_info`, and stores it in `RadioState`
(thread-safe, one entry per radio number).

Useful fields: `Freq` (tens of Hz → kHz via `/100`), `Mode`, `RadioNr`,
`ActiveRadioNr`, `EntryWindowHwnd` (used to focus the window). `RadioState.snapshot()`
returns the active radio's info plus derived `band` and `age`.

### Control (send, UDP 13064)

`N1MMController.set_frequency(khz)` sends:

```xml
<radio_setfrequency>
  <app>POUNCer</app>
  <radionr>1</radionr>
  <frequency>14015.500</frequency>
  <mousebutton>left</mousebutton>
</radio_setfrequency>
```

> **Transmit safety:** POUNCer never sends a transmit command. The original
> design used `<RCmd Cmd="KeyMap …">`, but the `RCmd` payload is *text to send in
> CW/digi*, so it keyed the callsign. That path was removed; callsign entry is
> now done with simulated keystrokes (`win32.type_text`), which matches how the
> TouchPortal N1MM plugin works. `_act_on_spot` only ever calls
> `set_frequency` + optional `wipe_callsign()` + `type_text()`.
> The only path that can transmit is the optional phone F-key buttons (§9.2),
> which are deliberately a separate, confirmed action.

---

### SO2R / SO2V: radio A / B

N1MM sends one `RadioInfo` per radio (`RadioNr` = the radio the packet is
about), each with that radio's own `EntryWindowHwnd` (Entry Window A / B).
`RadioState` keeps all of them; `snapshot(nr)`, `entry_window_hwnd(nr)`,
`active_radio_nr(nr)` pick a radio (falling back to the active one if N1MM
hasn't reported it - SO1R), `radio_numbers()` lists them. QSY:
`set_frequency(khz, radio_nr=n)` sends `<radionr>n</radionr>` and mouse
button `Right` for radio 2 (docs: "Left = Radio 1, Right = Radio 2" in
SO2V/SO2R). App: `self.radio` (main window, `[n1mm] default_radio`, A/B
button) and an optional `radio` on `_act_on_spot`, `_press_key`, `_tune`,
`_qsy_band`, `_current_band`, `_radio_khz`, `_visible_spots`; the phone
sends `?radio=1|2` with `/api/spots|qsy|key|band|tune` (`Handler._call`
adds `radio=` only when given) and `_web_cache` holds one payload per
radio (`radio`, `radios` in it).

## 6. Worked-call detection (`worked.py`)

N1MM stores each log as a SQLite `.s3db` in `Documents\N1MM Logger+`. **One file
can hold many contests**, distinguished by the `DXLOG.ContestNR` column. The
currently open contest is recorded in `N1MM Logger.ini` (`[Configurer]`) as
`DXLog Name=`, `Contest NR=`, `Contest Type=`.

`read_active()` reads that ini to find the active `.s3db` and contest number.
`WorkedLog` builds a set of `(call, band, mode)` from
`SELECT Call, Band, Mode FROM DXLOG WHERE ContestNR = <open>` and answers
`is_worked(call, freq_khz, mode)`. The same query also counts QSOs per band
(`qso_count`, `band_qsos()` in band-plan order; dupes included), shown in the
web status line (current band highlighted) and the main window's RBN line.
`is_worked(call, freq_khz, mode)`:
- band: log `Band` is MHz (e.g. `14.0`) → `band_label` → `20m`;
  spot freq kHz → `band_from_khz`.
- mode: phone modes collapse to `PHONE` (`normalize_mode`).

The log is opened read-only (`file:…?mode=ro`, `PRAGMA query_only=1`; falls back
to a normal connect if read-only fails).

### Is a log open? (`log_open` / `log_state` / `log_message`)

N1MM keeps `DXLog Name=` in the ini after it exits, so the ini alone can't
say whether a log is open. `WorkedLog` therefore also takes an
`n1mm_running` probe (the app passes `win32.is_n1mm_running`, a
`CreateToolhelp32Snapshot` scan for `N1MMLogger.net.exe`, compared without
spaces; `None` = can't tell, ignored). The app first checks RadioInfo: a
packet newer than 30 s (`RADIO_ALIVE_SECONDS`) means N1MM is running. States, checked in this order (auto-detect mode only; an
explicit `[worked] db` only checks that the file exists):

| `log_state` | When | Message shown |
| --- | --- | --- |
| `n1mm_not_running` | probe returns False | N1MM Logger+ is not running - start it and open a log |
| `no_ini` | no `N1MM Logger.ini` found | … set `[n1mm] ini` in config.ini |
| `no_log` | ini has no / empty `DXLog Name=` | No log open in N1MM - open one with File > Open Log |
| `log_missing` | named `.s3db` does not exist | Log X not found - open a log in N1MM |
| `ok` | log loaded | — |

When closed, the worked set is cleared (nothing is hidden) and the ini is
re-checked every `RETRY_SECONDS` (2 s) instead of `refresh_seconds`.
`maybe_reload()` returns True on an open/closed transition so views refresh.
`request_recheck()` (the **Reconnect** button) forces an ini re-read and a
full log reload on the next `maybe_reload()`. `inspect_active()` is the
detailed ini reader; `read_active()` wraps it for the old `None`-or-dict API.

### The WAL gotcha (important)

N1MM runs the database in **WAL mode**, so a newly logged QSO lands in
`<db>-wal` while the main file's size/mtime can stay unchanged. `maybe_reload()`
therefore computes a **change signature over both the `.s3db` and its `-wal`**:

```python
parts = [contest_nr]
for p in (path, path + "-wal"):
    st = os.stat(p); parts += [st.st_mtime_ns, st.st_size]
```

The signature is checked on **every tick** (~0.5 s), so a logged QSO disappears
from the list almost immediately. The heavier `N1MM Logger.ini` re-read (to catch
a contest/log switch) is throttled to `[worked] refresh_seconds`.

---

## 7. RBN integration (`rbn.py`)

- `TelnetFilter` strips IAC sequences and refuses (`DONT`/`WONT`) every option
  the server offers, so the feed works with raw sockets (stdlib `telnetlib` was
  removed in 3.13).
- `parse_spot` parses AR-Cluster lines, e.g.:

  ```
  DX de S53WW-#:  14014.0  K1ABC  CW  13 dB  25 WPM  CQ  1135Z
  ```

  → `Spot(dxcall, freq_khz, mode, snr, wpm, spot_type, spotter, time_utc, received)`.
- `RBNClient` connects, logs in with the callsign (on the `call` prompt or after
  a 3 s deadline), and keeps only spots whose spotter name starts with the
  configured prefix. Reconnects with exponential backoff (2→60 s).
- (v0.7.241) Hung connections: `enable_keepalive(sock)` on every socket
  (`SO_KEEPALIVE`; Windows `SIO_KEEPALIVE_VALS` 60 s idle / 10 s interval,
  else `TCP_KEEPIDLE` / `TCP_KEEPINTVL` / `TCP_KEEPCNT`; never fails the
  connection). `RBNClient.rx_silent_s` (app `rx_silent_s(app)` =
  `[rbn] telnet_silent_minutes` × 60, 0 = off; set on every RBN / Telnet
  client, `_apply_rx_silent` on a save): `_last_rx` = the last bytes received,
  checked on each 1 s read timeout -> `ConnectionError("nothing received for
  ... - the connection hung, reconnecting")` -> the normal backoff loop.
  `run()` closes the failed socket at once (`_close_sock`). Tests:
  `tests/test_telnet_silent.py` (a local server that goes silent).
- (v0.7.239 - 241) Quality trust: `spot_processing.parse_spot` reads `Q:n`
  (`quality`, `quality_split` for `*`) only for role `cluster`, GoCluster's
  confidence letter for role `gocluster` (also short lines with a grid before
  it). `SpotProcessor._trusted` (Q >= `trust_quality` or `V`) satisfies
  receiver confirmation in `_cw_hold`. Moves (v0.7.248): in `_select_output` a spot more than
  `move_tolerance_hz` from the episode's `Repeat.frequency` (and not older
  than it) drops the episode and is selected like a first discovery
  (reason `frequency-move`, a new `Repeat`); `_movement` /
  `_trusted_frequency` and the `max_changes` budget are gone. App:
  `_collector_policy()` puts `[cluster] trust_q` into the policy, a save
  updates the live engine; Spots menu `_trust_q_var` / `_set_trust_q`.
  App-level `spot_trusted(app, spot)` / `feed_role` (the Telnet's
  `collector_role` by `feed_id`) / `trust_word` also apply to FT windows.
  `_check_overlap` and `_relabel_overlap` check for a positive digital match
  first, then consult `cw_overlap_evidence`. Three recent independent CW
  receivers or a trusted report can release a pending spot even if later
  inputs were suppressed as repeats. The deadline follows the first report.
  See `tests/test_trust_quality.py`, `tests/test_telnet_silent.py` and
  `tests/test_pskr.py`.
- (v0.7.244) SPOTS light: `lights.rbn_light` - "paused" (RBN paused on SSB)
  counts only with RBN ticked as a source (`_light_states`), and a working
  Telnet keeps it green (`SPOTS via Telnet #n`); yellow `SPOTS on hold (SSB)`
  only when nothing else delivers. Tests: `tests/test_lights.py`.
- (v0.7.245) Out of order: `SpotProcessor.process` drops an older-stamped
  spot (`out-of-order`) only when it is the same receiver or more than
  `corroboration_tolerance_hz` from the newest; another receiver's older
  stamp on the same frequency is judged normally but never replaces
  `latest`. Drops before evaluation set `last_evaluation` via `_dropped`
  (`too-old`, `time-in-future`, `undated-frequency-conflict`,
  `out-of-order`) so `nonPublishedSpots.log` names them. Tests:
  `tests/test_out_of_order_selfspot.py`.
- (v0.7.245) People's spots: `Collector.person(cfg, spot)` = spotter without
  `-#`, a Telnet feed, role `cluster` / `gocluster`, not history,
  `[cluster] people_all` (default on). `Collector.process` lets the engine
  learn from it (`admit=False`) and returns it unselected
  (`collector_selected=False`, so `_merged_dup` and the server's `DUP_S`
  merge the mirrors); `wanted` skips the FT8 / FT4 mode gate for it. App:
  `person_direct(app, spot)` skips `_check_overlap` (no PSK Reporter hold)
  and the digital gate in `_serve`; `_console_shown` returns shown for it
  after the Spotters / Spotted / beacon / band checks. Tests:
  `tests/test_people_all.py`.
- (v0.7.245) Spots > Exclude: `bands.band_hidden(cfg, khz)` -> `WARC`
  (30 / 17 / 12 m, `[rbn] hide_warc`) / `60M` (`[rbn] hide_60m`, unset =
  `hide_warc`) / ''. Used by `Collector.wanted`, `_serve`, the list filter
  and `_console_shown` (`EXCL WARC` / `EXCL 60M`; console
  `HIDE_WITH_GROUP` puts both under WARC). Menu `_excl_vars` /
  `_set_exclude`; a save marks the list dirty and calls `readmit_spots`.
  Tests: `tests/test_exclude_bands.py`.
- (v0.7.246) Traffic console: `TrafficConsole.add` asks `_is_shown` before
  inserting; `_hidden_by_group` skips an EXCL line whose group is unticked
  (it used to show for `SHOWN_WAIT_S` first), and `_switched` ->
  `_drop_excluded_lines` removes the lines already shown with that group's
  EXCL reason. Tests: `tests/test_console_shown.py`
  (`ConsoleGroupUntickTests`).
- (v0.7.247 / 248) Frequency moves: see Moves above - v0.7.247 let a trusted
  Q / V confirm a move, v0.7.248 made any spot over 500 Hz away a move.
  Tests: `tests/test_collector_corroboration.py`,
  `tests/test_trust_quality.py`.
- `ports_for_modes(modes, cw_port, ft8_port)`: CW/RTTY → 7000, FT8/FT4 → 7001.
  The app runs one `RBNClient` per needed port.

---

## 8. User interface

**Main window** (`PouncerApp`): header (N1MM freq/band + RBN status line with
worked status, per-band QSO counts or the "no log" message, then a **Sort: Time /
Freq / SNR** button bar), a controls row with the *"Clicking a spot enters its callsign in the N1MM Entry
Window"* (now in the N1MM menu),
*"Hide worked"* checkboxes, **Clear spots**, **Reconnect log** and **Open in
browser**, the `[ui] fkeys` TX/log buttons in one row of their own (grid,
equal columns), then the spot `ttk.Treeview`.
The sort buttons and the column headings share one sort state (`_set_sort`);
picking Time or SNR starts descending (newest / strongest first).

- Clickable column headings: `time, freq, snr, wpm, call, mode, type, spotter`
  (▲/▼ shows sort direction; `snr` defaults to strongest-first).
- Rows with SNR ≥ 20 get the `strong` tag (green).
- Click a row to act: `<ButtonRelease-1>` or `<Double-1>` per `[ui] trigger`.

**Touch view** = the phone page in the default browser: **Open in browser**
(`_open_browser`, `webbrowser.open` of `http://127.0.0.1:<port>/` - or
`[web] host` if bound to one address); opened at startup if `[ui]
touch_view`. (The separate Tk touch window was removed in v0.7.6.)

**Phone view** (`web.py`): a local HTTP server (`ThreadingHTTPServer`) that
serves the same needed spots as tap tiles. Page layout, top to bottom:

1. **Header row** - tappable (▾): opens the **band picker** (160/80/40/20/15/10 m
   buttons, current band green) - then the radio frequency in kHz (payload `freq`; the band if
   unknown) + modes on the left (`POUNCer` prefix hidden under 480 px), **Sort: Time / Freq / SNR** and **↻ Log** (reconnect) on the right.
   Sorting is client-side, kept in `localStorage`; Time = newest first, Freq =
   ascending, SNR = strongest first. The **DX** toggle (`pouncer.dxfirst`)
   moves DX spots ahead of EU ones, keeping the chosen order inside each group.
2. **Status line** (11 px, one line, ellipsis): needed-spot count · QSOs per
   band in the open contest (current band yellow) · total · log name (`.s3db`
   dropped; the `#contest` number hidden on phones).
3. **No-log banner** (orange, only when no log is open) with **Reconnect**.
4. **Spot tiles** (left) - the last tapped tile keeps a yellow border (`sel`,
   client-side `selKey` = call + freq) until another is tapped or it leaves
   the list; the tile within 0.5 kHz of the radio (`freq`) gets a
   light-blue outline ("tuned to"; also a light-blue table row
   via `_on_freq_spot`, `ON_FREQ_KHZ`). under 620 px wide: one column of half-height (46 px)
   tiles, callsign left / details right on two lines (`freq mode`, `SNR
   time`), ~12 fit on an iPhone 16. Wider: two columns of tall (84 px) tiles,
   callsign over details. Details are 13 px.
5. **Key column** (right) - `[ui] fkeys` buttons top-down (F2 first), green;
   red while pressed and for 0.8 s after a tap. Each key is two spot rows tall
   (`calc(2 * var(--row) + var(--gap))`, CSS vars shared with the grid), sticky
   under the header (`--hdr` set from JS), and shrinks only when the window is
   too short for all keys.
6. **Footer** (fixed, bottom) - thirds: **WPM − / WPM +** left (`/api/key`
   PgDn / PgUp → N1MM CW speed), **−/+ `tune_step_hz` Hz** middle
   (`/api/tune`), **NEXT ▶** right (client-side: `shown` = the tiles in
   display order; the one after `selKey`, else the first → `qsy()` like a
   tap). The NAR / WIDE buttons were removed in v0.7.9 (`/api/filter` and
   `_set_filter` are still there, unused by the page). `--ftr` (its height, set from JS) keeps the list
   and the key column clear of it.

| Route | Returns |
| --- | --- |
| `GET /` | Mobile HTML page (polls `/api/spots` every 1 s; layout above). |
| `GET /api/spots` | JSON `{band, freq, home_cont, tune_step, filter, modes, worked, qsos:{total, bands:[{band,count}]}, log:{open,state,message,name}, fkeys:[{key,label}], spots:[{call,freq,mode,snr,wpm,time,cont,country,dx,mult}]}`. `mult` = new multipliers on that band (0/1/2) from `WorkedLog.new_mults` (contest's `Contest.MultiplierNName` → `ZN` / `CountryPrefix` per band, `WPXPrefix` per contest). `dx` = continent known and ≠ `home_cont` (from `[rbn] callsign`). When `log.open` is false (and state ≠ `unknown`) the page shows an orange banner with `log.message` and a **Reconnect** button. |
| `GET /api/qsy?call=&freq=&mode=` | Enqueues a QSY action; returns `{"ok": …}`. |
| `GET /api/cw?op=…` | Phone CW keyboard (`set_cw_handler`, only with `[web] cw_keyboard`): `open` / `text` (`clean_cw_text`) / `back` (`n`) / `done` / `stop` → `_web_queue` `("cw", …)` → `_cw`: `_cw_open` (front Entry Window, `win32.send_ctrl_k`, waits ≤ 0.5 s for a new foreground window of N1MM's process = the CW window, else `_cw_fail` and nothing typed), `_cw_ready` (brings the CW window back), `type_text`, `send_backspace`, `_cw_close` (Enter / Esc). `_cw_pump` drains the queue every 80 ms while open. Payload `cw_keyboard`, `cw_open`, `cw_error` + `cw_error_n` (page toasts a new error). Page: `armHold` on ENTER (1.3 s, `.holding` fill; focus on pointerup so the phone keyboard opens), `#cwkb` sheet, `input` diff → `back` + `text` in a promise chain (in order). |
| `GET /api/key?key=F4` | Enqueues a keystroke (`F1`-`F12`, `Enter`, or `PgUp`/`PgDn` = CW speed, else 400); returns `{"ok": …}`. |
| `GET /api/hide?call=&freq=` / `/api/unhide` | Long-press remove: enqueues `("hide", call, freq, bool)` → `_set_removed()`; `(call, band)` in `_removed` is filtered out of `_visible_spots` until restart. |
| `GET /api/tune?hz=25` | Footer −/+: enqueues `("tune", hz)` → `_tune()` → `set_frequency(next_tune_khz(...))` (steps from the last own target if recent / still matching, else from RadioInfo). |
| `GET /api/filter?w=narrow\|wide[&fix=1]` | (No button since v0.7.9.) Was the footer NAR/WIDE: enqueues `("filter", w, fix)` → `_set_filter()`. With `[ui] filter_narrow_cat` / `filter_wide_cat` set (shipped: Flex `ZZFI05;` / `ZZFI02;`), it sends `N1MMController.send_radio_command(cat_macro(cat, nr), nr, EntryWindowHwnd)` = `<RadioCmd><RadioNr>…</RadioNr><FocusEntry>hwnd</FocusEntry><RadioCommand>{CATnASC cmd}</RadioCommand></RadioCmd>` to UDP 13064 (undocumented N1MM packet; absolute setting, sent on every tap). Otherwise (both empty): N1MM only has a toggle (Alt+', `win32.send_filter_toggle`, VK_OEM_7 so any keyboard layout works), so the app remembers `_filter_width` (starts at `[ui] filter_start`, default `narrow`; empty = unknown) and sends the toggle only when it changes; `fix=1` (1 s hold) toggles the radio but keeps the remembered width, to resync after the Bandmap button was used. Never transmits. |
| `GET /api/band?band=40m` | Band picker: enqueues `("band", band)` → `_qsy_band()` - QSY to the last frequency used on that band (remembered each tick from RadioInfo) or `DEFAULT_BAND_KHZ`. Only `CONTEST_BANDS` (160/80/40/20/15/10 m), else 400. Never transmits. |
| tile line 2 | `first` (UTC first heard on that frequency, `OnFreqTracker.first_heard`, else the spot time) + SNR as `22dB` + `cq<min>`; line 1 = bold freq (`.fq`), mode only if not CW, `R<run>%`, `<hours>h`, `*`; a tile wider than the screen gets `.tight` (smaller text). Green tile = SNR ≥ 20. |
| `GET /help` | Help page (`HELP_HTML`, version filled in): every button, colour and mark. Linked from the `?` after the status line and from the band menu. |
| `GET /api/clear[?undo=1]` | Header CLR: enqueues `("clear", undo)` → `_clear_spots()` (keeps `_cleared` for Undo) / `_unclear_spots()`. |
| `GET /api/reconnect` | Enqueues `("reconnect",)` → `_reconnect_log()` (re-read which log N1MM has open). |

The page sorts client-side (instant, works while polling). The server feed is
capped at `WEB_MAX_SPOTS` (60) strongest-SNR spots.

**TX / log buttons:** `[ui] fkeys` (default `F1:CQ F2:RPRT F3:TU F4:CALL F5:HisCALL F7:? F11:.. Enter SpotIt:SPOTit`) renders the
same key bar in the main window and the phone page. Tapping one
fetches `/api/key`, the request is pushed onto `_web_queue` as `("key", key)` and
drained on the Tk tick like a QSY: `_press_key` focuses the Entry Window and
calls `win32.send_fkey(n)` (`SendInput` of `VK_F1+n-1`) for F-keys, or
`win32.send_enter()` (VK_RETURN) for `Enter`. N1MM then sends its configured
function-key message (F4 is normally `{MYCALL}`) or logs the QSO (Enter).
**F-keys transmit.** N1MM's documented hook for this is `EntryWindowHwnd`, which
exists precisely "to allow external software to send commands to a specific
EntryWindow (i.e. using AHK to send F1 to EW2 etc.)". Keys are sent even if
focusing fails (best-effort focus; the status line flags it).

Binds `[web] host` (default `0.0.0.0`) so it is reachable over the LAN and over
VPN/ZeroTier. The main window has a **Phone view** line, e.g.
`Phone view: http://10.66.66.5:8080 (ZeroTier)  listening on 0.0.0.0:8080`.
`web.pick_web_address()` picks the address: a ZeroTier adapter's IPv4 first
(adapters from `ipconfig`, parsed by `parse_ipconfig`; run with
`CREATE_NO_WINDOW`), else the LAN address of the default route, else
`localhost`; a specific `[web] host` is shown as-is. Re-checked every 60 s, so
ZeroTier coming up later is picked up. If the port can't be bound the line
says so. It is
LAN/VPN-only and unauthenticated.

---

## 9. Configuration reference (`config.ini`)

### `[rbn]`
| Key | Default | Meaning |
| --- | --- | --- |
| `host` | `telnet.reversebeacon.net` | RBN telnet host. |
| `port` | `7000` | CW/RTTY port. |
| `callsign` | *(empty)* | Login callsign sent to RBN (also gives the home continent for EU/DX). Commented out by default: then `worked.n1mm_station_call()` reads it from `N1MM Logger.ini` - `[Packet] Logon Callsign`, else `[EntryWindow] Operator` (`DEFAULT` ignored). None found: RBN login is skipped with a status message. |
| `spotter` | `S53WW` | Keep only spots whose spotter starts with one of these calls, or is in a listed CQ zone (`ZONE14`). |
| `follow_modes` | `CW` | Comma list of `CW, RTTY, FT8, FT4` (default CW only). |
| `ft8_port` | `7001` | FT8/FT4 port. |
| `cty` | *(blank)* | Country file for EU/DX; blank = N1MM's `SupportFiles\wl_cty.dat`. |
| `hide_beacons` | `true` | Drop beacon spots (`rbn.is_beacon`: type BEACON / NCDXF, `.../B`, or mode `BCN`). |
| `telnet_silent_minutes` | `5` | RBN / Telnet connection with nothing received this long = hung: dropped and reconnected (`RBNClient.rx_silent_s`); 0 = off (v0.7.241). |

### `[n1mm]`

| Key | Default | Meaning |
| --- | --- | --- |
| `listen_ip` / `listen_port` | `0.0.0.0` / `12060` | RadioInfo UDP receive. Settings `n1mm.listen_port` (choice 12060 - 12069, live): `_save_setting` -> `_restart_listener` (stop + join the old `RadioListener`, `_start_listener`, wait for `bound`; `bind_error` -> status via `status_queue`, safe from the web thread) (v0.7.243). |
| `control_ip` / `control_port` | `127.0.0.1` / `13064` | Control UDP send. |
| `radionr` | `1` | Radio to QSY. |
| `set_callsign` | `true` | Also type the callsign into the Entry Window. |
| `wipe_before_call` | `true` | Send Alt+W (wipe) before typing. |
| `focus_n1mm` | `true` | Bring the Entry Window to the foreground first. |
| `ini` | *(blank)* | Path to `N1MM Logger.ini`; blank = auto-detect. |

### `[worked]`

| Key | Default | Meaning |
| --- | --- | --- |
| `db` | *(blank)* | Explicit `.s3db`; blank = the log N1MM has open. |
| `hide` | `true` | Hide calls worked on the same band + mode. |
| `refresh_seconds` | `10` | How often to re-read the ini (contest/log switch). QSO changes are noticed every tick. |

### `[ui]`

| Key | Default | Meaning |
| --- | --- | --- |
| `sort` | `snr` | Initial sort column. |
| `max_age_minutes` | `10` | Drop spots older than this. |
| `trigger` | `single` | `single` or `double` click to act. |
| `touch_view` | `false` | Open the phone page in the default browser at startup. |
| `fkeys` | `F1:CQ F2:RPRT F3:TU F4:CALL F5:HisCALL F7:? F11:.. Enter SpotIt:SPOTit` | TX/log buttons (main/phone): `KEY[:label]` list, keys `F1`-`F12` (transmit) or `Enter` (logs); empty = no buttons. |

### `[web]`

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | Serve the phone/browser view. |
| `host` | `0.0.0.0` | Bind address (all interfaces, incl. ZeroTier). |
| `port` | `8080` | HTTP port. |

---

## 9.1 `_act_on_spot` (the action, shared by all views)

1. If `focus_n1mm` and we know `EntryWindowHwnd`: `force_foreground(hwnd)` then
   sleep 0.15 s.
2. `N1MMController.set_frequency(spot.freq_khz)` (QSY).
3. If `set_callsign` and the window is focused (or focusing is off):
   `wipe_callsign()` (Alt+W) then `type_text(spot.dxcall)`.
4. Update the status line. Never transmits.

## 9.2 `_press_key` (the TX / log buttons)

Reached from a main-window button or the phone page (via
`/api/key` -> `_web_queue` -> tick). Used by all three views.

1. If `focus_n1mm` and we know `EntryWindowHwnd`: `force_foreground(hwnd)` then
   sleep 0.15 s (best-effort; the key is still sent if focusing fails, and the
   status line notes it).
2. Dispatch: `F1`-`F12` -> `win32.send_fkey(n)` (N1MM runs that function-key
   message, e.g. F4 = `{MYCALL}` - **this transmits**); `Enter` ->
   `win32.send_enter()` (N1MM logs the QSO - no transmission).
3. Update the status line.

Same thread-safety rules as 9.1: reached only from the Tk thread (button command
or the tick draining a web request).

---

Keyboard: with `[ui] forward_fkeys` (default true) the root `bind_all`s
`<F1>`-`<F12>` (and `<Return>` / `<KP_Enter>` when `Enter` is in `fkeys`)
to `_forward_key(key)` → `_press_key(key)`, returning `"break"`.

## 10. Build & run

A source checkout runs with Python alone. Release builds require stable Rust,
Cargo and a platform linker (MSVC Build Tools on Windows). See the
[native build and replay guide](docs/RUST.md) for backend selection, timing
and parity checks.

```
run.bat                 # python -m pouncer --config config.ini
build.bat               # PyInstaller -> dist\POUNCer.exe (+ copies config.ini)
```

Both `build.bat` and the GitHub Actions workflow build from **`POUNCer.spec`**
(onefile, windowed, `upx=False`); never pass options on the PyInstaller command
line, that would regenerate the spec. Because PyInstaller executes the entry
script as a bare `__main__`, the launcher `pouncer_main.py` imports
`pouncer.__main__` so the package-relative imports still resolve when frozen.

**Antivirus false positive.** A onefile exe built with PyInstaller's
*prebuilt* bootloader gets flagged by Windows Defender as
`Trojan:Win32/Wacatac.B!ml` (machine-learning false positive) and can't be
copied to another PC. Fix, same as Callbooker 1.11 (`s55oo/N1MM_callbook`):

- **Release exe = the GitHub Actions build** (`.github/workflows/build-exe.yml`,
  run from the Actions tab or by pushing a `v*` tag): clean `windows-latest`
  runner, runs the tests, compiles the bootloader from source
  (`pip install --no-binary pyinstaller --no-deps pyinstaller==6.22.2`, MSVC on
  the runner), builds the spec, prints the SHA-256 and a Defender scan, and
  uploads `POUNCer.exe` + `config.ini` as the `POUNCer` artifact. On a `v*`
  tag it also creates the **GitHub Release** with both files and the SHA-256.
- **Release ritual:** bump `__version__` (`pouncer/__init__.py`) and
  `pyproject.toml`, add a CHANGELOG section, commit and push, then either
  push a tag (`git tag v0.2.0 && git push origin v0.2.0`) or - Actions tab →
  *Build POUNCer.exe* → *Run workflow* with **release** = `v0.2.0` (the
  workflow creates the tag). It builds, tests and publishes
  https://github.com/s55oo/POUNCer/releases/tag/v0.2.0.
  A build without a release: Actions tab → *Build POUNCer.exe* → *Run
  workflow* (download from the run's Artifacts).
- **Repo:** https://github.com/s55oo/POUNCer (AGPL-3.0). Only source goes in
  - `build/`, `dist/`, `__pycache__/` are git-ignored; `config.ini` holds no
  secrets (RBN login is the callsign only).
- `upx=False` in the spec (packing is another common trigger).
- A local `build.bat` exe is for quick tests only, unless PyInstaller was
  installed with `--no-binary pyinstaller` (needs Visual Studio Build Tools).
- Still unsigned; SignPath Foundation (free for OSS) is the next step if it is
  ever flagged again.

Install (optional): `pip install .` exposes a `pouncer` console script
(`pyproject.toml`, no runtime dependencies).

---

## 11. Testing

```
python -m unittest discover -s tests -v
```

| Test file | Covers |
| --- | --- |
| `test_bands.py` | Band lookup / conversions. |
| `test_n1mm.py` | `RadioInfo` parsing, `RadioState`, control XML. |
| `test_rbn.py` | `parse_spot`, `TelnetFilter`, `ports_for_modes`. |
| `test_worked.py` | Active-log resolution, band/mode normalisation, contest filter, reload (incl. WAL-only writes), log-open states (no ini / no log / missing file / N1MM not running), reconnect. |
| `test_config.py` | `parse_modes`, `parse_fkeys`, defaults, file parsing. |
| `test_web.py` | HTTP endpoints (spots/qsy/key/reconnect), handler marshalling, error containment. |
| `test_cty.py` | CTY parsing (N1MM `#` comments), longest prefix, exact calls, `{CONT}` overrides, portable calls. |
| `test_win32.py` | N1MM process-name matching (process list faked). |
| `test_runhist.py` | Shard name, contest mapping, log choice, run share (incl. two stations interleaved), background lookup + disk cache (fake downloads), warm-up download once + offline harmless, separate SSB list (same call, different run % on CW and SSB), SSB list missing keeps CW, band-only frequencies not a run. |
| `test_warmlist.py` | `server/warmlist.py` sets (SSB = phone folders, mode PH, `warm-ssb.sqlite`), measuring SSB logs, band-only log left out. |
| `test_runlist_server.py` | Run list server: `CALLSIGN:` header, HTTP endpoints, newest year per call. |
| (v0.7.167) phone control | `web.CONTROL_PATHS` (/api/qsy, key, cw, tune) refused 403 by `_Handler._control_ok()` = `_local_client()` or `server.phone_control` (`WebServer.set_phone_control`, `[web] phone_control`, live via `_save_setting`); `/api/spots` replies carry `control_ok` / `control_all`. (v0.7.168) mode 'phone' / 'all' / 'off' (`config.phone_control_mode`); team master sends it in `hi` (`pc`, `get_pc`), slaves `master_phone_control()`; app `_phone_control` / `_apply_phone_control` (each tick, on change). Page: `control` (localStorage `pouncer.control`, default off), `#ctlbtn` in the band sheet, `canControl()` guards `qsy` / `sendKey` / tune / CW speed / the ENTER hold; `body.locked` dims the keys. |
| (v0.7.169) worked reload | `WorkedLog._db_signature`: fstat through open handles of `.s3db` + `-wal` (Windows `os.stat` by name is stale for files N1MM holds open) + the first 48 bytes of `-shm` (WAL index header: change counter, mxFrame - not the read marks); `FORCE_RELOAD_S` = 30 s backstop; an N1MM contact packet bumps `RadioState.app()['contacts']` → `maybe_reload` drops the signature. Same-result loads log at DEBUG. (v0.7.170) `_connect` opens a copy (`_copy_log`: `.s3db` + `-wal` into `%TEMP%\\POUNCer-log-<pid>`, no `-shm`, so SQLite recovers the WAL itself) - a live `mode=ro` connection on Windows kept the snapshot of POUNCer's start; falls back to the live file. (v0.7.171) each copy a new name (`<n>-<log>`, old ones removed); contact packets → `RadioState.contact_events()` → `WorkedLog._take_contacts` → `_extra` (worked now) / `_gone` (deleted: call + band), merged in `is_worked`, trimmed on each log load. |
| (v0.7.172) tick safety | `_tick` catches any error of `_tick_body`, logs it (every 30 s at most) and schedules the next tick itself if the body didn't (`_tick_scheduled`); `root.report_callback_exception` logs Tk callback errors - one exception used to end the refresh loop and freeze the window. `test_tick_survives.py`. |
| (v0.7.173) selection across redraws | `_rebuild` keeps the selected spot by key; it selects in the table only when the table is the view (`kind == "tree"`) - with rows / tiles the table is empty and `selection_set` raised before `rows.set_items`, so the canvas showed the old list while clicks used `_row_spots` (one line off). `test_rows_click_after_select.py`. |
| (v0.7.174) FT8 / FT4 out of port 10000 | `PouncerApp._serve(spot)` is the one way to `ClusterServer.publish`: FT8 / FT4 not in `follow_modes` = not served; a key in `_overlap_keys` (CW / SSB in an FT8 window, PSK Reporter asked) waits in `_serve_held` until `_relabel_overlap` calls `_serve_verdict(key, mode)` (digital = dropped, none = published). Feeds' mode filters (`rbn._consume`, `rbnhttp`, `hamqth`) and each step write `traffic.digi_out` lines - the console's FT8 group. `test_ft8_exclusions.py`. |
| (v0.7.176) red error line | `_note_error(where, exc)` (from `_tick`'s except, `report_callback_exception`, a worked read failure) → `_err` {where, what, n, first, last} → `_show_error` packs `err_label` above the status line; click = `_open_error_log` (opens pouncer.log, clears). |
| (v0.7.176) worked log in a thread | `WorkedLog._load` = `_apply(_read(...))`; `_read` copies + queries and touches nothing the UI reads (also the call history: `_read_callhist` returns it). With `background` (set by the app) `maybe_reload` starts one `worked-log` thread and returns; a later call's `_take_job` applies the result on the Tk thread (discarded if the log changed meanwhile). `_invalidate()` bumps `_gen`: a read asked for while one runs leaves `_signature = None` after taking it = read again. `maybe_reload(wait=True)` for Reconnect. `test_worked_background.py`. |
| (v0.7.177) beacons at intake | `rbn.NCDXF_BEACONS` / `NCDXF_KHZ` / `ncdxf_beacon(call, khz)` (±`NCDXF_TOL_KHZ` 0.5) and `beacon_why(spot)` (NCDXF on its frequency, type BEACON / NCDXF, `/B`, mode `BCN` - a skimmer's own beacon detection, v0.7.232: `_MODE_RE` admits it so `parse_spot` keeps it as the mode instead of falling through to `parse_cluster_spot`'s guessed one); `is_beacon` = `bool(beacon_why)`. `PouncerApp._beacon_out` (cfg.hide_beacons) drops them first in `_drain_spots` (both queues) - never stored, never `_serve`d - with `traffic.kept_out("BEACON", ...)`. `test_beacons.py`, `test_rbn.py BeaconTests`. |
| (v0.7.182) canvas lists without leaks | `RowList` / `TileList` never `delete("all")` per refresh (Tk keeps ~80 bytes of every deleted canvas item for good: 10 GB in a contest night). `draw` fills a pool of slots (`_slot`, `_fill`, `_hide_slot`) for the rows `_visible()` (on screen ± `MARGIN`); `yscrollcommand` = `_scrolled` redraws when the view leaves the drawn range. New slots only when the columns / width change. `_merged_dup` sweeps at most every 10 s; `band_from_khz`, `wpx_prefix`, `rbn._beacon_why` are `lru_cache`d. |
| (v0.7.184) contest session profiles (PR #2) | `contest_rules.py`: `Profile` (UTC schedule, periods, bands, multiplier = unique call / suffix character), `profile_for(contest, override)` (exact N1MM identifiers only; `[worked] profile` auto / off / ttc / mini40 / mini80 / mwc), `SessionLog` (contacts with UTC time + GUID, reconciled with the database). `WorkedLog` with a profile: `_ensure_profile`, `_refresh_profile` (worked keys = current period), `session_summary`, `_profile_mult_detail`; without one every path returns early - ordinary behaviour. `test_contest_rules.py`, `browser_contest_profiles.cjs`. |
| (v0.7.184) duration-aware ⚡ (PR #3) | `urgency.py`: `classify(info, contest, duration_minutes)` - run share < 30 %, or hours < 25 % of the contest (`DURATIONS`, or `[ui] urgency_contest_minutes`), capped at 6 h, only with matching-contest history (`history_contests` from `runhist`). `_run_fields` returns its result (`rare`, reasons); window, phone, alerts and sorting share it. Also copied into the run-list server image. `test_urgency.py`, `browser_urgency.cjs`. |
| (v0.7.186) ZO mode (PR #4) | `[ui] zo_mode` (off by default, live; v0.7.192: View > ZO mode / Ctrl+Z = `app._toggle_zo`, `zo_var` follows Settings in `_tick_body`). `zo.py`: `layout(items, w, ch, gap, head)` puts cards in three columns Urgent / Medium / Normal (+ Unknown below) from `urgency.classify`, `neighbor()` for arrow keys. `TileList` in ZO mode: `_zo_visible` (pooled slots for on-screen cards), `_fill_zo` lays a card out top to bottom with measured fonts (call wraps, marks flow / `_fit` shortens with …, detail lines below). Browser: the same three columns. `test_zo.py`, `test_zo_tk.py`, `browser_zo.cjs`. |
| (v0.7.187) weekly downloads from S53M | `weekly.py`: `last_friday(now)` (most recent Friday 00:00 UTC), `due(last, now)`, `read_stamp` / `write_stamp`. `ScpList`: default `https://azure.s53m.com/cors/MASTER.DTA`, cache `MASTER.DTA`, `parse_dta` (little-endian offsets, first = start of the calls; zero-terminated calls, duplicates folded), `due()` = no copy or a Friday since `scp-check.txt`; N1MM's MASTER.SCP only as a last resort; `update_n1mm` writes text. `CtyUpdater`: default `.../cty.dat`, cache name = the URL's file name (`cache_name`), `due()` = Friday rule; copies into N1MM only a wl_cty.dat. App: `cache/cty.dat` > old `cache/wl_cty.dat` > N1MM's. `test_scp.py`, `test_ctyupdate.py`. |
| `test_team.py` | Election, discovery, master-only spot relay, sharing, joiner sync over HTTP, failover, `claim()` (become master) and `auto_master` (restarted master takes it back) - two `Team`s on localhost ports; `version_mismatch`. |
| `test_flow.py` | Flow-layout geometry (wrapping, wide items, group gaps). |
| `test_tk_layout.py` | Real Tk window (Windows build only, skipped without Tk): controls wrap instead of clipping, text labels wrap to the width. |

The RBN and email/network paths are tested with fakes; the GUI itself is not
unit-tested (verified manually / by smoke runs).

---

## 12. Design notes & gotchas

- **Transmitting is opt-in.** Spot clicks never transmit. The only paths that
  can key the radio are the explicit `[ui] fkeys` F-key buttons
  (`_press_key` -> `send_fkey`); the `Enter` button only logs. There is no
  `RCmd` send method in the code anymore.
- **WAL:** worked-log freshness depends on watching `<db>-wal`, not just the db.
- **Frozen imports:** keep `pouncer_main.py` as the PyInstaller entry point.
- **Single source of truth:** every view (table/web) derives from
  `_visible_spots()`.
- **Stdlib only:** no `watchdog`, no web framework, no `telnetlib`.

## Phone page: tap result, reset, reload

- `_act_on_spot` → module `_note_tap(app, spot, nr, ok, short)` → `app._last_tap` {n, call, freq, radio, ok, text}; `/api/spots` carries it as `tap`. The page's `qsy()` sets `pendingTap {call, since n}`; `tapResult(data)` toasts ✓ / ⚠ when `tap.n` grows for that call, or "no answer" after 8 s.
- `/api/spots` carries `version`; the page compares with `PAGE_VERSION` (filled in when served) and reloads once per version (`sessionStorage pouncer-reload`).
- Help page **Reset this page** removes every `pouncer.*` localStorage key. Since v0.7.66 the page also drops a remembered radio B when the server reports one radio.

## Mults waiting per band

`PouncerApp._mults_waiting()` (cached 3 s): every (call, band) in `self.spots` in the shown modes, not removed / own call / beacon, `_mults(s)` > 0 → {band: {mults, mm}}. `_band_info()` = `_band_open()` + that; used by `_update_band_lights` (chip text `· n mults`) and the phone payload `bandopen` (band menu `.bmult` badge).

## CQ zones page

`pouncer/zones.py` `ZoneMap(entity, home, own)`: fed by `PouncerApp._on_raw_spot` (the `on_raw` hook of RBN telnet / HTTP / SSB cluster, also feeding `bandact`). A spot of our call (base call, `/P` ignored) → `hears_me` (band, skimmer's CQ zone); a spot by a skimmer on our continent → `i_hear` (band, spotted station's CQ zone). Events kept 1 h (max 50 000); `table(window_s)` → {band: {zone: {snr (best), n, calls, who[:8], age (min)}}}. `PouncerApp._zones(minutes=15)` adds own / my_zone / home / team; `/api/zones?min=` and the `/zones` page (`ZONES_HTML`, refresh 15 s, 15 / 30 / 60 min, `pouncer.zonemin`).

## Band opening timeline

`pouncer/timeline.py` `Timeline(path)`: `BandActivity.on_count(band, t, call, dx)` (every spot it counts: skimmer on our continent) → `add` into 10-min slots {band: [spots, calls, dx]} - sets while the slot runs, counts once it is over (keeps `cache/timeline.json` small); kept 48 h; saved every 5 min, at `_save_window` (close / restart / update) and `_shutdown`. `grid(hours)` → slots + cells per band; `/api/timeline?hours=` via `PouncerApp._timeline`; page `TIMELINE_HTML` (6/12/24/48 h, 10 min / 1 h boxes, colour = DX share hue 28→125, lightness = log(spots) / log(max), scrolled to now on narrow screens).

## Performance log

`pouncer/perf.py` `PerfMonitor(cache_dir, stats)`: a daemon thread, every 60 s `sample()` → `write()` one row to `cache/perf.csv` (rotates at 5 MB to `.1`; a new header = new file). CPU from `time.process_time` deltas (all threads), PC CPU from `GetSystemTimes`; memory `GetProcessMemoryInfo` (working set, private, peak) and `GlobalMemoryStatusEx`; disk I/O `GetProcessIoCounters`; handles `GetProcessHandleCount` (ctypes with declared argtypes - 64-bit handles); `/proc` / `resource` elsewhere. `PouncerApp._perf_stats()` adds rates since the last row from `_perf` counters: `_tick` = timed wrapper around `_tick_body`, spots in (`_drain_spots`), raw feed (`_on_raw_spot`), rebuilds, `WebServer.load()` (requests, client IPs seen in 2 min). Windows: `ProcessWatch` (`win32.process_list()` + `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` / `GetProcessTimes` per process each minute) → `n1mm_*` columns for N1MMLogger.net.exe (CPU, memory, disk I/O, handles) and `pc_top_cpu` (three busiest programs). Summary line to pouncer.log every 15 min.

## Phone and window details (v0.7.73 - v0.7.78)

- **Pin**: `_act_on_spot` stores `self._pin = ((call, band), row index, time)`; `_rebuild` → `_apply_pin(items)` moves that station back to its row until it leaves the list, `worked.is_worked` says it is logged, or `PIN_S` (60 s). Phone: `qsy()` sets `pin {key: calmKey, idx, at}`, `applyPin(spots)` after `arrange()` (`PIN_MS`).
- **Settings window**: one sheet (Canvas + inner Frame + Scrollbar) with every page; `_wheel` scrolls it when the mouse is over it (`bind_all` MouseWheel / Button-4/5); help lines are re-cut on width changes (`_rewrap`).
- **Toasts** stack (`TOAST_MAX` 4, `retoast` updates one in place, e.g. the tap result).
- **Keys**: `config.parse_fkeys` accepts F1-F12, Enter, `SpotIt` (→ `win32.send_alt_p`, N1MM Alt+P); `fkeys_half` → payload `fkeys[].half` → `.fkeys button.half` (flex basis one row). `OLD_DEFAULT_FKEYS`: an unchanged old default list is read as the new default; `fkeys_text` / `fkeys_half_text` for Settings > Display.

## Window alert, compact chips, zones / timeline windows (v0.7.80)

- **Alert** (`pouncer/alerts.py`): `_rebuild` collects the rows that are rare
  (run % / hours, like the ⚡) **and** a new mult **and** not worked, and hands
  them to `_check_alerts` → `AlertWatch.fresh([(row_key, spot)])` (once per
  call + band; nothing returned in the first `warmup_s` = 30 s, so SH/DX and
  the run history coming in don't fire). `cfg.alert_popup` → `_show_alert`
  (one overrideredirect Toplevel made at start like the CW speed popup, never
  withdrawn: moved on / off screen + alpha; `make_no_activate(hwnd,
  click_through=False)` = WS_EX_NOACTIVATE without WS_EX_TRANSPARENT, so a
  click reaches it → `_on_alert_click` → `_act_on_spot`; hidden after
  `ALERT_MS` = 8 s). `cfg.alert_sound` → `alerts.beep` (winsound.Beep in a
  daemon thread; `root.bell()` elsewhere). View menu `alert_popup_var` /
  `alert_sound_var` → `_set_alert` → `settings.save` (`[ui] alert_popup`,
  `alert_sound`, both live).
- **Compact window**: `_compact_full` (⤢) and Ctrl+M (`bind_all`) →
  `_toggle_compact`. `_compact_bands` (a frame packed under `_compact_bar`
  while compact and `band_lights` on) holds `_compact_chips`; filled by
  `_update_compact_bands(data, here)` from `_update_band_lights` (its change
  key includes the compact state), click → `_on_band_chip`.
- **Zones / timeline windows** (`pouncer/panels.py`): `ZonesWindow(root,
  app._zones)` / `TimelineWindow(root, app._timeline)`, each a `_Panel`: the
  Toplevel is made on the first `open()` (raised on the next), a Canvas drawn
  from the same dict as `/api/zones` / `/api/timeline` (`zone_color`,
  `timeline_color`, `group_boxes` = the pages' JS in Python), `refresh()`
  every 15 s / 60 s while open (`after`, cancelled on close), click → hit
  list → `describe()` in the info line, *Open in the browser* →
  `_open_browser(page)`. Choices (minutes, hours, box size) live in the
  object until POUNCer closes.

## Phone debug sheet (v0.7.82)

Hold a tile → `askRemove` box has `#rmdbg` → `showDebug(s)`: `tileLook(s, lastData)`
re-derives each class of the tile in words (strong, stale, dx, m1/m2, onfreq,
sel, rare, busted, tried) from the same inputs `render` uses, then
`GET /api/explain?call&freq` → `PouncerApp._explain_spot` (newest spot of that
call on that band from `self.spots`: entity, `worked.mult_detail` per
multiplier type with value / scope / new, worked, run fields, SCP, tried, all
spots of it on the band, `raw` = `dataclasses.asdict(spot)` + `received_utc`)
→ `factsHtml`, then `rawTile(s)` = the tile's own JSON. The list stays still
while `#dbgsheet` is open (like the remove box).

## Phone ALL bands view (v0.7.83)

Band menu `chooseBand('ALL')` → `views[radio] = {band: 'ALL'}` → `/api/spots?band=ALL`
→ `_web_spots` accepts `ALL_BANDS` next to `CONTEST_BANDS` (built next tick like any
viewed band) → `_build_web_payload(radio, "ALL")`: `_visible_spots(band="ALL")` keeps
every contest band (one tile per call + band), sorted new mults first, then SNR,
cut at `WEB_MAX_SPOTS_ALL` = 120. The page's "radio changed band → follow it"
reset skips an ALL view, so it survives the QSY a tap makes.

Key list upgrades: `OLD_DEFAULT_FKEYS` / `OLD_DEFAULT_FKEYS_HALF` hold the defaults
older versions wrote; an ini line equal to one of them is read as today's default
(v0.7.85: F11 after F7, half size), a line you changed stays.

## Slow N1MM after a tap (v0.7.87)

`_act_on_spot`: `_wait_for_qsy` (`qsy_wait_ms`, default 2500; an ini 1500 = the old
default is read as 2500). No report → `_qsy` once more (UDP only, never the typed
radio B QSY) and wait again. After the call is typed, still no report → `_guard_call`
for every radio (1 s: the box is refilled if N1MM wipes it). Still none → `_late_qsy`
= {spot, nr, t0, typed, hwnd}, `_last_tap.wait` = True ("⏳ waiting", the phone keeps
listening); `_check_late_qsy` in `_tick`: the report comes → `_note_tap` ok ("reported
it late, n s") + `_restore_call` at 0.3 / 0.8 / 1.5 s (fills the callsign box only if it
is empty); `LATE_QSY_S` = 8 s more without → "never reported - check the radio". Every
tap's log line says how long N1MM took.

## Phone refresh: same list, hidden page (v0.7.90)

`/api/spots` adds `tag` = `payload_tag(data)` (sha1 of the payload without the
spots' `age`). The page sends `since=<tag>` when it asks the same band / radio
again; an equal tag → `{same: true, tag, version}`. The page then counts each
spot's age on from `_age0` + the time since the last full list and redraws only
when a tile crosses `fade_s` (darker); `tapResult` still runs. `refresh` returns at
once while `document.hidden` or a request is in flight (`inFlight`), and runs on
`visibilitychange` back to visible; the ping is skipped while hidden too.

## Run history saves (v0.7.91)

`RunHistory._save()` only asks for a save: at once when the last write is
`SAVE_EVERY_S` (30 s) old, else one `threading.Timer` for the rest of that time;
`flush()` writes (timer cancelled) and runs from the app's `_shutdown`. Before, each
learnt call rewrote the whole `runhist5.json` (6 MB on a contest PC).

## Contest multipliers (v0.7.92)

`pouncer/mults.py`: `resolve_slots(names, cols, rows)` - slots from
`Contest.Multiplier1Name..3` (case-insensitive DXLOG column, one of `CANDIDATES`);
`rows` = the contest's QSOs in time order with their candidate values and
`IsMultiplier1..3` flags. `agreement(rows, field, flag, scope)` replays the log
("value not yet seen in this scope" vs the flag) for scopes band / contest /
bandmode. A named slot keeps `default_scope` unless another scope matches the flags
2 % better (≥ `MIN_ROWS` rows, ≥ `MIN_FLAGS` flags); a named slot matching worse
than `DISTRUST` (0.6) is dropped and learnt like an unnamed one: the best
candidate column + scope ≥ `MIN_AGREE` (0.9), else the slot is "not known" (never
counts). `WorkedLog._load` reads all candidate columns + flags (re-learns every 25
QSOs), fills `_mult_worked[field][scope key]` and `_call_vals[call][field]` (newest
value), and reads N1MM's `CallHist` (`N1MM Admin.s3db` next to the log) when a slot
needs an exchange field. `station_value(field, call, from_call, exchange_hint)`: cty
fields from the call (a logged zone wins), exchange fields log → call history →
`exchange_hint` (`Exchange1` only; `app._exchange_hint` = `runhist.get(...)["exchange"]`,
the call's sent exchange in its newest archived log of this contest - a station never
worked and not in N1MM's call history, e.g. KVP, v0.7.226) → unknown.
`new_mults` / `mult_detail(..., call, continent, mode, exchange_hint)`; `mult_summary()`
for the window line and `/api/explain` (`mult_rules`); `summary.build` takes the slots.

## Looks, DPI, tiles (v0.7.93)

`theme.dpi_aware()` (`__main__`, before Tk: `SetProcessDpiAwareness(1)`, else
`SetProcessDPIAware`). `theme.apply(root, look)` first in `_build_ui`: `SCALE` =
`winfo_fpixels("1i")/96`, `px(n)` for pixel sizes (window, minsize, columns, row
height, compact size, settings window); `window.json` stores `scale` and a saved
geometry / column widths are rescaled by `SCALE / scale`. Looks: `dark` / `light`
source the vendored `pouncer/sunvalley/sv.tcl` (MIT, unchanged; bundled by
`POUNCer.spec` datas and package-data) and use `sun-valley-dark|light`; `SortOn.TButton`
copies `Accent.TButton`'s layout; `MODERN` → the F-key row uses `theme.key_button`
(flat tk.Button: green / blue, red pressed) instead of image-drawn ttk buttons. The
palette (`BG`, `T_STRONG` ... `CHECK`, `HELP_TEXT`) is set before widgets are made; a
look change is saved (`ui.look`) and needs a restart. `title_bar(win)` =
`DwmSetWindowAttribute(20|19)` for the dark title bar (main, settings, panels).
`tiles.TileList` (canvas cards, `CARD_W` 330 px per column) shares `tree_frame` with
the Treeview; `_rebuild` builds `_tile_item(...)` per row while `tiles_var` is on
and hands them over with the selected index; `_tile_tap(i)` → `_act_on_spot`.
`_open_app_window`: `msedge` / `chrome --app=<phone url>` (fallback: browser).

## Table again, traffic console (v0.7.96)

The window's list is the Treeview again by default (`Config.tiles` False, ini key
`[ui] spot_tiles` - the old `tiles = true` from v0.7.93 is not read); the modern
Treeview is compact (`rowheight=px(22)`, 9 pt, headings 8 pt bold). `pouncer/traffic.py`
is the tap: `_sink` None while closed (each hook checks `traffic._sink is not None`
before formatting anything), `start()` = a `deque(maxlen=5000)`, `emit(source, text)`
(thread-safe append), `drain()`, `squeeze()` (one line, cut at 400 chars),
`group_of(source)` → RBN / TELNET / HTTP / N1MM / TEAM / WEB / PSKR / SERVER / FT8 / BEACON (BEACON = `traffic.kept_out`, v0.7.177; FT8 = `traffic.digi_out(where, spot, why)`, v0.7.174; TELNET = the Telnet #1 - #5 clients ('telnet', 'telnet2', 'telnet3', 'telnet4', 'telnet5'), people's spots ('cluster') and the 'self-spot' feed - no SSB group since v0.7.213). Hooks: `rbn._consume` (each
line, source = client name; commands as `name >`), `n1mm` listener (`N1MM <ip>`) and
`_send` (`N1MM >`), `rbnhttp` (`HTTP`), `team` (`TEAM <ip>` / `TEAM >`), `web.do_GET`
(`WEB <ip>`, path). `console.TrafficConsole(root)`: `open()` → `traffic.start()` and a
Toplevel with group checkboxes, filter, Pause, Clear and a Text; `_tick` every 250 ms
drains → `add()` (counts per group, filters, keeps `KEEP` 3000 lines, follows the end
when scrolled there); `close()` (window X, app exit) → `traffic.stop()`. `notes=` (app
`_console_notes`: RBN paused / via master / not connected, SSB via N1MM / off, HTTP off,
WEB off) and `last` per group feed `states()` → {group: (live | quiet | dead | why, text)} (`QUIET_S` 5, `DEAD_S`
30; `why` = a note explains it) drawn as canvas dots + labels in a 3-column grid
(`summary()` = the texts joined); `_switched(g)` writes a marker line; not at the end
→ `below` bar (`_show_below`, click = `_follow`); `_tick` catches errors, writes them
into the view and always reschedules (restarting the tap if it was stopped).

## Station test, own skimmer ★, rate line, SPOTTED pop-up (v0.7.109)

- `stationtest.run(radios, snapshot, qsy, wait_for, entry_hwnd, read_box, set_box,
  skip_qsy=)` → per radio lines (QSY `STEP_KHZ` 0.1 up / back with `_wait_for_qsy`,
  `TEST` into an empty focused box via `set_focused_edit_text`, read back, cleared);
  app `_station_test` runs it in a thread (UDP `set_frequency`, typed radio B skipped),
  `_show_text_window` shows `report()`.
- `_note_own(spot)` in both drains: `_own_heard[(call, band)] = (t, receiver)` when the
  spotter starts with `spotter_filter.primary`; `_own_mark(s)` (only if `multi` or backup,
  `OWN_HEARD_S` 600) → Spotter column `★ TK0C-1`, tile `own`.
- `summary.build(..., now=)` adds per band / total `q10`, `q60`, `m60`; `rate_line()` text;
  app `_maybe_rate_line` (thread every `RATE_EVERY_S` 30 → `_rate_text`, shown in the
  tick) → `rate_label` under the lights; `[ui] rate_line`, View toggle.
- `alerts.SelfSpotWatch.check(dxcall, spotter, khz, my_call)`: `base_call` match, not
  `is_skimmer` (-# / -@), once per (spotter, kHz) per 15 min; fed from `_on_raw_spot`
  (live cluster / RBN lines) and `_on_n1mm_spot` (every packet, any mode) →
  `_self_spot_q` → `_drain_self_spots` (tick): `_show_alert(None, "SPOTTED: ...")`, sound,
  status line; "(self-spot)" via `is_self`.
- Lights: dots drawn on a Canvas (`create_oval`, `itemconfigure`), not a font glyph.

## Skimmer offline warning (v0.7.103)

`skimwatch.SkimmerWatch(spotter_filter.calls, quiet_s)`: `seen(spotter)` from
`_on_raw_spot` and `_team_spot` (prefix match: TK0C-1 / -2 count for TK0C), `quiet(feed_alive)`
→ [(call, s)] past `quiet_s` (from start if never seen). App `_skimmers_quiet(role)`: feed
alive = `_rbn_healthy()` / HTTP delivering (slave: a team spot < 120 s, master not
paused); not while paused; logs changes. Fact `skimmers` {names, quiet} → checks item
`Skimmer` ok / warn. Console `reset_counts()` (Reset counters button).

## No RBN for an SSB team (v0.7.102)

`rbn.is_phone_contest(name)` (SSB / PHONE / PH, no CW / RTTY / DIGI / FT / MIX / PSK).
`app._rbn_needed_here()`: option off or a radio not on phone → True; SSB contest →
False at once (also with no radio info); no radio info → True; else the 60 s
`_phone_since` timer. `_rbn_paused()` = not needed here and not
`team.peers_need_rbn()` (peers' `cw` in `hi`, missing = True for older versions).
`Team(needs_rbn=, rbn_paused=)` put `cw` / `paused` in `hi`; `master_paused()` for slaves
(light "RBN paused", check "paused", console note). `_rbn_ok` counts a pause as ok, so
a paused master stays healthy and master.

## Several skimmers, whole zones (v0.7.99)

`rbn.parse_spotters(text)` → (call prefixes, CQ zones; `ZONE|CQZ|CQZONE|NEARZONE<n>`).
`SpotterFilter(primary, ..., zone_of=)`: `calls`, `zones`, `primary` = first call,
`multi`; `chosen(spotter)` = a call prefix matches or `zone_of(base)` (app: cty
`Entity.cq`, cached per skimmer in `_zcache`) is listed; `accept` = chosen (refreshes
`last_primary`), else backups only after `quiet_s` with none of them. `label()` for the
"quiet - using" note. `RBNClient._primary()` = "" when `multi` (plain SH/DX).

## N1MM's spot packets (v0.7.98; only counted since v0.7.213)

`n1mm.parse_spot_packet` (tag `spot`, lower-cased children: dxcall, frequency kHz -
> 500000 = 10 Hz units, spottercall, comment, mode, action) → `RadioListener(on_spot=)`
→ `app._on_n1mm_spot` (listener thread): our own spots coming back are ignored
(`ClusterServer.echo`); `_n1mm_spot_first` / `_last` / `_n1mm_gap` / `_n1mm_spots` (a
sign of life of N1MM's telnet), and a spot of my call → `_note_self_spot` (SPOTTED).
Up to v0.7.212 they could stand in for the Telnet 2 connection (`use_n1mm_spots`);
since every Telnet carries skimmers too they never go into the list.

## RBN paused on SSB (v0.7.95)

`_rbn_paused()` (each `_ensure_rbn_clients` tick): `cfg.rbn_pause_on_phone`, N1MM reports
radios and all are `_phone_radio` (USB / LSB / SSB / AM / FM) for `RBN_PAUSE_S` (60 s,
`_phone_since`), and no `team.alive_peers()` → desired RBN ports = none (clients stopped;
the HTTP backup stops with them). `_rbn_pause_on` flips the log line, `rbn_status`, the RBN
light (`lights.rbn_light("paused")` → OFF "RBN paused"), the window's RBN line and the
check (`rbn = "paused"` → ok). Any radio back on CW → not paused at once, clients restart.

## Receiver-aware collector

`native/engine` adapts the MIT spot-collector engine from 54d38df.
`pouncer/native.py` selects the PyO3 module or the Python reference
`spot_processing.py` (originally from 196eb94). `collector.py` bridges the engine
to POUNCer's Spot records. Reader threads tag original observations with route
and connection epoch, then `_on_raw_spot` enqueues copies into a bounded evidence
queue. Routed originals skip the legacy filtered spot queue. `_drain_spots`
owns the engine on the UI thread: learn from all receivers, select only spots
passing current filters, then admit selected records to the list/team/server.
POUNCer's engine extensions provide `admit=False` evidence-only intake,
post-correction admission before committing presentation state, original arrival
timestamps, and replay without learning. `Spot.arrived` is physical local
reception; `received` retains upstream observation age where available.

Default episodes last 180 seconds. Each move over 500 Hz goes through the
same checks as a discovery. Upstream Q tags do not create votes.
`_cw_run` uses a sliding frequency window to find the strongest competing
call. A new call on that channel needs two to five independent receivers.
After a minute without a fresh report of the competing call, two suffice.
The `[cluster] contest_cw` filter defaults to on and checks independent reports,
frequency stability and revisits per band. `cw_reports` retains receiver
evidence for the conflict window. `cw_history` retains compact frequency
observations for 15 minutes while the contest filter is enabled. Both
stores are source-indexed and separately capped by `cw_max_entries`.
See `tests/test_contest_cw.py` for the December 2026 cases.

Frequency alignment and local callsign correction retain the upstream engine's
reference eligibility, freshness, bounded state and timeout rules. Pending local
holds are drained every UI tick, including when no new spots arrive. During a
backlog, receipt watermarks defer timeout evaluation until queued timely evidence
has been learned, including across the 500-item UI batch limit. Connection
resets retire measurements without clearing presentation episodes. Disabling or
reenabling processing starts fresh state and drops pending correction work.

Original wire lines travel with Spot records (and the team packet); only corrected
header spans change. Verified mode relabeling replaces/inserts only the mode
token, preserving the remaining source comment. Synthetic evidence serialization
is lossless; it never uses the width-limited display formatter. ClusterServer
publishes the selected line without applying a second presentation window,
while retaining N1MM echo protection. Team slaves do not rerun the engine.

History bypasses learning. Filter readmission is queued by settings/web callers
and executed by the UI after committing queued selections. Bounded selected and
deferred caches exclude rejected outliers and corrected-away aliases; deferred
replay consults existing evidence without adding votes or refreshing holds.
Raw monitoring and own-skimmer reception annotations remain separate from fanout.
