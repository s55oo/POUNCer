# POUNCer — Changelog

## v0.7.254 — 2026-12-22 — Rust spot processing and improved Contest CW

- Windows and macOS builds include the Rust engine for spot selection,
  confidence scoring and numeric ranking. Source installs retain a Python fallback.
- Contest CW uses recent, independent receiver reports and same-band activity
  to check similar calls near a strong runner. It does not use SH6 history.
- Filter changes are processed in smaller batches. Queued spots are checked
  against current filters before publication.
- Confidence scores retain correction penalties as new reports arrive.
  Stale reports no longer increase confidence.

## v0.7.253 — 2026-12-21 — Faster SH6 downloads and automatic database maintenance

- **SH6 downloads** use gzip with automatic SQLite fallback. A full transfer
  drops from about 402 MB to 48 MB. Interrupted scans resume automatically.
- **Friday updates** run in the background, including overdue checks at
  startup. POUNCer samples up to five cached SH6 indexes and checks all
  256 if any change. CW and SSB warm-up lists are rebuilt weekly.
- **Tools → Data & Maintenance** shows database status and lets you refresh
  data, download all SH6 indexes, clear run history and clean diagnostic logs.
- **Run history** migrates automatically to SQLite. Missing results expire
  within 24 hours. Diagnostic logs have 30-day retention, and detailed CW
  speed logging is now optional.

## v0.7.252 — 2026-12-03 — phone PIN

- **Phone PIN** (*Tools > Phone page > Phone PIN…*): optional. With a PIN
  set, a phone or other PC must enter it once before it may control or
  change anything - QSY, F-keys, ENTER, CW keyboard, tune, band, filters,
  hide, clear, remote settings. The phone asks at its first such tap and
  remembers the pass in that browser (also after restarts); a new PIN
  cancels every pass. Only a key made from the PIN is saved (`[web]
  pin_key`), never the PIN. 5 wrong PINs from one device in 5 minutes (30
  from all together): it waits. The PC's own browser never needs it.
  Without a PIN everything works as before.

## v0.7.251 — 2026-12-03 — one gate, Conf column, people's FT8 / FT4 follow Spots modes

- **People's FT8 / FT4 spots follow the Spots modes.** A person's spot (no `-#`) from a cluster Telnet went to port 10000 in every mode, so with Spots modes = CW people's FT8 / FT4 spots still reached N1MM. FT8 / FT4 now need to be ticked in Spots modes for people's spots too, in the collector, the list and the port 10000 server. A person's spot with no mode word on 7074 - 7077 / 1840 - 1843 (FT8 in a CW contest) is now judged as FT8 before the gate, in the list and in the traffic console too (it went out as SSB). Other modes (SSB, RTTY ...) are unchanged.

- **Conf (confidence) column, 0 - 100**, in the list (classic and clean):
  how sure the spot collector's evidence makes us that the call is on that
  frequency now - distinct receivers in the last 10 min within 0.5 kHz (or
  the server's Q:n), GoCluster V, a backed frequency, a corrected call. It
  rises as more receivers report him. Sortable (click Conf); *Settings >
  Program > Minimum confidence* hides spots below it (0 = off). Read-only:
  what the collector selects and sends doesn't change. Low values are shown
  quietly, 85+ in bold.
- **One gate for the list and port 10000:** what doesn't go to N1MM doesn't
  go into POUNCer's list (or the phone page) either - WARC / 60 m when
  excluded, FT8 / FT4 when not in the Spots modes (people's spots too),
  and a "call" that is no callsign. A spot held
  for PSK Reporter (FT8 window) waits in the list too and appears with its
  send to N1MM. The list's own view filters (band, radio mode, hide worked,
  min SNR) stay on top. Changing the Spots modes brings the last 15 min of
  spots back at once, as the WARC / 60 m switches already did.

## v0.7.250 — 2026-11-29 — published.log; no line without a callsign to N1MM

- **cache/published.log** - every line sent to port 10000 (N1MM's Telnet
  window), with the UTC time, exactly as N1MM got it; at most 5 MB (+ .1).
- **Last check before N1MM:** a line whose word after the frequency is not a
  callsign (needs 3+ characters, a letter and a digit - "C", "CQ") is not
  sent, whatever the spot behind it said; it goes to published.log as `NOT
  SENT (no callsign after the frequency)` and to the traffic console.

## v0.7.249 — 2026-11-29 — no more "C" spots: a call without a digit is dropped

- **Fix: spots with "C" (or "CQ", "TEST") as the callsign** reached N1MM. A
  skimmer's busted decode without a digit could not be parsed by the spot
  collector, which then passed the line through unchanged. Now a "call"
  without at least 3 characters, a letter and a digit is dropped before the
  collector and never published to port 10000 (traffic console: `collector
  C 7067.10: not a callsign - dropped`).

## v0.7.248 — 2026-11-21 — A spot over 500 Hz away is a move: always sent at once

- **Frequency moves, no wait and no limit** - a station already sent in
  the last 180 s, spotted more than 500 Hz away, now goes out at once from
  one spot, whatever its Q: he moved. Before, a move needed a second
  skimmer (or, since v0.7.247, a confirmed Q / V), and at most two moves
  per 180 s were allowed - DM7W on 21032.6 (`Q:4`) was held as
  "move-budget-exhausted". The move starts its own 180 s repeat window;
  within 500 Hz a spot stays a repeat, and an older-stamped spot never
  moves a station. `[spot_processing] max_changes` is no longer used.

## v0.7.247 — 2026-11-21 — A confirmed spot over 500 Hz away is a move: sent at once

- **Frequency moves with Q / V** - a station already sent within the last
  180 s, spotted again more than 500 Hz away, waited for a second skimmer of
  POUNCer's own ("pending-corroboration") unless its `Q:n` had no `*` -
  so R8XF with `Q:9*` on a new 15 m frequency was held. Now a spot whose
  call is confirmed upstream (`Q:n` from Trust DXSpider quality, also with
  `*`, or GoCluster `V`) moves the station at once: 500 Hz away, he moved.
  A lone low-Q skimmer still needs a second one to agree; within 500 Hz it
  stays a repeat; at most two moves per 180 s as before.

## v0.7.246 — 2026-11-21 — Traffic console: an unticked WARC box hides WARC lines at once (fix)

- **WARC / BEACON / FT8 unticked in the traffic console** - a line your
  filters keep out (EXCL WARC, EXCL 60M, EXCL BCN, EXCL FT8 ...) was shown
  first and only removed about 5 seconds later, so WARC spots kept flashing
  up with the WARC box unticked; the lines already shown when you unticked
  it stayed too. Now such a line is never shown while its box is unticked,
  and unticking removes the ones already there.

## v0.7.245 — 2026-11-21 — Every person's spot to port 10000, all modes; Spots > Exclude; late self-spot fix

- **Spots > Exclude: WARC, 60 m, Beacons** - three ticks in the Spots menu
  (and Settings > Spots > Exclude), each saved and applied at once: the list,
  the phone and port 10000. 60 m is now its own switch (`[rbn] hide_60m`),
  no longer part of WARC (30 / 17 / 12 m); not set, it follows `hide_warc`,
  so nothing changes until you tick it. Unticking brings back the spots of
  the last 15 minutes at once.

- **People's spots, all of them** (`[cluster] people_all`, default on;
  Settings > Spots > Spot collector) - a spot by a person (spotter without
  `-#`) from a cluster Telnet now goes to port 10000 as it is, in every mode
  (CW, SSB, FT8, FT4, RTTY ...): no 180 s repeat window, no CW-conflict or
  PSK Reporter hold, no call / frequency correction - the collector still
  learns from it. Your Spotters / Spotted filters, Remove WARC, beacons and
  your own call still apply, and the same spot from several Telnets goes
  out once. Skimmer spots (`-#`) are unchanged. Off = as before.

- **Older time stamp, same frequency** - cluster spots carry a whole-minute
  time, and nodes relay at different speeds: E77Z's self-spot of E77Z/P
  (1123Z, via a slower cluster) came in after a skimmer's 1124Z spot of
  him - which your Spotters filter kept out - and the collector dropped it
  silently as "out of order" (nonPublishedSpots.log: "no reason noted").
  Now another spotter's older-stamped spot within 100 Hz is judged
  normally (a repeat if he already went out, else sent); it never replaces
  the newer spot. A late spot on another frequency still can't roll a
  station back after a move, and a spotter's own older copy is still
  dropped.
- **nonPublishedSpots.log names every drop** - "out-of-order", "too-old"
  (older than 5 minutes), "time-in-future" and "undated-frequency-conflict"
  instead of "no reason noted".

## v0.7.244 — 2026-11-21 — SPOTS light green on SSB while a Telnet delivers (fix)

- **SPOTS light on SSB** - with every radio on SSB (or an SSB contest open)
  POUNCer pauses RBN, and the SPOTS light turned yellow "SPOTS on hold
  (SSB)" - even when RBN wasn't a source at all and Telnet #1 - #5 went on
  delivering (people's SSB spots and skimmer CW spots, for dual-mode
  operation). Nothing was missing, but the light said so. Now a Telnet that
  delivers keeps it green ("SPOTS via Telnet #1"); yellow only when nothing
  else brings spots, and "paused" counts only with RBN ticked as a source.

## v0.7.243 — 2026-11-21 — POUNCer's N1MM port in Settings (12060 - 12069)

- **POUNCer's N1MM port** (Settings > N1MM & radios > N1MM connection,
  `[n1mm] listen_port`) - the UDP port POUNCer listens on for N1MM's Radio /
  App Info and spots could only be changed in config.ini, and took a
  restart. Now a choice of 12060 - 12069, applied at once: POUNCer lets go
  of the old port and listens on the new one. Set the same
  127.0.0.1:<port> in N1MM (Config > Configure Ports... > Broadcast Data).
  A port another program already holds is reported in the status line
  ("N1MM port 12061 could not be opened ... Pick another one.") instead of
  only in pouncer.log.

## v0.7.242 — 2026-11-21 — N1MM Autostarter: minimized goes to the system tray

- **N1MM Autostarter in the tray** - minimizing its window now takes it
  off the taskbar and puts the **A** icon in the notification area (by the
  clock). Click the icon to bring the window back; right-click for **Show**
  / **Exit**. Starting your programs carries on while it is in the tray.
  Windows only, no extra libraries (`pouncer/tray.py`, ctypes); where no
  tray is available, minimize works as before. The icon comes back by
  itself if Explorer restarts.

## v0.7.241 — 2026-11-21 — hung telnet reconnects; trusted CW in FT windows not held

- **A hung connection reconnects** (Settings > Spots > Sources, `[rbn]
  telnet_silent_minutes`, default 5, 0 = off) - RBN and Telnet #1 - #5
  reconnected after the server closed the connection or a network error,
  but a connection that stayed open with nothing coming any more (a router
  that forgot it, a frozen node) sat there until POUNCer was restarted.
  Nothing at all received for that many minutes now drops it and connects
  again ("nothing received for 5 min - the connection hung, reconnecting"
  in pouncer.log).
- **TCP keepalive** on every RBN / Telnet socket (first probe after 60 s
  of quiet, then every 10 s): Windows notices a dead server in about three
  minutes, even on a quiet node. A failed connection's socket is now closed
  at once, not only at the next connect.
- **Trusted CW in an FT8 / FT4 window is not held** - a CW skimmer spot
  with Q:n from `trust_q` on (a cluster-role Telnet) or rated V by
  GoCluster goes to port 10000 at once instead of waiting up to two minutes
  for PSK Reporter: that many skimmers decoded CW there, not an FT false
  decode. E.g. N4OW 7050.5 Q:6 (40 m FT4 window). Traffic console FT8
  group: "not held: Q:6 - skimmers decoded CW there". Lower Q, Q from a raw
  RBN feed, SSB spots and trust_q = 0 are still checked.

## v0.7.240 — 2026-11-21 — Spots menu: Trust DXSpider quality Q:2+ / Q:3+ / off

- **Spots > Trust DXSpider quality (Q:n) / GoCluster V** - pick *Q:2 and
  up*, *Q:3 and up (default)* or *Off* straight from the menu (the same
  `[cluster] trust_q` as Settings > Spots > Spot collector). Saved at once
  and applied live: the running collector keeps its episodes and holds,
  only the threshold changes.

## v0.7.239 — 2026-11-21 — trust DXSpider's Q:n and GoCluster's V

- **Trust DXSpider quality** (Settings > Spots > Spot collector, `[cluster]
  trust_q`, default 3, 0 = off) - DXSpider's `Q:n` means n different
  skimmers heard the spot, yet the collector counted such a line as one
  receiver: `Q:9+` spots (nine skimmers, calling CQ over an hour) were held
  back as `cw-conflict-unconfirmed` - 703 spots with Q:2 or more in three
  days of nonPublishedSpots.log. From `trust_q` on the call counts as
  confirmed, and a frequency move with it needs no second receiver of
  POUNCer's own - unless `*` (the skimmers disagreed on the frequency).
  The same spot from several Telnets counts once (the highest Q, never a
  sum); repeats are still suppressed for 180 s. Q: is read only from
  cluster-role Telnets (in a local skimmer / raw RBN / GoCluster line it is
  text).
- **GoCluster's V** (a Telnet with `role = gocluster`, e.g. N2WQ's GoCluster)
  - "strongly corroborated" - confirms the call like a high Q:n, never a
  frequency move (V rates the call only). `?`, `S`, `P` keep the usual
  checks. The confidence letter is now read on short lines (no WPM) too,
  when a grid square stands before it.

## v0.7.238 — 2026-11-21 — traffic console: held-back repeats are yellow, not red (fix)

- **Traffic console: merge window = the collector's** - a spot line that
  came in after its station went out on port 10000 turned yellow ("merged
  into PT ...") only within the console's own 120 s, while the collector
  holds a station's repeats back for 180 s (`[spot_processing]
  repeat_seconds`). A repeat 120 - 180 s after the send stayed red with no
  note, as if never sent. With `[cluster] merge` on the console now uses
  the collector's repeat window (and remembers sends that long); merge off
  keeps 120 s. A line that came in before a delayed send still links
  within 120 s.

## v0.7.237 — 2026-11-19 — HTTP spots now laid out like a real telnet line (fix)

- **Collector: layout of a receiver-less spot** - a spot with no native
  telnet text (the RBN HTTP feed) was served as loose, unpadded text
  (`DX de X-#: 7033.0 K9VAN CW 36 dB CQ 1631Z`) instead of the fixed-width
  DXSpider-style columns every real telnet "DX de" line already has
  (`DX de X-#:    7033.0  K9VAN        CW 36 dB CQ                1631Z`).
  It now goes through the same layout, so port 10000 (N1MM's Telnet
  window) and the traffic console look the same whatever the source.

## v0.7.236 — 2026-11-19 — spots with no native line got six decimals (fix)

- **Collector: frequency precision** - a spot with no original telnet text
  (e.g. the RBN HTTP feed) is wired internally with the full Hz precision
  the merge engine needs for its own receiver-corroboration matching; that
  internal text was leaking straight through as the spot actually shown
  in the traffic console and sent to N1MM, e.g. `7008.000000` instead of
  `7008.0`. The frequency in what gets served now always reads with one
  decimal, whatever precision the internal evidence carried.

## v0.7.235 — 2026-11-19 — a fifth Telnet connection (Telnet #5)

- **Telnet #5** (Settings > Telnet, `[telnet5]`) - a fifth independent
  Telnet connection, the same as Telnet #1 - #4: its own host / port /
  login / commands / role and its own enable tick (same switch as its
  button under Settings > Spots). The Spots menu, the traffic console,
  the connection light, the cluster-server relay upstream and the team
  source list all treat it like any other Telnet.

## v0.7.234 — 2026-11-19 — traffic console: HamQTH / HTTP spots get a colour and PT too (fix)

- **Traffic console: HamQTH / HTTP** - `spot_key` only ever recognized the
  telnet `DX de ...` format, so a HamQTH line or an HTTP feed JSON line
  never entered the publish-tracking at all: always the group's own
  colour, never red / green / yellow, never a PT note or a "not sent"
  note either. It now also parses HamQTH's bare line and the HTTP feed's
  JSON (for the HTTP group only), so those sources get the same treatment
  as telnet / RBN.

## v0.7.233 — 2026-11-19 — "Allow my own spots" setting; traffic console EXCL SELF

- **Allow my own spots** (Settings > Spots > Sources, `[rbn] serve_own_spots`,
  off by default) - a spot of your own call is never listed, and was
  silently kept off port 10000 too, with no way to tell why from the
  traffic console. It now shows `EXCL SELF` there while the setting is
  off (the SPOTTED pop-up still fires either way); turning it on forwards
  your own spots to N1MM's Telnet window and other clients, like any other
  spot.

## v0.7.232 — 2026-11-19 — a skimmer's own "BCN" mode is now recognized as a beacon

- **Beacons: mode BCN** - some skimmers report a beacon detection with
  `BCN` where the mode normally sits, not an NCDXF beacon call/frequency,
  not type `BEACON` / `NCDXF`, not a `.../B` call (e.g. `WB4NCT` on
  28225.7, far from the 28200 NCDXF slot) - `hide_beacons` now drops these
  too (traffic console: `EXCL BCN`, removed outright with BEACON unticked).

## v0.7.231 — 2026-11-19 — traffic console: FT8 unticked now hides the raw line too

- **Traffic console: FT8/FT4** - unticking FT8 used to hide only the
  separate "kept out" summary line (`digi_out`); an `EXCL FT8` / `EXCL FT4`
  raw line under its real source (telnet, rbn ...) still showed. Every
  variant (plain, PSK Reporter, an unmarked one in the FT8 window) is
  removed too now, same mechanism as BEACON / WARC.

## v0.7.230 — 2026-11-19 — traffic console: "not sent" note on an unexplained red line

- **Traffic console: "not sent (likely a recent repeat)"** - a shown spot
  line that never gets a PT (no new publish ever matches it, and nothing
  ever will) now says so at its end, instead of staying red with no
  explanation forever. The usual real cause: the same station was already
  published moments earlier - before this console's own memory of it, or
  within the collector's / cluster server's own repeat window - so this
  copy of it is a genuine duplicate, not a fresh one. A line already
  showing an `EXCL ...` reason is left alone.

## v0.7.229 — 2026-11-19 — traffic console: a WARC button; FT8 shown as FT8/FT4

- **Traffic console: WARC** - a new group button next to BEACON: unticked,
  it removes a WARC-band spot's raw line (it has no separate "kept out"
  summary line of its own, unlike BEACON / FT8 - so this is the only way
  it ever worked).
- **Traffic console: FT8/FT4** - the FT8 checkbox and chip are now labelled
  "FT8/FT4" - it always kept out FT4 too, just didn't say so.

## v0.7.228 — 2026-11-19 — traffic console: BEACON unticked hides the raw line too (fix)

- **Traffic console: BEACON** - unticking the BEACON group used to hide only
  the separate "kept out" summary line; a beacon's own raw line (under its
  real source: telnet, rbn ...), marked `EXCL BCN`, still showed. It is now
  removed too when BEACON is unticked - ticked (the default), it still
  shows with the `EXCL BCN` reason, as before.

## v0.7.227 — 2026-11-19 — Settings > Telnet: enable each connection there too

- **Settings > Telnet: enable this connection** - a tick next to each
  Telnet #1 - #4, the very same switch as that source's button on the
  Spots line: ticking either one ticks the other, refused (and says why)
  without a server, and in a team it is the master's choice, same as the
  Spots button.

## v0.7.226 — 2026-11-19 — KVP: new mults for a station never worked before

- **KVP exchange multiplier** - S53ZO's contest-log archive (already used for
  run % / hours / rare CQ) now also supplies a station's own sent exchange
  from its newest archived log, for contests whose multiplier is the
  exchange itself rather than geography (KVP's two-digit licence-year
  number): a station never worked this session and not in N1MM's call
  history can now show as a **new mult** the first time it is spotted, not
  only after you work it once. Known from a single archived QSO - it does
  not wait for enough QSOs for a run % figure. Debug view (phone: hold a
  tile → Debug) shows "from the call's past logs" as the source.

## v0.7.225 — 2026-11-19 — traffic console: colour is the publish outcome

- **Traffic console: red / yellow / green** - every spot line now starts
  **red** (not sent to port 10000); the moment its station actually goes
  out it turns **green**; a line that comes in after its station already
  went out turns **yellow** ("merged into ...", still with its own `PT`
  note). This replaces the earlier scheme (yellow = matches your filters,
  orange = via the backup skimmers, green = a yellow line that got sent) -
  whether a spot is forwarded to N1MM now matters more than whether it is
  "primary" or "backup": a backup-sourced spot is green too once sent, and
  a spot still being decided (PSK Reporter, the 5 s look-again) can turn
  green right away, before that decision is in.

## v0.7.224 — 2026-11-19 — traffic console: PT fix (fix)

- **Traffic console: PT visible again** - v0.7.222's green (a primary spot
  that went out on port 10000) painted the whole line, including its own
  `PT ...` note, so the note disappeared into the green instead of standing
  out. The note now always keeps its own light orange colour, on every line
  colour (yellow, orange, green).

## v0.7.223 — 2026-11-19 — Telnet is its own settings page

- **Settings: Telnet** - the Telnet #1 - #4 topic is now its own page
  ("Telnet"), listed right above "Spots", instead of a part of the Spots
  page.

## v0.7.222 — 2026-11-19 — traffic console: green for published spots; settings dividers

- **Traffic console: green** - a primary (non-backup, yellow) spot line turns
  green once it actually goes out on port 10000; a backup (orange) line keeps
  its colour even when it is the one that gets forwarded.
- **Settings: dividers** - a line above every topic but the first on a page
  (window and the /settings page), so Sources / Telnet / SSB / Spotters /
  Spotted (and every other group of settings) are clearly set apart.
- **Settings: Telnet** - Telnet #1 - #4 are now one "Telnet" topic (Settings >
  Spots) instead of four separate ones.

## v0.7.221 — 2026-11-18 — traffic console: PT (published time) and EXCL reasons

- **Traffic console: PT** (published time) instead of PB - `PT 09:48:55 +1s`,
  `merged into PT ...`.
- **Traffic console: EXCL** - a spot line your filters keep out (white) gets
  the reason at its end, in grey: `EXCL SPOTTER`, `EXCL SPOTTED`, `EXCL FT8` /
  `EXCL FT4` (its mode, unmarked in the FT8 window, or PSK Reporter has him
  there), `EXCL BCN`, `EXCL WARC`, `EXCL PEOPLE (no Telnet on)`.

## v0.7.220 — 2026-11-17 — CW spots on occupied frequencies

- When two independent skimmers report a CW station, a new callsign within
  100 Hz needs confirmation from another receiver before it reaches the list,
  team or cluster clients. The evidence window defaults to 180 seconds.
  A genuine nearby station heard by only one receiver can also be withheld.
- The traffic console identifies the competing callsign. Existing configurations
  use the new defaults when receiver-aware spot collection is enabled.

## v0.7.219 — 2026-11-17 — nonPublishedSpots.log: one line per spot, no repeats

- **nonPublishedSpots.log** cleaner: a spot that came in through several
  Telnets is **one line** (the sources column lists them all: `telnet,
  telnet2, telnet3` - it showed `?` / `cluster` before); a **repeat** (the
  collector doesn't resend a station it sent in the last 180 s) is not
  written, and a spot of the station sent up to 4 minutes before counts as
  sent.

## v0.7.218 — 2026-11-17 — PB times in the traffic console; nonPublishedSpots.log

- **cache/nonPublishedSpots.log** - the spots that passed your filters
  (Spotters, Spotted, modes, no beacon / WARC / own call) but never went out
  on port 10000, to learn from and tune the spot collector. Each spot is
  judged 2 minutes after it came in; it counts as sent when a spot of the same
  station went out (same call within 1 kHz, or the same skimmer under a
  corrected call), so merged copies are not listed. One tab-separated line:
  time, source, call, kHz, mode, spotter, the last reason known (the
  collector's evaluation, the PSK Reporter check, or "no reason noted"), the
  raw line. Nothing is written while the cluster server or Relay is off; kept
  below 5 MB (older half in nonPublishedSpots.log.1).
- **Traffic console: PB** - when a spot goes out on port 10000, every spot
  line of that station that came in shortly before gets `PB 09:48:55 +1s` at
  its end: the publish time (UTC) and how long after it came in. `as G4ZFE-#`
  = it went out under another skimmer (merged), `as SQ6OEP` = under a
  corrected call; a line arriving after its station went out gets `merged
  into PB 09:48:55`. No PB = not sent (yet): filtered, held, or still being
  collected. Works with the SERVER group unticked too.

## v0.7.217 — 2026-11-17 — receiver-aware spot collection (S53ZO)

- Version number fixed: v0.7.216 was built from this code with the version
  still at 0.7.215, so its POUNCer.exe kept offering "v0.7.216" as an update.
  v0.7.217 is the same code with the right number.

- Replace the 30-second/Q:n output merge with spot-collector GoCluster's
  receiver-aware engine (196eb94), shared by the list, team and port 10000.
- Corroborate frequency moves, align receiver/band/routes against qualified
  references, and guard local CW callsign corrections with bounded holds.
- Add roles for all four Telnet sources and advanced `[spot_processing]` numeric policy.
  Preserve source comments and keep GoCluster login-only and receive-only.
- Learn from unselected receiver reports without consuming display episodes;
  keep raw monitoring and expose processing counts/alignment in connections.
- Preserve receiver identity/precision in synthetic feeds; use receipt-time
  evidence windows and bounded hold deadlines even across UI backlogs.
- Apply Spotted filters after correction, replay filters only on the UI owner,
  and keep reception markers independent of output suppression.
- Prevent legacy server dedupe from vetoing selections; preserve source comments
  while reflecting POUNCer's verified mode corrections in forwarded lines.

## v0.7.215 — 2026-11-17 — Telnet #4

- **Telnet #4**: a fourth telnet source, the same as #1 - #3 (its own server,
  port, login and commands - *Settings > Spots > Telnet #4*, `[telnet4]`;
  `telnet4` in `[rbn] sources`; the Spots menu). Empty by default.

## v0.7.214 — 2026-11-17 — one spot per station (S53ZO spot-collector); no MyCall

- **Spots > One spot per station to port 10000 (S53ZO spot-collector)** - a
  tick, on by default (`[cluster] merge`, also Settings > Cluster server). Two
  servers running S53ZO's spot-collector each send one merged spot of a
  station (`Q:9*`), but each names its own skimmer - so N1MM got both. Now the
  same call within 0.5 kHz of a spot sent in the last 30 s is not sent again,
  unless its Q:n is at least 3 higher. The first goes out at once (POUNCer
  never waits); POUNCer's list and the traffic console still show every
  spot. The Q:n of a spot is read now (`Spot.quality`).
- **No MyCall button any more**, and no extra connection for the spots of
  your own call (`<call>-77` with a node filter, up to v0.7.213): they come
  with the spots POUNCer already gets - a Telnet #1 / #2 / #3, N1MM's spots,
  or the team master - and still bring the **SPOTTED** pop-up (*Settings >
  Alerts > Pop-up when someone spots my call*, `[ui] self_spot_alert`).
  `[ssb] self_spot_host` / `self_spot_port` / `self_spot_filter` /
  `self_spot_ssid` are gone; Settings > Spots > *SSB* keeps follow-radio-mode
  and the PSK Reporter check.
- **config.ini** (the one in the release): only what POUNCer reads - no
  MyCall keys, no `[ssb] spotters` (only read from an older config.ini).

## v0.7.213 — 2026-11-17 — Telnet #1 / #2 / #3; station test asks three times

- **Spots: Telnet #1, #2 and #3** - equal sources, **tick as many as you
  like** in the Spots menu (the ticks are kept for the next start). Each one
  is its own connection with its own server, port, login and commands
  (*Settings > Spots > Telnet #1 / #2 / #3*, `[telnet1]` .. `[telnet3]`) and
  brings everything its server sends: skimmer spots **and** people's spots
  (SSB spots too), through your Spotters / Spotted filters. The menu shows
  each one's server. A Telnet set to the same server as RBN or a Telnet
  before it opens nothing extra; one without a server can't be ticked.
  Changing a Telnet's server, login or commands reconnects it at once - no
  restart.
- **Cleared away:** "Backup telnet server" (now Telnet #1), Telnet 2 as a
  people-only source (now Telnet #2, with skimmers too), **TelBck** (tick two
  sources instead), "Telnet 2: use N1MM's spots instead" and its N1MM spots
  light (N1MM's spots are still counted and checked for your call, but no
  longer put into the list), and the **SSB** group in the traffic console
  (people's spots are under **TELNET**). The Telnet light shows the ticked
  ones ("Telnet #1+#3"). **HamQTH** stays: it stands in while every telnet
  connection is down.
- Your config.ini keeps working: without `[telnet1]` / `[telnet2]`, Telnet #1
  is read from `[rbn] backup_host` / `backup_port` / `backup_commands` and
  Telnet #2 from `[ssb] host` / `port` / `login` / `commands` (left empty when
  that was Telnet #1's own server); the source `cluster` is Telnet #2. Nothing
  is rewritten until you save one of these settings.
- **Station test** asks **three times** before it starts (Yes, Yes, Yes - No
  is the default, so Enter or Esc stops it, and the first No stops it): it
  moves the radios, and a click by mistake during the contest must not. The
  menu item now reads **Station test (moves the radios - asks 3 times)**.

## v0.7.212 — 2026-11-17 — Telnet brings people's spots too; Telnet 2 = a second server

- **Telnet** now brings everything its connection carries: the skimmer spots
  **and** the spots of people (no `-#`), both through your Spotters / Spotted
  filters - e.g. `DX de GM0GMN: 7004.0 TM140FH` with only Telnet ticked. For
  skimmer spots only, use **RBN**.
- The source **Cluster** is now **Telnet 2**: people's spots from a **second
  server** of your choice, on a connection (and login) of its own - server,
  port and login together in **Settings > Spots > Telnet 2** (`[ssb] host`,
  `port`, `login` - unchanged keys). Set to Telnet's own server it adds nothing
  (its light: "Telnet 2 = Telnet's server (nothing extra)").
- Spots menu order: RBN, Telnet, Telnet 2, then HTTP; lights, check line
  ("SPOTS via Telnet 2"), console colours and the docs follow.
- **Settings cleaned up**: the unused *DX cluster for SSB* (`[ssb] mode`, only
  read from very old config.ini files) is gone from the Settings window;
  *SSB spots from N1MM* is now *Telnet 2: use N1MM's spots instead* in the
  Telnet 2 group; every help text that still said "Cluster" or "SSB cluster"
  says Telnet / Telnet 2; the SSB group is "SSB and spots of my call".
- Team menu: *Become team master now* (at once) and *Always the team master
  (also after a restart)* - the two items no longer read alike.

## v0.7.211 — 2026-11-17 — No people's spots to N1MM with Cluster off; see what goes to N1MM

- **Fix:** with the Spots source *Telnet* on and *Cluster* off, a person's spot
  on the same connection could still reach the list and **port 10000** (N1MM's
  Telnet window): `DX de UT4VL: 7074.0 YO2CK 0724Z` was read as a skimmer spot
  with the mode "0724Z" (the time) - so neither the Cluster switch, nor the FT8
  check with PSK Reporter, nor the mode filter caught it. Now a skimmer line
  needs a real mode word (CW, RTTY, FT8 ...), and people's spots on the Telnet
  connection are taken only with Cluster on (then with the mode from the band
  plan, and PSK Reporter asked in the FT8 windows).
- **Unmarked spots on 7074 - 7077 and 1840 - 1843 are FT8** outside an SSB
  contest: a person's spot without a mode word there was taken as SSB (the
  band plan) and PSK Reporter was asked; in a CW or mixed contest these
  windows hold FT8 stations, so such a spot is FT8 at once - not in the list,
  not to port 10000, not yellow. In an SSB contest it stays SSB and PSK
  Reporter decides, as before. (The other FT8 / FT4 windows - 3573, 7047.5,
  14074 ... - were already FT8 for unmarked spots.)
- Traffic console: every spot POUNCer sends to its cluster server (port
  10000, N1MM's Telnet window) is now a line of its own, source
  **server >**, so you can check what N1MM really gets. (Until now only the
  spots kept out or held were listed.)
- A person's spot (no `-#`) is no longer yellow while the **Cluster** source
  is off: POUNCer takes no people's spots then - neither into the list nor
  to port 10000 (e.g. `DX de UT4VL: 7074.0 YO2CK` with Spots: Telnet only).

## v0.7.210 — 2026-11-17 — PSK Reporter timing in the log; Mac again

- pouncer.log notes how long each PSK Reporter answer took ("PSK Reporter:
  K1ABC on FT8 7074.5 - answer after 34 s", or "no FT8 / FT4 report in 120 s")
  and every 15 min a summary - "12 answers, median 34 s, 90 % within 75 s,
  slowest 110 s; 3 without one" - to tune the waits (2 min watch, 2.5 min in
  the traffic console).
- **A wider filter fills the list at once:** POUNCer remembers every spot of
  the last 15 min, also the ones the filters kept out. When you widen the
  Spotters or Spotted filter (e.g. to ww), those that pass now come straight
  into the list instead of waiting for new spots ("filter widened: N spots of
  the last 15 min brought back" in pouncer.log).
- GitHub: a **Delete old releases** workflow keeps the newest 3 versions (+
  warmup, screenshots) and deletes the older ones with their tags - after each
  release build, or by hand with a dry run. No .bat needed any more.
- macOS builds are back on this release.

## v0.7.209 — 2026-11-17 — PSK Reporter decides FT8-frequency lines

- Traffic console: a spot labelled CW (or SSB, or with no mode) on an FT8 /
  FT4 frequency (7074, 7047.5, 14074, 14080 ... + 3 kHz) now waits for **PSK
  Reporter**: when it has him on FT8 / FT4 there, the line stays **white** -
  it is no CW spot (the list relabels it to FT8 and drops it, as before). No
  FT8 report within 2.5 min = a real CW / SSB station: yellow then. With PSK
  Reporter off, as before.

## v0.7.208 — 2026-11-16 — No yellow FT8 lines

- Traffic console: an FT8 / FT4 spot is never yellow unless FT8 / FT4 is in
  your Spots modes - also a person's spot without a mode in an FT8 window
  (e.g. `DX de W7O: 14074.4 JH8ESQ`, which POUNCer reads as FT8). Such spots
  were never in the list or on port 10000; only the colour said otherwise.
- Releases are built for **Windows only** for now (the macOS builds only when
  asked: the workflow's new `macos` input); v0.7.207 is the newest with Mac files.

## v0.7.207 — 2026-11-16 — Relay is the one switch

- Settings > Cluster server: **Relay** now decides everything, both ways.
  On = the spots go to N1MM's Telnet window **and** whatever you type in N1MM
  (Alt+P / Spot It spots, sh/dx, filters) goes on to the DX cluster. Off =
  nothing either way; a spot made in N1MM gets "*** POUNCer: spot not sent -
  Relay is off" (before it went nowhere without a word).
- The separate *Send spots made in N1MM to the DX cluster* setting
  (`[cluster] spots_out`) is gone; an old line in config.ini is ignored.

## v0.7.206 — 2026-11-16 — Backup skimmers: orange, and a switch

- Traffic console: a spot taken only because your chosen skimmers are quiet
  and the **backup skimmers** are in use (`backup_spotters`, or every skimmer
  on your continent, after `backup_after_minutes`) is **orange**; spots of
  the chosen skimmers stay yellow. So "DXCC S5" with an MM0ZBH line in
  colour is explained at a glance.
- **Settings > Spots > Disable backup spots** (`[rbn] backup_off`, off by
  default): only the chosen skimmers, always - no backup skimmers when they
  are quiet.

## v0.7.205 — 2026-11-16 — Remove WARC spots

- **Settings > Spots > Remove WARC spots** (`[rbn] hide_warc`, off by
  default): no spots on 60 m, 30 m, 17 m and 12 m - not in the list or on the
  phone, not on port 10000 (N1MM's Telnet window), not yellow in the traffic
  console. Switch it off and they show again.

## v0.7.204 — 2026-11-16 — The SPOTS light

- The first light in the row (before N1MM, Log, Team ...) is now **SPOTS**
  (was RBN) and is **green as long as one source brings spots** - "SPOTS via
  Telnet", "via RBN", "via HTTP", "via HamQTH", "via Cluster" (connected, a
  spot line in the last 2 min). Red only when no source brings any; yellow
  on hold (SSB) as before.

## v0.7.203 — 2026-11-16 — SPOTS check: READY with any working source

- Traffic console: **yellow = the spot matches your filters** - from every
  enabled source (RBN, Telnet, Cluster, HTTP, HamQTH, N1MM's spot packets):
  its spotter passes the Spotters filter (skimmers / zones, or the backups
  while those are quiet; people's spots the people rule) and its station the
  Spotted filter, and it isn't a dropped beacon. Modes, Min SNR, Hide worked
  and duplicates no longer matter for the colour (in v0.7.201 - .202 only the
  spots then in the list were yellow), so the filtering itself can be checked.

- The pre-contest check's **RBN** item is now called **SPOTS**, and it no
  longer says **NOT READY** because RBN itself isn't logged in while another
  source brings spots: one source delivering is enough - RBN, **Telnet**, the
  HTTP backup, **HamQTH** or the **Cluster** (connected and a spot line in the
  last 2 min). It reads e.g. "✓ SPOTS via Telnet"; "✗ SPOTS no source brings
  spots" only when none does.

## v0.7.202 — 2026-11-16 — Readable console legend

- Traffic console: the note "yellow = spots POUNCer shows" in the bar is in the
  normal text colour (it was yellow, unreadable on the light look's grey bar).
  The shown spot lines in the dark traffic view stay yellow.

## v0.7.201 — 2026-11-16 — Yellow spots in the traffic console

- *Tools > Traffic console*: the raw lines of the spots POUNCer shows are
  **yellow and bold** - the spot passed every filter (skimmers / zones such
  as `ZONE14, ZONE15`, Spotted, beacons, duplicates) and its station is in the
  list now (modes, Min SNR, Hide worked; any contest band). Spots from
  skimmers outside your zones, or of filtered-out stations, stay white. A
  line is looked at again for 5 s (its spot may reach the list a moment
  later). Only while the console is open - nothing extra otherwise.

## v0.7.200 — 2026-11-16 — Programs start with the N1MM Autostarter only

- POUNCer no longer starts programs: *File > Autostart*, the Autostart part of
  Settings (the page is now just **Updates**) and `[autostart]` in config.ini
  are gone. N1MM Logger+ and your other programs start with
  **N1MMautostarter.exe**.
- N1MMautostarter.exe 1.2.0: the first time (no N1MMautostarter.ini yet) it
  copies an `[autostart]` list from a POUNCer config.ini in the same folder -
  config.ini is only read. POUNCer's log notes an old list it no longer
  starts.
- No setting of POUNCer starts a program any more, so the web page's
  "autostart only in the app" exception is gone too.
- N1MM menu: "Also enter callsign in N1MM" is now called **Clicking a spot
  enters its callsign in the N1MM Entry Window** (same tick, same setting).

## v0.7.199 — 2026-11-16 — P and A icons

- POUNCer's icon is now a **P**, the N1MM Autostarter's an **A** - same blue
  tile, orange spot and waves - so the two are easy to tell apart.

## v0.7.198 — 2026-11-16 — An icon

- POUNCer and the N1MM Autostarter have an icon: a bold C on a blue tile with
  an orange spot in its mouth - in Explorer, the taskbar and the title bar.

## v0.7.197 — 2026-11-16 — A small N1MM Autostarter window

- N1MMautostarter.exe (1.1.0) has a new, small window: your programs as a
  list with a light each - grey waiting, amber starting / waiting for N1MM,
  green started, red not found or failed - and one Start and Stop.
- **Edit** shows four programs (path, delay, "wait for N1MM" switch);
  **+ Add program** goes up to eight; **More options** has the folder, the
  N1MM timing, "close when done" and "Start with Windows...".
- **Light / Dark** changes its look (saved as `look` in N1MMautostarter.ini).
  Your existing N1MMautostarter.ini works unchanged.

## v0.7.196 — 2026-11-15 — About

- *Help > About* now says "S55OO software".

## v0.7.195 — 2026-11-14 — Nicer looks

- Band chips are quieter: closed bands show in the look's own grey, open
  ones keep their colours.
- Yes/no settings in the Settings window are switches (light and dark).
- More room around the band chips and between the MyCall and Relay buttons.

## v0.7.194 — 2026-11-13 — Team settings log

- Every POUNCer of a team now tells the master which settings it runs with:
  at start, a few seconds after a Save in Settings, and every 10 minutes.
  The master keeps them in `cache\team-settings.jsonl` - the whole set the
  first time, then only what changed (old -> new), with call, IP, version
  and time. *Help > Troubleshooting > Save diagnostics* puts the file in the
  zip, so the settings operators really choose can tune the defaults.
- Private things never leave a PC: program paths, host names, logins and
  command lines are sent only as "(set)" or empty. Without a team nothing
  is sent or written.

## v0.7.193 — 2026-11-13 — HamFiles light

- New light **HamFiles** in the lights row (before Update): the country file
  (cty.dat) and the Super Check Partial list (MASTER.DTA). **Green** = both
  loaded, **amber** = one missing ("HamFiles: no MASTER.DTA" / "no cty.dat"),
  **red** = both missing ("HamFiles NOK"). With Super Check Partial switched
  off only cty.dat counts. Right after a start MASTER.DTA is still loading,
  so the light can be amber for a moment.

## v0.7.192 — 2026-11-13 — ZO mode in the View menu

- **View > ZO mode** (Ctrl+Z): the three history columns (Urgent / Medium /
  Normal) on and off without opening Settings. Saved in config.ini
  (`[ui] zo_mode`) like before; the tick follows a change made in Settings or
  on the phone's /settings page. Ctrl+Z does nothing while you type in a box.

## v0.7.191 — 2026-11-12 — Settings: help lines cut to the window on Windows

- The grey help line under each setting is now cut to the window's width
  with *more* on every PC: on Windows it could run past the right edge with
  no *more* (the font maths there differ from what is drawn, so it is now
  measured on screen). Checked once more when the window is up.

## v0.7.190 — 2026-11-12 — Settings window: pages, search, tidy rows

- **Pages on the left** instead of 10 tabs: *Display* (window, spot list,
  keys), *Alerts & history*, *N1MM & radios* (Tap -> N1MM, SO2R / SO2V, CW
  speed), *Phone page*, *Spots* (sources, backups, SSB, spotters, spotted),
  *Cluster server*, *Startup & updates* (autostart, country file & SCP,
  auto-update). All of them are on one sheet that scrolls; a page name jumps
  to it, and the page in view is lit while you scroll.
- **Search** (Ctrl+F): type "snr", "cluster", "beacon" ... and only the
  matching settings stay. Pages without a hit go grey. Esc clears the search,
  a second Esc closes the window.
- **The box or tick is right next to the name** - before, a long help text
  could push it out of the window. Clicking the name of a tick setting ticks
  it too. Sub-options ("... TCP port") are indented under their switch.
- **Help is one grey line**; *more* opens the rest, *less* closes it.
- **Settings menu**: *All settings...* (Ctrl+,) or straight to one page.
  Spotters / Spotted > *Edit the lists...* open the window at those lists.
  On the Mac the pages are in the POUNCer menu.
- The browser's /settings page shows the same pages and parts.
- Save, Discard, Restart, Ctrl+S and the "not saved yet" marks work as
  before; config.ini is unchanged. Help texts and docs name the new pages.

## v0.7.189 — 2026-11-11 — Menus grouped by what you do; shortcuts

- The menu bar is grouped by task instead of one long *View* menu:
  **File** (program, Autostart ▸) · **N1MM** (Reconnect log, Also enter
  callsign, Station test) · **View** (this window only) · **Spots** (sources,
  **Hide worked**, **Clear spots**) · Spotters · Spotted · **Tools** (summary,
  CQ zones, timeline, Phone page ▸, Alerts ▸, Traffic console) · **Team**
  (password, master, update all) · Settings... · **Help** (Versions ▸,
  Troubleshooting ▸).
- Items that can't do anything now are grey: the team items without a team,
  *Update all POUNCers* except on the master, *Don't wait for N1MM* except
  while autostart waits.
- New shortcuts: **Ctrl+H** Hide worked, **Ctrl+L** Clear spots, **Ctrl+,**
  Settings (Ctrl+M, Ctrl+T, Ctrl+Shift+D as before). Not while you type in a
  box; the F-keys still go to N1MM.
- Mac: Settings is in the *POUNCer* menu (⌘,), as Mac programs have it - a
  plain command on the menu bar is not shown there.
- Every help text, the docs and the settings hints name the new places.

## v0.7.188 — 2026-11-11 — Audit fixes (F01-F17), layout switch, faster cluster server

From S53ZO's pull requests #6 - #11 (an audit of 17 findings, each checked
before and after):

- **Keys never go to the wrong window (F01):** an F-key (transmits) or Enter
  (logs) is sent only when N1MM's Entry Window really is in front - before,
  a failed focus sent it to whatever window was there.
- **Phone page (F02, F04):** band and filter changes from a phone obey
  *phone control* too; every button is now a POST with a per-server token,
  checked against Host / Origin - another web site, a HEAD or a plain GET can
  no longer press anything. **Reload phone pages that are open** after the
  update (once).
- **Team key out of diagnostics (F03).**
- **A slow telnet client can't freeze POUNCer (F05):** the cluster server
  sends from a queue per client and drops one that stops reading.
- **Bad packets can't stop reception (F06 N1MM, F07 team).**
- **Worked status (F08, F09):** deleting one of two QSOs with a call on a band
  keeps the other one worked; AppInfo decides the open contest (a late
  contact packet from another contest no longer switches it).
- **List (F10 - F13):** ages, fading and history refresh while no spots come
  in (at most every 5 s); a clicked station keeps its row after sorting;
  Time sorts across 00:00 UTC; a bulk run list no longer overwrites the
  detailed history.
- **Team spot age (F14), autostart Stop (F15), country-file recovery after a
  bad download or a full disk (F16), quoted macOS autostart arguments (F17).**

Also:

- **Faster cluster server:** it swept its 10-minute memory of served spots on
  every spot once it held 5000+ (a contest: ~1.3 ms a spot on the window
  thread); now at most every 10 s. Test: `SweepCostTests`.

### Layout switch: no error, band chips stay

- Switching *View > Detailed layout* (clean <-> detailed) gave "window
  callback failed ... bad window path name" in pouncer.log (and the red
  error line): the band chips are rebuilt on a layout change, and the row
  they sat in still measured the old, destroyed chips - and then stopped
  laying out, so the new band chips could stay hidden. A row now forgets a
  child as soon as it is destroyed. Test: `test_flow_survives_a_destroyed_child`.

## v0.7.187 — 2026-11-11 — Country file and Super Check Partial from S53M, every Friday

- **Country file:** S53M's `cty.dat` (`https://azure.s53m.com/cors/cty.dat`,
  AD1C's standard file - the list CQWW uses) instead of N1MM's
  `wl_cty.dat` / country-files.com. Kept as `cache\cty.dat`, used at once.
- **Super Check Partial:** S53M's `MASTER.DTA`
  (`https://azure.s53m.com/cors/MASTER.DTA`, ~50 000 calls) instead of
  supercheckpartial.com's MASTER.SCP. POUNCer reads the binary MASTER.DTA
  itself (an index, then the calls); kept as `cache\MASTER.DTA`.
- **Every Friday:** both are downloaded at the first start after the most
  recent Friday 00:00 UTC and checked hourly while POUNCer runs - a PC that
  was off on Friday catches up at its next start. Only a changed file is
  downloaded ("not modified" costs a few bytes).
- N1MM's own files are used only before the first download ever (e.g. a
  first start offline). `[scp] update_n1mm` writes N1MM a normal **text**
  MASTER.SCP from the list (never the binary file); S53M's cty.dat is never
  copied over N1MM's wl_cty.dat (N1MM needs its WAE entries).
- Settings > Country file: "Download S53M's cty.dat every Friday" (the
  "every ... days" setting is gone).

## v0.7.186 — 2026-11-11 — ZO mode: three priority columns

From S53ZO's pull request #4.

- Add live Settings → Program → ZO mode: three permanent priority columns on
  desktop and browser, including phones, with counts and a separate Unknown
  section. Existing sorts operate inside groups; disabling restores the previous
  desktop layout. Historical run-share and duration-aware hours evidence drive
  Urgent / Medium / Normal, with explanations instead of departure probabilities.
  Preserve canvas pooling, browser tile reuse, controls and NEXT order.
- Apply deferred browser updates after interaction holds, even when the next
  server response is unchanged.
- ZO cards are laid out top to bottom with the real fonts: the call (wraps),
  the marks (next line when one does not fit, shortened with … when one alone
  is too wide), then the two detail lines below them - nothing leaves a card
  or overlaps at any width or font (the pull request's own test failed at
  210 - 320 px with other fonts than the Mac's). Each detail line stays on
  one line (… when too wide); if a card is still too tall the call font gets
  smaller, and at last the call goes on one line with … (Windows' wider
  fonts needed this; checked on GitHub's Windows and Mac builds).
- ZO mode is off by default (*Settings > Program > ZO mode*); everything else
  works as before.

## v0.7.185 — 2026-11-11 — Exact operating minutes for the ⚡ hours hint

From S53ZO's pull request #5.

- A station with exactly 15 minutes in a one-hour contest was stored as
  0.2 h, shown as ~12m and wrongly marked urgent. Operating hours now keep
  their exact value from the archive and from new warm-up files; old,
  rounded values stay visible but no longer drive the hours hint (the
  run-share hint still works). See [docs/URGENCY.md](docs/URGENCY.md).
- After this release the warm-up lists should be rebuilt (*Build warm-up
  list* workflow), so the hours hint has exact values again.
- Keep measured activity unrounded through archive summaries and warm-up
  builds. Exactly 15 minutes now stays at the one-hour contest threshold and
  displays as `~15m`.
- Legacy rounded caches remain readable but do not drive hours-based
  priority. New warm-up data replaces their values; desktop and browser
  preserve the rounded hour unit until precise history is available.

## v0.7.184 — 2026-11-11 — Weekly contest sessions (TTC, Mini-Test, OK1WC); duration-aware ⚡ hints

From S53ZO's pull requests #2 and #3.

- **CQWW, WPX, ARRL DX and every other contest work as before**: the
  session rules switch on only for the exact N1MM names of TTC, Mini-Test
  and OK1WC (or when chosen in *Settings > Program > Contest session
  profile*). See [docs/CONTEST_PROFILES.md](docs/CONTEST_PROFILES.md) and
  [docs/URGENCY.md](docs/URGENCY.md).
- PR #2 audit fixes: explicit reference logs load in background even when
  N1MM has another database open; session countdown stays visible in clean
  desktop layout; delayed old-band deletes and ID-less pre-edit creation
  packets no longer undo corrected contacts.

- Contest session profiles: TTC (15-minute stages), MINI40/MINI80 (10-minute
  periods), and OK1WC Memorial (one whole-hour session). Worked status resets
  at fixed UTC boundaries; weekly rounds in the same log stay separate.
- Session-wide unique-call multipliers for TTC/Mini-Test and per-band suffix
  multipliers for MWC; session totals also feed the rate and summary views.
- Desktop/browser session status and countdown, automatic list refreshes,
  and timestamp/GUID-aware Contacts reconciliation. Explicit profile override
  in Settings / config.ini for custom or unverified N1MM contest names.
- Historical opportunity hints account for contest duration: operating-hours
  threshold is 25% of the event, capped at six hours, and requires verified
  matching-contest history. Unknown durations/context disable the hours rule;
  an explicit duration override is available in Settings/config.ini.
- Desktop and browser share one classification for ⚡, sorting and alerts.
  Tooltips/help explain the evidence and avoid departure forecasts or promises
  that a station can wait. Sub-hour historical activity is shown in minutes.

## v0.7.183 — 2026-11-11 — Run-history save 3x faster

- The run-history file (`cache\runhist5.json`, 6 - 7 MB after a few
  contests) is written in one go: 93 ms instead of 321 ms. It is saved at
  most every 30 s while run lookups come in, and Python holds the window
  while it writes - a short pause in the list each time, now a third.

## v0.7.182 — 2026-11-11 — Memory leak fixed; faster list with many spots

- **Memory leak fixed.** In the contest night of 8 Nov POUNCer grew from
  140 MB to **10.6 GB** (≈1.8 GB an hour, the PC at 98 % memory) and the
  list got slow (250 - 380 ms a refresh). Cause: the row list and the tiles
  deleted and re-drew every row on every refresh, and Tk never gives back
  the memory of a deleted canvas item (~80 bytes each - thousands of rows,
  80 refreshes a minute). Now they draw **only the rows on screen** into a
  fixed set of re-used items. Test with contest traffic (3000 spots/min,
  1.5 min): 613 MB and rising before, **177 MB** now; tiles 420 → 176 MB.
  The list looks exactly the same (pixel-compared).
- **Faster with many spots:**
  - the check for the same spot from two sources (RBN + telnet + HTTP)
    cleaned its memory on every spot once over 20000 keys - 1.25 ms per
    spot, seconds a minute in heavy RBN; now at most every 10 s;
  - band of a frequency, WPX prefix and the beacon check are remembered
    (asked millions of times a minute).
  Median refresh at that load: 36 → 20 ms, while handling 60 % more spots.
- Tests: `test_rowlist.py` (items re-used, only visible rows, scrolling and
  clicks), `test_looks.py` (the same for tiles).

## v0.7.181 — 2026-11-10 — Phone / browser: two or more bands on one list

- Browser band menu: select two or more bands and show their spots together
  (*Select multiple bands*, tap e.g. 80m + 40m, *Show selected bands*).
  Selections are remembered per browser and per radio, stay active across
  band changes, and use the existing worked, mode, SNR and multiplier rules.
  Single-band, ALL bands and following the radio remain available.
- Its browser test now also runs on Windows (a CRLF checkout made a search
  in the test find nothing); a failing run shows Node's output.

## v0.7.180 — 2026-11-10 — Radio A / B badge in the lights row

- The SO2R **Radio A / B** switch moved from the sort row to the lights row,
  right after the **Update** light: a bold badge, **blue = A, orange = B**
  (like the phone page's key); click = switch. The sort row keeps its room,
  so the band numbers (160 ... 10) move up a line. Still shown only when
  N1MM reports two radios (or B is chosen).

## v0.7.179 — 2026-11-10 — Bold A / B button

- The SO2R **Radio A / B** button (shown when N1MM reports two radios) and
  its compact-mode twin are now **bold** and a point larger, so the radio
  that clicks and F-keys go to is easy to see (both looks: classic and
  modern). The phone page's A / B key was bold already.

## v0.7.178 — 2026-11-10 — macOS builds of v0.7.177

- Same program as v0.7.177 (NCDXF beacons kept out). v0.7.177's Apple
  Silicon build stopped on a timing slip in a new test (on a slow build Mac
  the background read had not started before the test added a QSO); the
  test now waits for the read. Windows users: v0.7.177 and v0.7.178 are the
  same.

## v0.7.177 — 2026-11-10 — NCDXF beacons kept out (list and port 10000)

- **Hide beacons** (`[rbn] hide_beacons`, on by default, now also in
  *Settings > RBN*) also knows the 18 NCDXF / IARU beacons (ncdxf.org):
  4U1UN, VE8AT, W6WX, KH6RS, ZL6B, VK6RBP, JA2IGY, RR9O, VR2B, 4S7B,
  ZS6DN, 5Z4B, 4X6TU, OH2B, CS3B, LU4AA, OA4B, YV5B - but only **on a
  beacon frequency** (14100, 18110, 21150, 24930, 28200, ±0.5 kHz), where
  it is for sure the beacon, also when a skimmer spots it as CQ. 4U1UN on
  14025 is a real operation and stays.
- Beacons (these, type BEACON / NCDXF, `/B` calls) are now **dropped as
  they come in**: not in the list and not served on port 10000 to N1MM's
  Telnet window (before they were only hidden in the list and still served).
- *View > Traffic console*: new group **BEACON** - one line per beacon spot
  dropped, with why. With **None** then **BEACON** ticked you see only them.
- Test: `test_beacons.py`.

## v0.7.176 — 2026-11-10 — Red error line; the N1MM log is read in the background

- **Red line at the bottom of the window** when something fails: the
  refresh, a button / timer, or reading the N1MM log - e.g.
  `Error in the refresh at 19:47z (35x since 19:30): TclError: Item 0 not
  found - click: open pouncer.log`. Until now only pouncer.log knew (the
  wrong-row click of v0.7.173 was such an error, for hours). Click it: the
  log opens and the line goes away; it comes back if the error does.
- **The N1MM log is read in a thread.** The window only starts the read and
  takes the finished result, so a big log (TK0C: thousands of QSOs, copied
  and read every change) no longer makes the window and the clicks stutter.
  A QSO logged while a read runs is read again at once; *File > Reconnect
  log* still waits for its read. 15000 QSOs: the window waited 84 ms per
  read before, now under 1 ms.
- Tests: `test_worked_background.py`, `test_tick_survives.py`.

## v0.7.175 — 2026-11-10 — Console: None / All button

- *View > Traffic console*: a **None** button after the source switches
  unticks them all at once (still counted in the chips) - then tick only
  the one to watch, e.g. **FT8**. With all off it reads **All** and ticks
  them all again.
- The filter and the Pause / Clear / Reset counters buttons are on a
  second row: with ten sources one row was wider than the window and cut
  the buttons off.

## v0.7.174 — 2026-11-10 — Console: every FT8 / FT4 spot kept out of port 10000

- *View > Traffic console* has a new group **FT8**: one line for every FT8 /
  FT4 spot POUNCer keeps out, with call, frequency, mode, spotter and why:
  - `dropped` - a feed (RBN, telnet, cluster, HTTP, HamQTH) had an FT8 /
    FT4 spot and FT8 / FT4 is not in the Spots modes: not in the list, not
    on port 10000;
  - `not served to port 10000` - an FT8 / FT4 spot that came in anyway (a
    person's cluster spot with FT8 in the comment, at 14074 ...);
  - `held` - a CW / SSB spot in an FT8 window while PSK Reporter is asked,
    then `not served: PSK Reporter has him on FT8` or `served now`.
  Type a call in *filter* to check one station. Hover the FT8 chip for the
  rules.
- **Fixed while checking this:** FT8 / FT4 spots of people from the cluster
  were served on port 10000, and a CW / SSB spot in an FT8 window went out
  at once, before PSK Reporter's answer. Now FT8 / FT4 is served only if it
  is in the Spots modes, and the FT8-window spots wait for PSK Reporter
  (up to about 2.5 min; a real CW station there is served then).
- Test: `test_ft8_exclusions.py`.

## v0.7.173 — 2026-11-09 — A click takes the station you clicked again

- In the clean row list a click on F8EXX took the station one line below.
  The list on screen was the old one while the click already used the new
  one: with a row selected, each refresh tried to select that row in the
  (hidden, empty) table, failed with "Item 0 not found" and stopped before
  the row list was redrawn. Now only the table selects in the table, and
  the row list (and tiles) are redrawn every refresh.
- The same error is what stopped the refresh before v0.7.172 - so the
  "worked station still in the list" reports came from this too.
- Test: select a row, a new spot comes on top, then every row is clicked -
  each click must give the station drawn on that line
  (`test_rows_click_after_select.py`).

## v0.7.172 — 2026-11-09 — Worked stations: find out what happens

- PA7AL logged on 40 m CW still stayed in the list with v0.7.171. To see
  why on the real PC, pouncer.log now says:
  - every QSO packet N1MM sends (`contactinfo` / `contactreplace` /
    `contactdelete` / `lookupinfo`) with call, band, mode and contest;
  - every read of the log: why (packet, files changed, 30 s), how many QSOs
    of the open contest, the newest QSO time in the log, and whether a copy
    (and how big its `-wal`) or the live file was read.
- The phone's Debug (hold a tile; `/api/explain`) shows the last read and
  the stations taken from N1MM's packets.
- **Found the real problem**: right after PA7AL was logged the window's
  refresh stopped (the phone data froze at that minute) - an error in one
  refresh step was never logged and ended the refresh loop for good, so the
  list kept PA7AL. Now the refresh always goes on, and any such error is
  written to pouncer.log with its details (also for buttons and timers).

## v0.7.171 — 2026-11-09 — Worked stations: straight from N1MM's QSO packet

- Still seen after v0.7.170: IS0AFM and G5HOW logged on 40 m CW stayed in
  the list; deleted QSOs were noticed, new ones only after a restart.
- Now the QSO is taken **from N1MM's Contacts broadcast itself** (call,
  band, mode in the `contactinfo` packet): the station counts as worked the
  moment N1MM sends it - no waiting for the log file. A deleted QSO
  (`contactdelete`) makes it needed again. Needs *Config > Broadcast Data >
  Contacts* to the address POUNCer listens on (the same as *Radio*, e.g.
  127.0.0.1:12060 - or 12061 if `[n1mm] listen_port` says so).
- The log copy now gets a new name each time (a stale index of the previous
  copy, still held by Windows, could show the old log), and pouncer.log says
  once that copies are read - or why a copy failed.

## v0.7.170 — 2026-11-09 — Fix: worked stations, the real cause

- v0.7.169 made POUNCer re-read the log after each QSO - but on Windows
  the re-read still showed the log **as it was when POUNCer started**
  (DJ9QQ logged on 40 m CW stayed in the list, even after *Reconnect log*).
  SQLite's shared index of N1MM's live log gave POUNCer's read-only
  connection an old view, although the QSO was in the `-wal` file.
- Now POUNCer reads a **fresh copy** of the log (`.s3db` + `-wal`, in its
  own temp folder) each time the log changes: SQLite rebuilds the index from
  the WAL itself and sees every logged QSO. N1MM's files are only read.
  If the copy fails for any reason, POUNCer reads the log directly as before.

## v0.7.169 — 2026-11-09 — Fix: a worked station stayed in the list

- Bug: after logging a QSO in N1MM (e.g. S55S on 40 m CW) the station often
  stayed in POUNCer's list on Windows, sometimes for up to an hour. POUNCer
  noticed a new QSO by the times / sizes of the log files - and Windows
  keeps those stale for a file N1MM holds open (Python 3.12+ reads them from
  the folder entry).
- Now POUNCer asks each log file through an open handle (current values)
  and also reads SQLite's WAL index header in `<log>-shm`, which changes on
  every commit - so a logged QSO is seen within half a second and the
  station leaves the list (or turns grey with *Hide worked* off).
- Backstop: the log is re-read every 30 s anyway (logged only when
  something changed).
- Also: when N1MM broadcasts a QSO (*Config > Broadcast Data > Contacts*,
  to 127.0.0.1:12060 - now recommended), POUNCer re-reads the log at once.

## v0.7.168 — 2026-11-09 — Phone control for all phones, from the master

- Settings > Tap -> N1MM > **Phones may control N1MM** is now a choice
  (`[web] phone_control`): **phone** = each phone's own switch (as in
  v0.7.167, off until set), **all** = every phone controls N1MM at once - no
  switch needed (it shows "on for all phones"), **off** = look only for all.
- In a team the **master's** choice counts for every POUNCer: set it once
  on the master and all PCs' phones follow (within ~2 s). Alone, or with an
  older master, a POUNCer uses its own. `true` / `false` from v0.7.167 are
  read as phone / off.

## v0.7.167 — 2026-11-09 — Phone: Control N1MM switch (look only by default)

- Phone band menu (tap the frequency): **Control N1MM (QSY, F-keys, CW)**.
  Off = **look only**: tapping a station, NEXT, the F-keys, ENTER, Spot It,
  the CW keyboard, tune and CW speed do nothing - the keys are dimmed and a
  note says how to switch it on. Remembered per phone; **off on every phone
  until you switch it on there once** - a phone lying on the table, or a
  visitor's, can't QSY or transmit by accident.
- PC side: Settings > Tap -> N1MM > **Phones may control N1MM**
  (`[web] phone_control`, on). Off = POUNCer itself refuses QSY / keys / CW /
  tune from every phone and other PC (HTTP 403), whatever the phone's switch
  says; the browser on the PC itself always can. Changes at once.

## v0.7.166 — 2026-11-09 — Take the team master role back

- When the master PC was shut down or lost the network, another POUNCer
  took over - and stayed master after the first one came back (the master
  is the one running longest). Now:
  - click the **SLAVE** badge (or *File > Become team master*): this
    POUNCer becomes the master at once, the other one a slave;
  - *File > This PC is the team master* (`[team] master = on`, off by
    default): it takes the role back **by itself** each time it finds the
    team again - after a restart or when the network comes back. Set it on
    one PC only.
- How: the POUNCer announces a start time just before everyone else's, so
  the usual election picks it - older POUNCers in the team agree too.

## v0.7.165 — 2026-11-08 — Keep N1MM's spots off the DX cluster

- Settings > Cluster server > **send spots made in N1MM to the DX cluster**
  (`[cluster] spots_out`, on by default). Off: a spot you make in N1MM
  (Alt+P / Spot It, `DX ...`) is not sent on over POUNCer's telnet
  connection - N1MM gets "*** POUNCer: spot not sent to the DX cluster";
  sh/dx and other commands still go.

## v0.7.164 — 2026-11-07 — SNR from the Telnet (azure) skimmer spots

- azure (S50DXS) writes the skimmer SNR glued to "dB" (`CW   9dB Q:9*
  Z:3,4,5,14`); POUNCer read only RBN's `9 dB`, so Telnet spots had no SNR.
  Now `9dB` (and `28WPM`) are read too: the SNR shows in the list, counts
  for Min SNR and goes out on port 10000 (`CW 9 dB`).

## v0.7.163 — 2026-11-07 — CLR BAND / CLR ALL in the top bar

- Two buttons in the top bar next to the team badge: **CLR BAND** forgets
  the spots of the band in the list (the radio's band, or the band chip
  you clicked), **CLR ALL** the spots of every band. The status line says
  how many; the phone's Undo brings them back.

## v0.7.162 — 2026-11-07 — Spotted filter (the DX)

- New menu **Spotted** next to Spotters, with the same choices but for the
  **spotted stations** (the DX): Calls (prefix: 3Y0, VP8), DXCC (JA, VK or
  Japan), Zones (3, 4, 5), Continents (NA, OC) or WW (all, the default).
  Spots of other stations are dropped at once, from every source - also not
  passed on on port 10000. Lists in Settings > Spotted (`[spotted]`); the
  line in the window shows "Spotted: ..." when it is not WW.

## v0.7.161 — 2026-11-07 — Spots and Spotters as menus

- **Spots** and **Spotters** are now menus in the menu bar instead of rows
  of buttons: Spots = RBN, Telnet, HTTP, Cluster (ticked = on, each with its
  server), the backups TelBck and HamQTH, and *The connections now…* (every
  connection, login and state in one window); Spotters = Calls / DXCC /
  Zones / Continents / WW (each with its list) and *Edit the lists…*.
- In the window one short line says what is in use - "Spots: RBN + Cluster
  Spotters: S53WW" (click = the connections) - next to MyCall | Relay.

## v0.7.160 — 2026-11-07 — Buttons: MyCall / Relay on the first row, one width

- **MyCall** and **Relay** moved to the first row, after Min SNR.
- Every Sort, Spots and Spotters button has the same width, room for six
  letters; "Telnet-bck" is now **TelBck**.

## v0.7.159 — 2026-11-07 — One Spotters filter for every source

- **Spotters: Calls | DXCC | Zones | Cont | WW** buttons in the window: one
  filter for every source - RBN, Telnet, HTTP, HamQTH and Cluster, skimmer
  spots and people's spots alike. Calls = the listed skimmers / spotters
  (S53WW; backups on your continent while they are quiet; people's spots:
  those calls' continent), DXCC = spotters in the listed countries (prefix
  or name: S5, 9A, OE), Zones = CQ zones (14, 15), Cont = continents (EU),
  WW = everyone. Hover = the list and what passes.
- **Settings > Spotters**: the mode and the lists (Calls, DXCC, Zones,
  Continents - one or many each), `[filter]` in config.ini. An older
  config.ini is taken over (calls / zones from `[rbn] spotter`, continents
  from `[ssb] spotters`).

## v0.7.158 — 2026-11-07 — Country file every 5 days

- POUNCer checks **country-files.com every 5 days** for a newer
  `wl_cty.dat` (AD1C's country file; If-Modified-Since, a few bytes when it
  is current). A newer, good file is saved in the cache folder and used at
  once; the newer of N1MM's and POUNCer's copy is used at start.
  `[cty] update_n1mm = true` also copies it into N1MM's SupportFiles.
  Settings > Country file.

## v0.7.157 — 2026-11-07 — HamQTH alone gives spots

- **HamQTH with the telnet sources switched off** is now the source itself,
  at once: HamQTH alone on = skimmer spots (through your skimmer choice) and
  cluster spots from HamQTH.com. With RBN / Telnet or Cluster on it stays
  their backup (only while that telnet is down a minute), as in v0.7.156.

## v0.7.156 — 2026-11-07 — HamQTH backup button

- **HamQTH** on the Spots line (`[rbn] hamqth_backup`, off by default): the
  backup when POUNCer's telnet connections die. Skimmer telnet (RBN /
  Telnet) down a minute -> RBN's skimmer spots from HamQTH.com's API
  (through your skimmer choice); Cluster telnet down -> HamQTH's DX cluster
  spots. Every 20 s, no login; stopped a minute after the telnet works
  again. Hover = standby / active per part. Data provided by HamQTH.com.
- The build fetches HamQTH's real APIs once and publishes the result with
  the screenshots (`hamqth-check.txt`).

## v0.7.155 — 2026-11-07 — Relay = hand out the spots (no connection of its own)

- **Relay** no longer opens a connection to the cluster for N1MM. It is now
  the switch for the cluster server's output (port 10000): on = every spot
  of the sources switched on with the Spots buttons (RBN, Telnet, HTTP,
  Cluster) goes out; off = nothing goes out.
- What N1MM sends (your `DX` spots, `sh/dx`, filters) goes over **POUNCer's
  own telnet connection** (open while Telnet or Cluster is on); its answers
  and announcements come back to N1MM. Telnet and Cluster both off: N1MM
  gets "not sent - no telnet connection".
- So there is only ever **one** connection to azure, POUNCer's - no login
  fights. The `relay` lines and "(not to N1MM)" in the traffic console are
  gone; `[cluster] upstream` is no longer used.

## v0.7.154 — 2026-11-07 — Telnet-bck button

- **Telnet-bck** on the Spots line (`[rbn] telnet_backup`, off by default):
  with RBN on and Telnet off, the telnet server (azure.s53m.com:8000,
  S50DXS) takes over when RBN has been down or silent for a minute, and
  closes again after RBN has worked for a minute. Hover = standby / active
  and why; the note next to the buttons says when it is active.

## v0.7.153 — 2026-11-07 — MyCall and Relay buttons

- Two more buttons on the Spots line for the other spot connections:
  **MyCall** (the spots-of-my-call connection, azure `<call>-77`, and the
  SPOTTED pop-up) and **Relay** (N1MM's Telnet through POUNCer to the
  cluster - the `relay` lines in the traffic console). Click = on / off,
  saved; hover = the connection behind it and its state. Relay off: N1MM
  on port 10000 gets POUNCer's spots only, no cluster connection for it.

## v0.7.152 — 2026-11-07 — Docs and lights for the Spots buttons

- Lights: **Cluster** (was "SSB cluster") and **HTTP** (was "HTTP
  backup") - grey when that Spots button is off; no "on hold" for HTTP.
- Docs brought up to date with the four Spots buttons: README (lights table,
  traffic console, cluster server, config tables), docs/SYMBOLS.md (lights,
  the buttons), docs/OVERVIEW.md, config.ini.

## v0.7.151 — 2026-11-07 — Spots: RBN | Telnet | HTTP | Cluster, each on / off

- **The Spots buttons are switches now**, each on or off on its own:
  **RBN** (reversebeacon.net), **Telnet** (azure's skimmer spots), **HTTP**
  (RBN over HTTP) and the new **Cluster** (the DX cluster's spots of people,
  every mode). Whatever is on goes into POUNCer and out on port 10000; the
  same spot from two sources counts once. Only what you switched on is
  used - nothing takes over when a source is down (for now). `[rbn] sources
  = rbn,cluster` (default; an older `source = ...` is taken over + Cluster).
- **Hover over a button**: the connection behind it - server and port,
  login, filter and its state now.
- Telnet and Cluster on the same node share **one** connection (one login);
  with N1MM on the relay it is the relay's.
- Relay: the cluster's spots of people reach N1MM only with Cluster on;
  skimmer spots always from POUNCer's switched-on sources.
- The SSB cluster no longer switches by the radio's mode - the Cluster
  button decides (`[ssb] mode` is only read from an older config.ini).
- Removed: the automatic RBN <-> telnet backup and the HTTP fallback.

## v0.7.150 — 2026-11-07 — Relay: no login war

- When the node throws the relay out because **another** connection logged
  in with the same call ("Reconnected as S55OO at ..., this instance is
  disconnected"), POUNCer tells N1MM so and waits 2 minutes before logging
  in again, instead of throwing the other one out after 10 s (they kept
  throwing each other out). The log says it too.
- Traffic console: cluster skimmer lines the relay keeps back from N1MM
  are marked `(not to N1MM)`.

## v0.7.149 — 2026-11-07 — N1MM gets the skimmer spots you chose; HTTP fixed

- **Relay: N1MM's skimmer spots follow Spots: RBN | Telnet | HTTP.** The
  cluster's own skimmer spots (`DX de S53WW-#:`) are no longer passed on to
  N1MM - it gets them from POUNCer, from the chosen source and with
  POUNCer's skimmer choice (S53WW, backups while it is quiet). Spots of
  people, announcements, prompts and answers still pass through.
- **Fix (v0.7.148): the HTTP feed never started** - neither with the HTTP
  button nor as the backup (an attribute name clashed with Python's
  thread; it then looked "down" after 2 minutes). Now covered by a test with
  the real feed.
- **Fix:** with Spots: HTTP the telnet connection could still log in when
  standby came during a connect; it now checks standby (and the relay's
  shared login) after connecting and while reading.

## v0.7.148 — 2026-11-07 — Spots: RBN | Telnet | HTTP

- **Fix (v0.7.147):** while the CW feed shared N1MM's login through the relay,
  POUNCer took it for "telnet down" and started the HTTP backup after a
  minute. The shared login now counts as working (light "RBN via N1MM's
  login").
- **HTTP button** next to RBN and Telnet (`[rbn] source = http`): the HTTP
  feed is the first choice and runs all the time; the telnet connection
  waits on standby (no login) and connects only while HTTP doesn't answer
  for 2 minutes ("using RBN - HTTP down"). The note "using HTTP - telnet
  down" shows when HTTP stands in for RBN / Telnet.

## v0.7.147 — 2026-11-07 — One login on the cluster for N1MM and POUNCer

- With N1MM connected through the relay, POUNCer's own connection to the
  same node with the same call (the CW feed on *Spots: Telnet*, the SSB
  cluster) threw N1MM out and back ("Reconnected as S55OO ..., this instance
  is disconnected" / "the connection to azure.s53m.com:8000 was lost"). Now
  POUNCer closes its own and reads the relay's lines - one connection for
  both. When N1MM disconnects, POUNCer connects itself again. The
  spots-of-my-call feed (`<call>-77`, its own login) is not affected.

## v0.7.146 — 2026-11-07 — No 5-minute empty list when the own skimmer is off

- At start, if your skimmer (`[rbn] spotter`, S53WW) hasn't spotted at all,
  the backup skimmers (your continent / `backup_spotters`) are used after
  **90 s** instead of 5 minutes. Once it has spotted, a quiet spell still
  waits `backup_after_minutes` as before. (Found on TK0C's G4 PC: S53WW
  silent, the list stayed empty for 5 minutes after a restart.)

## v0.7.145 — 2026-11-07 — FT8 / FT4 out of the CW list (PSK Reporter)

- A **CW spot in an FT8 / FT4 window** (3573, 3575.5, 7047.5, 14074, 14080,
  21074, 21140, 28074, 28180 ... dial + 3 kHz) - a skimmer's false decode or
  an FT8 spot with "CW" in its comment - is checked with PSK Reporter (MQTT,
  that one call, 2 minutes), like the 40 / 160 m SSB check. FT8 / FT4 reports
  of him there = the spot leaves the CW list; none = a real CW station (those
  windows are busy in a CW contest), it stays, and its alert is not delayed.

## v0.7.144 — 2026-11-07 — PSKR hover: when FT8 is excluded

- The **PSKR** hover in the traffic console lists when POUNCer asks PSK
  Reporter (MQTT), when a spot is taken for FT8 without asking, and when
  your own radio on USB counts as SSB.

## v0.7.143 — 2026-11-07 — Traffic console: hover explains each source

- **Hover over RBN, TELNET, SSB, HTTP, N1MM, TEAM, WEB, PSKR or SERVER** in
  the traffic console (the switch or its dot): a pop-up says what that
  source is and what POUNCer monitors with which settings now - server and
  port, login call, CW source, own skimmer, min SNR, SSB mode / spotters,
  N1MM listen address, team role / peers / password set or off (never the
  key), phone page address, cluster server port, clients and relay target -
  plus why it is quiet and how many lines came.

## v0.7.142 — 2026-11-07 — Cluster relay for N1MM; SSB cluster only on USB / LSB

- **Cluster relay** (*Settings > Cluster server*, `[cluster] relay = true`,
  the default while the server is on): N1MM's Telnet window connects to
  POUNCer and still gets its real cluster. POUNCer connects through to
  `[cluster] upstream` (empty = the `[ssb]` host:port, azure.s53m.com:8000)
  in N1MM's call and passes everything both ways - the cluster's spots,
  announcements and prompts to N1MM, N1MM's `DX` spots and commands to the
  cluster - and adds POUNCer's own spots in between (never one N1MM just got
  from the cluster, never in the middle of a cluster line). Cluster
  unreachable: a `*** POUNCer:` note, POUNCer's spots only, retried every
  minute. `relay = false` = POUNCer's spots only, read-only (v0.7.141).
- **N1MM's spot broadcast is ignored while N1MM is connected through the
  relay**: POUNCer reads the same cluster stream straight from the relay and
  uses it as its SSB source (one login on the cluster, as before).
- **SSB cluster only while a radio is on USB / LSB** in N1MM (`[ssb] mode =
  auto`): a team master no longer keeps it open for nothing - only while
  another station's radio is on USB / LSB (each POUNCer now says so in its
  team hello) - and it closes a minute after the last radio leaves USB / LSB
  (was 15 minutes).

## v0.7.141 — 2026-11-07 — POUNCer as a DX cluster; Runs explained

- **POUNCer as a DX cluster** (*Settings > Cluster server*, off by default):
  N1MM's Telnet window connects to this PC on **TCP 10000** and gets every
  spot POUNCer collects (RBN / telnet, SSB cluster, HTTP backup, team) as
  standard `DX de` lines. Spots that came from N1MM are never served back,
  and POUNCer ignores its own spots coming back through N1MM - so it doesn't
  mistake them for N1MM's SSB spots and close its own SSB cluster. Read-only,
  up to 10 clients, `sh/dx` / `bye`; firewall rule with *File > Allow POUNCer
  in Windows Firewall…*; traffic console group **SERVER**.
- **Hover over Runs** (clean layout): a pop-up explains `R26% ~18h` for that
  station - % of its QSOs made running in its past logs of this contest, the
  hours on the air, a reconstructed log (*), and what it means (⚡ rare runner:
  work it now; a regular runner usually stays).

## Docs — 2026-11-07 — which VPN for the team

- README *Several POUNCers (team)*, docs/NETWORK.md and config.ini: which
  VPNs carry the team's broadcasts (ZeroTier, OpenVPN TAP) and which need
  `[team] peers` (Tailscale, WireGuard, OpenVPN TUN); WireGuard AllowedIPs;
  the VPN adapter must be Private for the firewall rules.

## v0.7.140 — 2026-11-07 — Firewall button, team password, safer updates

From N1MMPingPong (same author):

- **File > Allow POUNCer in Windows Firewall…**: adds the inbound rules for
  the phone page (TCP 8080) and the team (UDP 12079), private and domain
  networks, with one administrator prompt. Checked at start - the menu then
  reads "Windows Firewall: POUNCer allowed ✔".
- **Firewall hint**: when the team should be there but no other POUNCer is
  heard for 30 s, the check line says "Team: no other POUNCer heard –
  firewall?".
- **File > Team password…** (optional): team messages signed with
  HMAC-SHA256 and a time stamp; unsigned, wrong, changed or over 5 min old
  ones are ignored. Only a key from the password is stored. Off by default.
- **Two checksums for updates**: each release has a `SHA256SUMS.txt`; an
  update is installed only if it and GitHub's own record agree with the file.
- **Help > Switch version…**: install any published version, newer or
  older, checked the same way; the running one is kept in `versions\`.
- The network addresses (top bar, QR codes) come straight from Windows
  instead of running `ipconfig` every minute (`ipconfig` stays the fallback).

## v0.7.139 — 2026-11-07 — QR code for the phone page

- **Phone page QR code**: click the address in the top bar (or *View > Phone
  page QR code…*) - a window with one QR code per address, **LAN** and
  **ZeroTier** (when this PC is on ZeroTier). Scan it with the phone's camera
  and the page opens, no typing. Click a code to open the page in this PC's
  browser; Esc closes. The same approach as N1MMPingPong's phone lamp (same
  small QR encoder, standard library only).
- Every build checks the codes with a real QR reader (OpenCV): each must read
  back exactly its address, or nothing is built or released.

## v0.7.138 — 2026-11-07 — TELNET in the traffic console

- The traffic console has a **TELNET** group (own switch, dot, counter and
  colour): the CW spots while they come from the telnet server (*Spots:
  Telnet*, or RBN down), with the login and commands sent, and the
  spots-of-my-call connection (before: under RBN / SSB). When the CW feed is
  on RBN the group says why it is quiet: "CW spots from RBN now (Spots:
  Telnet to switch)".

## v0.7.137 — 2026-11-07 — Spots: RBN | Telnet button

- **Spots: [RBN] [Telnet]** next to Min SNR: one click switches where the CW
  spots come from - RBN (telnet.reversebeacon.net) or the telnet backup
  (azure.s53m.com:8000, the same skimmer spots) - **at once**, and it is
  saved (`[rbn] source`, also in Settings > RBN). The other one still takes
  over automatically while the chosen one is down ("using Telnet - RBN down"
  beside the buttons) and the chosen one is tried again every 10 minutes.
- In a team only the master is connected: a slave's click asks the master
  (team message `src`), and every POUNCer's buttons show the master's choice
  ("master's choice").
- Hidden when no telnet server is set (`[rbn] backup_host` empty).

## v0.7.136 — 2026-11-05 — No sorting by WPM

- The **WPM** column is still shown, but clicking its heading no longer sorts
  (in both layouts) - the speed says nothing about whom to call first. An old
  `[ui] sort = wpm` in config.ini starts sorted by SNR.

## v0.7.135 — 2026-11-05 — Clean window layout

- **New clean layout** (the default; *View > Detailed layout* brings back
  every status line and the old table, `[ui] layout`):
  - **one row of lights** - only the connections that are on - and **one
    sentence** when something is wrong ("✗ Log: N1MM Logger.ini not found
    (+1 more) – click: details"); the check items, the N1MM / RBN / Log lines
    and the long rate line only on that click (or in the detailed layout);
  - **band chips and the rate on the Sort row** (`20 · 7M`, `Rate 84/h ·
    1234 Q 345 M`), the phone address only in the top bar;
  - the **frequency twice as big**, `20m · CW · 28 WPM` beside it;
  - the **spot list as readable rows**: the call big and bold, the rest
    small and quiet; colour only where it means something (new mult: red call
    + M / MM tag, worked: grey row, DX: warm tint, tuned: blue frame);
    **Runs** (R84% ~23h, ⚡ rare runner) and **Age** (since the last spot)
    columns; Mode / Type only when they say something. Click a heading to
    sort, a row to QSY and call; arrows + Space as before.
- **Mult** sort button (new multipliers first) next to Time / Freq / SNR.
- The build takes screenshots of the window on Windows (both layouts) so
  the look can be checked before a release.

## v0.7.134 — 2026-11-05 — Address next to the frequency

- The top bar shows this PC's address with the phone page's port next to
  the frequency: **ZeroTier 10.66.66.5:8080**, or **LAN 192.168.1.20:8080**
  when ZeroTier doesn't run (re-checked every minute, so it switches when
  ZeroTier comes up). Click it to open the phone page. With the phone page
  off: the IP only, "(phone page off)".

## v0.7.133 — 2026-11-05 — N1MM Autostarter

- **N1MMautostarter.exe** (new, on every release): POUNCer's autostart as a
  small program of its own, for PCs without POUNCer. Program 1-8 (Browse,
  arguments, start after, wait for N1MM) and a folder; N1MM first and the
  rest when it is up; already running programs are not started again; a 5 s
  countdown with Stop at start; *Close when everything is started*; a button
  for the Windows Startup folder. Settings in `N1MMautostarter.ini` (the same
  keys as POUNCer's `[autostart]`), a log in `N1MMautostarter.log`.
- "N1MM is up" = its first broadcast on UDP 12060 (listened to only while
  waiting, never taken from another program), or N1MM running for 30 s.

## v0.7.132 — 2026-11-05 — N1MM port hint follows the setting

- The window's "no radio info" hint names the port POUNCer really listens on
  (`[n1mm] listen_port`, e.g. 12061), not always 12060.
- README *N1MM Logger+ setup* and the config.ini comment explain how to give
  POUNCer its own port (`listen_ip = 127.0.0.1`, `listen_port = 12061`) when
  another program uses 12060, and which N1MM Broadcast Data lines get the
  second address.

## v0.7.131 — 2026-10-22 — Watched calls removed

- **Watched calls** (`[ui] watch_calls`, v0.7.123) removed - it was there to
  test the SPOTTED pop-up with real traffic (S9R). SPOTTED is again only for
  spots of **your** call by a person. A `watch_calls =` line left in your
  config.ini is simply ignored.

## v0.7.130 — 2026-10-22 — Autostart only in the app

- **Autostart can be changed only in POUNCer's own Settings window** (the
  exe) - never from the browser's settings page, not even with
  `[web] remote_settings = true`. The page shows Program 1-8, the folder and
  the other autostart settings read-only, with a note. A change sent to the
  web server anyway is refused (and logged). Before, a hidden request from a
  web page opened on the PC could have pointed the autostart folder or a
  program at something else.
- Security note on the phone help page (own LAN / private ZeroTier only).

## Docs — 2026-10-22 — security note

- README **Security: use it on your own network only**: POUNCer trusts every
  device on its network (phone page, team, N1MM port have no login; team
  messages are not signed) - own isolated LAN or private ZeroTier only, never
  forward its ports or run it on a shared network; how to lock it down if you
  must; the known web-request issue until it is fixed. Short notes in
  docs/NETWORK.md, config.ini (`[web]`, `[team]`) and the phone help page
  (from the next release).
- Example addresses in the docs, config.ini and tests changed to 10.66.66.x.

## v0.7.129 — 2026-10-22 — Internet down: one clear message

- **Red bar "⚠ Internet down since 12:03 (14 min)"** in the window (and on the
  phone) when this PC has no internet - one answer instead of every feed
  failing on its own. Checked every 30 s with a plain connect to 1.1.1.1 /
  8.8.8.8 / 9.9.9.9 (nothing sent); down after two rounds without an answer.
- The **last spots stay in the list, greyed out**, instead of ageing out to
  an empty list; spots from the team master or N1MM still come in colour.
- **Quiet reconnecting:** a connection error is logged the 1st and then
  every 10th time in a row ("connected again after 37 failed tries").
- **Internet back:** a green "✔ Internet back after 14 min" for 8 s, and every
  feed (RBN, SSB cluster, self-spot feed) reconnects at once instead of after
  its backoff of up to a minute.
- `[ui] internet_check` (Settings > Program), on by default.

## v0.7.128 — 2026-10-22 — No freeze on a click, less CPU

- **No more 2-3 s freeze on a click / tap:** the window keeps drawing while
  POUNCer waits for N1MM to report the new frequency (the wait was a sleep in
  the window's own thread). Same order as before - QSY, wait for N1MM, wipe,
  call in, check. A new click while the last one still waits replaces it.
- **Less CPU:** the phone page's lists are built every half second only while
  a phone has the page open (asked in the last 20 s), else every 5 s - about
  half of each refresh when no phone looks. (Your PC's perf log: POUNCer
  itself was ~4 % of one core, ~1 % of the PC; most of the CPU there is N1MM
  and other programs.)
- **CW speed pop-up** placed like the SPOTTED pop-up (on one PC Windows kept
  that kind of window off screen) and checked 150 ms later.
- **Self-spot feed filter check:** pouncer.log shows the node's answer to
  `accept/spots call <call>` and says once per connection whether the node
  really applies it ("the node filter works" after 10 min with only your
  call, or a warning after 20 spots of other calls). The sent command also
  shows in the traffic console.
- Help messages about `versions\` fixed (a Python warning).

## v0.7.127 — 2026-10-22 — Update the team, keep old versions

- **Help > Update all POUNCers in the team** (team master only): every
  POUNCer in the team gets the newest version from GitHub and restarts into
  it. Works on PCs running v0.7.127 or newer (older ones ignore it).
- Each update from v0.7.127 on keeps the exe it replaces in `versions\`
  (the last 3). **Help > Go back to the previous version** puts the newest
  kept one back and restarts.

## v0.7.126 — 2026-10-22 — SPOTTED for 3 s

- The SPOTTED pop-up and its yellow bar show for **3 seconds** (were: until
  clicked). The status line keeps the last one, the log has them all.

## v0.7.125 — 2026-10-22 — SPOTTED on the PC on that band

- The SPOTTED pop-up (and its yellow bar and sound) only on the PC whose
  radio is on the spot's band - S55OO spotted on 20 m pops up at the 20 m
  station; the others log it and show it in the status line. Every PC still
  gets it from the master. No radio info yet = pop-up anyway. Watched calls
  pop up on every band. `[ui] self_spot_band_only` (Settings > Program).

## v0.7.124 — 2026-10-22 — SPOTTED bar in the window

- **SPOTTED** also shows as a **yellow bar inside the window** under the top
  bar, until clicked (5 min at most) - on one PC Windows did not draw the
  floating pop-up at all (the log said it was shown; a screenshot showed
  nothing). The likely cause, found by the Windows test: the pop-up's new
  place took effect only later, so it could stay at its hiding place off
  screen. It is now moved at once, checked 0.15 s later and placed again if
  it isn't there (logged, with where it really is).

## v0.7.123 — 2026-10-22 — watched calls

- `[ui] watch_calls` (Settings > Program, e.g. `S9R`): the SPOTTED pop-up for
  **every** spot of these calls - skimmer spots too, once per spotter and
  frequency in 15 min, "(watched call)". A DXpedition you need, or a test of
  the pop-up with real traffic. Through the team like your own call.

## v0.7.122 — 2026-10-22 — pop-up diagnostics

- The alert / SPOTTED pop-up logs where it was shown (position, size, the
  window's state and place, the screen) - or why it could not be made or
  shown (it was silent before). To find why one PC shows no pop-up.

## v0.7.121 — 2026-10-22 — SPOTTED on the master too

- **Fix:** a spot of your call that came into the master's list (e.g. with
  the last spots after its SSB cluster login) was passed to the slave, which
  showed the pop-up - but the master didn't check its own list. Now every
  spot reaching the list is checked (up to 15 min old), on the master too.
- A spot of your own call is no longer a row in your spot list; the master
  passes the pop-up to the team instead of the spot.
- A slave takes the master's word whose call it is, even if its own N1MM
  names another station call.

## v0.7.120 — 2026-10-22 — SPOTTED pop-up stays

- The SPOTTED pop-up stays until you click it (5 min at most) - 8 s like the
  rare-CQ alert was easy to miss (it was shown, the log says so).
- Connection errors in the log name the connection and the server
  ("self-spot connection error (azure.s53m.com:8000): ..."), not always "RBN".

## v0.7.119 — 2026-10-22 — spots-of-my-call login <call>-77

- The spots-of-my-call connection logs in as **`<call>-77`**
  (`[ssb] self_spot_ssid`). In a team only the master logs in (one -77 on the
  node) and passes a spot of your call on to the other POUNCers, which show
  the SPOTTED pop-up too.

## v0.7.118 — 2026-10-22 — your call straight from N1MM

- Your call (SPOTTED pop-up, its node filter, "my call" everywhere) is now
  first N1MM's current station call from its radio info (`<mycall>`), then
  the open log's station call, then N1MM's ini - never fixed. Open a TK0C log
  and the spots-of-my-call connection follows with `accept/spots call TK0C`.

## v0.7.117 — 2026-10-22 — SPOTTED pop-up: its own filtered connection

- N1MM never passes on spots of your own call (tested: another station's
  spot of S55OO showed in N1MM's Telnet window, no `<spot>` came). POUNCer
  now keeps a small cluster connection of its own for them: login
  `<call>-<2..9>` (its own SSID per PC, never N1MM's), and after login the
  node filter `accept/spots call <call>` so the node sends **only spots of
  your call**. `[ssb] self_spot_host` (azure.s53m.com), `self_spot_port`
  (8000), `self_spot_filter`; empty host = off. "self-spot" in the traffic
  console.

## v0.7.116 — 2026-10-22 — N1MM spots with a decimal comma

- **Fix:** on a Windows with a decimal comma (Slovenian and most of Europe)
  N1MM sends `<frequency>21035,56</frequency>` - POUNCer dropped every such
  spot (only whole-kHz ones like 14245 got through), so SSB spots from N1MM
  were few and POUNCer kept falling back to its own cluster. Read now.
- SNR from N1MM's skimmer comments like "CW 6DB" (one word, capitals).

## v0.7.115 — 2026-10-22 — Settings: Save button, change log

- The settings window writes **nothing until Save** (top right, Ctrl+S):
  changed rows say "changed - not saved yet", the button counts them,
  **Discard** puts them back, closing with unsaved changes asks.
- Every saved setting is logged: "setting changed: Skimmers (rbn.spotter):
  'S53WW' -> 'TK0C' [after a restart]" - from the window, the phone's
  settings page and the View menu; a refused value too.

## v0.7.114 — 2026-10-22 — SPOTTED pop-up on team slaves

- **Fix:** a team slave gets its SSB spots from the master, and those were
  not checked for your call - no SPOTTED pop-up on a slave. Now they are.
- Every spot of your call is logged ("spot of my call: S55OO by DL1ABC on
  7197.0"), pop-up or not, so the log shows whether it arrived.

## v0.7.113 — 2026-10-22 — PSK Reporter check in SSB contests too

- **Fix:** with an SSB contest open (CQWW SSB) a spot like ZL4AS on 7074.0
  stayed SSB without asking PSK Reporter - and set off the rare-CQ alert.
  The check now runs in SSB contests too (it only ever confirms FT8 / FT4; a
  real SSB station stays), and the alert for such a spot waits 30 s for the
  answer.

## v0.7.112 — 2026-10-22 — PSK Reporter check: 40 / 160 m only, stops early

- The FT8-or-SSB check runs only on **40 m (7074 - 7077)** and **160 m
  (1840 - 1843)** - no longer on 6 m.
- A watched call is dropped at **the first FT8 / FT4 report** near the spot
  (was: always 2 minutes) - a confirmed FT8 station costs a few KB.

## v0.7.111 — 2026-10-22 — FT8 or SSB? PSK Reporter decides on 40 m

- FT8 / FT4 windows **below** the SSB segment (14074, 21074, 28074, 3573 ...):
  a spot there - or the radio on USB there - is FT8 / FT4, not SSB (N1MM often
  marks FT8 spots "USB").
- **7074 - 7077** (also 1840 - 1843 and 6 m) is **inside** the SSB segment and
  contesters work SSB there too: a spot without "FT8" / "SSB" in it stays SSB,
  and POUNCer asks **PSK Reporter** about that **one call** for 2 minutes
  (MQTT, only his reports, not the whole feed). FT8 / FT4 reports of him
  within 3 kHz = the spot is FT8 / FT4 and leaves the SSB list. Not in an SSB
  contest. `[ssb] pskreporter` (Settings > SSB); the traffic console shows it
  as PSKR. A radio on USB at 7074 - 7077 is "on SSB" only in an SSB contest.

## v0.7.110 — 2026-10-22 — docs brought up to date

- README (at a glance, View menu, team, configuration table with the new
  keys), OVERVIEW (v0.7.109), SYMBOLS (check items in their own colours,
  Skimmer check, rate line, SPOTTED pop-up, station test, traffic console),
  NETWORK (RBN not connected on SSB / team, SSB cluster on hold while N1MM
  sends, team `cw`), ARCHITECTURE (new modules) and the phone's help page
  (SSB from N1MM, no RBN in an SSB contest, the Skimmer warning).

## v0.7.109 — 2026-10-21 — station test, ★ own skimmer, rate line, SPOTTED pop-up

- **Station test** (View menu): per radio QSY 0.1 kHz up and back (no TX)
  with N1MM's response time, then a test call into the empty callsign box,
  read back and cleared. Runs in the background; result in a small window.
- **★ in the Spotter column**: your own skimmer (first in `spotter`) heard
  this station in the last 10 min - when other skimmers / zones are listed.
- **Rate line** under the lights: rate (10 min as /h, last hour), QSOs and
  mults in total and per band (+ new this hour), from the log every 30 s.
  `[ui] rate_line`, View menu.
- **SPOTTED pop-up**: your call spotted on a DX cluster by a person (not a
  skimmer): "SPOTTED: S55OO by DL1ABC on 14025.0". Self-spots show too
  (marked) for testing. `[ui] self_spot_alert`.
- The light dots are drawn circles now (sharp at any scaling, any font).
- New window screenshot in the README.

## v0.7.108 — 2026-10-21 — stream lights: green / yellow on hold / red

- Lights: **green** = this stream works, **yellow** = on hold (ready, not
  needed now), amber = connecting, **red** = connection problem. RBN on SSB
  and the SSB cluster while N1MM's spots are used are yellow now (were grey /
  green). New lights **HTTP backup** (yellow while RBN telnet works, green
  when it delivers, red when nothing comes) and **N1MM spots** (green = used
  for SSB, yellow = sending but not used, red = stopped).
- Amber (connecting) is more orange now, so it can't be mistaken for yellow.

## v0.7.107 — 2026-10-21 — N1MM takes over at its first spot

- POUNCer's own SSB cluster closes as soon as **the first spot from N1MM**
  arrives (was: after a minute with 3 spots). After a fallback (N1MM quiet
  20 s) the own cluster stays at least a minute (was 5), then N1MM again.

## v0.7.106 — 2026-10-21 — time on every spot

- **Fix:** spots from N1MM (SSB via N1MM) and cluster spots without a time
  had an empty **Time** column (and sorted last by time). They now show the
  UTC time POUNCer received them.

## v0.7.105 — 2026-10-21 — N1MM hand-over on a quiet band

- **Fix:** on a quiet band (N1MM's spots often more than 20 s apart) POUNCer
  kept its own SSB cluster although N1MM was sending: every 20 s pause
  restarted the minute it waits before handing over. Now N1MM takes over
  after a minute with at least 3 of its spots, pauses allowed.
- Falling back stays at 20 s without an N1MM spot; on a slow band (usual
  gap over 5 s) 4 x the usual gap, so a quiet evening doesn't switch back
  and forth. The log line says how long N1MM was silent.

## v0.7.104 — 2026-10-21 — own SSB cluster back sooner

- When N1MM stops sending spots, POUNCer's own SSB cluster comes back after
  **20 seconds** (was 5 minutes) and stays at least 5 minutes before N1MM's
  spots are used again - no switching back and forth on a quiet band.

## v0.7.103 — 2026-10-21 — skimmer offline warning, reset counters

- Check line **Skimmer** (amber, ⚠ on the phone): a skimmer listed in
  `spotter` (S53WW, TK0C) has sent nothing for 3 min while RBN works -
  "TK0C sends nothing (4 min) - skimmer offline or its connection down".
  `[rbn] skimmer_quiet_minutes` (Settings > RBN).
- Traffic console: **Reset counters** button.

## v0.7.102 — 2026-10-21 — no RBN for an SSB team

- **SSB contest** open in N1MM (CQWWSSB, CQWPXSSB, ARRLDXSSB ...): RBN is
  not started at all (before: after a minute on SSB).
- **Team**: each POUNCer tells the others whether it needs RBN (a radio on
  CW, not an SSB contest). The master connects only while one does - the
  whole team on SSB = no RBN on any PC; one goes to CW = back at once. The
  slaves' light shows "RBN paused" too. (A paused master stays master.)

## v0.7.101 — 2026-10-21 — traffic console: dots, new lines below

- A **coloured dot per source**: green = lines now, amber = quiet 5 s,
  red = quiet 30 s, grey = quiet for a known reason (RBN paused on SSB, SSB
  from N1MM ...). "quiet" shows after 5 s (was 30 s), in seconds up to 2 min.
- Scrolled up: a blue bar "**n new lines below - click to follow**".
- Safety net: an error while showing a line is written into the view and
  the console keeps running (before, its refresh could stop for good).

## v0.7.100 — 2026-10-21 — traffic console tells why a source is quiet

- A line under the source switches: lines per source, **hidden**, **quiet
  for** how long and **why** - "RBN paused - every radio on SSB", "SSB spots
  come from N1MM", "via the team master", "backup off - RBN telnet works".
  On SSB RBN sends nothing (paused since v0.7.95), which looked like the
  console stopped after switching RBN off and on.
- Switching a source off / on leaves a marker line in the view.

## v0.7.99 — 2026-10-21 — several skimmers, whole CQ zones

- `[rbn] spotter` takes a **list**, all used together: callsigns (prefix:
  `TK0C` = TK0C-1, TK0C-2 ...) and **whole CQ zones** (`ZONE14` = every
  skimmer in zone 14, by the country file). E.g. `TK0C, IT9ABC, ZONE15`:
  your own skimmer plus near ones that keep hearing while your own
  receivers are deaf from your transmitter. Backup skimmers only when all
  of them are quiet for 5 min. Settings > RBN > Skimmers.

## v0.7.98 — 2026-10-21 — SSB spots from N1MM

- When N1MM sends its spots (Broadcast Data > **Spots**, 127.0.0.1:12060),
  POUNCer takes the **SSB spots from N1MM** after a minute and closes its own
  DX cluster connection - no second telnet for the same spots. Light "SSB
  via N1MM". 5 minutes without a spot from N1MM = its own cluster again.
  CW keeps the RBN feed. `[ssb] use_n1mm_spots = auto` / `off` (Settings > SSB).

## v0.7.97 — 2026-10-21 — check line: a colour per item

- The window's check line colours **each item on its own**: red = not
  working, amber = check, green = OK. With N1MM closed only N1MM (and the
  NOT READY word) is red; RBN, SCP, cty ... stay green. (It was all red.)

## v0.7.96 — 2026-10-19 — table back, traffic console

- The window's spot list is the **table in small fonts** again (as up to
  v0.7.92) - clickable rows, columns, sorting. Tiles stay in View > Spot
  list as tiles (Ctrl+T, `[ui] spot_tiles`, now off; the old `tiles = true`
  is not read). The phone page is unchanged.
- **Traffic console** (View > Traffic console, Ctrl+Shift+D): raw lines of
  every source - RBN, SSB cluster, HTTP feed, N1MM UDP in / out, team, phone
  page requests - with source switches, a filter word, Pause and Clear. Only
  works while open; closed it costs no CPU.

## v0.7.95 — 2026-10-19 — RBN paused on SSB

- While **every radio is on SSB / AM / FM** for a minute, the RBN
  connection is closed (SSB spots come from the DX cluster); it comes back
  **at once** when a radio goes to CW. Light "RBN paused" (grey), check line
  "paused - radio on SSB". Not while other team POUNCers use this one's feed.
  `[rbn] pause_on_phone` (on) / Settings > RBN.

## v0.7.94 — 2026-10-19 — phone page fixed

- **Fix:** the phone / browser page stayed at "connecting..." since v0.7.92:
  an apostrophe in a text of the Debug sheet ended a JavaScript string, so
  the whole page script stopped. A new test checks every page's script with
  Node (`node --check`) so this can't ship again.

## v0.7.93 — 2026-10-19 — modern look

- **Sharp text** at 125 / 150 % Windows display scaling: POUNCer is now DPI
  aware (it was stretched by Windows and looked blurry); sizes scale with
  the screen, a saved window size is converted once.
- **Look** (View > Look, `[ui] look`, from the next start): **Dark** (new
  default) - Windows 11 style (the Sun Valley ttk theme, MIT, built in) in
  the phone page's colours with a dark title bar and flat coloured keys like
  the phone; **Light** - the same, light; **Classic** - the look so far.
  Segoe UI Variable font where Windows 11 has it.
- **Spot list as tiles** (View menu / **Ctrl+T**, `[ui] tiles`, on): cards
  like the phone - call big, green = strong, pink bar = new mult, blue frame
  = tuned, darker = old; click / arrows / Space work as in the table.
- **Phone page as an app window** (View menu): the phone page in its own
  Edge / Chrome app window.
- Tests: a racy check in the warm-up test (it sometimes failed the Windows
  build) now checks only what it means to.

## v0.7.92 — 2026-10-19 — multipliers of any contest

- **Multipliers learnt from N1MM itself.** N1MM's built-in rules are compiled
  in; every log has the `Contest` table (multiplier names of all 262
  contests) and the `IsMultiplier1/2/3` flags N1MM sets on every QSO.
  POUNCer now uses any multiplier column (country, zone, WPX prefix,
  section, exchange, misc, grid, continent ...), learns from the flags
  whether it counts per band, per band and mode or once per contest,
  learns slots the table doesn't name (SPDX: SP provinces) and stops using
  a name the flags contradict (CQMM's "WPXPrefix"). Was: country, zone and
  WPX prefix only.
- **Exchange multipliers** (section, DOK, province ...): a spot has no
  exchange, so the value comes from your log (the station worked on another
  band) or **N1MM's call history** (`CallHist` in `N1MM Admin.s3db`).
- The window's log line shows the open contest's multipliers
  (`mults: CQ zone per band + country per band`); the phone's Debug lists
  each multiplier with its value, where it counts, where the value came
  from and how well the rule matches N1MM.

## v0.7.91 — 2026-10-19 — far fewer disk writes

- The run history file (`cache\runhist5.json`, several MB) was rewritten
  in full **for every call** whose run history POUNCer learnt - at a contest
  start dozens a minute: the WAG perf log showed up to **185 MB written a
  minute**. It is now saved at most every 30 s (one write for many calls)
  and once more at exit.

## v0.7.90 — 2026-10-19 — phone: lighter refresh

- When nothing changed since the last second, POUNCer answers the phone
  with **"same"** (about 60 bytes instead of the whole list, ~15-20 KB) and
  the page doesn't redraw; the spots' ages count on by themselves, so a tile
  still turns darker on time.
- The page **pauses** while the phone screen is off or it is in the
  background (no list, no ping) and refreshes at once when you come back.
- A slow answer is no longer piled up with the next request.

## v0.7.89 — 2026-10-18 — "ping 6ms"

- The phone's ping label reads **ping 6ms** (no answer: **ping ✕**).
- Docs: removed a duplicate, outdated ping paragraph that v0.7.88 left in
  the README, help page, SYMBOLS, NETWORK and changelog.

## v0.7.88 — 2026-10-18 — phone ping

- Phone: a small **ping** label above CLR - the round trip of a tiny request
  to the POUNCer PC, every minute: green < 150 ms, amber < 500 ms, red
  slower, **✕ping** = no answer in 5 s. Tap it for min / avg / max of the
  last 10 minutes. It takes no room in the header row. New `/api/ping`.

## v0.7.87 — 2026-10-18 — slow N1MM: no false warning, no lost call

- A tap when N1MM is slow to report the new frequency (the radio moved, but
  the report came after 1.5 s) no longer says "didn't report - check the
  radio", and the call is no longer lost when N1MM's late QSY wipes it:
  - wait up to **2.5 s** (`qsy_wait_ms`; an unchanged 1500 is read as 2500);
  - no report → the QSY is **sent once more** (UDP, not the typed radio B QSY);
  - the call is **kept in the box** 1 s longer and put back if wiped - radio
    A too now (was radio B only);
  - a report that comes later still is watched for 8 s: the phone shows
    **⏳ waiting**, then **✓ reported it late (3.1 s)** and the call is put
    back into the box if N1MM wiped it (only an empty box - never over your
    typing); only then **⚠ never reported - check the radio**.
- The log says for every tap how long N1MM took to report.

## v0.7.86 — 2026-10-18 — new default keys

- Default keys: `F1:CQ F2:RPRT F3:TU F4:CALL F5:HisCALL F7:? F11:.. Enter
  SpotIt:SPOTit`, half size `F1 F3 F5 F7 F11 SpotIt`. A list an older
  POUNCer wrote unchanged gets them by itself; a list you changed stays.
- Docs: new phone page picture (40 m, the new keys).

## v0.7.85 — 2026-10-18 — F11 key

- New **F11** key after F7, half size like F5 / F7 (window and phone). A key
  list or half-size list an older POUNCer wrote unchanged gets it by itself;
  a list you changed yourself stays (add `F11` in *Settings > Program*).

## v0.7.84 — 2026-10-18 — phone: shorter full keys

- Phone key column: the full-size keys (F2, F4, ENTER ...) are a third
  shorter, so more keys fit (add them in *Settings > Program* / `[ui] fkeys`).
  Half-size keys stay as they were.

## v0.7.83 — 2026-10-18 — phone: ALL bands, smaller band keys

- Band menu (tap the frequency): band keys a third smaller, and a new wide
  **ALL bands** key - every contest band on one list (up to 120 spots, new
  mults first), for hunting new multipliers with **MLT**. A tap QSYs the
  radio to that station's band and the list stays on ALL; the pink number
  on the key = new mults spotted on all bands.

## v0.7.82 — 2026-10-18 — phone Debug for a spot

- Hold a tile 2 s: next to **Remove** there is **Debug: why does it look like
  this?** It shows, for that exact spot, every colour and mark with its
  reason, what each number means, POUNCer's facts (country, zones, every
  multiplier type new / worked, worked on this band, run history, all
  skimmers that spotted it) and the raw RBN spot as received - to verify
  everything works right. New `/api/explain`.

## v0.7.81 — 2026-10-18 — old tiles readable

- Phone: a tile not re-spotted for 5 minutes is no longer greyed out as a
  whole - only its background gets darker, the call stays white (yellow for
  DX) and easy to read, so old and new spots still look different.

## Docs — 2026-10-17 — one-page overview

- New **docs/OVERVIEW.md**: POUNCer on one page (what it is, how it works,
  main features, getting started, when something goes wrong), with a
  section on the parts built on **S53ZO's** work. Linked at the top of the
  README; README ends with a **Thanks** section.

## v0.7.80 — 2026-10-17 — window alert, compact chips, zones / timeline windows

- **Alert in the window**: when a rare CQ (⚡) that is also a new multiplier
  appears in the list, a yellow **pop-up** at the top of the window for 8 s -
  **click it = QSY and call** (it never takes the keyboard from N1MM) - and /
  or **two beeps**. *View > Alert pop-up* (on) and *View > Alert sound* (off)
  switch them on their own; saved as `[ui] alert_popup` / `alert_sound`.
  Once per station and band, nothing for the first 30 s after the start.
- **Phone**: the one *Alerts* switch is now two in the band menu - **Alert
  pop-up** and **Alert sound** (beep + vibrate). An old "off" turns both off.
- **Compact window**: a row of small **band chips** (colour = band open,
  `40·3` = 3 new mults there, click = list that band), a **⤢** button back
  to the full window, and **Ctrl+M** to switch.
- **CQ zones** and **Band opening timeline** (View menu) open as **windows of
  POUNCer** - the same pictures as the pages, refreshed by themselves, click
  a box for the details, *Open in the browser* for the page.

## v0.7.79 — 2026-10-17 — help page up to date

- The phone help page (**?**) describes F1-F7 and the half-size keys,
  SPOTit, stacked messages, the pinned tapped station and how to mute the
  alert beep (no other change).

## Docs — 2026-10-17

- New phone page picture (80 m, F1-F7 with half-size keys and SPOTit) in
  README and SYMBOLS, with a caption to match.

- README: **Everything at a glance** (all features in one list, with links),
  the menus (CQ zones, timeline, diagnostics, log, performance log, Don't
  wait for N1MM), the settings tabs (Autostart, keys, scrolling), stacked
  messages and the alert switch. Help page: F1-F7 and half-size keys,
  stacked messages, how to mute the alert beep. ARCHITECTURE: pin, scrolling
  settings, toasts, keys.

## v0.7.78 — 2026-10-17 — F1 first; key list upgraded and in Settings

- Default keys now **F1 first**: `F1:QRL? F3:TU F2:RPRT F4:CALL F5:HisCALL
  F7:? Enter SpotIt:SPOTit` - on the phone F1 + F3 (half size) at the top.
- A key list an older POUNCer wrote **unchanged** (its default, without F1 /
  SPOTit) is now read as the new default - so a PC that updated gets F1 and
  SPOTit without editing config.ini. A list you changed yourself stays.
- **Settings > Program**: *TX / log keys* and *half-size keys* (used after a
  restart).

## v0.7.77 — 2026-10-17 — SPOTit key (N1MM Alt+P)

- New half-size **SPOTit** key under ENTER (phone; also in the window):
  presses **Alt+P** in N1MM's Entry Window - N1MM's *Spot It*, which spots
  the call there to the DX cluster (no transmission). Blue, not green.
  `fkeys` default ends with `SpotIt:SPOTit`; half size via `fkeys_half`.

## v0.7.76 — 2026-10-17 — half-size F-keys on the phone

- Phone page: **F3, F1, F5 and F7 are half as tall** (same width): F3 + a
  new **F1 (QRL?)** key share one key's place under F2, F5 + F7 one under F4,
  so the column is shorter. Default keys now `F2:RPRT F3:TU F1:QRL? F4:CALL
  F5:HisCALL F7:? Enter`; which keys are half size: `[ui] fkeys_half =
  F1 F3 F5 F7` (empty = all full size). F1 transmits, like every F-key.

## v0.7.75 — 2026-10-17 — phone messages stack

- **Phone: pop-up messages stack** instead of replacing each other - press
  two or three keys and you see each one (newest at the bottom, up to 4,
  the older ones a bit smaller); each fades after its own time, tap one to
  close it. The tap's "QSY OK1BB ..." turns into its result in place.

## v0.7.74 — 2026-10-17 — settings window scrolls

- **Settings window: every tab scrolls** (scrollbar + mouse wheel) - the
  Autostart tab with 8 programs didn't fit and the last ones couldn't be
  reached. The window is also as tall as the screen allows (up to 760 px).

## v0.7.73 — 2026-10-17 — the tapped station stays in its place

- **The station you tap (phone) or click (window) keeps its place in the
  list** until you log it (it leaves the list or turns grey) or for 60 s -
  new SNRs / run % re-sort the others around it, so it can't jump away
  while you work it. (From the first contest test.)

## v0.7.72 — 2026-10-16 — performance log (CPU, memory, disk)

- **`cache\perf.csv`**, one row a minute (opens in Excel; *Help > Open the
  performance log*): POUNCer's CPU (% of a core and of the PC) and the PC's
  CPU, POUNCer's memory (working set / private / peak) and the PC's, free
  disk, cache folder size, POUNCer's disk reads / writes, threads, handles,
  plus POUNCer's own load - spots in the list, spots in and RBN spots per
  minute, queue, refresh tick average / max ms, list redraws, phone requests
  per minute and phones open. **N1MM Logger+** too (CPU, memory, disk
  reads / writes, handles) and **Windows** as a whole (processes, the three
  busiest programs of the minute). A summary every 15 min in pouncer.log;
  in the diagnostics zip. For checking a contest weekend: what to offload, if
  anything.

## v0.7.71 — 2026-10-16 — band opening timeline

- **New page `/timeline`** (*View > Band opening timeline*, phone band menu):
  one row per band 160-10 m, **10-minute boxes** from left to right (UTC,
  every hour marked, now at the right), from what the skimmers on your
  continent heard. Colour = DX share (orange = only your continent, green =
  DX) like the band chips, brighter = more spots; tap a box for spots,
  stations and DX stations. 6 / 12 / 24 / 48 h, boxes of 10 min or 1 hour.
  Kept 48 h in `cache/timeline.json` (counts only), also over a restart.

## Docs — 2026-10-16 (5)

- **docs/zones-page.png**: a picture of the CQ zones page (example data) in
  the README and docs/SYMBOLS.md; the README, help page, SYMBOLS,
  ARCHITECTURE and NETWORK already describe the page and the mults per band.

## v0.7.70 — 2026-10-16 — CQ zones page: who hears me, what I hear

- **New page `/zones`** (*View > CQ zones: who hears me*, phone band menu >
  **CQ zones**): per band **two rows of CQ zones 1-40** - **hears me** =
  skimmers in that zone spotted your call (calling CQ), **I hear** =
  skimmers on your continent heard stations from that zone. Best SNR in each
  box (brighter = stronger), tap for who / how many / how long ago, your own
  zone in yellow. **Last 15 minutes** (30 / 60 min buttons). From the RBN /
  cluster feed POUNCer already has - no new connection.
- docs/NETWORK.md: `/zones`, `/api/zones`, the tap result in `/api/spots`;
  now valid for v0.7.70.

## v0.7.69 — 2026-10-16 — new multipliers waiting, per band

- **Band chips show the new multipliers spotted per band**: "20m: 34 DX 85%
  · 6 mults" = 6 stations spotted on 20m right now would be a new
  multiplier there (counted from the spots in the list: same modes, removed
  calls and your own call left out; a station spotted twice counts once).
  The phone band menu shows it as a pink **6M** on the band (hold it: how
  many are double). Which band next, at a glance. With the band lights
  (`[ui] band_lights`).

## v0.7.68 — 2026-10-16 — start crash with the window a bit off the screen edge

- **Fix:** POUNCer didn't start ("invalid literal for int() with base 10:
  '+-4'") when it was last closed with its window a few pixels off the left
  (or top) screen edge - Tk saves that as `+-4`. The position is now read
  right, written back the way Tk reads it, and a bad saved window can never
  stop the start again (it is just not restored).

## v0.7.67 — 2026-10-16 — log file, diagnostics, tap results on the phone, 8 autostart programs

- **Log file** `cache\pouncer.log` (1 MB, 3 old ones kept): taps and QSYs
  (and whether N1MM reported the new frequency), phone taps, which Entry
  Window got the call, QSY failures, autostart, connections.
  *Help > Open the log file*.
- **Help > Save diagnostics (zip)**: log + facts (version, radios, log, team,
  checks, last tap) + config.ini with password / token / key values removed,
  saved next to config.ini.
- **Phone: the real result of a tap** - after "QSY OK1BB ..." comes
  "✓ OK1BB: radio on 7012.0 · call in" or "⚠ ... N1MM didn't report 7012.0"
  (or "no answer from POUNCer" after 8 s).
- **Phone: Reset this page** (help page, **?**): forgets what that browser
  remembers (radio A / B, sort, band view, filters, alerts).
- **Phone page reloads itself** once when POUNCer was updated under it.
- **Autostart: 8 programs** (was 4), and per program **"only when N1MM is
  up"** (`appN_wait_n1mm`): it waits until N1MM broadcasts (at most
  `n1mm_timeout`), also when N1MM isn't in the list.
- "Call shown twice": not seen with one radio (tested two taps on this
  station's N1MM: the call went into the callsign box once); the log now
  records which window got the call, for the next time it happens in SO2V.

## v0.7.66 — 2026-10-16 — phone band menu fixed after an SO2V session

- **Bug:** a browser / phone that had **radio B** chosen once (SO2R / SO2V)
  kept "B" after N1MM went back to one radio. The A/B key is then hidden, so
  B could not be switched off, and the band menu saved the chosen band for
  radio A but looked it up for radio B: picking 40m did nothing, and taps
  went out as radio B. The page now forgets B (and moves a band view over to
  A) as soon as N1MM reports only one radio. Radio B with two radios works
  as before.

## Docs — 2026-10-16 (4)

- README / config.ini: **which config.ini** POUNCer reads (the one next to
  the POUNCer.exe you start - two copies = two autostart lists), and **more
  than 4 programs** (a shortcut or a `start "" /D ...` .bat in the autostart
  folder). The N1MM-first wait was tested: N1MM starts, POUNCer waits, then
  the rest and the other programs.

## v0.7.65 — 2026-10-16 — Autostart: N1MM first, the rest when it is up

- **N1MM as Program 1**: when the first autostart program is N1MM Logger+
  (`N1MMLogger.net.exe`, any install folder) and N1MM isn't running yet,
  POUNCer starts it and **waits until N1MM is up** - its first RadioInfo /
  AppInfo broadcast (Entry Window and log open) plus 3 s - before it starts
  the rest of itself (RBN, log reading, team, phone page, CW speed, SCP,
  clock check) and programs 2-4 and the autostart folder (Program 2's
  delay counts from then). Status bar: "waiting for N1MM to start (n s)".
- Goes on anyway after `[autostart] n1mm_timeout` (180 s; N1MM's
  broadcasts not switched on?) or when N1MM still isn't running after 45 s;
  **File > Don't wait for N1MM** goes on at once. N1MM already running =
  no waiting. Off: `wait_n1mm = false` (Settings > Autostart).

## Docs — 2026-10-16 (3)

- **docs/SYMBOLS.md**: every symbol, colour and badge explained, for the
  window (top bar, READY checks, team badge, lights, band chips, spot-list
  colours, ⚡ ? ↻ M / MM marks, keys) and the phone page (tiles, keys,
  status tags, band menu, CW keyboard). Linked from the README.

## v0.7.64 — 2026-10-16 — same as v0.7.62

- The v0.7.63 test (Alt+W after the call) is removed again - it didn't
  help. v0.7.64 is the v0.7.62 code with a new number, so installs that
  took v0.7.63 update back to it.

## Docs — 2026-10-16 (2)

- **docs/main-window.png**: a new screenshot of the 0.7.62 window (top bar,
  READY / team badges, band chips coloured by DX share with a band clicked,
  bold info lines, green ENTER, spot list); README caption and layout list
  updated (clickable band chips, A/B only with two radios, autostart menu).

## v0.7.62 — 2026-10-16 — Super Check Partial checked at every start

- MASTER.SCP is now checked **at every start** (was: only when our copy was
  over 7 days old): POUNCer asks supercheckpartial.com "changed since our
  copy?" and gets **304 Not Modified** - a few bytes - when it hasn't, so
  only a newer list is downloaded. A fresh list published just before a
  contest arrives at the next start. While POUNCer runs, it asks again
  every `refresh_days`.
- The copy keeps the server's date (Last-Modified) and ETag, so the
  comparison is exact; the RBN line says *SCP: … - up to date (checked
  13:52)*.

## v0.7.61 — 2026-10-16 — SSB warm-up count in bold too

- The warm-up part of the RBN line shows **both** counts bold:
  *CW **46044** + SSB **60917** stations known in advance* (only the CW
  number was bold).
- Tests: a run-history test no longer fails when its background downloads
  still write while the temporary folder is removed (macOS build).

## v0.7.60 — 2026-10-16 — click a band chip; A/B switch only with two radios

- The window's **Radio A / B** switch (and the one in the compact window)
  only shows while N1MM reports two radios / VFOs (SO2R / SO2V) - with one
  radio there is nothing to switch. Like the phone's A / B key.
- **Click a band chip** in the window: the list shows that band's spots
  (▶ on the chip, "▶ list: 20m" in the top bar) - the radio stays where it
  is. Click a spot there and the radio QSYs to it; the list then follows
  the radio again. Click the chip again (or the radio's own band) to go
  back. Like the phone's band menu.
- Band chip text follows the same numbers as its colour: with only a few
  DX stations it reads **15m: 2 DX 100%** (was "EU only" on a green chip);
  **80m: EU only** = no DX at all.

## v0.7.59 — 2026-10-16 — band chips coloured by DX share, clock via NTP

- **Band open chips coloured by the DX share** (window and the phone's
  band-menu dots): orange = the stations heard are (almost) all from your
  own continent, through yellow, to green = (almost) all DX - in proportion
  to the % of DX among all different stations heard on the band. The chip
  shows the %: **20m: 34 DX 85%**. Grey = nothing heard.
- The check line's PC clock now comes from an **NTP time server**
  (pool.ntp.org, else time.windows.com; UDP 123, milliseconds) instead of a
  web server's `Date` header, which could be seconds old when the answer
  came from a cache (a correct clock read "Clock -24 s"). The web header is
  only a fallback, now corrected by `Age` and with more slack.
- The text says **PC 24 s fast** / **PC 3 s slow** instead of "-24 s".

## Docs — 2026-10-16

- **docs/NETWORK.md** brought up to v0.7.58: N1MM App Info (open log and
  contest) on UDP 12060, the CW speed read and the Ctrl+K CW keyboard
  (Windows messages), the master's band-open counts in the team message,
  the PC clock check against GitHub, and autostart (local programs, no
  network). The **network diagram** (SVG + PNG) shows them too.

## v0.7.58 — 2026-10-16 — band open chips say what they mean

- The window's band-open chips now read **20m: 34 DX** (open: 34 different
  DX stations heard), **80m: EU only** (only your own continent) and
  **160m: –** (nothing heard), after the title *Band open (DX heard,
  10 min):* - before it was just "20 34".

## v0.7.57 — 2026-10-16 — autostart: the same program more than once

- The same program listed several times (e.g. 4 copies of a log router as
  programs 1-4) now starts every copy. Only programs that were already
  running **before** POUNCer started its autostart list are skipped, so a
  second POUNCer start doesn't add 4 more copies.

## v0.7.56 — 2026-10-16 — autostart your other programs

- **Settings > Autostart**: up to 4 programs (.exe, .bat, .cmd, shortcut;
  full path, **Browse...**; arguments after a quoted path), each with its
  own delay - *start after N seconds* (program 1 after POUNCer's start, the
  others after the one before).
- **autostart folder** next to config.ini (made at the first start, with a
  README): everything in it starts after programs 1-4, in name order,
  `folder_delay` (3) seconds apart.
- An .exe that already runs is not started again; a POUNCer restart
  (update, File > Restart) starts nothing again. *File > Start autostart
  programs now* and *File > Open the autostart folder*. The status bar says
  what was started (or not found).
- `[autostart]` in config.ini: `enabled`, `app1`-`app4`, `app1_delay`-
  `app4_delay`, `folder`, `folder_delay`.

## v0.7.55 — 2026-10-16 — new look for the main window

(v0.7.54 had the same new look but still called itself 0.7.53 inside, so
the update check kept offering it - use 0.7.55.)

- **Dark top bar** with the radio frequency large (band, mode, CW speed and,
  in SO2R / SO2V, the other radio's frequency next to it), the **READY /
  CHECK / NOT READY** badge (click: show the check items) and the team
  badge on the right - three rows less than before (team bar, check line,
  N1MM line).
- The check items only show while something is wrong (or after a click
  on the badge).
- Connection lights and *Band open* chips in **one row**.
- N1MM / RBN / Log lines smaller and grey, values in dark bold.
- Flat theme (ttk "clam", Segoe UI 10): the active **sort key filled
  blue**, Radio A/B as an accent key, F-keys bold, **ENTER green**.
- Spot list: taller rows (26 px), light **zebra stripes**, bold grey
  headings, Cont / Mult / Mode / Type centred; same colours as before
  (new mult red bold, worked grey, strong green, tuned-to blue, DX orange).
- A **status bar** at the bottom: the last action and the phone page URL.

## v0.7.53 — 2026-10-16 — no false "Log" warning in the check line

- The check line warned *CHECK: Log ... enable App Info* whenever the open
  contest came from N1MM's ini - also with App Info ticked, when POUNCer
  was started after N1MM had opened the contest (N1MM sends App Info only
  at its start and when a contest is opened or switched). Now it warns
  only when the ini really looks out of date: the QSOs of the last 24
  hours are in **another** contest than the ini names. A freshly opened,
  still empty contest is fine.

## v0.7.52 — 2026-10-16 — counts only the contest open in N1MM

- QSOs per band, worked and mults now always come from the **contest open
  in N1MM**, never from the whole database (which holds many logs).
  POUNCer follows N1MM's **AppInfo** broadcast (database + contest, sent
  at start and on every contest open / switch) and the contest number in
  logged-QSO packets - at once, no waiting. Tick **App Info** in N1MM's
  *Config > Config Ports > Broadcast Data* (127.0.0.1:12060, like Radio).
- Without it the ini is used as before - but N1MM saves its ini only now
  and then, so after opening another contest it could still name the old
  one (that's where e.g. "40m 1000" from last year's contest came from);
  the check line then says *CHECK: Log ... enable App Info*. And if the ini
  names no contest, the contest of the newest QSO is taken - no longer
  every contest in the file.
- The Log line says where the contest came from: *(from N1MM)*, *(from N1MM
  Logger.ini)* or *(newest QSO's contest)*.
- Phone help page (?): how the QSO counts follow the open contest and the
  App Info setting.

## v0.7.51 — 2026-10-16 — band open lights

- **Band open?** A row of band lights in the window (*Band open: 160 80
  40 34 20 12 15 10*) and a dot on every band in the phone's band menu,
  from what the skimmers on **your continent** hear - the whole RBN feed
  (and the HTTP backup / SSB cluster), not only the skimmers of the list -
  in the last 10 minutes:
  - **green + number** = open: that many different DX stations (other
    continents) heard (5 or more),
  - **amber** = spots, but (almost) only your own continent,
  - **grey** = nothing heard.
  The band the radio is on has a frame. A team slave shows the master's
  counts (sent with the team's "hi" message). `[ui] band_lights` (on;
  Settings).

## v0.7.50 — 2026-10-16 — "already tried" marks, pre-contest check line

- **Already tried**: a station you tapped (called) gets a mark after its
  call - in the window `K1ABC   ↻3m`, on the phone a small blue **↻3m** -
  minutes since your last tap on that band; **×2** = tapped twice. So you
  don't keep calling the same pile-up. Shown for 30 minutes after the last
  tap; taps are kept over a restart. Settings / `[ui] mark_tried`
  (on / off) and `tried_minutes`.
- **Pre-contest check line** at the top of the window: **READY** (green) /
  **CHECK** (amber) / **NOT READY** (red) with ✓ / ⚠ / ✗ for N1MM radio
  info, the log, the station call, RBN (also via team or HTTP backup), the
  country file (⚠ older than 60 days), Super Check Partial (⚠ older than
  30 days), the phone page and the **PC clock** (compared with a web
  server's clock every 30 minutes: ⚠ more than 5 s off, ✗ more than a
  minute). The phone shows **⚠ cty** etc. in its top line only when
  something is wrong - tap it for the details. `[ui] check_line` (on).
- **Values in bold** in the window's info lines (the grey part): radio
  frequency, band, mode and CW speed; RBN state, spotter, mode, band,
  spot / hidden counts, team role and IP, SCP and warm-up counts; log
  name, station call, QSOs per band; the phone URL and listening
  address:port. The lines can still be selected and copied.

## v0.7.49 — 2026-10-16 — phone: minimum SNR on the SNR key (hold 1.3 s)

- No extra ≥dB button in the phone's top row any more (too little space):
  **hold the SNR sort key 1.3 s** (it fills teal) for the minimum-SNR sheet
  (all / 3 / 6 / 10 / 13 / 15 / 20 / 25, −1 / +1). A short tap still sorts
  by SNR. When a minimum is set the key shows it small under "SNR" (≥10).

## v0.7.48 — 2026-10-16 — minimum SNR (window and phone)

- **Min SNR** box next to the sort buttons in the window (arrows, mouse
  wheel or type + Enter; **default 0 = off, all spots**): spots weaker than that are not listed -
  in the window **and** on the phone (one setting, saved in config.ini as
  `[ui] min_snr`). The RBN line shows how many weak spots are hidden.
- On the phone a **≥dB** button next to SNR (teal **≥10** when on): tap it
  for all / 3 / 6 / 10 / 13 / 15 / 20 / 25 dB or −1 / +1. The top line
  shows e.g. "12 needed spots (+5 weak)".
- New multipliers are always listed, also when weaker
  (`[ui] min_snr_keep_mults = true`); spots without an SNR (SSB cluster
  spots) are always listed. Both in Settings too.

## v0.7.47 — 2026-10-16 — phone list: only changed tiles are updated

- The phone page no longer throws all tiles away and draws them again every
  second. Each tile (call + MHz) is kept; only what changed is updated - a
  new SNR or time changes that tile's text, a new station adds one tile, a
  gone one removes it, a re-sort only moves tiles. With an unchanged list
  nothing on the page is touched at all (was: 60 tiles rebuilt per second).
- Faster and smoother in a busy contest, no flicker, and the tile under
  your finger stays the same button; a tap always uses the spot's newest
  data (e.g. a slightly moved frequency).

## v0.7.46 — 2026-10-15 — same as v0.7.45, complete release

- v0.7.45 with the macOS builds too (the macOS tests hung on Tk objects
  freed in the web server's thread - fixed in the tests). No app change.

## v0.7.45 — 2026-10-15 — CW keyboard on the phone (to test)

- **Hold ENTER on the phone for 1.3 s** (the key fills up yellow): a **CW
  keyboard** opens at the top of the page. POUNCer presses **Ctrl+K** in
  the radio's Entry Window (A / B) and types what you type, letter by
  letter, into N1MM's CW window, so N1MM sends it as CW (**transmits**).
  Backspace removes letters N1MM hasn't sent yet.
- **DONE** (or Enter on the phone keyboard) = Enter in N1MM: the rest is
  sent and its CW window closes. **STOP (Esc)** = Esc: stops sending at once.
- Safe: POUNCer types only when N1MM's CW window has the keyboard - if
  Ctrl+K didn't open it, nothing is typed (no letters in the callsign box)
  and the phone says so. If you click elsewhere meanwhile, the CW window
  is brought back before the next letters.
- Typed letters go out every 80 ms while the keyboard is open.
- Off with `[web] cw_keyboard = false` (Settings: *Phone CW keyboard*);
  then ENTER is only ENTER.

## v0.7.44 — 2026-10-15 — same as v0.7.43, complete release

- v0.7.43's release got only the Windows exe (a macOS-only test fix
  followed); this one has the exe and both macOS builds. No other change.

## v0.7.43 — 2026-10-15 — N1MM's CW speed shown (to test)

- **CW speed (WPM) from N1MM**: N1MM doesn't broadcast its keyer speed, so
  POUNCer reads it from the speed box of each Entry Window (A and B) once
  a second (Windows `WM_GETTEXT`, nothing sent to N1MM). Shown in the main
  window's N1MM line (`CW 28 WPM`, SO2R / SO2V: `CW A 28 / B 30 WPM`), in
  the compact bar, and on the phone between **WPM −** and **WPM +**.
- **Popup when the speed changes** - from POUNCer's or the phone's WPM − / +,
  PgUp / PgDn in N1MM or anything else: a short **CW 30 WPM ▲** over the
  POUNCer window (1.5 s) and on the phone. The window popup can never take
  the keyboard from N1MM (not activated, clicks go through it).
- Finding the box: the only spin box with a number (5 - 99) in the Entry
  Window; if that isn't clear POUNCer learns it at the first WPM + / −.
  What it found goes to `cache\cwspeed.txt` (with all of the Entry
  Window's controls if nothing was found) - please send it if the speed
  doesn't show.
- New options `[n1mm] cw_speed` and `cw_speed_popup` (both on; Settings).

## v0.7.42 — 2026-10-15 — compact window (to test)

- **View > Compact window (beside N1MM)**: the main window becomes narrow
  (330 × 430) and stays on top next to N1MM: one line with the **Radio A /
  B** button and both frequencies, then the spot list with only frequency,
  call (⚡ / ?) and mult; header, lights, sort row, F-keys and status lines
  hidden. Clicks, arrow keys and Space as always. Untick = the full window
  back at its old size. **View > Always on top** on its own too.
- Compact on / off, its own size and position, and on-top are remembered
  between starts (`cache\window.json`).

## Docs — 2026-10-15

- **docs/NETWORK.md**: every connection POUNCer opens or listens on - N1MM
  (UDP 12060 / 13064, files, Windows messages), RBN telnet, the telnet
  backup, RBN over HTTP, the SSB DX cluster, team (UDP 12079), the phone
  page API (HTTP 8080) and the downloads - with ports, message formats and
  examples; firewall summary. **Network diagram** (SVG + PNG) there and in
  the README.
- README: the configuration table now lists **every** config.ini option,
  by section, with its default.

## v0.7.41 — 2026-10-15 — HTTP RBN backup, spot list colours and keys, busted calls, SCP updates

- **RBN over HTTP** as a second backup (`[rbn] http_backup`, S53ZO's Azure
  feed `/cors/rbn/live`): starts after a minute without a working telnet
  feed (not logged in, or no lines for 2 minutes), stops a minute after
  telnet works again. No login, so no clash with the SSB cluster; first
  asks for the last 10 minutes, then only what is new (cursor), so a
  dropout is caught up. Same skimmer filter; light "RBN via HTTP".
- **Spot list in the exe**: new mult = bold red, worked = grey, **⚡** = rare
  CQ, **?** = not in SCP. **Arrow keys** move, **Space** taps the selected
  spot (QSY + call); the selection stays while the list updates.
- **Busted-call marks**: a call not in Super Check Partial gets a **?**
  (main window and phone tile, explained in the tooltip and help page).
- **SCP updates from the web**: MASTER.SCP is downloaded from
  supercheckpartial.com when the copy in `cache` is missing or older than a
  week (`[scp] refresh_days`); a broken download never replaces a good list;
  until then N1MM's own MASTER.SCP is used. `[scp] update_n1mm = true` also
  refreshes N1MM's copy. On the Settings page / window.

## v0.7.40 — 2026-10-15 — run % per band, hours from logs without CAT, window memory

- **Run % per band.** A station that runs on 20 m but only S&Ps on 80 m now
  shows its **80 m** run % on an 80 m spot (and so gets the ⚡). Used when
  its logs have at least 20 measurable QSOs on that band, else the overall
  run % as before. Warm-up lists (CW and SSB) rebuilt with a per-band
  column; live lookups do the same. Tooltip: "runs 12% of QSOs on 80m".
  A warm-up list in the cache from before (no per-band data) is downloaded
  again at once - no need to delete `warm.sqlite` by hand.
  Lists built 2026-10-15: **CW 46 044** stations (7 713 of them hours
  only), **SSB 60 917** (14 401 hours only); ~5 100 CW and ~5 500 SSB
  stations run 40+ points more on one band than another.
- **Hours from logs without CAT.** Logs that give only the band edge as
  frequency (many SSB logs) used to be dropped completely; now they still
  give the **hours on the air** (~h), only the R% stays empty. The ⚡ sort
  puts such stations after the ones with a known run %.
- **The main window remembers** its size and position (maximised too),
  column widths and sort between starts (`cache\window.json`), moved back
  onto the screen if that monitor is gone. Saved when you close POUNCer or
  it restarts (menu, settings, update).

## v0.7.39 — 2026-10-14 — menu bar and settings window in the exe

- **Menu bar** in the main window instead of the long row of buttons:
  **File** (open the config folder, Reconnect log, Restart POUNCer, Exit),
  **View** (Also enter callsign, Hide worked, Clear spots, Contest summary,
  Phone page in the browser), **Settings...**, **Help** (what every button
  does, check for a new version, POUNCer on GitHub, About). Sort, A / B and
  the F-keys stay as buttons; the spot list gets the room.
- **Settings window** (Settings...): the same settings as the browser's
  Settings page, on tabs - Tap -> N1MM, SO2R / SO2V, RBN, SSB, Program.
  Tick boxes and lists save at once, numbers and text with Enter or when
  leaving the box; "Saved - in use now" / "used after a restart" (↻) under
  each, **Restart POUNCer** button when needed. Works without the phone view
  too. Both use the same list and the same save, so they always agree.

## v0.7.38 — 2026-10-14 — after radio B, focus back to A (option)

- New setting **After radio B: focus back to A** (Settings page, SO2R /
  SO2V; `[n1mm] focus_back_to_a`, default off): every tap or -/+ for radio
  B - QSY and call into Entry Window B as before - ends by bringing Entry
  Window A to the front, so the keyboard (and N1MM's focus) is on A again,
  wherever the cursor was before. Off = "Cursor back where it was" as
  before. Used at once, no restart. Status line: "[focus back on A]".

## v0.7.37 — 2026-10-14 — radio B: udp-left is the default

- Tested on S55OO's SO2V: **udp-left** (N1MM's UDP QSY for radio 2 with
  mouse button Left, nothing typed) moves VFO B and the call lands
  reliably - it is now the default for `[n1mm] radio_b_qsy`. `type` and
  `udp` stay as fallbacks on the Settings page.

## v0.7.36 — 2026-10-14 — radio B QSY option "udp-left" (to test)

- New choice for **How radio B is QSYed** (Settings page, or `[n1mm]
  radio_b_qsy`): **udp-left** = N1MM's UDP QSY command for radio 2 with
  mouse button **Left**, nothing typed - the way S53ZO's SP_Helper tunes
  radio 2. Our "udp" sent mouse button Right (as N1MM's docs say), which
  moved VFO A on S55OO's SO2V. The **call** still goes into Entry Window B
  as now: after N1MM reports the new frequency, in one go, checked, and kept
  in the box if N1MM's QSY wipe comes late (now for every radio B mode).
- Choices: `type` (default, frequency typed + Enter), `udp-left`, `udp`
  (Right). Switch on the Settings page - used at once, no restart - and keep
  the one that works best.

## v0.7.35 — 2026-10-14 — separate run history for SSB contests

- **SSB warm-up list.** Run % and hours on the air for SSB contests now come
  from SSB logs only: a second list, `warm-ssb.sqlite`, built from **CQWW
  SSB, ARRL DX SSB and CQ WPX SSB** (last 5 years, submitted +
  reconstructed logs), downloaded at start next to the CW one. A station
  that runs all weekend on CW but only S&Ps on SSB is marked by its SSB
  habits on an SSB spot. Live lookups were already per mode.
- **Logs without CAT no longer look like a 100% runner**: many (mostly SSB)
  logs give only the band edge (28000, 14000 ...) as frequency; those QSOs
  are left out of the run %. Applies to the CW list too (rebuilt), and the
  per-call cache starts fresh (`runhist4.json`).
- Lists built 2026-10-14: **CW 39 404 stations** (was 46 044 - the rest had
  only band-only logs), **SSB 47 933 stations**, from 117 372 submitted +
  40 326 reconstructed SSB logs (CW: 100 146 + 32 844), 2021-2026.
- Main window: "Warm-up: CW n + SSB m stations known in advance".

## v0.7.34 — 2026-10-13 — radio B frequency typed key by key again

- The radio B tap code was the same from v0.7.24 to v0.7.31; the one change
  around the time B worked best was v0.7.24, which put B's **frequency**
  into N1MM's box in one go (WM_SETTEXT) instead of typing it. B's
  frequency is now **typed key by key again, as up to v0.7.23** (clear the
  box, type e.g. 14025,3, Enter, 0.3 s). Only the **call** still goes in in
  one go with the check (no "PHB9CBR/P"), plus v0.7.33's guard if N1MM's
  QSY comes late. Radio A unchanged.

## v0.7.33 — 2026-10-13 — radio B: frequency first, then the call

- v0.7.32 was too quick on radio B: the call went in before N1MM had moved
  the radio, and N1MM's wipe on the QSY then took it out again. Radio B
  waits again until N1MM reports the new frequency (at most
  `qsy_wait_ms`, then `qsy_settle_ms`) before the call goes in - about
  1.2 s per tap. The fixed 0.3 s after Enter stays replaced by "until N1MM
  took the frequency out of the box".
- If N1MM's report comes later than the wait, POUNCer now keeps watching
  the call box for up to 1 s more and puts the call in again if N1MM wiped
  it - so the call stays even on a slow PC.

## v0.7.32 — 2026-10-13 — radio B tap fast again

- **A tap for radio B was slow** (about 2.5 s) since v0.7.21: after typing
  the frequency into Entry Window B, POUNCer waited up to 1.5 s for N1MM's
  frequency report plus 0.25 s, and a fixed 0.3 s before that. Now it waits
  only until N1MM has taken the frequency out of the box (usually a few
  tens of ms), then at most 0.4 s for the report and 0.1 s more - about
  0.6 s per tap, like v0.7.18. The call check (put the call in again if
  N1MM's wipe came late) stays. Radio A unchanged.
- The status line shows how long the tap took, e.g. "(0.6 s)".

## v0.7.31 — 2026-10-13 — diagnostic log removed

- The **Diagnostic log** from v0.7.26 is removed: no **Diagnostics** button
  in the main window, no "Diagnostic log" in the phone's band menu, no
  `/diag` page and no `cache\diag.log` any more (an old file can simply be
  deleted). Taps, QSY and putting the call in work exactly as before.

## v0.7.30 — 2026-10-13 — self-test removed

- The **Self-test** button and window from v0.7.29 are removed again (no
  extra checks run). The Diagnostics log stays as before.

## v0.7.29 — 2026-10-13 — pre-contest self-test

- **Self-test** button in the main window (exe only, not on the phone):
  checks before the contest what otherwise shows up in the first hour -
  N1MM radio info (A / B, frequency, mode, Entry Window), the N1MM log,
  the callsign, the RBN feed and whether RBN answered **SH/DX** at login,
  whether the **RBN, backup and SSB servers** answer (connect and read
  the greeting only, no login, so the running connection is not
  disturbed), the **same login call** on the backup and SSB cluster (tip:
  `[ssb] login = S55OO-2`), the typed frequency's **decimal sign**, and
  **TEST** put into Entry Window A / B and read back (what was in the
  box is put back).
- Optional **QSY test**: each radio 1 kHz up and back (radio A by UDP,
  radio B typed), with how long N1MM took to report it.
- Each line OK / CHECK / FAIL, a summary, **Copy result**; also in the
  diagnostic log. Taps wait while it runs. Nothing transmits.

## v0.7.28 — 2026-10-13 — SSB

- **SSB contests.** RBN skimmers don't decode SSB, so SSB spots come from a
  **DX cluster** (human spots): **azure.s53m.com:8000**, only spots from
  **spotters in Europe**. The mode is guessed from the spot comment
  (SSB / USB / LSB / CW / FT8 ...) or else the band plan (phone segment).
- **The list follows the radio mode**, per radio: radio on USB / LSB = SSB
  spots, on CW = the RBN CW spots as before - so in SO2R radio A can be on
  CW and radio B on SSB. On SSB the WPM keys are hidden.
- The cluster is connected only while a radio is on SSB (and on a team
  master, which passes the SSB spots on to the others; 15 min after the
  last SSB). It gets the last 30 spots at start (SH/DX). Light **SSB
  cluster** in the main window; events in the diagnostic log.
- `[ssb] mode = auto|always|off`, `host`, `port`, `spotters = EU` (or ALL /
  NA / ...), `history`, `login` (e.g. S55OO-2 if the cluster already has
  you as the RBN backup), `commands`, `follow_radio_mode`; also on the
  Settings page.

## v0.7.27 — 2026-10-13 — settings page

- **Settings page** (`/settings`: **Settings** button in the main window,
  "Settings" in the phone's band menu): the most-used settings changed in
  the browser and written straight into this POUNCer's config.ini - only
  that line, all comments stay. Tap -> N1MM (wait times, settext / keys,
  wipe, focus), SO2R (radio B QSY, decimal sign, cursor back, radio at
  start), RBN (skimmer, SH/DX at start, backup server / port / commands),
  auto-update. Most are used at once; the ones marked ↻ after a restart -
  **Restart POUNCer** button on the page. Bad values are refused.
- Changes only from the browser on the PC itself (each PC its own); from a
  phone / other PC read-only unless `[web] remote_settings = true`.
  Every change is in the diagnostic log.

## v0.7.26 — 2026-10-13 — diagnostic log

- **Diagnostic log** (`/diag`: "Diagnostic log" in the phone's band menu,
  **Diagnostics** button in the main window): what POUNCer did, step by
  step. Each tap is one line with timings (+ms after the tap): Entry
  Window focus, QSY (UDP or the typed frequency, e.g. `"14000,1"+Enter`),
  when N1MM reported the new frequency (or that it didn't), wipe, the call
  put in and what the callsign box really showed (and if it was put in
  again), cursor back. Also F-keys / Enter, RBN connection changes (incl.
  the backup), the N1MM radios, and the settings at start (version,
  Windows decimal sign, type_mode, waits, ...). **Copy all** button to send
  it on. Last 500 lines; also in `cache\diag.log` (kept under 2 MB).

## v0.7.25 — 2026-10-13 — backup telnet server (azure.s53m.com:8000)

- **Backup when RBN's telnet dies:** after RBN's own telnet failed twice in
  a row (no connection / dropped) or sent no spots for 2 minutes, POUNCer
  connects to the backup server **azure.s53m.com:8000** (same login, same
  S53WW filter, same SH/DX at start). The light shows **RBN via backup**.
  Every 10 minutes RBN itself is tried again.
- `[rbn] backup_host`, `backup_port`, `backup_commands` (sent after login,
  e.g. `set/skimmer`); empty `backup_host` = no backup.
- Spot lines right after a prompt without a newline are read too.

## v0.7.24 — 2026-10-13 — calls go into N1MM in one go

- **Fix: long calls sometimes arrived wrong in N1MM** (e.g. "PHB9CBR/P"
  instead of "HB9CBR/P"), more often on a slow PC. The call was typed key
  by key; v0.7.21's check then read the box while a slow PC was still
  typing, cleared it and typed again - the keys still waiting got mixed in.
  Now the call (and radio B's frequency) is **put into N1MM's box in one
  go** (WM_SETTEXT, cursor at the end): nothing can get mixed up, however
  slow the PC. Then POUNCer reads the box and puts it in again if N1MM's
  wipe came late (up to 3 times). The extra Alt+W key wipe is gone (N1MM's
  {WIPE} command does it).
- `[n1mm] type_mode = settext` (default) or `keys` (typed as before, no
  re-typing).

## v0.7.23 — 2026-10-13 — last spots at start (SH/DX)

- **At start (and after a reconnect) POUNCer asks RBN for the last spots**,
  so there are stations to click right away instead of waiting for new
  spots: `sh/dx/100 spotter=S53WW-#` (your skimmer's last spots), and if
  that gives nothing `sh/dx/30`. They come with their own time, so old
  ones fade / expire as usual. In a team the master passes them on.
  `[rbn] history = 30` (0 = off).

## v0.7.22 — 2026-10-13 — radio B: frequency with the right decimal sign

- **Fix: radio B jumped to a wrong frequency** (e.g. 140001 instead of
  14000.1 kHz) and failed. N1MM reads a typed frequency with the Windows
  number format; on a Slovenian PC the decimal sign is "," so "14000.1"
  was read as 140001. POUNCer now types it with the Windows decimal sign
  ("14000,1"). `[n1mm] freq_decimal = auto` (or force "." / ",").

## v0.7.21 — 2026-10-13 — call typed reliably after the QSY

- **Fix: sometimes the frequency changed but the call didn't arrive in
  the Entry Window.** POUNCer typed the call after fixed short pauses; when
  N1MM / the radio took longer, N1MM's own "clear the call on QSY" wiped it
  again. Now POUNCer **waits until N1MM reports the radio on the new
  frequency** (max `qsy_wait_ms` = 1500), waits `qsy_settle_ms` (250) more,
  then wipes and types the call - and afterwards **reads the callsign box**
  and types the call once more if it isn't there ("[call typed again]" in
  the status line).
- `[n1mm] qsy_wait_ms`, `qsy_settle_ms` in config.ini.

## v0.7.20 — 2026-10-13 — click the Update light to check now

- Main window: the **Update** light ("Up to date (0.7.20) ↻") is clickable -
  it asks GitHub for a new version **right away** (instead of waiting for
  the 6-hour check); a newer exe is downloaded and checked as usual, then
  click the light again (or **Restart**) to start it. macOS: a click on
  "vX available" opens the Releases page.

## v0.7.19 — 2026-10-13 — SO2R: cursor goes back where it was

- **SO2R / SO2V: after a tap (or −/+ Hz) for the other radio the cursor
  returns to where you were** - the same Entry Window, the same box
  (callsign, exchange, ...) and the same cursor position / selection. E.g.
  typing the exchange in Entry Window A, tap a station for radio B on the
  phone: radio B QSYs and gets the call, then the cursor is back in A's
  exchange box. Status line: "[cursor back in Entry Window A]". Only when
  the cursor was in the *other* N1MM Entry Window (not when you were in
  POUNCer's own window or another program). N1MM's green dot (receive /
  keyboard focus) follows the cursor back.
- `[n1mm] return_focus = true` (false = stay in the other radio's window).

## v0.7.18 — 2026-10-13 — SO2R: radio B really QSYs

- **Fix: a tap with radio B chosen put the call into Entry Window B but
  moved radio A.** N1MM's UDP QSY command (radio 2) moved radio A in SO2R.
  Radio B is now QSYed like by hand: POUNCer brings Entry Window B to the
  front, types the frequency in kHz (e.g. `14025.3`) into it and presses
  Enter - N1MM tunes radio B, no transmit - then wipes it and types the
  call. Same for −/+ Hz on B. Radio A unchanged (UDP command).
- `[n1mm] radio_b_qsy = type` (default) or `udp` (the old way).

## v0.7.17 — 2026-10-13 — one band menu for the A / B radio

- Phone band menu: **one row of bands (160-10 m)** again, for the radio
  chosen with the **A / B** key in the header ("Band for radio B"). With A
  it shows that band's spots for radio A, with B for radio B; tap a station
  there and that radio goes to it. The two-row A / B menu is gone.

## v0.7.16 — 2026-10-13 — band menu shows a band, tap QSYs

- **Band menu (phone) no longer QSYs the radio** - it shows **that band's
  spots** for the radio (A or B). Tap a station there and the radio goes to
  it exactly like any spot tap (which works for A and B). Reason: in SO2R
  the band QSY for radio B moved radio A, also with Entry Window B in front.
- Small line: "15m list · B on 20m ✕" while looking at another band - tap
  it to go back. The list follows the radio again as soon as the radio
  changes band (e.g. after the tap). Menu: green = band shown, blue ring =
  band the radio is on. A band in B's row switches the phone to radio B.
- `/api/spots?band=15m` (with `radio`): the list of that band; POUNCer
  builds it on its next tick for as long as a phone asks (10 s).

## v0.7.15 — 2026-10-13 — contest summary, SO2R band fix

- **Contest summary** page (`/summary`, its own page like the help): **Σ**
  next to **?** on the phone page, "Contest summary" in the band menu, and a
  **Summary** button in the main window (opens it in the browser). Shows for
  the open N1MM log: QSOs, QSOs **from POUNCer** (call tapped on that band up
  to 15 min before it was logged) and %, multipliers and mults from spots,
  QSOs / hour on the air (gaps of 30 min+ = off time), best 60 minutes,
  tapped stations worked, a per-band table, rate per hour as bars (POUNCer
  part green) and the list of multipliers worked from spots. Updates every
  minute; Refresh button.
- **Fix (SO2R): band menu and −/+ Hz for radio B moved radio A.** N1MM
  QSYs the radio whose Entry Window has the focus, so - like a spot tap -
  POUNCer now brings Entry Window B to the front first (only with two
  radios; `focus_n1mm`).
- Every tap (tile, NEXT, main window) is kept in `cache\taps.jsonl`
  (14 days) so a restart doesn't lose them. New module `pouncer/summary.py`.

## v0.7.14 — 2026-10-13 — SO2R band menu for both radios

- Phone, SO2R: tapping the frequency opens the band menu with **a row for
  radio A and a row for radio B** (each radio's current band green, "this
  phone" marked), so either radio's band can be changed - also radio B's
  while the phone works A, and the other way round. Payload `rbands`
  {radio: band}. The ▾ menu hint is back next to the bright frequency.

## v0.7.13 — 2026-10-13 — busy-contest test options, A + B frequency

- **Test options** for busy contests (phone page), each on / off under
  *Test options* on the help page (**?**), saved per phone:
  - **Freq from my radio up** (button shows **Freq↑**; tap **Freq** twice
    to switch): the frequency sort starts at the radio frequency instead of
    the band bottom - the station you're on first, then up the band, the
    ones below at the end. The list goes with you as you tune up; NEXT
    walks up the band.
  - **Calm list**: tiles stay where they are instead of reshuffling every
    second. New stations are added at the end (yellow line), gone ones drop
    out, SNR / time change in place; a full re-sort every 15 s, never within
    3 s of touching / scrolling; sort, DX / MLT / ⚡, band or radio changes
    re-sort at once. "calm" in the small line while on.
- **SO2R: both frequencies** in the phone's top row - A with B under it,
  the radio this phone works big and bright (payload `freqs`).

## v0.7.12 — 2026-10-13 — team version check

- **Team version check.** Every POUNCer already announced its version to
  the team; now it is compared. When a team POUNCer runs another version
  than this one, the **Team** light turns **amber** and says which PC is
  on which version (e.g. `Team master (2): 192.168.1.20 on 0.7.9`), the
  team bar at the top turns orange with "VERSIONS DIFFER ... update all to
  the same", and the phone page shows a ⚠ note in its small line.
  A very old POUNCer that doesn't send its version shows as `?`.

## v0.7.11 — 2026-10-13 — SO2R: radio A / B

- **Radio A / B** for SO2R / SO2V. On the phone page a **A / B** key
  (top row, next to the frequency, CLR-sized; only shown when N1MM reports
  two radios - A blue, B orange)
  chooses which radio this phone works: spot taps (QSY + call), F-keys,
  ENTER, −/+ Hz and the band menu go to that radio, and the list follows
  **that radio's band**. Each phone remembers its own choice, so one phone
  can work radio A and another radio B. Main window: **Radio A (A/B)**
  button (clicks, keyboard F-keys and the table follow it).
- How (per N1MM's UDP docs): QSY packet with `radionr` 2 and mouse button
  **Right** for radio 2 ("Left = Radio 1, Right = Radio 2" in SO2V/SO2R);
  typing and keys go to that radio's own Entry Window (`EntryWindowHwnd`
  of its RadioInfo packet - N1MM sends one per radio), and the {WIPE}
  command carries its RadioNr.
- `[n1mm] default_radio = A` (or B) - the radio at start; empty = `radionr`.
  With one radio only A is used, exactly as before.

## v0.7.10 — 2026-10-13 — function keys from the keyboard

- Main window: pressing **F1-F12 on the keyboard** while POUNCer is the
  active window works like in N1MM - POUNCer brings N1MM's Entry Window to
  the front and presses that key there, so the N1MM message is **sent**.
  **Enter** too when it is one of the set keys (`[ui] fkeys`), logging the
  QSO. `[ui] forward_fkeys = true` (false = off).

## v0.7.9 — 2026-10-13 — NEXT button, macOS builds

- **macOS builds** (by S53ZO): every release also has
  `POUNCer-macos-arm64.tar.gz` (Apple Silicon) and
  `POUNCer-macos-x86_64.tar.gz` (Intel), built by the same workflow.
- macOS POUNCer **discovers new versions** too: the Update light turns
  blue with "vX available on GitHub" (download it from the Releases page);
  installing by itself stays Windows-only.

- Phone / browser page: **NEXT ▶** in the footer (right) goes to the next
  station of the list, in the order shown (sort + DX / MLT / ⚡): QSY and
  enter its call, exactly like tapping its tile. It starts after the
  station you tapped last; after the last one it starts at the top again.
  No transmit.
- The **NAR / WIDE** filter buttons are removed (NEXT took their place);
  the `filter_*` lines are gone from config.ini.

## v0.7.8 — 2026-10-13 — (don't use)

- Published by mistake from the commit before the NEXT change: it is
  v0.7.7 inside (and says so). Use v0.7.9.

## v0.7.7 — 2026-10-13 — Restart button restarts at once

- The blue **Restart -> vX** button (update ready) now restarts POUNCer
  right away with the new version - no "are you sure" question.

## v0.7.6 — 2026-10-13 — touch view = the browser page

- The separate Tk **touch view** window is removed. Its place is taken by
  the phone page in the PC's **default browser**: the **Open in browser**
  button (instead of *Touch view*), or `[ui] touch_view = true` to open it
  at startup. One view for phone, tablet and touch screen - with
  everything the page has (run history, ⚡, alerts, filters, CLR ...).
- `[ui] touch_columns / touch_rows / touch_font` are no longer used
  (ignored if still in config.ini).

## v0.7.5 — 2026-10-13 — function keys in one row

- Main window: the function-key buttons (`[ui] fkeys`, e.g. F2 RPRT ...
  ENTER) have their own row, always **one row**: equal buttons sharing the
  window width, narrower when the window is narrow (no wrapping).

## v0.7.4 — 2026-10-13 — auto-update

- **Auto-update** (POUNCer.exe): at start and every 6 hours POUNCer asks
  GitHub for the latest release. If it is newer, POUNCer.exe is downloaded
  in the background, its SHA-256 is checked against the one GitHub
  publishes (asset digest, else the hash in the release notes), and it
  replaces the exe on disk (the running one becomes `POUNCer.exe.old`,
  deleted at the next start). POUNCer **never restarts by itself** - the
  new version runs from the next start, or press the blue **Restart ->
  vX** button next to the lights. A wrong hash or no internet = nothing
  changes. New light **Update**: green = up to date, blue = update ready,
  amber = checking / failed. `[ui] auto_update = true` (false = off).
  `pouncer/update.py`.

## v0.7.3 — 2026-10-13 — connection lights

- Main window, under the MASTER / SLAVE bar: one light per connection -
  **RBN** (or "RBN via master" on a slave), **N1MM** (radio info coming
  in), **Log** (contest log open), **Team** (master / slave and how many
  POUNCers; amber = alone), **Phone** (web view running), **Warm-up**.
  Green = working, amber = waiting / partly, red = not working, grey =
  switched off. `pouncer/lights.py`.

## v0.7.2 — 2026-10-13 — warm-up: show when it was downloaded

- POUNCer.exe main window: `warm-up: 46044 stations known in advance
  (downloaded 2026-10-13 06:52)`.
- After each download POUNCer also writes `cache\warm-up.txt` next to
  `warm.sqlite`: date, stations, contests, years, source, next check.

## v0.7.1 — 2026-10-13 — warm-up list

- **Warm-up**: POUNCer downloads at start (once into `cache/warm.sqlite`,
  refreshed after 30 days) the run history of **46 044 stations** from
  CQWW CW, ARRL DX CW and CQ WPX CW 2021-2026 - submitted logs, and
  reconstructed logs for stations that never sent one. The R% / ~h / ⚡
  marks are there the moment a call is spotted, no per-call lookup wait.
  Calls not in the list are still looked up live. Main window shows
  `warm-up: N stations known in advance`. `[ui] warmup = true` (false =
  off); no download if the file is already there and fresh; harmless
  offline.
- `server/warmlist.py` builds the list from S53ZO's archive (sparse
  checkout); `.github/workflows/build-warmup.yml` (manual) publishes it as
  the `warmup` pre-release.

## v0.7.0 — 2026-10-12 — fade, alert, backup skimmers

- **Fade**: a tile whose station hasn't been re-spotted for 5 min
  (`[ui] fade_minutes`) is dimmed - it has probably stopped calling there.
- **One tile per station and band** (the newest spot) - no doubles from
  drift or several skimmers.
- **Alert** on the phone when a rare CQ (⚡) that is also a new multiplier
  appears on the band: beep (+ vibrate where the phone can; iPhone has no
  web vibration) and a pop-up "⚡ rare CQ + new mult: M0KTZ 7003.1". Once
  per station and band; not for what is listed when the page opens. On /
  off in the band menu (saved per phone). Sound needs one tap on the page
  first (browser rule).
- **Backup skimmers**: if the chosen skimmer (S53WW) sends nothing for 5 min
  (`[rbn] backup_after_minutes`), spots from `[rbn] backup_spotters` (call
  prefixes) or - if empty - every skimmer on your continent are used until
  it spots again. Main window: `BACKUP: S53WW quiet - using skimmers in EU`;
  phone: "⚠ backup skimmers" in the status line. In a team the master
  decides and passes the spots on. `rbn.SpotterFilter`.
- Help page and README updated; `/api/spots` gives `age`, `fade_s`,
  `backup`.

## v0.6.2 — 2026-10-12 — team over ZeroTier too

- The team announcement now goes out of **every network adapter** (LAN,
  ZeroTier, ...): one broadcast socket bound to each local IPv4 (Windows
  sends a broadcast only out of the adapter the socket is bound to; the
  list is re-read every 60 s, e.g. ZeroTier coming up later). Before, only
  the main adapter was used, so POUNCers on ZeroTier didn't see each other.
- POUNCers that know each other also talk **directly** (unicast), and spots
  / run history go only directly (no broadcast flood).
- New `[team] peers = 10.66.66.5, 10.66.66.8`: extra POUNCer IPs for
  networks that drop broadcasts.

## v0.6.1 — 2026-10-12 — MASTER / SLAVE in the Windows window

- The main window shows the team role at the top in a coloured bar:
  **MASTER** (green: this one talks to RBN for the team), **SLAVE** (blue:
  spots come from the master at <IP>), **ALONE** (grey: no other POUNCer on
  the network) or "Team off". The window title says `POUNCer 0.6.1 -
  MASTER` / `- SLAVE` too.

## v0.6.0 — 2026-10-12 — POUNCer team (several on one network)

- **Team mode** (`pouncer/team.py`, `[team] enabled = true`, UDP port
  12079): POUNCers on the same network (e.g. one per band / PC) find each
  other by UDP broadcast every 2 s - nothing to configure.
- **Master / slaves**: the one running longest - with a working RBN
  connection - is the master. Only the master connects to RBN; it passes
  its (S53WW-filtered) spots to the slaves, which don't connect at all.
  Master gone (6 s without a sign) or its RBN down over a minute -> the
  next longest-running one takes over. A new POUNCer waits 3 s before
  connecting to RBN so it doesn't log in just to hand over.
- **Shared learning**: every run-history result one learns is sent to all;
  a POUNCer that joins later fetches everything known from the master
  (`GET /api/runhist`). Each call is downloaded from GitHub only once for
  the whole station. The cq-minutes come from the same spots everywhere.
- Shown as `team: master (3 POUNCers)` / `team: slave of 192.168.1.10` in
  the main window's RBN line, and **M** / **S** at the start of the phone's
  status line (help page explains it).
- `RunHistory.merge` / `snapshot` / `on_learn`, `WebServer.set_runhist_provider`.
  Tests: election, spot relay only from the master, sharing, joining
  later, failover - two real teams on one machine.

## v0.5.12 — 2026-10-12 — "~7h"

- Hours on the air shown as an approximation: `~7h` (tiles, tooltip, help,
  README).

## v0.5.11 — 2026-10-12 — N1MM's own {WIPE} before every call

- Tapping a spot now first sends N1MM its own **`{WIPE}`** command (RadioCmd
  packet on the UDP control port, like NAR / WIDE) so N1MM wipes the Entry
  Window itself, whatever has the keyboard; Alt+W stays as a backup. Then
  0.2 s wait, the callsign box is emptied directly, and the clicked call is
  typed.

## v0.5.10 — 2026-10-12 — callsign box always clean

- Tapping a spot sometimes left several calls in N1MM's callsign box
  (Alt+W wipe not done yet when the call was typed). Now each tap: Alt+W
  (wipes call + exchange), then the focused callsign box is **emptied
  directly** (WM_SETTEXT "" on the focused EDIT control), then the call is
  typed (so N1MM still runs its dupe / mult checks). Status says
  `[box not cleared]` if the box couldn't be found.
  `win32.clear_focused_edit`; a Windows-only test on a real EDIT box runs
  in the build.

- README: "Reading a tile" table (colours, marks, line format); tile layout
  in ARCHITECTURE.

## v0.5.9 — 2026-10-12 — first-heard time on the tiles

- Tile line 2 starts with the **UTC time the station was first spotted on
  that frequency**: `1132Z 22dB cq3m` (from the RBN tracking; a spot not
  tracked yet shows its own spot time). Tooltip: "calling on this
  frequency for 3m (since 1132Z), last spot 1135Z". Help page updated.
- `OnFreqTracker.first_heard`; `/api/spots` gives `first` per spot.

## v0.5.8 — 2026-10-12 — bold frequency, cq3m, fit

- Spot frequency on the tiles in **bold** (white).
- Time on frequency written `cq3m` / `cq1h35` (was `CQ 3m`).
- Mode shown only when it isn't CW (e.g. `RTTY`) - saves room.
- Tiles that still don't fit (long call + every mark) get slightly smaller
  text automatically; under 380 px the details are a bit smaller. Checked
  320-430 px: everything fits from 360 px up.

## v0.5.7 — 2026-10-12 — "17dB"

- Signal strength written without a space: `17dB` (phone tiles, help page,
  touch view).

## v0.5.6 — 2026-10-12 — pop-up next to ENTER

- The pop-up message now appears **level with the ENTER key** (the last
  key on the right), centred over the spot list so it never covers the
  keys; without keys, just above the footer; kept on screen in landscape.
  Positioned from JS (`placeToast`) each time it shows.
- Dark grey with a light border (was the same green as the tiles).

## v0.5.5 — 2026-10-12 — help page

- Phone: **help page** (`/help`) explaining every button, colour and mark:
  top row (frequency / band menu, CLR, sorts, DX, MLT, ⚡, ↻), the status
  line and orange log bar, the tiles (tap, hold, yellow / green / magenta /
  blue, R% / h / * / ⚡ / CQ 3m), the F-keys and ENTER, the bottom row
  (WPM, ±25 Hz, NAR / WIDE) and the pop-ups. Opens from the small **?** at
  the end of the status line and from the band menu; "Back to the spots".

## v0.5.4 — 2026-10-12 — CQ time on frequency (from RBN)

- Each tile shows **`CQ 3m`**: how long the station has been calling on
  that frequency, learned live from the RBN spots (no internet lookup). A
  re-spot within 0.5 kHz and within 20 min of the last one = still there;
  moved or silent longer = starts again. Shown as `CQ 27m` / `CQ 1h35` in
  place of the spot time (which moves to the tile's tooltip).
- With R% / ⚡ this tells "rare runner, just started" - the best moment.
- `rbn.OnFreqTracker`; `/api/spots` gives `cq_min` per spot.

## v0.5.3 — 2026-10-12 — run history over the last 6 years

- Run history now uses the station's logs of the **last 6 years** of the
  same contest + mode (e.g. CQWW CW 2020-2025, up to 6 logs; was only the
  newest log). Run % is over all their QSOs, hours = average per contest.
  No log of this contest: its **other contests in the same mode** (CW
  contest open in N1MM -> CW contests) of those 6 years. Reconstructed logs
  still only for stations that never sent one.
- A call's logs download in parallel (12 downloads at a time overall).
  Real archive (CQWW CW): S50R R82% 24h (6 logs), K3LR R68% 46h (6),
  9A1A R85% 48h (4), S53M R81% 45h (6), S53CC R77% 15h (1), OH2BH R41% 13h
  (2: 9 % in 2025, more in 2020 - no longer marked), M0KTZ R6%* 3.5h ⚡.
- Cache file `cache/runhist3.json` (older entries were from one log only).

## v0.5.2 — 2026-10-12 — CLR on the phone

- Phone header: **CLR** button in front of Time clears every spot from the
  list (e.g. old spots from before the contest started); new spots come in
  again as RBN sends them. The pop-up offers **Undo** for 5 s (brings the
  cleared spots back; newer spots of the same call win). Same as the main
  window's "Clear spots". New `GET /api/clear[?undo=1]`.

## v0.5.1 — 2026-10-12 — own call from Change Your Station Data, never listed

- POUNCer's own call is now the **open log's station call** (N1MM Config >
  Change Your Station Data = the log's `Station` table), read with the log
  and re-read when another log is opened (e.g. a CR3A log -> CR3A, home
  continent AF). Fallback: `[rbn] callsign`, then N1MM's ini (as before).
- **Your own station is never in the list** (bug seen in the contest: own
  RBN spots showed up). Also `/P`, `9A/S55OO` style variants.
- Home continent (EU/DX colouring) follows that call; the main window's Log
  line shows `station: S55OO (EU)`; `/api/spots` gives `station`.
- `worked.same_station`, `WorkedLog.station_call`.

## v0.5.0 — 2026-10-12 — rare CQ: run % + hours on air, reconstructed logs

- Run history also measures **hours on the air** in the station's last log
  of the contest (time between QSOs; a pause over 30 min = off time). Tiles
  show e.g. `R11%* 4h`.
- **⚡ = rare CQ**: runs under 30 % of its QSOs **or** on the air under 6 h.
  The ⚡ sort puts rare ones first (then lowest run %, then fewest hours),
  unknown last.
- Stations that never sent a log now use the archive's **reconstructed
  logs** (rebuilt from other stations' logs), marked `*`: a minimum - only
  QSOs with stations that sent logs. Example M0KTZ (8 logs, all
  reconstructed): CQWW CW 2025 = 75 QSOs, 11 % run, 4.1 h -> `R11%* 4h ⚡`
  (was no info). Submitted logs are always preferred.
- Real archive check: OH2BH R9% 15h ⚡, S50R R82% 23h, K3LR R65% 48h,
  S53CC R77% 15h, 9A1A R84% 48h.
- Cache file is now `cache/runhist2.json` (old "no info" entries would
  have hidden the reconstructed results). `/api/spots` gives `run`,
  `hours`, `rec` per spot and `rare_hours`.

## v0.4.1 — 2026-10-12 — run list file on Windows (no server needed)

- POUNCer reads a ready-made **`runlist.sqlite`** (built by
  `server/runlist.py`) straight from its folder: `[ui] run_list =
  runlist.sqlite` (default; missing file = ignored). The whole list (CQWW
  CW+SSB 2023-2025, 47 879 logs) loads in 0.16 s at start, so the R% / ⚡
  marks are there at once with no Docker, server or network. Calls not in
  the list still come from GitHub. `RunHistory.load_run_list`.
- The Docker server (`run_server`) stays optional, e.g. for several PCs.

## v0.4.0 — 2026-10-12 — run list server (Docker), live re-sort

- New **run list server** (`server/`: `runlist.py`, `Dockerfile`,
  `docker-compose.yml`, README) for a Docker host on ZeroTier / LAN. First
  start downloads only CQWW CW + SSB logs of the last 3 years from S53ZO's
  archive (partial clone + sparse checkout) and computes every station's
  run %: measured 47 879 logs, 3.3 GB, 3.5 min -> 2.6 MB `runlist.sqlite`,
  12 190 CW calls (OH2BH 9 %, K3LR 65 %, S50R 82 %). Serves
  `/runs?contest=&mode=` (whole list, 130 KB in 0.09 s), `/run?call=`,
  `/status`.
- POUNCer: `[ui] run_server = http://<host>:8077` - loads the whole list for
  N1MM's contest + mode once, so R% / ⚡ show the moment a call is spotted;
  calls not in the list (e.g. S53CC: last CQWW CW log 2020) still come from
  GitHub one by one. Server down = GitHub as before.
- Phone page: the list re-sorts live as run % arrives (every 1 s poll, ⚡
  sort on); it stays still while a tile is touched and 0.4 s after, so a
  re-sort can't swap the tile under your finger.
- `.dockerignore`; tests for the server (HTTP, newest year, header call)
  and for the list mode (no GitHub when the server knows the call).

## v0.3.1 — 2026-10-12 — run history fast, ⚡ sort

- Run history is looked up **8 calls at a time** (was one by one) and from
  the **newest log only** (was 2). Measured for S53CC: index shard 1.27 MB
  in 0.78 s + log 105 KB in 0.44 s + 3 ms to compute = ~1.2 s for a call
  never seen before (~0.45 s once its shard is cached; instant once the
  call is cached). A band with 40 new calls: all known after ~6 s instead
  of ~49 s (simulated with those download times). Two calls in the same
  shard download it once; the cache file is written atomically.
- New **⚡** header button (next to MLT): rarely-running stations on top =
  lowest run % first, unknown last; DX / MLT still group on top of it.
  Saved per phone like the other toggles.
- Header buttons a bit tighter below 400 px so the frequency always shows
  in full (checked at 320-430 px).

## v0.3.0 — 2026-10-12 — run history from the contest-log archive

- Phone tiles show how often a spotted station **runs**: `R81%` = 81% of
  its QSOs in past logs were made calling CQ (same frequency as one of its
  last two QSOs on that band). **⚡** = runs under 30%: a station that
  mostly searches but is spotted calling CQ won't stay long - work it now.
  Hover / long text in the tile title explains it.
- Data: S53ZO's public archive
  (github.com/s53zo/Hamradio-Contest-logs-Archives). The call's `SH6`
  shard (`logs_XX.sqlite`, XX = crc32(CALL) & 0xff, ~1.4 MB) says which logs
  exist; the newest 2 of the same contest + mode (N1MM's contest, e.g.
  CQWWCW -> `CQWW` CW; else any contest in that mode, never reconstructed
  logs) are downloaded and measured. Fewer than 30 QSOs = no info.
- Runs in one background thread, nothing blocks; shards and results are
  kept in a `cache` folder next to config.ini (`runhist.json`), so each call
  is fetched once. No internet = simply no info.
- New `pouncer/runhist.py`; `[ui] run_history = true` (false = off);
  `/api/spots` gives `run` per spot and `rare_run`.

## v0.2.10 — 2026-10-11 — NAR / WIDE set the filter by CAT (Flex)

- NAR / WIDE no longer use N1MM's Alt+' **toggle** (POUNCer could never know
  which width the radio was on, so the buttons kept ending up reversed).
  They now send an absolute CAT command to the radio through N1MM: the
  undocumented N1MM `<RadioCmd>` UDP packet (port 13064, as other N1MM
  control apps use) carrying the macro `{CAT1ASC <cmd>}`. NAR always sets
  narrow, WIDE always sets wide, and every tap is sent.
- New `[ui] filter_narrow_cat` / `filter_wide_cat`. `config.ini` ships with
  FLEX-6000 (SmartSDR CAT) values: `ZZFI05;` (narrow) and `ZZFI02;` (wide)
  = filter preset 05 / 02 of the current mode (00 widest .. 07 narrowest).
  Change the numbers to the presets you like; Kenwood-style radios can use
  e.g. `FW0250;`. Both empty = the old Alt+' toggle behaviour.
- `n1mm.radio_command_xml`, `n1mm.cat_macro`,
  `N1MMController.send_radio_command`, `RadioState.active_radio_nr`;
  `/api/spots` gives `filter_mode` (`cat` / `toggle`).
- Note: N1MM's Bandmap Wide/Narrow indicator follows only its own button,
  not the CAT commands.

## v0.2.9 — 2026-10-11 — Windows window: nothing cut off when narrow

- Main (Tk) window, top part: when the window was made narrower, the end of
  the long status line and the row of buttons were cut off at the right.
  Now:
  - the status is three lines: **N1MM** (frequency, band, mode), **RBN**
    (status, spotter, mode, band, spots, hidden) and **Log** (log name,
    worked, QSOs per band) - the log info used to be on the end of the RBN
    line;
  - every text line (also the phone-view and status lines at the bottom)
    wraps onto more lines instead of being clipped;
  - Sort, the two checkboxes, the F-keys and Clear spots / Reconnect log /
    Touch view flow left to right and move onto a second / third row as
    the window gets narrower (new `pouncer/flow.py` + `app.FlowFrame`);
  - the window can be made narrower: minimum width 420 px (was 720).
- Build: a real-Tk layout test (`tests/test_tk_layout.py`) runs on the
  Windows runner; its result is written into the release notes.

## v0.2.8 — 2026-10-11 — pop-up hides completely

- The pop-up message could stay on screen after hiding (seen on the
  iPhone): it was only faded out (opacity / visibility). Now, after the
  fade, it is taken out of the page completely (`hidden` attribute ->
  `display: none`), both after the 5 s timeout and when tapped; it starts
  hidden too. New `hideToast()` in the page script.

## v0.2.7 — 2026-10-11 — pop-up message at the top

- The pop-up message (toast) now appears at the **top**, just under the
  header (`top: --hdr + 12px`), instead of above the footer - well clear of
  the footer buttons. Dark shadow and a light edge so it stands out over
  the spot tiles. Still 5 s, tap to close.

## v0.2.6 — 2026-10-11 — NAR/WIDE no longer reversed, pop-up higher

- **NAR / WIDE were reversed**: POUNCer started with the filter width
  "unknown", so the first tap always sent N1MM's Alt+' toggle - with the
  radio already narrow, NAR made it wide, and from then on every button did
  the opposite. POUNCer now starts assuming **narrow** (NAR lit), so NAR
  does nothing and WIDE switches to wide. Set by the new
  `[ui] filter_start = narrow` (`wide`, or empty = unknown). Holding a
  button 1 s still toggles the radio without changing the lit button, to
  resync if they ever differ.
- Pop-up message raised one more row: now **three** tile rows above the
  footer (still 5 s, tap to close).

## v0.2.5 — 2026-10-11 — callsign from N1MM, none in config.ini

- `config.ini`: `callsign = S55OO` is now commented out, so the file can be
  given to others as is. With no `[rbn] callsign`, POUNCer uses the call N1MM
  has in `N1MM Logger.ini` (`[Packet] Logon Callsign`, else the Entry Window
  `Operator`) for the RBN login and the home continent. If none is found,
  the status says "no callsign: set [rbn] callsign in config.ini". New
  `worked.n1mm_station_call()`; the built-in default is now empty (was
  S55OO).

## v0.2.4 — 2026-10-11 — pop-up message higher, 5 s

- The pop-up message (toast) now shows two tile rows above the footer, so it
  never covers the footer buttons. Before, a "hidden" toast was only slid
  80 px down - right onto the footer; now it fades out completely.
- Every message stays 5 s (was 1.2 s; Undo was already 5 s); tap it to close
  it sooner.

## v0.2.3 — 2026-10-11 — RX filter NAR / WIDE in the footer

- Right third of the footer: **NAR** and **WIDE** buttons for the radio's
  receive filter, like the Wide/Narrow button on N1MM's Bandmap. N1MM has
  only a toggle for it (**Alt+'** in the Entry Window, using the filter
  codes set in the Bandmap's "Set Transceiver Filter Codes"), so POUNCer
  remembers which width it set and lights that button amber:
  - tap the dark button: Alt+' is sent and that button lights up;
  - tap the lit one: nothing is sent ("Already narrow");
  - **hold 1 s**: Alt+' is sent but the label stays - use it if the radio
    and the lit button differ (after the Bandmap button was used, or at
    start, when neither is lit).
  New `GET /api/filter?w=narrow|wide[&fix=1]`, `win32.send_filter_toggle`
  (virtual key VK_OEM_7, works with a Slovenian keyboard too), `filter` in
  `/api/spots`. Does not transmit.

## v0.2.2 — 2026-10-11 — rounded selection ring, version shown

- The selected (tapped) station's yellow border is now drawn as a rounded
  ring (box-shadow) instead of an outline - older iOS draws outlines with
  square corners. It combines with the magenta mult bar and the blue
  tuned-to glow.
- The version is shown in the page title (browser tab) and the main window
  title, e.g. "POUNCer 0.2.2", so an old copy still running on port 8080 is
  easy to spot.

## v0.2.1 — 2026-10-11 — footer (VFO step, CW speed), sticky selection

- **Footer** on the phone page with four buttons (none of them transmit):
  - **−25 Hz / +25 Hz**: move the VFO via N1MM (`radio_setfrequency`, same as
    a spot click). Steps from the last target it set, so repeated taps don't
    drift on N1MM's 10 Hz RadioInfo resolution (3 x +25 = exactly +75 Hz);
    after tuning by hand it steps from the radio again. Step size:
    `[ui] tune_step_hz = 25`. New `GET /api/tune?hz=±N`,
    `n1mm.next_tune_khz`.
  - **WPM − / WPM +**: press PgDn / PgUp in the N1MM Entry Window = N1MM's
    CW speed down / up (by the step in N1MM's Configurer). `/api/key` now
    also takes `PgUp` / `PgDn`; `win32.send_cw_speed`.
  Layout: **WPM − / WPM +** on the left, **−25 / +25 Hz** in the middle,
  right side (under the key column) left free. The key column and the list
  keep clear of the footer.

- Phone page: the station you tap keeps its **yellow border** until you tap
  another one (or it leaves the list - worked, aged out, removed); before, the
  border vanished after 0.9 s. It stays yellow when it is also the tuned-to
  station (blue glow around it).

## v0.2.0 — 2026-10-11 — first GitHub release

- Code published at **https://github.com/s55oo/POUNCer** (AGPL-3.0), first
  commit `07f46ae`. Scanned before publishing: no passwords, tokens or keys
  (config holds only the callsign, skimmer and RBN host).
- First Actions build (run 38150237295) passed: tests, bootloader compiled
  from source, build, SHA-256, Defender scan, artifact.
- The workflow now also publishes a **GitHub Release** (POUNCer.exe +
  config.ini, SHA-256 in the notes) when a `v*` tag is pushed, or when
  *Run workflow* is given a **release** tag (the workflow then creates the
  tag itself). Release ritual: bump `__version__` + `pyproject.toml`,
  CHANGELOG, commit, push, then tag or *Run workflow* with the tag.
- README: new **Download** section (Releases page).
- Version 0.2.0.

## 2026-10-11 — log detection, reconnect, QSO counts, phone layout

Work done after taking the project over from the earlier OpenCode sessions.
Direction: moving towards a **web-only app** (server + `config.ini`); the Tk
GUI is kept for now while we observe which files are really needed.

### Already in the code when taken over (now documented)

- **Sort buttons** (Time / Freq / SNR) in the main window header and on the
  touch board. They share the sort state with the table's column headings;
  the touch board now follows the chosen sort instead of always SNR.

### N1MM log detection — "open a log" (`worked.py`, `win32.py`, `web.py`, `app.py`)

- POUNCer now knows whether N1MM actually has a log open. States
  (`WorkedLog.log_state`): `ok`, `n1mm_not_running`, `no_ini`, `no_log`,
  `log_missing` (plus `unknown` before the first check).
- **N1MM running check:** N1MM leaves `DXLog Name=` in its ini after it exits,
  so the ini alone can't tell. New `win32.is_n1mm_running()` scans the running
  processes for `N1MM Logger.net.exe` (stdlib `ctypes`,
  `CreateToolhelp32Snapshot`). Returns None on non-Windows → check skipped.
- New `worked.inspect_active()` reports *why* no log was found (no ini / ini
  names no log / file missing). `read_active()` keeps its old behaviour.
- While no log is open: the worked set is cleared (nothing is hidden), spots
  still show, and the ini is re-checked every 2 s (`RETRY_SECONDS`) so the
  warning clears quickly once a log is opened.
- Fixed: after a log disappeared, the status could flip back to "N calls"
  using the stale path. Closing now resets the path, signature and worked set.
- **Phone page:** orange banner with the reason, e.g. *"No log open in N1MM -
  open one with File > Open Log"* or *"N1MM Logger+ is not running - start it
  and open a log"*.
- **Main window:** the RBN line shows `LOG: <message>` instead of the worked
  status when no log is open.

- **Fix (after first Windows test):** the process check looked for
  `N1MM Logger.net.exe`, but the real exe is `N1MMLogger.net.exe` (no space,
  confirmed in `C:\HAM\N1MM Logger+`), so POUNCer wrongly said "N1MM is not
  running". Names are now compared without spaces. An empty/failed process
  scan now means "can't tell" (no warning), and a RadioInfo packet from N1MM
  within the last 30 s (`RADIO_ALIVE_SECONDS`) counts as proof N1MM is running.
  New `tests/test_win32.py`.

### Reconnect

- `WorkedLog.request_recheck()` forces an immediate ini re-read and full log
  reload (even if the file signature looks unchanged).
- Phone page: **Reconnect** button in the banner and an always-visible
  **↻ Log** button. New endpoint `GET /api/reconnect` → `("reconnect",)` on the
  web queue → `PouncerApp._reconnect_log()`.
- Main window: **Reconnect log** button.

### QSO counts per band

- The worked-log read now also counts QSOs per band for the open contest
  (`WorkedLog.qso_count`, `band_qsos()` in band-plan order; dupes included).
- `/api/spots` has a new `qsos: {total, bands: [{band, count}]}` field.
- Phone status line: `12 needed spots · QSOs 40m 6 · 20m 15 · total 21 ·
  S55OO_26 #8 CQWWCW` — the band you are on is highlighted yellow.
- Main window RBN line: `QSOs: 40m 6 20m 15 (total 21)`.

### Phone page layout (`web.py`)

- Sort buttons moved into the **top header row**, next to the band/mode title
  (the `POUNCer` word is hidden on phones to make room).
- Status line moved under the header row: one line, 11 px, ends with "…" if
  too long; `.s3db` dropped from the log name, contest `#nr` hidden on phones.
- **Compact tiles on phones** (< 620 px wide): half height (46 px), callsign
  left and freq / mode / SNR / time right on one line — about 10 callsigns fit
  on an iPhone 16 instead of 5. Wider screens keep two columns of big tiles.
- Spot details (freq, mode, SNR, time) one font size smaller (13 px).
- Header shows the radio's **exact frequency in kHz** (e.g. `14025.5 kHz CW`)
  instead of the band (`20m CW`); falls back to the band when N1MM sends no
  RadioInfo. `/api/spots` has a new `freq` field. On phones the reconnect
  button shrinks to just **↻** so the header stays on one line.
- **Band picker:** tap the frequency in the header (▾) to get big
  160 / 80 / 40 / 20 / 15 / 10 m buttons (current band green). Choosing one
  QSYs the radio via N1MM (`radio_setfrequency`, never transmits) to the last
  frequency used on that band this session, or a CW default
  (1820 / 3520 / 7020 / 14020 / 21020 / 28020 kHz). New `GET /api/band?band=`
  (contest bands only, else 400), `bands.CONTEST_BANDS` /
  `DEFAULT_BAND_KHZ`, `PouncerApp._qsy_band` + per-band frequency memory.
  On phones the header shows just the frequency (no "kHz", no mode).
- **Key buttons** (F2, F3, MyCall, Enter) are all **green**, turn **red** while
  pressed and stay red for 0.8 s after a tap. Same on the Tk touch board.
- Key buttons 30% bigger on the phone page (21 px text, 12 px vertical
  padding); they share the row equally (max 180 px each) so F2 / F3 / MyCall /
  Enter fit on one line on an iPhone 16.
- **Key column on the right:** the F2 / F3 / MyCall / Enter keys moved out of
  the header into a column on the right side of the spot list, F2 at the top
  going down. Each key is exactly two spot rows tall (phone: 98 px = 2 × 46 px
  + gap; wide: 2 × 84 px + gap) and lines up with the rows; the column is
  sticky (stays visible while the list scrolls) and shrinks only if the window
  is too short for all keys. On phones the spot details now sit on two short
  lines (`freq mode` / `SNR time`) so the narrower tiles still fit; 12 calls
  still fit on an iPhone 16.

### EU / DX marking (`cty.py`, `app.py`, `web.py`)

- Every spot's callsign is looked up in **N1MM's own country file**
  (`Documents\N1MM Logger+\SupportFiles\wl_cty.dat`, kept current by N1MM;
  override with `[rbn] cty =`). Our continent comes from `[rbn] callsign`
  (S55OO → EU); a spot on any other continent is **DX**.
- Phone page: **DX callsigns are yellow**, EU callsigns white (an orange
  continent badge was tried first and replaced). Tap-and-hold / hover shows
  the country. Long portable calls shrink so tiles stay one row high.
- Main window: new **Cont** column (sortable); DX rows get a light orange
  background. Touch board: DX callsigns in yellow.
- `/api/spots` spots have new `cont`, `country`, `dx` fields; payload has
  `home_cont`.
- New `pouncer/cty.py` (stdlib): CTY parser with longest-prefix match, exact
  `=CALL` entries, `{CONT}` overrides, portable calls (`EA8/DL1ABC`,
  `DL1ABC/EA8`, `/P`, `/4`; `/MM` = none). N1MM's file has multi-line `#`
  comments containing `;` - they are stripped first. Checked against the real
  `wl_cty.dat`: 45/45 sample calls on the right continent (incl. UA vs UA9,
  TA1 vs TA2, EA8, CT3). New `tests/test_cty.py`.

### Multipliers - MLT button (`worked.py`, `cty.py`, `app.py`, `web.py`)

- POUNCer reads the open contest's multiplier types from N1MM (`Contest`
  table, e.g. CQWWCW = `ZN` + `CountryPrefix`, CQWPX = `WPXPrefix`) and what
  is already worked from the log (`DXLOG.ZN / CountryPrefix / WPXPrefix`,
  open contest only). Zone and country count **per band**, a WPX prefix once
  per contest. IARU contests use the ITU zone.
- Each spot gets a count: **2 = double mult** (e.g. new zone + new country),
  **1 = single**, 0 = none. Zone / country / WPX prefix come from N1MM's
  `wl_cty.dat`; the CQ/ITU zone now also uses N1MM's call-area hints (the
  `#` blocks: W6 -> zone 3, RA9H.. -> 18, VE7 -> 3, VK6 -> 29, ...).
- Phone page: **MLT** button next to DX - doubles first, then singles, then
  the rest, each group still in the chosen Time / Freq / SNR (and DX) order.
  Mult tiles have a magenta bar on the left: thick = double, thin = single.
  Main window: new sortable **Mult** column (`MM` / `M`).
- Checked on the real log (CQWW CW #8): K1ABC on 20m = double, OH2BH and
  RA9HA = single, RV3DEP / S51A = none.
- Contests whose multipliers are other kinds (sections, states, exchange)
  show no mults yet.

### Remove a call from the list (long press)

- Phone page: **hold a callsign tile for 2 s** -> "Remove K1ABC (14015.5) from
  the list?" -> **Remove**. The call stays hidden on that band until POUNCer
  restarts (even when RBN spots it again); the toast offers **Undo** for 5 s.
  A short tap still QSYs; the list doesn't redraw while a tile is held.
  New `GET /api/hide` / `/api/unhide?call=&freq=` -> `_set_removed`.

### Beacons hidden (`rbn.py`, `app.py`, `config.ini`)

- Beacon spots are no longer shown (phone page, table, touch board): RBN type
  `BEACON` or `NCDXF B` (international beacon project), or a callsign ending
  in `/B`. New `rbn.is_beacon()`, filtered in `_visible_spots`. Setting
  `[rbn] hide_beacons = true` (default); `false` shows them again.

### "Tuned to" highlight (`web.py`, `app.py`)

- The spot nearest the radio frequency (within **0.5 kHz**, `ON_FREQ_KHZ`)
  is the station you are on: **light-blue outline** on the phone page,
  light-blue row in the main window table, blue tile on the touch board.
  Only one at a time; it follows the radio as you tune (the table/touch
  board redraw when the RadioInfo frequency changes) and disappears when you
  are between spots.

### DX-on-top button and more keys (`web.py`, `config.py`, `config.ini`)

- New **DX** toggle next to **SNR** on the phone page: when on (yellow), DX
  spots come first and EU after, each group still in the chosen Time / Freq /
  SNR order (stable sort). Remembered in the browser (`pouncer.dxfirst`).
- Keys are now **F2 RPRT, F3 TU, F4 CALL, F5 HisCALL, F7 ?, ENTER**
  (`fkeys = F2:RPRT F3:TU F4:CALL F5:HisCALL F7:? Enter`; F5 and F7 added,
  Enter last) - in `config.ini` and the built-in default. Each key shows the
  key name big and its label underneath in smaller text (phone page); the
  main window shows "F2 RPRT", the touch board "F2" over "RPRT". Six keys fit
  down the right side on an iPhone 16 (two rows each; they shrink a little
  on shorter screens).
- Fix: the phone-only sizes of the header sort buttons were overridden by
  the general rule, so they never applied; they do now (header fits on one
  line at 360-393 px with the extra DX button).

### Phone-view address in the main window (`web.py`, `app.py`)

- New **Phone view** line in the main window:
  `Phone view: http://10.66.66.5:8080 (ZeroTier)  listening on 0.0.0.0:8080`.
  Shows the ZeroTier address when ZeroTier is running, otherwise the LAN
  address; re-checked every minute. If the port is in use it says so.
- `parse_ipconfig` / `adapter_ipv4s` / `pick_web_address` in `web.py`
  (stdlib; works with localised Windows, e.g. Slovenian `Naslov IPv4`).

### Exe flagged by antivirus — build like Callbooker 1.11

- The exe could not be copied to another PC: Windows Defender flags onefile
  PyInstaller exes built with the prebuilt bootloader
  (`Trojan:Win32/Wacatac.B!ml`, false positive).
- New `.github/workflows/build-exe.yml` (copied from `s55oo/N1MM_callbook`):
  clean Windows runner, tests, **bootloader compiled from source**, build,
  SHA-256 + Defender scan, artifact `POUNCer` (exe + config.ini).
- `POUNCer.spec`: `upx=False`; `build.bat` now builds from the spec instead
  of passing options (which regenerated the spec).
- Repo: https://github.com/s55oo/POUNCer - the workflow lives in
  `.github/workflows/build-exe.yml` there (a copy sits in `ci/` in the local
  working folder, because the remote file tools may not write `.github`).

### Tests

- `test_worked.py`: log-open states (missing ini, ini without log, missing
  file, N1MM not running, "can't tell"), reconnect picking up a newly opened
  log, reconnect re-reading an unchanged log, per-band QSO counts.
- `test_web.py`: `/api/reconnect` (handler called; 404 when not wired), page
  contains the banner and reconnect hooks.
- 79 tests, all passing (Linux). Checked against a copy of the real log
  (`S55OO_26.s3db`, contest #8 CQWWCW): log found, 15 QSOs on 20m, latest
  WAL-only QSOs detected as worked.

### Not yet verified on Windows

- `is_n1mm_running()` (process scan) — run the app, close N1MM, the banner
  should appear within ~10 s.
- `dist\POUNCer.exe` has **not** been rebuilt; run `build.bat`.

### Files changed

`pouncer/worked.py`, `pouncer/win32.py`, `pouncer/web.py`, `pouncer/app.py`,
`tests/test_worked.py`, `tests/test_web.py`, new `tests/test_win32.py`,
`POUNCer.spec`, `build.bat`, new `.github/workflows/build-exe.yml`, `README.md`, `ARCHITECTURE.md`,
new `CHANGELOG.md`.

### Web-only migration notes (for later)

- Only `pouncer/app.py` uses tkinter. Its non-GUI half (spot store,
  `_visible_spots` filter, prune, tick loop, RBN client management,
  `_act_on_spot`, `_press_key`, `_reconnect_log`, web payload) should move to an
  engine module; the rest (`_build_ui`, table, touch window, labels) can go.
- Tk-only config keys: `[ui] trigger`, `touch_view`, `touch_columns`,
  `touch_rows`, `touch_font`; `[web] enabled` becomes meaningless.
- The "Also enter callsign" / "Hide worked" toggles exist only in Tk and need
  web equivalents.
- `build.bat` / `POUNCer.spec` use `--noconsole`; a headless server needs a
  console window or a tray icon.
- The server must keep running on the N1MM PC (SendInput keystrokes, UDP to
  localhost, reading the `.s3db`).
