# POUNCer

**Search & pounce helper for N1MM Logger+ contesting.** POUNCer follows the
band your radio is on and shows who is calling CQ there right now - live
**Reverse Beacon Network** spots from a chosen skimmer (default **S53WW**) on
CW, and **DX-cluster** spots on SSB. Each station is marked with what helps you
decide: new multiplier, already worked, and whether it usually runs for hours
or only briefly (from 5 years of contest logs). **One tap** tunes the radio -
radio A or B in SO2R / SO2V - and puts the call into N1MM's Entry Window.
Use it on the PC, or on a phone or tablet next to the radio; several
operators' POUNCers share one feed as a team.

Windows (POUNCer.exe) and macOS; nothing to install - put the exe and
`config.ini` in a folder next to N1MM and start it.

> **New to POUNCer? Read the [one-page overview](docs/OVERVIEW.md) first** -
> what it does, how it works, getting started, and the parts built on
> **S53ZO's** work.

<p align="center"><img src="docs/phone-view.jpg" width="320"
  alt="POUNCer phone page on 40 m: frequency with band menu, sort and filter buttons, spot tiles, the key column F1 CQ to F11 with half-size keys, ENTER and SPOTit, WPM / Hz / NEXT at the bottom"></p>

*The phone page in a contest on 40 m: frequency 7022.2 (tap it for the band
menu, also **ALL bands**), CLR / Time / Freq / SNR / DX / MLT / ⚡ sorting,
needed spots and QSOs per band under it. Tiles sorted by frequency: green =
strong (20 dB+), ⚡ = rare CQ, **?** = not in Super Check Partial, run % and
hours from past logs (R81% ~3h), first heard, SNR and how long it has been
calling (cq2m), pink stripe = new multiplier, ↻28m = you tapped it 28
minutes ago. On the right the default keys: F1 CQ, F2 RPRT, F3 TU, F4 CALL,
F5 HisCALL, F7 ?, F11 .., ENTER and SPOTit (half size: F1, F3, F5, F7, F11,
SPOTit); WPM / ±25 Hz / NEXT at the bottom.*

## How it works

<p align="center"><a href="docs/NETWORK.md"><img src="docs/network-diagram.svg" width="760"
  alt="POUNCer network connections (v0.7.188): on the shack PC N1MM (UDP 12060 / 13064, Windows messages, files, optional Telnet window on TCP 10000) and POUNCer; to the internet RBN telnet, azure.s53m.com (Telnet + Cluster on one login, TelBck, MyCall, HTTP), HamQTH, PSK Reporter, GitHub, azure.s53m.com country file and Super Check Partial (every Friday), NTP and the internet check; on your network phones on HTTP 8080, other POUNCers on UDP 12079 and other PCs\' N1MM on TCP 10000"></a></p>

### All network traffic, in and out

Everything POUNCer receives or sends, with the default ports (each can be
changed in `config.ini`). **No passwords anywhere:** RBN and the DX cluster
get your callsign only, and nothing personal is sent. Message formats and
examples: [docs/NETWORK.md](docs/NETWORK.md).

**Coming IN to POUNCer** - the only ports a firewall must let in:

| From | Transport / port | What comes in | When |
|---|---|---|---|
| N1MM Logger+ (same PC) | UDP **12060** | `RadioInfo` (frequency, mode, radio A/B, Entry Window), `AppInfo` (open log + contest, station call), N1MM's cluster `spot`s | all the time (N1MM *Broadcast Data*: Radio, App Info, Spots) |
| Phones, tablets, browsers (LAN / ZeroTier) | TCP **8080** (HTTP) | the phone page and its API: list, tap = QSY + call, F-keys, band, settings (changes only from the PC itself) | while a page is open |
| Other POUNCers (team) | UDP **12079** (broadcast + direct) | `hi` every 2 s, the master's `spot`s, `self` (SPOTTED), `update` (update all), `rh` (run history) | in a team |
| Other POUNCers (team) | TCP **8080** (HTTP) | `GET /api/runhist` when a POUNCer joins the team | once per join |
| N1MM's Telnet window, other cluster clients | TCP **10000** (telnet) | login (a call), `sh/dx`, `bye` - the spots of the switched-on sources go out as `DX de` lines (Relay on); the client's lines go over POUNCer's own telnet connection | only with *Settings > Cluster server* on |

**Going OUT from POUNCer:**

| To | Transport / port | What goes out → what comes back | When |
|---|---|---|---|
| N1MM Logger+ (127.0.0.1) | UDP **13064** | XML commands: QSY radio A/B, `{WIPE}`, CAT strings (filter). Never transmits | on a click / tap, band, ±Hz, filter |
| N1MM's windows (same PC) | Windows messages (no network) | the call into the Entry Window, F-keys, Enter, PgUp/PgDn, Ctrl+K CW text; reads the CW speed box | on a click / key; WPM once a second |
| N1MM's files (same PC) | file read, read-only | the log `.s3db` (+ `-wal`), `N1MM Logger.ini` (`wl_cty.dat`, `MASTER.SCP` only before POUNCer's first download) | log every 0.5 s, ini every 10 s |
| telnet.reversebeacon.net | TCP **7000** / 7001 (telnet) | login = your callsign → RBN skimmer spots (CW/RTTY; 7001 = FT8/FT4) | while a radio is on CW; team: the master only |
| Telnet #1 - #5 (default #1 azure.s53m.com) | TCP **8000** (telnet, or the port you set) | login = your call (or the one you set) → the server's skimmer and people's spots (SSB too) | each one while ticked in the Spots menu; team: the master only |
| azure.s53m.com | HTTPS **443** | `GET /cors/rbn/live` → RBN spots as JSON pages | while HTTP is ticked |
| mqtt.pskreporter.info | TCP **1883** (MQTT) | subscribe to one call → its FT8/FT4 reports (is that spot FT8 or SSB?) | only for SSB spots in the 40 m / 160 m FT8 windows and CW spots in an FT8 / FT4 window, max 2 min |
| api.github.com, github.com | HTTPS **443** | update check → new POUNCer.exe (SHA-256 checked); warm-up lists (CW, SSB) | start + every 6 h; lists every Friday or at the next start |
| raw.githubusercontent.com | HTTPS **443** | S53ZO's public contest-log archive → run history of a call (the call is in the URL) | weekly SH6 sample and on-demand lookups, full index check if the sample changes |
| azure.s53m.com | HTTPS **443** | `GET /cors/MASTER.DTA` (Super Check Partial) and `/cors/cty.dat` (country file), only if newer (304 otherwise) | every Friday (or the first start after one) |
| pool.ntp.org, time.windows.com | UDP **123** (NTP) | one 48-byte time request → the PC clock check | at start + every 30 min |
| api.github.com | HTTPS **443** (`HEAD`) | clock check fallback (its `Date` header) | only if no NTP server answers |
| 1.1.1.1, 8.8.8.8, 9.9.9.9 | TCP **53** | a plain connect, **nothing sent** → the "Internet down" bar | every 30 s (10 s while down) |
| 8.8.8.8 | UDP (connect only) | **no packet** - only asks Windows which network card has the LAN address | at start (phone address) |

Firewall in short: allow **in** UDP 12060 (from N1MM), TCP 8080 (phones,
team) and UDP 12079 (team); everything else is outgoing.

* **Own call** - taken from the open N1MM log's *Change Your Station Data*
  (follows the log you open); your own spots are never listed, and EU/DX
  colouring is from that call's continent. Not on port 10000 either, by
  default - the SPOTTED pop-up still fires; tick **Allow my own spots**
  (Settings > Spots) to also forward them to N1MM's Telnet window and other
  clients. Traffic console: **EXCL SELF** while off (v0.7.233).
* **RBN** - a telnet client connects to `telnet.reversebeacon.net:7000`, logs in
  with your callsign (from N1MM unless `[rbn] callsign` is set), and keeps only the spots whose spotting node matches the
  configured `spotter` (e.g. `S53WW`). By default it is **CW only**; the
  `[rbn] follow_modes` option can additionally show RTTY (port 7000) and
  FT8/FT4 (port 7001).
* **N1MM radio info** - N1MM broadcasts an XML `<RadioInfo>` packet on UDP port
  **12060**. POUNCer reads the frequency/mode from it and uses the band to
  filter the spots it displays.
* **N1MM control** - clicking a spot sends XML to UDP port **13064**:
  * `<radio_setfrequency>` to QSY the radio.
* **Callsign entry** - the callsign is typed with simulated keystrokes
  (`SendInput`) into the focused N1MM Entry Window (Alt+W to wipe, then the
  characters). No N1MM transmit command is ever sent, so the callsign is never
  sent over the air. The `[n1mm] focus_n1mm` option brings the Entry Window to
  the foreground first so the keystrokes land in the callsign box.
* **EU / DX** - each spotted call is looked up in N1MM's own country file
  (`SupportFiles\wl_cty.dat`). Stations outside your continent (EU for S5)
  are DX: their callsign is **yellow** on the phone page
  (EU calls white), plus a **Cont** column and light-orange rows in the main
  window.
* **Worked calls** - N1MM logs are SQLite (`.s3db`) files, and each file can
  hold many contests. POUNCer opens the database N1MM currently has open
  (read-only, auto-detected from `N1MM Logger.ini`) and considers **only the
  contest N1MM has open** (`Contest NR=` in the ini), so QSOs from other
  contests are not treated as worked. Spots whose callsign is already worked on
  the **same band and mode** are hidden - as soon as you log the QSO (POUNCer
  watches the log's `-wal` / `-shm` files through open handles, and N1MM's
  *Contacts* broadcast if ticked, and reads a fresh copy of the log -
  v0.7.169 / 0.7.170 fixed a worked station staying in the list on Windows). The status line also shows how many
  QSOs the open contest has per band (the band you are on is highlighted) and
  the total. The log is re-read every few seconds -
  and whenever you switch contests - so changes take effect quickly.
* **No log open** - if N1MM Logger+ is not running, its ini names no log, or the
  named `.s3db` is missing, the phone page shows an orange **"open a log in
  N1MM"** banner (and the main window says so in its Log line). Spots are still
  shown, but nothing can be hidden as worked. POUNCer looks again every 2 s, so
  the banner clears on its own once you open a log; the **Reconnect** button
  (banner, the **Log** button next to Sort, or *N1MM > Reconnect log* in the
  main window) re-reads which log N1MM has open immediately.
* **Touch / big-button view** - the phone page in your PC's default browser
  (touch screen, second monitor): *Tools > Phone page > In the browser* in the
  main window opens it (or set `[ui] touch_view = true` to open it at startup).
  The old separate Tk touch window is gone - one view for everything.
* **Phone view (web)** - a small local web server (stdlib only) serves the same
  needed spots as big tap tiles for a phone/browser. Tapping a tile QSYs and
  enters the call on this PC. Open
  `http://<pc-ip>:8080` - the exact address is shown in the top bar next to
  the frequency and on the **Phone view** line of the main window: the ZeroTier address if ZeroTier is running, otherwise the
  LAN address, plus the port it listens on. **Easier: a QR code** - click
  that address in the top bar (or *Tools > Phone page > QR code…*): a window with
  one QR code per address (**LAN**, and **ZeroTier** when this PC is on
  ZeroTier). Scan it with the phone's camera and the page opens, no typing.
  Click a code to open the page in this PC's browser; Esc closes.
  Binds to all interfaces, so it works over your LAN and over ZeroTier/VPN for
  remote access. LAN/VPN only, no password (see *Security*). **Sort: Time / Freq / SNR** buttons (**CLR** in front clears all spots, with Undo)
  in the top header row reorder the tiles (the choice is remembered in the
  browser); the **DX** button next to them puts DX spots on top, still in that
  order, and **MLT** puts new multipliers on top (double, then single; magenta
  bar on the tile - thick = double). The station your radio is tuned to
  (within 0.5 kHz) has a light-blue outline. **Hold a tile for 2 s** for a box with
  **Remove** (that call off the list, with Undo) and **Debug** (below); the station you tapped keeps a yellow
  border until you tap another. The **footer** has **WPM − / WPM +** on the
  left (N1MM PgDn / PgUp = CW speed) and **−25 Hz / +25 Hz** in the middle
  (move the VFO via N1MM; step = `[ui] tune_step_hz`), and **NEXT ▶** on
  the right: the next station of the list in the order shown (after the one
  you tapped last; at the end it starts again at the top) - QSY and call,
  like tapping its tile. None of them transmit.
  The **?** at the end of the status line opens a help page explaining
  every button.
  **cq3m** on a tile = how long that station has been calling on that
  frequency (from the RBN spots, live).
  **Run history:** each tile shows `R81% ~23h` = how often that station ran
  (called CQ) and how many hours it was on the air in its logs of the last 6 years of
  the same contest (else its other contests in that mode), from S53ZO's public contest-log archive (`*` = reconstructed log,
  for stations that never sent one). The **R%** is for the **spot's band**
  when its logs have enough QSOs there (a 20 m runner that only S&Ps on 80 m
  shows its 80 m habit on an 80 m spot), else over all bands. Logs written
  without CAT (no real frequencies) still give the **hours**, just no R%; **⚡** =
  historical opportunity hint: run share under 30%, or matching-contest hours
  below 25% of contest duration (capped at 6 h). It does not predict departure
  (`[ui] run_history`, cached in a `cache` folder). The **⚡** header button
  sorts the rarely-running stations to the top. A new call is known in about
  a second (8 looked up at a time; instant once cached).
  **Exchange multipliers** (v0.7.226): for a contest whose multiplier is a
  station's own exchange rather than geography - KVP's two-digit licence-year
  number - the same archive lookup supplies it for a station never worked
  before and not in N1MM's call history, so it can show as a **new mult**
  the first time it is spotted, not only after you work it once. A spot's
  debug view (phone: hold a tile → Debug) shows "from the call's past logs"
  as the source when this is what decided it.
  **Warm-up:** POUNCer checks at startup and hourly for the Friday refresh of the
  ready lists: **CW** - about 46 000 stations from CQWW CW, ARRL DX CW and
  CQ WPX CW - and, **separately, SSB** - the same contests' phone versions
  (CQWW SSB, ARRL DX SSB, CQ WPX SSB, about 61 000 stations), since who runs and for how long is
  different on SSB. Last 5 years, submitted + reconstructed logs, so the
  marks are there the moment a call is spotted; an SSB spot gets the SSB
  numbers (`[ui] warmup`; built by `server/warmlist.py`, release `warmup`).
  Stored as `cache\warm.sqlite` and `cache\warm-ssb.sqlite`;
  `cache\warm-up.txt` / `warm-up-ssb.txt` and the main window say when
  they were downloaded. QSOs logged without CAT (only the band edge, e.g.
  28000) don't count as running.
  Calls not in it are looked up live.
  Or put a ready-made **`runlist.sqlite`** next to `config.ini`
  (`[ui] run_list`) - loads at start, no download.
  Or with the optional **run list server** (`server/`, Docker, e.g. on ZeroTier;
  `[ui] run_server`) the whole CQWW list is loaded at start, so the marks
  are there the moment a call is spotted. See `server/README.md`.
  Confirmations ("Wide filter", "CW faster", Undo after a remove) pop up at
  the top, just under the header, for 5 s (tap to close). On a phone the tiles are compact one-line rows (callsign left,
  details right) so about 10 fit on screen; wider screens get two columns of
  big tiles. The TX/log key buttons sit in a column on the right of the list
  (full keys such as F2, F4 and ENTER are about 1.3 spot rows tall - room for more keys - half keys one row); they are green and turn red when
  pressed.
  The header shows the radio frequency; **tap it to pick a band** (160, 80,
  40, 20, 15, 10 m): the list then shows **that band's spots** - the radio
  stays where it is until you **tap a station** there, which QSYs it as
  usual. "15m list · on 20m ✕" in the small line (tap it to go back to the
  radio's band); once the radio changes band the list follows it again.
* **TX / log buttons** - the main window and the phone page all
  show buttons for `[ui] fkeys` (default `F1:CQ F2:RPRT F3:TU F4:CALL F5:HisCALL F7:? F11:.. Enter SpotIt:SPOTit`; on the phone F1 + F3 (at the top) and F5, F7, F11 are half as tall and share one key's place each, SPOTit is half size under ENTER, `[ui] fkeys_half`; both in *Settings > Display*; a list an older POUNCer wrote unchanged is read as the new default; **SPOTit** = N1MM's Spot It, Alt+P: it spots the Entry Window call to the cluster, no TX). An F-key
  button presses that function key in the focused N1MM Entry Window, so N1MM
  sends its message - e.g. F4 normally sends `{MYCALL}`. Unlike tapping a spot,
  **F-keys transmit over the air**. The `Enter` button logs the current QSO in
  N1MM (no transmission). N1MM's documented way to do this from another program
  is to send the keystroke to the Entry Window (`EntryWindowHwnd`). Reorder or
  disable the buttons with e.g. `fkeys = F1:CQ F4:MyCall Enter` (empty = no
  buttons).
* **Control N1MM** (phone band menu - tap the frequency) - **off** on every
  phone until you switch it on there once (remembered per phone): **look
  only**, tapping a station, NEXT, F-keys, ENTER, Spot It, CW keyboard, tune
  and CW speed do nothing (keys dimmed). On the PC, *Settings > Phone page >
  Phones may control N1MM* (`[web] phone_control`): **phone** = each phone's
  own switch, **all** = every phone at once (no switch needed), **off** = no
  phone or other PC can (POUNCer refuses it, HTTP 403). In a team the
  **master's** choice counts for all POUNCers. The browser on the PC itself
  always can.
* **Phone PIN** (*Tools > Phone page > Phone PIN…*, v0.7.252) - optional.
  With a PIN set, a phone or other PC must enter it once before it may
  change anything (tap / QSY, F-keys, ENTER, CW keyboard, tune, band,
  filters, hide, clear, remote settings); it asks at the first such tap and
  then remembers it in that browser - also after POUNCer restarts. A new
  PIN cancels every phone's pass (each asks once more); empty = off. Only a
  key made from the PIN is saved (`[web] pin_key`), never the PIN itself.
  5 wrong PINs from one device: it waits 5 minutes. Each PC of a team has
  its own PIN. The browser on the PC itself never needs it. Recommended
  whenever someone you don't trust can reach the network (shared Wi-Fi,
  ZeroTier with guests).
* **Keyboard F-keys** - with the POUNCer window active, F1-F12 (and Enter,
  if it is one of the set keys) go straight to N1MM: POUNCer focuses the
  Entry Window and presses the key there, so the message is sent
  (`[ui] forward_fkeys`).

Only the Python standard library is used (tkinter for the GUI). No pip install
is required.

## Data and maintenance

Open **Tools → Data & Maintenance** to see local sizes, file dates, database
build dates and check times. Friday checks become due at 00:00 UTC. Leave
POUNCer running or start it just before the contest. Existing data remains
available while checks run in the background.

- **Refresh now** checks enabled country, SCP and warm lists and makes
  historical entries due for rechecking. POUNCer compares up to five random
  cached SH6 indexes with the archive. A changed sample automatically triggers
  a background check of all 256 indexes. Unchanged samples can miss additions,
  so other indexes are still checked on first use each week.
- **Download all SH6** checks every index even if the sample was unchanged.
  POUNCer tries `logs_XX.sqlite.gz` first and falls back to plain SQLite
  if needed. A full transfer is about 48 MB compressed or 400 MB uncompressed.
  The local cache stays readable by SQLite. Only changes to the records
  POUNCer uses trigger an automatic full check. Interrupted full scans resume
  on the next hourly check or startup. **Stop download** cancels the scan
  after the current request and clears its retry list. Individual contest
  logs still require internet.
- **Clear run history** clears calculated results while keeping the indexes
  and warm lists. POUNCer imports existing positive results from
  `runhist5.json` once and keeps the original as a backup. Only supplementary
  results go into `runhist.sqlite`. Missing results expire after 24 hours
  or at the Friday boundary, whichever comes first.
- **Clean logs** clears selected diagnostic logs and their rotated copies
  after confirmation. With no selection it covers all five categories.
  Daily cleanup removes entries older than 30 days alongside size rotation.
  Tap history, team settings, contest state and Callbooker files are separate.
  For CW detection troubleshooting enable `cw_speed_diagnostics = true`
  under `[n1mm]` and restart. Speed detection works without the report.

## Everything at a glance

**Spots and tapping**
- RBN skimmer spots (CW; default S53WW, or **several skimmers and whole CQ
  zones** together, `TK0C, IT9ABC, ZONE15`; backup skimmers / RBN over HTTP
  when quiet) and SSB spots - **from N1MM's own cluster spots** (Broadcast
  Data > Spots), POUNCer's own DX-cluster connection only as a backup - for
  the band your radio is on.
- No RBN when it isn't needed: an **SSB contest** open in N1MM, or every
  radio on SSB - also for the **whole team** (each POUNCer says whether it
  needs RBN).
- Marks: new multiplier (single / double), worked, ⚡ rare CQ (from 5 years
  of logs), ? busted call (Super Check Partial), ↻ already tried, strong,
  ★ heard by your own skimmer (with several listed).
- **Tap** (phone) or **click** (window) = QSY + call into N1MM, no TX. The
  phone then says what really happened (✓ radio on 7012.0 · call in; ⏳
  waiting for N1MM when its report is slow, then ✓ "reported it late" or ⚠
  "never reported - check the radio"). A slow N1MM is handled: no report in
  2.5 s → the QSY is sent once more; the call is kept in the box and put
  back if N1MM's late QSY wipes it (only into an empty box, never over your
  typing). The tapped station **keeps its place** until logged or 60 s.
- Band menu / band chips: look at another band without moving the radio;
  **ALL bands** on the phone = every band on one list (hunting new mults).
- Minimum SNR, DX / MLT / ⚡ first, calm list, NEXT, CLR with undo.
- **Alert** when a rare CQ (⚡) that is also a new mult appears: **pop-up**
  and **sound** switched on their own (window: Tools > Alerts; phone: band menu);
  click the window's pop-up = QSY and call.
- **SPOTTED pop-up**: someone spotted your call on a DX cluster ("SPOTTED:
  S55OO by DL1ABC on 14025.0"; skimmers don't count, a self-spot shows marked).
- Window list: the **table in small fonts** (default) or tiles like the phone
  (Ctrl+T); looks Dark / Light (Windows 11 style) / Classic, sharp at 125 /
  150 % scaling.
- **Compact window** beside N1MM (Ctrl+M): A / B, frequencies, small band
  chips, the list; ⤢ = back to the full window.

**Keys** - F1 ... F7 (transmit), ENTER (log; hold 1.3 s = CW keyboard),
**F11**, **SPOTit** (N1MM Alt+P, spot to the cluster), WPM − / +, −/+ 25 Hz;
half-size keys on the phone (F1 + F3, F5, F7, F11, SPOTit); full keys are compact too, so more keys fit. Order and sizes in
*Settings > Display*.

**Pictures of the band**
- Band chips: DX heard, DX share colour, **new mults waiting** per band.
- **CQ zones**: who hears you / what you hear, per band and zone 1-40 - a
  window of its own (Tools menu) or the phone / browser page.
- **Band opening timeline**: spots per band in 10-minute boxes, 48 h - a
  window or the page.
- **Contest summary**: QSOs, from POUNCer, mults, rate, best 60 min.
- **Rate line** in the window: rate (10 min / hour), QSOs and mults per band.

**Station** - SO2R / SO2V (radio A / B, per phone), team of POUNCers on the
LAN (one RBN feed for all), pre-contest check (READY / CHECK, each item in
its own colour; **skimmer offline** warning), stream lights (green working,
yellow on hold, red problem), **station test** (QSY + callsign per radio),
CW speed popup, auto-update from GitHub. N1MM and your other programs
start with **N1MMautostarter.exe**, a small program of its own (see *N1MM
Autostarter* below).

**When something is wrong** - a **red line** at the bottom of the window
says what failed (the refresh, a button, reading the N1MM log), when and
how often; click it to open pouncer.log (v0.7.176). `cache\pouncer.log`, *Help > Save
diagnostics* (zip, no passwords), `cache\perf.csv` (CPU / memory / disk of
POUNCer, N1MM and Windows, a row a minute), **traffic console** (Tools menu,
Ctrl+Shift+D: the raw data of every source, only while open), phone *Reset
this page*.

**Quick reference to print** (2 pages, PC + phone):
[docs/POUNCer-quick-reference.pdf](docs/POUNCer-quick-reference.pdf) ·
Every symbol and colour: [docs/SYMBOLS.md](docs/SYMBOLS.md) · network
connections: [docs/NETWORK.md](docs/NETWORK.md) · code:
[ARCHITECTURE.md](ARCHITECTURE.md) · changes: [CHANGELOG.md](CHANGELOG.md).

## Main window menu

<p align="center"><img src="docs/main-window.png" width="820"
  alt="POUNCer 0.7.135 main window on Windows, clean layout, dark look: the frequency 14025.0 large with 20m · CW, the address, NOT READY and TEAM OFF badges; one row of lights and one problem sentence; Sort, Min SNR and the band chips on one row; the F-keys; the spot list as rows with big bold calls, new mults red with M / MM tags, rare runners in yellow with a lightning mark, DX rows tinted, the tuned station framed in blue"></p>

*The Windows main window (0.7.135, clean layout, dark look, made-up spots):
the call big, new multipliers red with an M / MM tag, ⚡ = a rare runner,
DX rows tinted, the station the radio is on framed in blue.*

<p align="center"><img src="docs/main-window-live.png" width="820"
  alt="POUNCer 0.7.164 on the air, light look: menu bar File, View, Spots, Spotters, Spotted, Settings, Help; 7044.5 40m CW 37 WPM, the ZeroTier address, NOT READY, CLR BAND, CLR ALL and TEAM: ALONE; lights RBN, N1MM, Log, Team alone, Phone, Cluster, Warm-up, Up to date; Sort, Min SNR, MyCall and Relay, and the line Spots: Telnet + Cluster, Spotters: continent EU, Spotted: continent EU; the band chips; the F-keys; two spots from Telnet skimmers DF7GB-# and SE5E-# with SNR 26 and 14, both MM"></p>

*On the air (0.7.164, light look, the address replaced by an example):*
- *menu bar:* **Spots** (RBN / Telnet #1 - #5 / HTTP, HamQTH),
  **Spotters** (who spots), **Spotted** (who is spotted);
- *top bar:* frequency, band, mode and N1MM's CW speed; the phone-page
  address; **CLR BAND** / **CLR ALL**; the team badge;
- *first row:* Sort, Min SNR, **Relay**, then the line saying what
  is in use - here *Spots: Telnet + Cluster, Spotters: continent EU,
  Spotted: continent EU* (click = every connection and its state);
- *the list:* skimmer spots from the Telnet source (azure) with their SNR
  (26, 14 dB) - both new multipliers on two bands (MM), one a rare runner
  (⚡); the status line says the cluster server is waiting for N1MM on TCP
  10000.

The window has two layouts (*View > Detailed layout*, `[ui] layout`).

**Clean** (the default since v0.7.135) - the spots first:

- a **dark top bar**: the radio frequency **large**, then band · mode · CW
  speed (and the other radio in SO2R / SO2V); on the right this PC's
  address with the phone page's port - **ZeroTier 10.66.66.5:8080**, or
  **LAN 192.168.1.20:8080** without ZeroTier (click: the QR codes for the phone) - the
  **READY / CHECK / NOT READY** badge and the team badge;
- **one row of lights** - only the connections that are on (a light that is
  simply off isn't shown) - and, when something is wrong, **one sentence**
  after them: *"✗ Log: N1MM Logger.ini not found (+1 more) – click: details"*.
  A click on it (or on the badge) shows every check item; click again to hide;
- **CLR BAND** / **CLR ALL** in the top bar, next to the team badge: forget
  the spots of the band in the list (the radio's, or the band chip clicked) /
  of every band.
- **one row of controls**: Sort (Time / Freq / SNR / Mult), Min SNR,
  **Relay** (every button the same width, room for six letters),
  then one short line **"Spots: RBN + Cluster   Spotters: S53WW"** - what is
  in use (click = every connection and its state). Where the spots come
  from and which spotters: the menus **Spots** and **Spotters** (see *Spots:
  where they come in from*; in a team the master's choice, a slave's click
  asks the master). Then the
  **band chips** (`20 · 7M` = 7 new mults spotted on 20 m; colour = band
  open; click = list that band) and the **rate** (`Rate 84/h · 1234 Q 345 M`);
- the F-keys (ENTER green);
- the **spot list as readable rows**: the **call big and bold**, the rest small
  and quiet; colour only where it means something - **new mult**: the call
  red and an **M / MM** tag; **worked**: the row grey; **DX**: a warm row tint;
  the station the radio is on: a blue frame; **Runs** `R84% ~23h` (⚡ yellow =
  rare runner; **hover over it** for what it means for that station);
  **Age** = since its last spot. *Mode* and *Type* appear only
  when the list has more than one mode or a spot that isn't a CQ. Click a
  heading to sort (not WPM); click a row (or arrows + Space) to QSY and call;
- a status bar: what the last tap did.

**Detailed** - everything as before v0.7.135: the check items whenever
something is wrong, the lights with *Band open* chips, the rate line, the
N1MM / RBN / Log info lines, the table with every column, and the phone
address in the status bar. The compact window (Ctrl+M) and the tiles
(Ctrl+T) work in both.

The options and actions are in the menu bar (sort, the A / B key and the
F-keys stay as buttons - they're used all contest long):

Grouped by what you do (v0.7.189):

* **File** - open the config folder (Explorer), Allow POUNCer in Windows
  Firewall…, Restart POUNCer, Exit.
* **N1MM** - Reconnect log, *Clicking a spot enters its callsign in the N1MM
  Entry Window* (tick; off = a click only tunes the radio), **Station
  test** (QSY + callsign, each radio).
* **View** - this window: **Compact window (beside N1MM)** (tick,
  **Ctrl+M**), **Always on top**, **Detailed layout** (every status line and
  the old table), **Spot list as tiles** (**Ctrl+T**), **ZO mode** (**Ctrl+Z**, the
  Urgent / Medium / Normal columns), **Rate / QSOs / mults
  per band line**, Look ▸ (Dark / Light / Classic).
* **Spots** - the sources (RBN / Telnet #1 - #5 / HTTP, HamQTH),
  **Hide worked** (**Ctrl+H**), **Clear spots** (**Ctrl+L**), the connections
  now.
* **Spotters** / **Spotted** - the filters, one click in the contest. A wider
  filter (e.g. Spotters > ww) brings back at once the spots of the last 15 min
  it had kept out, instead of waiting for new ones (v0.7.210; the log says
  "filter widened: N spots ... brought back").
* **Tools** - Contest summary, **CQ zones: who hears me**, **Band opening
  timeline** (each a window of its own), **Phone page ▸** (in the browser ·
  QR code · as an app window), **Alerts ▸** (pop-up · sound), **Traffic
  console** (**Ctrl+Shift+D**).
* **Team** - team password, Become team master now, Always the team master,
  Update all POUNCers in the team (on the master). Items that can't do
  anything now are grey (no team, not the master ...).
* **Settings** - **All settings...** (**Ctrl+,**) or one page of the settings window (below). On a Mac:
  *POUNCer > Settings… (⌘,)*.
* **Help** - what every button does, POUNCer on GitHub, **Versions ▸** (check
  for a new version · go back to the previous one · switch version),
  **Troubleshooting ▸** (save diagnostics (zip) · the log file · the
  performance log), About.

The shortcuts work while POUNCer's window has the keyboard - not while you
type in a box (Ctrl+H stays backspace there); the F-keys always go to N1MM.

**Look** (View > Look, from the next start; `[ui] look`): **Dark** (the
default: Windows 11 style in the phone page's colours, dark title bar, flat
green F-keys / ENTER and a blue SPOTit like the phone), **Light** (the same
Windows 11 style, light) or **Classic** (the look up to v0.7.92). POUNCer
draws **sharp at 125 / 150 % display scaling** (it tells Windows it handles
the scaling; the saved window size is converted once).

The window's spot list is the **table in small fonts** (default, as up to
v0.7.92); the phone page keeps its tiles.

**Spot list as tiles** (View menu or **Ctrl+T**, `[ui] spot_tiles`, off by
default): the spots as cards like the phone - the call big (yellow = DX,
grey = worked, ⚡ rare CQ, ? not in SCP, ↻ tapped), frequency / run history
over first heard / SNR / calling time; green = strong, darker = not
re-spotted lately, pink bar = new mult (thick = double), blue frame = the
radio is on it, yellow frame = selected. Click = QSY and call; arrow keys
move, Space taps. Off = the table with columns (sorting by a column heading).

**Rate line** (under the lights, `[ui] rate_line`, View menu): the rate of
the last 10 minutes (as QSOs/h) and of the last hour, QSOs and multipliers in
total and per band, "+n" = new this hour - from the open N1MM log, every
30 s.

**Internet down** (`[ui] internet_check`): every 30 s POUNCer tries a plain
connect to 1.1.1.1 / 8.8.8.8 / 9.9.9.9 (port 53, nothing sent). No answer
twice: a **red bar "⚠ Internet down since 12:03 (14 min)"** under the top bar
(and on the phone). The spots you had stay in the list **greyed out** instead
of ageing out (spots from the team master or N1MM still come in colour), so
you still see who was where. POUNCer reconnects by itself, quietly (a
connection error is logged once, then every 10th try); when the internet is
back - "✔ Internet back after 14 min" for 8 s - every feed reconnects at once
instead of after its backoff of up to a minute, and old spots age out
normally again.

**A hung connection reconnects too** (v0.7.241): RBN and Telnet #1 - #5
reconnect when the server closes the connection or the network fails - and
also when a connection stays open with nothing coming any more (a router
that forgot it, a frozen node): nothing at all received for *Reconnect a
silent connection after* minutes (Settings > Spots > Sources, `[rbn]
telnet_silent_minutes`, default 5, 0 = off) drops it and connects again -
"nothing received for 5 min - the connection hung, reconnecting" in
`cache\pouncer.log`. Every RBN / Telnet socket also has TCP keepalive (a
probe after 60 s of quiet, then every 10 s), so Windows notices a dead
server in about three minutes even on a quiet node.

**SPOTTED pop-up** (`[ui] self_spot_alert`; also a yellow bar in the window
under the top bar, for 3 s): when your call (the log's
station call - S55OO, TK0C ...) is spotted by a person (not a skimmer -#) in
the spots of a Telnet, of N1MM or passed on by the team master, a pop-up like the multiplier alert says "SPOTTED: S55OO by
DL1ABC on 14025.0" (with the alert sound, if on). Your own self-spot shows too,
marked "(self-spot)". *Your call* = N1MM's station call (`<mycall>` in its
radio info, Config > Change Your Station Data), else the open log's, else
N1MM's ini - so with a TK0C log open it is TK0C. No connection of its own is
needed (v0.7.214; up to v0.7.213 the MyCall button kept one, `<call>-77`):
spots of your call come with the Telnet spots and N1MM's. In a team the
master passes them on and every PC gets them, but the **pop-up only shows on the PC whose
radio is on the spot's band** (`[ui] self_spot_band_only`, on); the others log
it and show it in the status line (no radio info yet: pop-up anyway).
Every spot of your call is written to
the log ("spot of my call: ..."), so `cache\pouncer.log` shows whether it
arrived at all.

**Station test** (N1MM > Station test): per radio a QSY 0.1 kHz up and back
(no TX) with N1MM's response time, then a test call into the empty callsign
box of its Entry Window, read back and cleared (a box that holds something
is left alone). A quick check after setting up - cables, COM ports,
Broadcast Data. It **moves the radios**, so it asks three times (Yes, Yes,
Yes - No is the default, the first No stops it): a click by mistake during
the contest leaves the radios alone.

**Phone page as an app window** (View menu): the phone page on the PC in a
window of its own - Edge or Chrome "app" mode, no tabs, no address bar.

**Traffic console** (View menu or **Ctrl+Shift+D**): the raw data of every
source as it arrives or goes out - RBN lines, **TELNET** (*Spots: Telnet
#1 - #4*, their skimmer and people's spots and the commands sent), N1MM UDP packets in and QSY / call commands
out, the HTTP feed, the team, the cluster server (**SERVER**), FT8 / FT4
spots kept out of port 10000 (**FT8**), beacon spots kept out (**BEACON**: the NCDXF beacons on their frequencies, /B calls), the phone page's requests (WEB, off
at first). Tick sources on / off - **None** unticks them all, to then tick
only the one to watch (**All** ticks them back) - type a filter word (a call, `DX de`, `RadioInfo` ...),
Pause, Clear; outgoing lines have a yellow source name (`>`). **Spot lines
that match your filters are yellow and bold** (v0.7.201; v0.7.203: every
source): the spotter passes the **Spotters** filter - your skimmers / zones
(e.g. `ZONE14, ZONE15`), or the backups while those are quiet; people's
spots the same filter for people - and the station passes the **Spotted**
filter (not a dropped beacon, and not an FT8 / FT4 spot unless those are in your Spots modes - a person's spot without a mode in an FT8 window counts as FT8). A CW / SSB spot on an FT8 / FT4 frequency waits for **PSK Reporter** (v0.7.209): reported there on FT8 / FT4 = white; no report within 2.5 min = a real CW / SSB station, yellow. A person's spot (no `-#`) is yellow only with **Telnet** or **Telnet 2** on - with RBN / HTTP alone POUNCer takes no people's spots. Every spot that goes to N1MM's Telnet window (port 10000) is a **server >** line (v0.7.211). A person's spot without a mode word in an FT8 / FT4 window counts as FT8 - on 7074 - 7077 and 1840 - 1843 too, except in an SSB contest (there PSK Reporter decides). RBN, Telnet, Cluster, HTTP, HamQTH and N1MM's
spot packets all count; the list's own extras (modes, Min SNR, Hide worked,
the same spot from two sources) don't. A line from a skimmer outside your
zones stays white - so you can watch at a glance whether the filtering is
right ("yellow = spots that match your filters" in the bar). **Orange**
(v0.7.206) = taken only because your chosen skimmers sent nothing for
`backup_after_minutes` (5) and the **backup skimmers** are in use
(`backup_spotters`, or every skimmer on your continent) - the window then
says "... quiet - using skimmers in EU". *Settings > Spots > Disable backup
spots* keeps it to the chosen skimmers always. **Hover over a source** (its
switch or its dot): a pop-up says what that source is and what POUNCer is
monitoring with which settings right now - server and port, login call,
mode, filters, listen address, team role and peers, Relay on / off (a team
password only as "set" / "off", never the key) - plus why it is quiet and
how many lines came. Under the switches each
source has a **dot**: green = lines now, amber = quiet 5 s+, red = quiet
30 s+, grey = quiet for a known reason; next to it how many lines came,
"hidden", how long it has been quiet and why (RBN paused - every radio on SSB, SSB spots come from N1MM, via the
team master ...), so a quiet source doesn't look like a stuck console;
switching a source off / on leaves a marker line in the view; **Reset
counters** sets the counts to 0. Scrolled up,
a blue bar says how many **new lines are below** - click it to follow
again. An error while showing a line is written into the view and the
console goes on. The taps only
work while the console is open - closed, it costs nothing.

**PT** (published time; v0.7.218 as PB): when a spot goes out on port 10000
(the `server >` line), each spot line of that station that came in shortly
before gets **`PT 09:48:55 +1s`** at its end - when it was sent (UTC) and how
long after it came in. `as G4ZFE-#` = it went out under another skimmer's
spot (merged by the spot collector), `as SQ6OEP` = under a corrected call; a
copy that comes in after its station went out gets `merged into PT 09:48:55`.
No PT = not sent (yet): filtered out, held (FT8 check), or still being
collected. It works with the SERVER group unticked too.

**EXCL** (v0.7.221): a spot line your filters keep out (white) gets the
reason at its end, in grey, about 5 s after it came in: `EXCL SPOTTER` (the
Spotters filter), `EXCL SPOTTED` (the Spotted filter), `EXCL FT8` / `EXCL FT4`
(its mode, `(unmarked, FT8 window)` or `(PSK Reporter)` - he is on FT8
there), `EXCL BCN` (a beacon), `EXCL WARC` / `EXCL 60M` (Spots > Exclude), `EXCL PEOPLE
(no Telnet on)` (a person's spot, but no Telnet ticked).

**cache/nonPublishedSpots.log** (v0.7.218): the spots that passed your
filters but never went out on port 10000 - for learning and tuning the spot
collector. A spot is judged 2 minutes after it came in; a merged copy (its
station went out under another skimmer) or a corrected call counts as sent,
and what your own filters keep out (Spotters, Spotted, modes, FT8 / FT4,
beacons, WARC, your own call) is not listed, nor a repeat (a station the
collector sent in the last 180 s). Tab separated: received UTC, sources
(every Telnet it came from - one line for all), call, kHz, mode, spotter, reason (the collector's evaluation, the PSK
Reporter check, or "no reason noted"), raw line. Nothing is written while the
cluster server or Relay is off; at most 5 MB (+ nonPublishedSpots.log.1).

The spot list (table): **new multiplier** rows in bold red, **worked** ones in grey
(when *Hide worked* is off), **⚡** before the call = rare CQ, **?** after it
= not in Super Check Partial; tuned to it = blue, DX = orange background.
**Arrow keys** move through the list, **Space** taps the selected spot (QSY
and call, like a click); the selection stays put while the list updates.

**Compact window** (View menu or **Ctrl+M**): a narrow window (330 × 430)
that stays on top beside N1MM's Entry Windows - one line with the **Radio
A / B** button and both radios' frequencies (and WPM), a row of **small band
chips** (colour = band open like the big chips, `40·3` = 3 new mults spotted
on 40 m, frame = the radio's band; click one = list that band, ▶ = shown),
then the spot list with just frequency, call (⚡ / ?) and mult. Clicks, arrow
keys and Space work as always. **⤢** (right of the frequencies), Ctrl+M or
unticking it brings the full window back at its old size. The compact size
and position are remembered separately; *Always on top* also works on its
own. Want only what you still need? Tick *Hide worked* too.

**Alert** (View menu, window): when a **rare CQ (⚡) that is also a new
multiplier** appears in the list - once per station and band, not for what
is listed in the first 30 s after the start:

- **Alert pop-up** (on by default): a yellow pop-up at the top of the window
  for 8 s, `⚡ history hint + new mult: 3B8X 7012.0`; **click it = QSY and call**,
  like clicking the spot. It never takes the keyboard from N1MM.
- **Alert sound** (off by default): two short beeps.

Each on its own - the pop-up without the beep, or the beep only. Saved in
`config.ini` (`[ui] alert_popup`, `alert_sound`). The phone page has its own
two switches (band menu), so a phone can beep while the PC stays quiet.

**Min SNR** (next to the sort buttons; on the phone **hold the SNR key 1.3 s** -
a short tap still sorts by SNR; when on, the key shows a small ≥10):
spots weaker than that are not listed, in the window and on the phone -
one setting (`[ui] min_snr`; **default 0 = off, all spots listed** - raise it
only when a busy band needs it). New multipliers and SSB cluster
spots (no SNR) are always listed; the window's RBN line and the phone's
top line ("+5 weak") say how many are hidden.

**Band open lights** (window: a row under the lights; phone: a dot on each
band in the band menu): per contest band, what the skimmers on **your
continent** heard in the last 10 minutes (the whole RBN feed) -
**20m: 34 DX 85%** = 34 different DX stations, 85 % of all heard. The colour
goes with that share: orange = (almost) only your own continent, through
yellow, to green = (almost) all DX; **80m: EU only** = no DX to speak of;
grey **160m: –** = nothing. **· 6 mults** = 6 stations spotted on that band
right now would be a new multiplier there (the spots in the list, same
modes; phone: a pink **6M** on the band) - which band next, at a glance.
**Click a chip** to see that band's spots in the
list (the radio stays; ▶ marks it) - click a spot to QSY there, or the chip
again to go back to the radio's band. A team slave shows the master's
counts. `[ui] band_lights = false` hides them.

**Already tried**: stations you tapped (called) get **↻3m** after the call
(window and phone) = last tapped 3 minutes ago on this band, **×2** = twice,
for 30 minutes (`[ui] mark_tried`, `tried_minutes`; Settings).

**Pre-contest check line** (top of the window): **READY** / **CHECK** /
**NOT READY** with ✓ / ⚠ / ✗ for N1MM radio info, log, station call, SPOTS,
country file (⚠ > 60 days old), Super Check Partial (⚠ > 30 days), phone
page and PC clock (checked against an NTP time server every 30 min). **SPOTS**
(called RBN up to v0.7.202) is ✓ as long as **one** spot source delivers -
RBN, Telnet #1 - #5, HTTP or HamQTH (connected, a spot line in
the last 2 min): "✓ SPOTS via Telnet #1" when RBN itself isn't logged in but
Telnet brings spots; ✗ only when no source brings any (v0.7.203). Each item
has its own colour: **red** = not working, **amber** = check it, **green** = OK
(N1MM closed: N1MM red, SPOTS / SCP still green). The phone
shows ⚠ in its top line only when something is wrong; tap it for details.
`[ui] check_line = false` hides it.

**CW speed**: POUNCer reads N1MM's keyer speed from the speed box of each
Entry Window (A and B) once a second and shows it in the N1MM line
(`CW 28 WPM`), the compact bar and on the phone between WPM − and WPM +.
When the speed changes - from the WPM buttons, PgUp / PgDn in N1MM or
anything else - a short **CW 30 WPM ▲** popup shows the new speed (it
never takes the keyboard from N1MM). If the speed doesn't show, enable
`cw_speed_diagnostics = true` under `[n1mm]`, restart and inspect
`cache\cwspeed.txt` - it lists what POUNCer found in the Entry Window.

The window remembers its size and position (maximised too), the column
widths and the sort for the next start (`cache\window.json`; delete it to
start with the defaults). A position on a monitor that is no longer there
is moved back onto the screen.

## Connection lights (Windows window)

Every mark, colour and badge of the window and the phone page is explained
in **[docs/SYMBOLS.md](docs/SYMBOLS.md)**.

Under the MASTER / SLAVE bar a row of lights shows at a glance that
everything is connected:

Green = this stream works, **yellow = on hold** (ready, just not needed
now), amber = connecting, red = connection problem, grey = off.

| Light | Green | Yellow (on hold) | Amber | Red | Grey |
|---|---|---|---|---|---|
| SPOTS (called RBN up to v0.7.202) | **one** source brings spots - "SPOTS via RBN / Telnet #1 / HTTP / HamQTH ..." (a spot line in the last 2 min; slave: via master) | SSB contest / every radio on SSB, and no Telnet delivers (a Telnet that does keeps it green, v0.7.244) | connecting | no source brings spots | no source on |
| Telnet | every ticked Telnet #1 - #5 logged in ("Telnet #1+#3") | a ticked Telnet on the same server as RBN (nothing extra) | connecting, or some not yet | disconnected | no Telnet ticked |
| HTTP | the HTTP feed delivers | - | starting | running, nothing comes | *Spots: HTTP* off / no URL / team slave |

| Light | Green | Amber | Red | Grey |
|---|---|---|---|---|
| N1MM | radio info coming in | none for 2 min | never received | - |
| Log | contest log open | checking | no log / N1MM not running | - |
| Team | master or slave (count) | alone on the network, or a team POUNCer runs another version (says which IP / version) | - | team off |
| Phone | web view running | - | port in use | disabled |
| Warm-up | list loaded | downloading | download failed | off |
| HamFiles | cty.dat and MASTER.DTA loaded (only cty.dat with Super Check Partial off) | one of them missing (says which) | both missing (NOK) | - |
| Update | up to date | checking / check failed | - | off (blue = new version ready: **Restart** button) |

**Auto-update:** click the **Update** light ("Up to date (…) ↻") to check
GitHub right now - a new version is downloaded, then click it again (or
**Restart**) to start it. Otherwise the exe checks GitHub at start and every 6 h; a newer
release is downloaded, its SHA-256 checked, and it replaces POUNCer.exe on
disk. It runs from the next start (or press **Restart -> vX**); POUNCer
never restarts by itself in the middle of a contest. `[ui] auto_update`.

**Update the whole team (from the master):** *Team > Update all POUNCers in
the team* - only on the team master. Every POUNCer in the team (v0.7.127 or
newer) checks GitHub, downloads the newest version and restarts into it by
itself; the master does the same. A slave says "Only the team master…".

**Kept versions / going back:** each update keeps the exe it replaces in
`versions\POUNCer-<version>.exe` next to POUNCer.exe (the last 3).
*Help > Versions > Go back to the previous version* installs the newest kept one and
restarts. The first copy appears with the first update after v0.7.127.

**Switch version…** (*Help*, v0.7.140): the published versions, newest
first; pick any one - newer or older - and POUNCer installs it (checked like
an update), keeps the running one in `versions\` and restarts.

**Two checksums** (v0.7.140): every release has a `SHA256SUMS.txt`; an update
or a switch is installed only if GitHub's own record of POUNCer.exe and
`SHA256SUMS.txt` **agree with each other and with the downloaded file**.
Older releases without that file are checked against the one checksum they
have.

## Windows Firewall and team password

**File > Allow POUNCer in Windows Firewall…** adds the inbound rules
`POUNCer phone page TCP` (TCP 8080, phones) and `POUNCer team UDP` (UDP
12079, the team) on **private and domain** networks - Windows asks for
administrator rights; older rules with the same names are replaced. POUNCer
checks at start whether they are there: then the menu item reads **Windows
Firewall: POUNCer allowed ✔** (click it to add them again, e.g. after a port
change). The rules don't apply to networks Windows calls **Public** - set
the LAN / VPN adapter to **Private**.

When the team should be there (`[team] peers` set, or another POUNCer was
heard earlier) but none is heard for 30 s, the check line says
**Team: no other POUNCer heard – firewall?** (rules missing) or **– check
that PC's POUNCer and its firewall**.

**Team > Team password…** (optional): typed twice, the same on every POUNCer
of the team. Every team message then carries a time stamp and an
**HMAC-SHA256** signature; messages without one, with another password,
changed on the way, or **older than 5 minutes** (a recorded message played
back) are ignored - so nobody else on the network can pretend to be the
master. The PC clocks must agree within 5 minutes (the clock check shows
it). Only a key made from the password is stored (`[team] key`), never the
password. The check line names what is ignored (`10.0.0.3: wrong team
password - ignored`), and a POUNCer without the password says when the
others use one. Empty = off (the default). Same scheme as N1MMPingPong's
network password.

## Two radios (SO2R / SO2V)

When N1MM runs two radios (it then has Entry Windows **A** and **B**), the
phone page shows an **A / B** key in the top row, next to the frequency
(CLR-sized; A blue, B orange). It
chooses which radio that phone works: taps (QSY + callsign), F-keys,
ENTER, −/+ Hz and the band menu go to that radio's Entry Window, and the
spot list follows that radio's band. Every phone keeps its own choice -
e.g. one phone for radio A, a second one for radio B. In the main window
the **Radio A (A/B)** badge (in the lights row, after Update; blue = A, orange = B) does the same for clicks and keyboard F-keys;
it only shows while N1MM reports two radios (with one there is nothing to
switch). A phone / browser that had radio B chosen goes back to A by
itself when N1MM reports only one radio again (since v0.7.66).
`[n1mm] default_radio = A` / `B` sets the start radio. Radio B is
QSYed with N1MM's UDP command for radio 2 with mouse button **Left**,
nothing typed (`[n1mm] radio_b_qsy = udp-left`, as SP_Helper does; with
"Right", as N1MM's docs say, it moved radio A on an SO2V). Fallbacks:
`type` = the frequency typed + Enter into Entry Window B, `udp` = the UDP
command with Right. Either way the call then goes into Entry Window B
after N1MM reports the new frequency. After a tap
for the other radio the cursor goes back to where it was - same Entry
Window, same box (callsign / exchange) and cursor position
(`[n1mm] return_focus = true`). Or, with **After radio B: focus back to
A** (`[n1mm] focus_back_to_a = true`, Settings page), every tap or -/+ for
radio B ends with the cursor in Entry Window A, wherever it was - you keep
running on A while B pounces. With one radio
nothing changes. The frequency in the top row then shows **both radios** -
A with B under it; the radio this phone works is the big one. Tapping it
opens one band menu (160-10 m) for the radio chosen with the **A / B** key:
with A it shows that band's spots for radio A, with B for radio B (green =
the band shown, blue ring = the band the radio is on). Tap a station there
and that radio goes to it.

**ALL bands** (the wide key under the bands): **every contest band on one
list** - handy when hunting new multipliers: press **MLT** and the new mults
of all bands are on top (up to 120 spots, new mults first). The pink number
on the key = new mults spotted on all bands. Tap a station: the radio goes
to it (and to its band) and the list **stays on ALL**; tap the *ALL bands
list* tag in the small line to go back to the radio's band.

## Settings

**Settings** in the main window's menu bar: **All settings...** (**Ctrl+,**)
or straight to one page. The settings window lists its pages on the left -
*Display* (window, spot list, keys), *Alerts & history*, *N1MM & radios*
(Tap -> N1MM, SO2R / SO2V, CW speed), *Phone page*, *Spots* (sources,
backups, SSB, spotters, spotted), *Cluster server*, *Updates*
(country file & SCP, auto-update) - and shows all of them on one
sheet that scrolls (mouse wheel); a page name jumps to it. **Search** (top
left, **Ctrl+F**) keeps only the settings whose name or help has every typed
word (Esc clears it). Each row: the name, its box right next to it, one grey
help line (**more** opens the rest). Spotters / Spotted > *Edit the lists...*
open it at those lists. The browser's /settings page has the same pages. **Nothing is written until you press
Save** (top right, or **Ctrl+S**): a changed box only shows "changed - not
saved yet" and the button counts them (**Save (3)**); **Discard** puts the
boxes back; closing the window with unsaved changes asks "Save them?". Save
writes them into this POUNCer's config.ini (only those lines; comments
stay). Most work at once, the ones marked ↻ after **Restart POUNCer**. Every
saved change is written to `cache\pouncer.log`: *setting changed: Skimmers
(rbn.spotter): 'S53WW' -> 'TK0C, ZONE15' [after a restart]* (also changes
from the phone's settings page and the View menu).

The same settings are on the **Settings** page in the browser (the phone's
band menu, `/settings`) - only from the browser on the PC itself unless
`[web] remote_settings = true`.

**CW keyboard on the phone**: hold **ENTER** for 1.3 s (it fills up
yellow) and a text box opens at the top. POUNCer opens N1MM's CW window
(Ctrl+K in that radio's Entry Window) and types what you type there on
the fly - N1MM **sends it as CW**. **DONE** (or Enter on the phone
keyboard) lets N1MM send the rest and close its window; **STOP (Esc)**
stops at once. Nothing is typed unless N1MM's CW window really has the
keyboard. `[web] cw_keyboard = false` turns it off.

## SSB

RBN has no SSB, so SSB spots are people's spots from a **DX cluster**: tick
a **Telnet #1 - #5** in the Spots menu (each brings its server's skimmer
and people's spots, through your Spotters filter - see *Spots: where they
come in from*). The list follows the radio: on USB / LSB it shows SSB spots,
on CW the CW spots - per radio, so SO2R with one radio on CW and one on SSB
works.

The other way round: RBN isn't needed in an **SSB contest** open in N1MM
(CQWWSSB, CQWPXSSB, ARRLDXSSB ... - RBN isn't even started) or while **every
radio is on SSB / AM / FM** for a minute: POUNCer **closes the RBN
connection** (light "SPOTS on hold (SSB)", yellow; the check line says "paused - SSB,
not needed"). It reconnects at once when a radio goes to CW. Only RBN (and the
HTTP backup) pause: **Telnet #1 - #5 keep running** - people's SSB spots and
the skimmer CW spots go on, for dual-mode operation - and while one of them
delivers the SPOTS light stays green, "SPOTS via Telnet #1" (v0.7.244; it was
yellow before, though nothing was missing). **In a team**
each POUNCer tells the others whether it needs RBN (a radio on CW, not an SSB
contest); the master connects only while at least one does - all on SSB =
no RBN anywhere (the slaves' light says "RBN on hold" too). `[rbn]
pause_on_phone = false` keeps it always connected.

**FT8 or SSB?** On 20 / 15 / 10 / 80 m the FT8 / FT4 frequencies (14074,
21074 ...) lie below the SSB segment: a spot there (or the radio on USB there)
is FT8 / FT4, not SSB. On **40 m 7074 - 7077** and **160 m 1840 - 1843** the
FT8 window is **inside** the SSB segment and contesters work SSB there too, so
a spot without "FT8" / "SSB" in it is listed as **SSB**, and POUNCer asks
**PSK Reporter** about that **one call** for 2 minutes (MQTT,
`pskr/filter/v2/+/+/<CALL>/#` - only his reports, not the whole feed). If
PSK Reporter has him on FT8 / FT4 within 3 kHz, the spot becomes FT8 / FT4
and leaves the SSB list (and POUNCer stops watching him at once); otherwise
it stays SSB. Also in an SSB contest (it only ever confirms FT8, a real SSB
station is never hidden); the rare-CQ alert for such a spot waits 30 s for
the answer.

**On CW too:** a **CW** spot in any FT8 / FT4 window (3573, 3575.5, 7047.5,
14074, 14080, 21074, 21140, 28074, 28180 ... dial + 3 kHz) - a skimmer's
false decode, or an FT8 spot with "CW" in the comment - is checked the same
way. PSK Reporter has him on FT8 / FT4 there = the spot leaves the CW list;
no report = a real CW station (in a CW contest those windows are full of
them), it stays, and its alert is **not** held back. Cluster spots there
without a mode word are FT8 / FT4 at once anyway. `[ssb] pskreporter`
(Settings > Spots > SSB). The traffic console shows it as **PSKR**.

## Spots: where they come in from

The menu **Spots**: RBN, **Telnet #1, #2, #3, #4, #5** and HTTP -
**tick as many as you like** (ticked = on; the menu names the server of
each; `[rbn] sources`, kept for the next start; default `rbn,telnet`), then
HamQTH, and *The connections now…* (every connection, its login and state).
Whatever is on goes into POUNCer's list **and** out to N1MM / any client of
the cluster server (port 10000):

| Source | What | Connection |
| --- | --- | --- |
| **RBN** | skimmer spots only | telnet.reversebeacon.net:7000, login = your call |
| **Telnet #1** | everything its server sends: skimmer spots (`-#`) **and** people's spots (SSB spots too) | `[telnet1]` host / port / login / commands / role (default azure.s53m.com:8000) |
| **Telnet #2** | the same, from a second server | `[telnet2]` (empty by default) |
| **Telnet #3** | the same, from a third server | `[telnet3]` (empty by default) |
| **Telnet #4** | the same, from a fourth server | `[telnet4]` (empty by default) |
| **Telnet #5** | the same, from a fifth server | `[telnet5]` (empty by default) |
| **HTTP** | RBN's skimmer spots over HTTP - no login, works where telnet is blocked, catches up after a dropout | `[rbn] http_backup` (azure.s53m.com) |

- **Telnet #1 - #5** (v0.7.213; #5 v0.7.235; were "Telnet" and "Telnet 2") are
  equal: each its own server, port, login call (empty = your call; e.g.
  `S55OO-2` where your call is already logged in) and commands after login
  (`set/skimmer` ...) - *Settings > Telnet*. A Telnet
  with **the same server** as RBN or a Telnet before it opens nothing
  ("nothing extra - the same server as Telnet #1" in its hover). A Telnet
  without a server can't be ticked. An older config.ini keeps working:
  `[rbn] backup_host` / `backup_port` / `backup_commands` are read as
  Telnet #1 and `[ssb] host` / `port` / `login` / `commands` as Telnet #2
  (the source `cluster` = `telnet2`) until you save these settings.
- **HamQTH** (`[rbn] hamqth_backup`, off by default): the stand-in when
  **every telnet connection** you ticked (RBN, Telnet #1 - #5) has been
  down for a minute: RBN's skimmer spots from HamQTH.com's API
  (`https://www.hamqth.com/api/v2/rbn`, through your skimmer choice) and,
  with a Telnet ticked, its DX cluster spots (`/api/v2/spots`). Every 20 s,
  no login, nothing to sign up for; stopped a minute after a telnet works
  again ("HamQTH: telnet down - ... from HamQTH.com meanwhile" on the Spots
  line). With nothing ticked HamQTH is the source itself, at once. No WPM or
  CQ in those spots. *Data provided by [HamQTH.com](https://www.hamqth.com/).*
- One more button, on the **first row** (after Min SNR): **Relay**
  (`[cluster] relay`, needs the cluster server on): the switch that hands the
  spots out on port 10000 (N1MM's Telnet window) - no connection of its own;
  N1MM's commands go over POUNCer's first Telnet connection.
- **Hover** over a button: the connection behind it - server and port,
  login, filter, and its state now ("logged in as S55OO", "standby",
  spots and the last HTTP answer ...).
- **The same spot from two sources counts once** (same call, frequency and
  skimmer within a minute) - e.g. RBN and HTTP both on.
- **Receiver-aware spot collection** (Spots menu, `[cluster] merge`, on by
  default) replaces the earlier 30-second/Q:n output merge. POUNCer's list,
  team and port 10000 use the same selected callsigns and frequencies. Repeats
  share a 180-second window. A move over 500 Hz starts a new window once
  admitted. Mirrors and numeric SSIDs of the same receiver count once.
  Reports excluded by the Spotters filter may supply evidence without
  consuming a selected station's episode. Raw traffic remains visible.
- **CW on an occupied frequency.** POUNCer looks back 180 seconds for
  skimmers that agree on a call within 100 Hz of each other and the new spot.
  When 2–4 receivers heard the runner, the newcomer needs two independent
  receivers. That rises to three for 5–15, four for 16–30, and five for 31
  or more. After 60 seconds of silence from the runner, two receivers suffice
  again. This lets a new station start calling CQ under its own call.
  A weak station close to an active runner may be missed. The traffic console
  shows the competing call and the number of receivers needed. The settings
  are `cw_conflict_seconds`, `cw_conflict_hz` and `cw_max_entries` (32,768
  entries per CW evidence store).
- **Similar CW calls on a busy frequency.** In Contest CW, a call one
  character away from a strong runner may need more receivers than the
  usual thresholds above. Recent reports carry more weight. A call heard
  within 250 Hz on the same band in two earlier UTC minutes, 90–420 seconds
  ago, can pass the usual checks without the extra hold. A move of more than
  500 Hz breaks continuity. This check never rewrites the call or consults
  SH6 logs. The console reports an extra hold as `cw-alias`.
- **CW on clear frequencies and moves.** Receiver-aware collection applies
  the contest filter by default. Two skimmers within 300 Hz and 120 seconds, or trusted
  DXSpider / GoCluster confirmation, qualify a discovery. One skimmer can
  establish a run with a fresh report 90–300 seconds later within 125 Hz.
  A call heard on four or more frequencies on one band in 15 minutes without
  returning to any of them must settle on a frequency or return before it
  passes. The occupied-frequency check still applies. Isolated reports can
  disappear completely. To allow immediate first reports on clear channels,
  set `contest_cw = false` under `[cluster]` in `config.ini` and restart.
  These rules adapt the behavior checks described in
  [RBN by the Numbers](https://sites.google.com/view/rbn-by-the-numbers/full-page-embed).
- Set each Telnet's **source role** in Settings > Telnet (`role` in `[telnet1]`
  .. `[telnet5]`): `cluster` (default), `local` (direct skimmer), `rbn` (raw
  multi-receiver feed), or `gocluster` (processed reference). Only `cluster`
  receives relayed logger commands. GoCluster sends only the login: automatic
  history and startup commands are disabled, preserving its managed profile.
  Configure the desired host/login yourself; no additional feed is enabled.
- The engine can align each receiver/band/input route against qualified
  reference groups. Defaults require five distinct calls spanning 30 seconds
  and 10 kHz, with fresh references and bounded scatter, offset and slope.
  This is relative alignment, not an RF accuracy guarantee. A lone GoCluster
  observation cannot establish independent corroboration. Reconnects retire
  affected evidence. Original measurements remain separate from corrections.
- Eligible suspicious local CW calls may wait up to three seconds for a unique,
  externally corroborated one-character correction within 200 Hz. Without
  sufficient support, the original identity is released through ordinary
  admission. Portable calls are excluded. Spot suffixes remain intact; only
  eligible callsign/frequency header fields change. If POUNCer later confirms a
  different mode, only that mode token is replaced (or inserted for human
  reports without one); the rest of the comment stays intact. No Q/Z tags are
  generated.
- Advanced numeric policy is in `[spot_processing]` (restart after editing).
  **Trust DXSpider quality** (`[cluster] trust_q`, default 3; Settings >
  Spots > Spot collector): a spot with `Q:n` (n different skimmers) from
  that n on counts as confirmed - never held as a CW conflict; a GoCluster
  `V` counts the same. Mirrors count once; 0 = off (v0.7.239).
  **People's spots** (`[cluster] people_all`, default on; Settings > Spots >
  Spot collector): a spot by a person (no `-#`) from a cluster Telnet goes to
  port 10000 as it is, in every mode but FT8 / FT4 (those follow the
  Spots modes, people's spots too - v0.7.251) - past the repeat window, the CW-conflict
  and PSK Reporter holds and the corrections (the engine still learns from
  it). The Spotters / Spotted filters, Exclude WARC / 60 m / beacons and your own call
  still apply; the same spot from several Telnets goes out once (v0.7.245).
  `[cluster] merge = false` bypasses the engine. Startup history bypasses
  learning; textual `sh/dx` replies use a five-second/200-row bypass which may
  also include concurrent live spots. Team slaves consume the master's
  selected feed without applying another processing window. Collector counts
  and receiver alignment appear in *Spots > The connections now*; traffic
  console `collector` lines explain evaluated decisions. Filter widening
  replays retained selected records or reevaluates previously filtered candidates
  without adding receiver votes; rejected outliers and corrected-away typos
  cannot bypass the collector. Replay runs on the UI owner, including for web
  settings edits. Own-skimmer reception markers use observations independently
  of output suppression.
- **Only what you ticked**: nothing takes over when a source is down -
  except HamQTH, when it is on. All off = no spots ("nothing on - no spots"
  next to the buttons, light "SPOTS: no source on").
- **Spotted** (the menu **Spotted**, `[spotted]`): the same choices for the
  **spotted stations** (the DX) - Calls (prefix: `3Y0, VP8`) | DXCC (`JA,
  VK`) | Zones (`3, 4, 5`) | Continents (`NA, OC`) | WW (all, the default) -
  separate from Spotters (who spots). Spots of other stations are dropped
  at once, from every source (also not passed on on port 10000). Lists in
  Settings > Spots > Spotted.
- **Spotters** (the menu **Spotters**, `[filter]`): **one filter for every
  source**, skimmers and people alike - **Calls** (the listed skimmers /
  spotters, `[rbn] spotter`, S53WW; while all of them are quiet the other
  skimmers on your continent; people's spots: those calls' continent) |
  **DXCC** (spotters in the listed countries: `S5, 9A, OE`) | **Zones** (CQ
  zones: `14, 15`) | **Cont** (continents: `EU`) | **WW** (everyone). One is
  active; hover = its list and what passes; the lists in Settings >
  Spotters (one or many each).
- RBN and Telnet pause while every radio is on SSB (`pause_on_phone`); a
  team slave connects nothing (the master passes the spots on).
- Older config.ini with `source = rbn / telnet / http`: that one + Telnet #1
  (unless `[ssb] mode = off`).

### One gate and Conf (confidence)

**One gate** (v0.7.251): what doesn't go to port 10000 doesn't go into the
list either - WARC / 60 m when excluded, FT8 / FT4 when not in your Spots
modes (people's spots too), a "call" that is no callsign; a spot
held for PSK Reporter waits in the list too. The list's own view filters
(band, radio mode, Hide worked, Min SNR, Min Conf) stay on top.

**Conf** (v0.7.251): a column in the list, 0 - 100 - how sure the spot
collector's evidence makes us that this call is on this frequency now. It
counts the distinct receivers (skimmers / nodes, SSIDs ignored) that
reported him within 0.5 kHz in the last 10 minutes, or the server's `Q:n`
when higher: 1 receiver 35, 2 → 60, 3 → 72, 4 → 80, 5 → 85, 6 or more 90;
GoCluster's `V` at least 85; a frequency backed by several receivers +5; a
corrected call -15; a person's spot without skimmer evidence 60. It rises as
more receivers report him (the row updates; nothing is resent). Click the
Conf heading to sort; *Settings > Program > Minimum confidence* hides spots
below a value (0 = off; new mults stay with "Min SNR: keep new mults"). It
only reads the collector's evidence - what is selected and sent doesn't
change.

## Country file (cty.dat)

POUNCer uses its own copy of the country file - AD1C's standard `cty.dat`
(continent, country and zones of every call: DX marks, mults, skimmer and
spotter filters; the list CQWW uses) from **S53M's server**
(`https://azure.s53m.com/cors/cty.dat`), downloaded **every Friday**
(v0.7.187): at the first start after the most recent Friday 00:00 UTC, and
checked hourly while POUNCer runs (If-Modified-Since: a few bytes when it is
current). A newer file is checked (a few hundred countries), saved as
`cache/cty.dat` and used **at once**. N1MM's `wl_cty.dat` is used only
before the first download ever (e.g. a first start offline). `[cty]
update_n1mm` copies a downloaded file into N1MM only if it is a
`wl_cty.dat` - never S53M's `cty.dat` over N1MM's (it lacks N1MM's WAE
entries). Off: `[cty] auto_update = false` (Settings > Updates);
another source: `[cty] url`.

## Busted calls (Super Check Partial)

A spotted call that is not in the **Super Check Partial** list (calls
active in contests) gets a **?** - in the main window's list and on the
phone tiles. It is often a skimmer error, one letter wrong (PHB9CBR for
HB9CBR). The list is S53M's **`MASTER.DTA`**
(`https://azure.s53m.com/cors/MASTER.DTA`, ~50 000 calls), downloaded
**every Friday** like the country file (only when it changed - a "not
modified" answer costs a few bytes) and kept as `cache/MASTER.DTA`. N1MM's
own `MASTER.SCP` is used only before the first download ever. `[scp]
update_n1mm = true` writes N1MM a normal text `MASTER.SCP` from it (never
the binary file; N1MM reads it at its next start). `[scp] enabled = false`
= no marks; `[scp] url` can name a text `MASTER.SCP` instead.

## Spots at start

**★ = heard by your own skimmer.** With several skimmers listed
(`spotter = TK0C, IT9ABC, ZONE15`) the Spotter column shows **★ TK0C-1** for
stations your own skimmer (the first in the list) heard in the last 10
minutes, even when a later spot came from another one - your own reception
is the best sign you can work him. Tiles show a ★ after the call.

**Skimmer offline warning.** When a skimmer listed in `spotter` (S53WW, TK0C)
has sent nothing for 3 minutes while RBN itself works, the check line shows
an amber **Skimmer** item "TK0C sends nothing (4 min) - skimmer offline or
its connection down" (⚠ on the phone too) - a crashed SDR / CW Skimmer at
night shows at once. `[rbn] skimmer_quiet_minutes` (Settings > Spots).

**Several skimmers / whole zones.** `[rbn] spotter` takes a list, all used
together: callsigns (prefix match - `TK0C` also takes TK0C-1, TK0C-2) and
whole CQ zones (`ZONE14` = every skimmer in zone 14, from the country file).
E.g. your own skimmer plus the ones near you, who keep hearing the band
while your own receivers are deaf from your transmitter:
`spotter = TK0C, IT9ABC, ZONE15`. A station heard by several is one row
(the best SNR). The backup skimmers start only when every chosen one has
been quiet for 5 minutes.

Right after logging in to RBN POUNCer asks for the **last spots**
(`sh/dx/100 spotter=S53WW-#` - plain `sh/dx/100` with several skimmers - or
`sh/dx/30` if that gives nothing), so the
list has stations to click straight away. `[rbn] history = 30` (0 = off).

## Multipliers: how POUNCer knows them

N1MM's built-in contest rules are compiled into N1MM - no file describes
them (user-defined contests have `.udc` files). But every N1MM log database
carries what POUNCer needs:

- the **`Contest` table** - all 262 built-in contests (and the user-defined
  ones you opened) with `Multiplier1Name` / `2` / `3`: the log column each
  multiplier is counted from (CQWW: `ZN` + `CountryPrefix`; WPX: `WPXPrefix`;
  ARRL DX from outside W/VE: `Sect` = state / province; KING of Spain: `Sect`
  = EA province + country; HA DX / YU DX: country + `Exchange1` ...);
- on **every logged QSO** `IsMultiplier1` / `2` / `3` = 1 when N1MM counted
  it as a new multiplier - N1MM's own decision for your location.

POUNCer takes the slots from the table and, as QSOs come in, checks them
against those flags: it learns whether a multiplier counts **per band**,
**per band and mode** or **once per contest**, learns the column of a slot
the table doesn't name (SPDX from outside SP: SP provinces), and stops using
a name the flags clearly contradict. The window's log line shows the result
(`mults: CQ zone per band + country per band`; "(learnt)" = from the log);
the phone's *Debug* lists every multiplier with its value, where it counts,
where the value came from and how well the rule matches N1MM's flags.

Values: country, zone, WPX prefix and continent come from the call
(cty.dat; a zone your log has for that call wins). **Exchange multipliers**
(section, DOK, province, `Exchange1` ...) are not in an RBN spot - POUNCer
knows them when the station is **in your log on another band**, or from
**N1MM's call history** (load a call-history file in N1MM; POUNCer reads its
`CallHist` table in `N1MM Admin.s3db`). Unknown = not marked as a mult.

## Contest summary

**Σ** on the phone page (next to **?**, also in the band menu) or the
*Tools > Contest summary* in the main window opens a summary of the log N1MM has
open: QSOs and how many came **from POUNCer** (you tapped that call on that
band - tile, NEXT or main window - up to 15 minutes before it was logged),
multipliers and how many came from spots, QSOs per hour on the air, best
60 minutes, a per-band table, rate per hour (bars) and every multiplier
worked from a spot. Taps are kept in `cache\taps.jsonl` for 14 days.

## CQ zones: who hears me, what I hear

<p align="center"><img src="docs/zones-page.png" width="820"
  alt="POUNCer CQ zones page: for each band a blue 'hears me' row and a green 'I hear' row across CQ zones 1 to 40, boxes showing the best SNR, own zone 15 framed in yellow (example data)"></p>
<p align="center"><i>The CQ zones page (example data)</i></p>

*Tools > CQ zones: who hears me* opens it as a **window of POUNCer** (the
same picture, refreshed every 15 s, click a box for the details, *Open in the
browser* for the page); **CQ zones** in the phone band menu opens the page
`/zones`. For every band **two rows of CQ zones 1-40**:

- **hears me** (blue) = skimmers in that zone spotted **your call** - you need
  to be calling CQ (skimmers only spot CQ / TEST calls);
- **I hear** (green) = skimmers on **your continent** heard stations from that
  zone - the band is open from here to there.

The number is the best SNR (dB), brighter = stronger; tap a box for how many
skimmers / stations, which ones and how long ago. Your own zone is marked
yellow. The **last 15 minutes** by default (30 / 60 min buttons). It uses the
RBN / cluster feed POUNCer already receives - nothing new on the network.
Zones come from the country file: a big country (W, VE, UA, VK ...) gets
the zone cty.dat gives the call (its main zone unless cty lists that call).
A team slave has no RBN feed of its own: open the page on the master.

## Band opening timeline

<p align="center"><img src="docs/timeline-page.png" width="820"
  alt="POUNCer band opening timeline: six rows 160 to 10 m, 10-minute boxes over 24 hours, coloured orange to green by DX share and brighter with more spots (example data)"></p>
<p align="center"><i>The band opening timeline, 24 h (example data)</i></p>

*Tools > Band opening timeline* opens it as a **window of POUNCer** (the same
picture, refreshed every minute, click a box for its numbers, *Open in the
browser* for the page); **Band opening timeline** in the phone band menu
opens the page `/timeline`: **one row per band (160-10 m), time
from left to right in 10-minute boxes**, every hour marked (UTC), now at the
right (yellow frame). It counts what the skimmers on **your continent** heard
- the same spots as the band chips. **Colour** = the DX share (orange = only
your continent, green = DX), **brighter** = more spots; the number after each
row = its spots. Tap a box: spots, stations and DX stations in it.
**6 / 12 / 24 / 48 h** and **10 min / 1 hour** boxes. Kept 48 hours in
`cache\timeline.json`, so a restart doesn't lose it. A team slave has no RBN
feed of its own: open the page on the master.

## Busy contests: test options (phone page)

Two options to try, on / off under **Test options** on the help page (**?**),
saved per phone:

- **Freq from my radio up** (**Freq↑**; also: tap **Freq** twice) - the
  frequency sort starts at the radio frequency: the station you're on first,
  then the next ones up the band, the ones below you at the end. As you tune
  up the list goes with you, and **NEXT** walks up the band.
- **Calm list** - tiles keep their place instead of jumping every second:
  new stations are added at the end (yellow line on top), gone ones drop out,
  SNR / time update in place. The list is re-sorted every 15 s, never within
  3 s of a touch or scroll; changing the sort, DX / MLT / ⚡, band or radio
  re-sorts at once. "calm" starts the small line while it is on.

## POUNCer as a DX cluster (for N1MM's Telnet)

*Settings > Cluster server > Serve the spots as a DX cluster* (`[cluster]
enabled`, off by default) makes POUNCer a small telnet cluster on **TCP
10000** (`port`). In N1MM's **Telnet** window add a cluster with this PC's
address (`127.0.0.1` on the same PC, its LAN / ZeroTier address from other
PCs) and port 10000, and connect: N1MM gets `login:`, sends your call, and
from then on every spot of the sources switched on in the Spots menu -
RBN, Telnet, HTTP, Cluster - and the team master's spots, as standard lines:

```
DX de S53WW-#:   14025.0  DL1ABC       CW 23 dB 28 WPM CQ             1200Z
```

- **No FT8 / FT4** (v0.7.174): an FT8 / FT4 spot is not served unless
  FT8 / FT4 is in the Spots modes (`[rbn] follow_modes`) - also a cluster
  spot of a person with FT8 in the comment or at 14074 / 21074 .... A CW /
  SSB spot in an FT8 / FT4 window (14074 - 14077, 7074 - 7077 ...) is held
  until PSK Reporter answers (up to about 2.5 min): on FT8 = not served, no
  report = served then. Each one is a line in the traffic console
  (*Tools > Traffic console*, the **FT8** group - type a call in *filter*):
  `dropped` (a feed kept it out: not in the list either), `not served to
  port 10000`, `held`, `served now`.
- **CW in an FT window.** An existing positive PSK Reporter match takes
  priority. Otherwise, trusted DXSpider `Q:n` or GoCluster `V` can clear a
  hold immediately. With receiver-aware collection on, three independent
  CW receivers agreeing within 100 Hz in the last minute also suffice.
  Repeats can release the original held spot once. They do not restart its
  timer. Turning off upstream trust leaves the independent receiver check on.
- **Trust DXSpider quality** (*Spots > Trust DXSpider quality (Q:n) /
  GoCluster V*: Q:2 and up / Q:3 and up / Off; also Settings > Spots > Spot
  collector, `[cluster] trust_q`, default 3): DXSpider's `Q:n` = n different
  skimmers heard the spot (`*` = they disagreed on the frequency, `+` = he
  has been calling CQ over an hour); GoCluster's letter: `V` strongly
  corroborated, `P` corroborated, `S` / `?` one reporter, `C` corrected, `B`
  correction failed. From that Q on, or with `V`, the call counts as
  confirmed for CW conflicts. The contest filter can still hold a confirmed
  call that keeps changing frequency.
  The same spot from several Telnets counts once (the highest Q, never a
  sum); repeats are still suppressed for 180 s (v0.7.239 / 240).
- **No loop:** spots that came **from N1MM** (its own telnet, via
  Broadcast Data > Spots) are never served. And POUNCer recognises its own
  spots coming back from N1MM's broadcast (the same call and frequency within
  10 minutes) and ignores them - they are not N1MM's own spots.
- **Relay** (the **Relay** button, `[cluster] relay = true`, the default) is
  the switch for this output - it opens **no connection of its own**:
  - **on**: every spot of the sources switched on in the Spots menu
    (RBN, Telnet #1 - #5, HTTP - through your Spotters / Spotted
    filters) goes out to the clients. What a client sends after login - your
    `DX` spots (Alt+P / Spot It), `sh/dx`, filters - goes over **POUNCer's
    own telnet connection** (the first Telnet #1 - #5 that is on), and that connection's answers and announcements come back to
    the client. With no Telnet on, N1MM gets `*** POUNCer:
    not sent - no telnet connection` and `sh/dx` = POUNCer's last 30 spots.
  - **off**: nothing either way (the client stays connected): no spots
    come to N1MM, and a spot made in N1MM stays here - N1MM gets `*** POUNCer:
    spot not sent - Relay is off`. Relay is the only switch (v0.7.207: the
    separate *Send spots made in N1MM* setting is gone - in or out, all or
    nothing).
  - One connection to azure, POUNCer's (login = your call); N1MM never logs
    in there itself, so no "Reconnected as S55OO ..." fights.
- Receiver-aware collection selects the same feed for the list, team and
  server: 180-second episodes and up to two corroborated frequency moves.
  The server retains an additional exact-spot loop/duplicate guard. Original
  source comments survive forwarding; see the Spots settings above.
- Other PCs need the port open: *File > Allow POUNCer in Windows Firewall…*
  adds `POUNCer cluster TCP` while the server is on.
- The traffic console shows it as **SERVER** (logins, commands). On your own
  network only, like the phone page - no password.

## Several POUNCers (team)

Running one POUNCer per band / PC on the same network - LAN or ZeroTier? They
find each other by themselves (UDP broadcast on every network adapter, port
12079; `[team] peers` = extra IPs if a network drops broadcasts) and work as
a **team**:

- the one **running longest** (with a working RBN connection) is the
  **master** - the only one connected to RBN; it passes the spots to the
  others (**slaves**), so there is one RBN connection for the whole station;
- whatever run history one learns is shared with all - each call is
  downloaded from GitHub only **once**; a POUNCer started later gets
  everything known so far from the master;
- if the master is switched off (or its RBN is down over a minute) the next
  one takes over within seconds;
- **taking the master back**: click the blue **SLAVE** badge (or *Team >
  Become team master now*) and this POUNCer is the master at once, the old one
  a slave. Tick *Team > Always the team master* (`[team] master = on`)
  on the PC that should always be master (e.g. the radio PC): it then takes
  the role back by itself each time it finds the team again - after a
  restart, or when the network comes back after a drop. Set it on one PC
  only. Works with older POUNCers in the team too;
- each POUNCer tells the others whether it **needs RBN** (a radio on CW, not
  an SSB contest): the master connects to RBN only while one does - the whole
  team on SSB = no RBN connection anywhere, back at once when a radio goes to
  CW (all PCs on v0.7.102 or newer; an older one counts as "needs it");
- SSB: the master's SSB spots (from N1MM or its own cluster) go to the
  slaves too.

The main window shows a coloured bar at the top - **MASTER** (green) or
**SLAVE** (blue, with the master's IP) - and the role in its title; the phone's status line starts with **M** or **S**. Allow UDP 12079
in the Windows firewall on each PC. `[team] enabled = false` = stand-alone.
Give them all the same `[rbn] spotter` and modes. Team messages are not
signed - use the team only on your own LAN / private ZeroTier (see
*Security* below).

> **Which VPN for PCs in different places.** POUNCers find each other by
> **UDP broadcast** (port 12079), and only some VPNs carry broadcasts:
>
> | VPN | Team | What to do |
> |---|---|---|
> | **ZeroTier** | works by itself | keep the network **Private** (members approved by hand) |
> | **OpenVPN, TAP mode** (`dev tap`, `client-to-client`) | works by itself | the OpenVPN community client with the TAP-Windows6 driver (OpenVPN Connect and the DCO driver are TUN only) |
> | **Tailscale** | needs `peers` | `[team] peers = <the other PC's 100.x address>` |
> | **WireGuard** | needs `peers` | `[team] peers = <the other PC's VPN address>`; its **AllowedIPs** must include that address (or the whole VPN range) |
> | **OpenVPN, TUN mode** (the usual) | needs `peers` | `[team] peers = <the other PC's VPN address>` |
>
> With `peers` the team works on any VPN: POUNCer sends to those addresses
> directly, and one side listed is enough (the other learns the address from
> the first message) - listing both is safer. The phone page, N1MM and the
> internet connections don't use broadcasts, so they work on every VPN.
>
> Whichever VPN: set its network adapter to **Private** in Windows, or the
> firewall rules (*File > Allow POUNCer in Windows Firewall…*, private and
> domain networks only) don't apply - symptom: works on the LAN, not over
> the VPN. The top bar and the QR codes show the ZeroTier address; with
> another VPN they show the LAN one - type the VPN address on the phone.

## Reading a tile (phone view)

**Ping**: a small label above **CLR** shows the round trip from the phone
to the POUNCer PC (**ping 23ms**, measured every minute; green under 150 ms,
amber under 500, red slower, **ping ✕** = no answer in 5 s). Tap it for
min / avg / max of the last 10 minutes - handy over Wi-Fi or ZeroTier.

**Light on the network**: the page asks every second, but when nothing
changed POUNCer answers "same" in a few bytes and the page keeps its tiles
(the spots' ages count on by themselves); a slow answer is never piled up
with a second request; with the screen off or the page in the background it
doesn't ask at all and catches up at once when you come back.

Pop-up messages **stack**: press several keys quickly and each one's
message stays, newest at the bottom (up to 4). Only the rare-CQ + new-mult
alert beeps. The band menu has two switches for it: **Alert pop-up** (its
message) and **Alert sound** (beep + vibrate) - each on its own.

All phone keys and marks: **[docs/SYMBOLS.md](docs/SYMBOLS.md#phone-page)**.

```
 M0KTZ ⚡          7003.1 R6%* ~4h
                   1132Z 22dB cq3m
```

| Part | Meaning |
| --- | --- |
| **Green** tile | strong on the skimmer: 20dB or more; **grey** = weaker |
| **Yellow** call | DX (outside your continent); white = your own continent |
| **Magenta** bar on the left | new multiplier on this band (thin = single, thick = double) |
| **Blue** outline | your radio is on that frequency (within 0.5 kHz) |
| **Yellow** ring | the tile you tapped last |
| **7003.1** (bold) | spot frequency, kHz; the mode is shown only when it isn't CW |
| R6% / ~4h / `*` | run history: % of QSOs made running (on this band when known) and hours on the air in its logs of the last 6 years of this contest; `*` = reconstructed log |
| ⚡ | historical opportunity hint: low run share or brief participation relative to this contest; no departure prediction |
| 1132Z | first spotted on this frequency (UTC) |
| 22dB | skimmer SNR |
| cq3m | calling on this frequency for 3 minutes (from RBN) |

A **darker** tile (text still white) = not re-spotted for 5 min (probably gone). When a rare CQ
(⚡) that is also a **new multiplier** appears, the phone shows it and beeps
(*Alert pop-up* / *Alert sound* in the band menu, each on its own). If S53WW goes quiet for 5 min, other skimmers on your
continent are used ("⚠ backup skimmers") until it is back. At start they come
after **90 s** already if S53WW hasn't spotted at all (offline skimmer = no
5 minutes of an empty list).

Tap = QSY + call into N1MM (no TX; the callsign box is always emptied first); hold 2 s = **Remove** or **Debug**.

**Debug** (hold a tile 2 s > *Debug: why does it look like this?*) shows
everything about that exact spot, to check POUNCer works right:

- **Colours and marks** - each one ✔ / – with the reason: green (SNR ≥ 20 dB),
  darker (last spot older than 5 min), yellow call (its continent vs yours),
  pink bar (new mult), blue outline (radio within 0.5 kHz), yellow ring, ⚡
  (run % / hours against the limits), ?, ↻.
- **Numbers on the tile** - what each one means for this station.
- **From POUNCer** - country and prefix, continent, CQ / ITU zone, WPX
  prefix; the open contest; worked on this band + mode; **every multiplier
  type** with its value, new or already worked, per band or per contest; run
  history (run %, hours, own or reconstructed log); spot type, WPM, newest
  skimmer, SCP, tapped; **all skimmers** that spotted it on this band.
- **Exact spot** - every field of the newest RBN spot as received (with its
  UTC time), and the tile data the phone got.
The station you tapped (or clicked in the window) **keeps its place in the
list** until you log it or for 60 s, while the others re-sort around it. The
**?** after the status line opens the same explanation on the phone.

## Download

Get **POUNCer.exe** and **config.ini** from the
[Releases page](https://github.com/s55oo/POUNCer/releases) and put both in the
same folder. Only the newest three versions are kept there (plus `warmup`):
the workflow *Delete old releases* removes older ones after each release
build (or by hand: Actions > Delete old releases > Run workflow, with a dry
run to only list them) - the code stays in git. Release builds come from GitHub Actions with the PyInstaller
bootloader compiled from source, so Windows Defender doesn't flag them
(locally built exes can be flagged `Trojan:Win32/Wacatac.B!ml` - a false
positive). Each release lists the exe's SHA-256.

To start N1MM Logger+ and your other programs (POUNCer too): put
**N1MMautostarter.exe** from the same release next to them (see *N1MM
Autostarter* below). POUNCer itself no longer starts programs.

For macOS (v0.7.208 - .209 were Windows only; take the newest release that has
the Mac files), download **POUNCer-macos-arm64.tar.gz** (Apple Silicon) or
**POUNCer-macos-x86_64.tar.gz** (Intel) from the same release. Extract the
archive, keep `POUNCer` and `config.ini` together, and run `./POUNCer` from
Terminal in that folder. The archives preserve executable permissions and
include an editable config; matching `.sha256` files are published alongside
them. These builds are unsigned and are not notarized. Installing updates by
itself is Windows-only; the macOS POUNCer turns its Update light blue ("vX
available on GitHub") when a new version is out - download it from the
Releases page.

The **Build POUNCer (Windows and macOS)** GitHub Actions workflow also makes
both macOS builds available as artifacts when run manually without a release
tag. N1MM Logger+ still runs on Windows; configure its broadcast destination
to the Mac's IP address when using POUNCer on another computer. Local Windows
keyboard and window controls are unavailable on macOS.

## Security: use it on your own network only

POUNCer is built for a **station network you control**: an isolated shack LAN
or a **private ZeroTier network** (members you authorise yourself). On such a
network every device that can reach the PC is trusted - there is no login:

- **Phone page (TCP 8080):** anyone who can open `http://<PC>:8080` can QSY
  the radio, press the F-keys and use the CW keyboard - **F-keys and CW
  transmit**. Settings can be changed only from the PC itself (unless
  `[web] remote_settings = true`), and no setting starts a program.
- **Team (UDP 12079):** without a team password messages are not signed - a
  device on the network could pretend to be the master (spots, SPOTTED
  pop-ups, "update all"). With **Team > Team password…** (v0.7.140) every
  message is signed and anything else is ignored (see below).
- **N1MM port (UDP 12060):** listens on all adapters, so a device on the
  network could send fake radio / spot packets.

So:

- **Never forward** ports 8080, 12079 or 12060 on your router, and don't run
  POUNCer on a network you share with strangers (hotel, club or contest-site
  Wi-Fi, a public ZeroTier network). If you must: set the Windows network to
  **Public** and allow 8080 / 12079 only for the **Private** profile (or the
  ZeroTier adapter), or `[team] enabled = false` and `[web] enabled = false`.
- On ZeroTier keep the network **private** and remove members you no longer
  use.
- Browser controls use **authorized POST requests**, with a token read from
  this POUNCer instance. Foreign browser origins and unrecognized Host names
  are rejected; HEAD and GET never execute controls or change settings.
  The token protects browser intent, **not membership of the station LAN**:
  trusted devices on that LAN can still obtain it. Band changes and RX filter
  changes obey the same `phone_control` policy as QSY and keys.
- After upgrading from the older GET control API, **reload open phone and
  settings pages**. Old control links return HTTP 405 without acting. Custom
  clients must first read `GET /api/session`, then send `POST` with its
  `token` in the `X-POUNCer-Token` header. Parameters can stay in the URL
  query or use a form-encoded body (maximum 8 KiB). Tokens change on restart;
  the included pages renew an expired token before retrying a rejected
  request. They never automatically retry an action after a network failure.
- Use the displayed LAN/ZeroTier IP, `localhost`, or this computer's local
  hostname (including its `.local` name). DNS aliases must be explicitly used
  as `[web] host` when binding the server; arbitrary Host aliases and reverse
  proxy origins are not accepted. This prevents another domain from rebinding
  to the station PC to read its control token.

What POUNCer never does: store or send passwords (RBN and the DX cluster get
your callsign only), send personal data, or accept settings changes from
another PC by default. Updates come only from this repository's GitHub
releases over HTTPS and are checked with their SHA-256 before they replace
the exe.

## N1MM Autostarter: N1MM and your other programs

**N1MMautostarter.exe** (on every release, Windows; the **A** icon) starts
N1MM Logger+ and your other programs - POUNCer too - in order, each after
its delay. Up to v0.7.199 POUNCer did this itself (`[autostart]` in
config.ini); now it is only here. It starts programs and nothing else (no
spots; only the brief N1MM listen below).

- Put **N1MMautostarter.exe** in a folder and run it. The window shows your
  programs as a list, each with a light: grey = not yet, amber = starting
  next / waiting for N1MM, green = started (or was already running), red =
  not found or failed. **Start** and **Stop** below.
- **Edit** (top right): four rows - the program (**…** to browse, or the path
  with arguments after it: `"C:\HAM\My Tool\tool.exe" --port 9000`), **after
  s** (seconds after the one before) and the **N1MM up** switch (start this one
  only when N1MM is up). **+ Add program** goes up to eight. **More options**:
  a **folder** (everything in it, in name order, after the eight), N1MM
  first, the N1MM port and wait, **Close when everything is started**,
  **Start with Windows…**. **Save** writes `N1MMautostarter.ini` next to the
  exe; what it did goes to `N1MMautostarter.log`.
- **Coming from an older POUNCer:** the first time, when there is no
  N1MMautostarter.ini yet but a POUNCer `config.ini` with an `[autostart]`
  list sits in the same folder, the list is copied over (config.ini is only
  read) - check it and **Start**. POUNCer's pouncer.log notes an old
  `[autostart]` list it no longer starts.
- Every later start: a 5 s countdown (**Stop** to change something first),
  then your programs. An .exe that already runs is not started again.
- **N1MM first:** with N1MM Logger+ as the first program (and *N1MM first*
  on), N1MM is started and the others wait until it is up - its first Radio /
  App Info broadcast on UDP **12060** (*Config > Configure Ports... >
  Broadcast Data*), or, if that port is used by another program or the
  broadcasts are off, N1MM running for **30 s**. The Autostarter listens on
  the port only while it waits, frees it at once, and never takes it from
  another program. Port 0 = don't listen.
- **Light / Dark** (top) changes its look.
- **Minimized = in the system tray** (v0.7.242): minimize the window and it
  leaves the taskbar for an **A** icon in the notification area (by the
  clock; Windows may put it under the **^** arrow - drag it out to keep it in
  sight). Click it to bring the window back; right-click: **Show** /
  **Exit**. Your programs keep being started meanwhile. If the tray is not
  available, minimize works as before.
- **At Windows logon:** *More options > Start with Windows…* opens the
  Startup folder; put a shortcut to N1MMautostarter.exe in it.
- `N1MMautostarter.exe --setup` opens the window without starting anything.

## When something doesn't work

- **Log file:** POUNCer writes what it does - taps and QSYs (and whether N1MM
  reported the new frequency), which window got the call,
  connection problems - to `cache\pouncer.log` next to config.ini (1 MB,
  3 older ones kept). *Help > Troubleshooting > Open the log file*.
- **Diagnostics:** *Help > Troubleshooting > Save diagnostics (zip)* puts the log, a facts
  list (version, radios, log, team, checks, last tap) and config.ini with
  any password / token / key removed into one zip next to config.ini and
  opens the folder - send that zip when you report a problem. On the team
  master it also holds `team-settings.jsonl` (below).
- **Team settings log:** every POUNCer of a team sends its settings to the
  master - at start, a few seconds after a Save in Settings, and every
  10 minutes. The master writes them to `cache\team-settings.jsonl`: the
  whole set the first time a POUNCer reports, then only what changed
  (old -> new), one line each, with the call, IP, version and time (kept
  under 1 MB). It goes into the diagnostics zip, so the settings people
  really choose can be used to tune POUNCer's defaults. Program paths, host
  names, logins and command lines are never sent: only "(set)" or empty.
- **Performance log:** once a minute POUNCer writes a row to
  `cache\perf.csv` (opens in Excel; *Help > Troubleshooting > Open the performance log*):
  POUNCer's CPU (% of one core and of the whole PC), the PC's CPU, POUNCer's
  memory (working set, private, peak) and the PC's memory, free disk, the
  cache folder's size, POUNCer's disk reads / writes, threads, handles - and
  POUNCer's own load: spots in the list, spots in / RBN spots per minute,
  queue, refresh tick average / max ms, phone requests per minute and how
  many phones are open. Also **N1MM Logger+** (its CPU, memory, disk reads /
  writes, handles) and **Windows as a whole** (number of processes and the
  three programs that used the most CPU in that minute, e.g.
  `N1MMLogger.net.exe 34% | chrome.exe 12% | POUNCer.exe 3%`). Every 15 min
  a summary line goes to pouncer.log.
  About a week at 5 MB (one older file kept); in the diagnostics zip too.
- **The phone shows what really happened:** after a tap, "QSY OK1BB ..." is
  followed by **✓ OK1BB: radio on 7012.0 · call in**, or **⚠ ... N1MM didn't
  report 7012.0** when the radio didn't move.
- **Only one browser misbehaves?** Phone help page (**?**) > **Reset this
  page**: forgets what that browser remembers (radio A / B, sort, band view,
  filters) - nothing in POUNCer or N1MM changes.
- **After an update** an open phone page reloads itself once with the new
  version.

## N1MM Logger+ setup

1. Open N1MM Logger+.
2. `Config` -> `Config Ports...` -> **Broadcast Data** tab.
3. Tick **Radio**.
4. In the destination/IP box next to it enter `127.0.0.1:12060`.
5. Tick **App Info** too, same address `127.0.0.1:12060`. N1MM then says
   which log and contest are open - at start and whenever you open or switch
   a contest - so POUNCer counts **only the open contest** at once (QSOs per
   band, worked, mults). Without it POUNCer reads `N1MM Logger.ini`, which
   N1MM saves only now and then, so after switching contests it can still
   name the old one; the check line says CHECK when today's QSOs are in
   another contest than the ini names. (N1MM sends App Info only at its
   start and when a contest is opened, so a POUNCer started later reads the
   ini until then - that's fine.) **Tick Contacts too** (strongly
   recommended, same address as Radio): every logged QSO is sent to POUNCer
   (call, band, mode), so the worked station leaves the list the moment you
   log it; a deleted QSO brings it back. POUNCer also re-reads the log.
6. For SSB contests tick **Spots** too (same address): POUNCer then uses
   N1MM's cluster spots instead of a second cluster connection of its own.
7. Click OK. N1MM now broadcasts radio info every ~10 s and on every change.

No setting is needed for the control direction (port 13064 is always listened
to by N1MM).

**Another program already listens on 12060?** Give POUNCer its own port -
*Settings > N1MM & radios > N1MM connection*, 12060 - 12069, applied at once
(v0.7.243) - or in config.ini:

```ini
[n1mm]
listen_ip = 127.0.0.1    ; only from N1MM on this PC
listen_port = 12061
```

and in N1MM's Broadcast Data add `127.0.0.1:12061` **after** the address on
each line POUNCer uses - **Application Info, Radio, Contacts, Spots, Score**
and **External Callsign Lookup** - separated by a space, e.g. Radio
`127.0.0.1:12060 127.0.0.1:12061`. N1MM sends to every address listed. Then
restart POUNCer (the port is read at start).

## Running

```
python -m pouncer --config config.ini
```

or double-click `run.bat`.

Edit `config.ini` and set at least your `callsign` under `[rbn]` and, if
desired, a different `spotter`.

## Configuration

All options live in `config.ini` and are documented there, line by line:

| Option | Default | Meaning |
| --- | --- | --- |
| **[rbn]** | | |
| `callsign` | N1MM's station call | Your call, the RBN / cluster login (nothing else is sent). |
| `host`, `port`, `ft8_port` | telnet.reversebeacon.net, 7000, 7001 | RBN telnet (CW/RTTY; FT8/FT4 on `ft8_port`). |
| `spotter` | S53WW | Only spots of these skimmers: calls (prefix match) and `ZONE14` = all in a CQ zone, comma separated; empty = all. |
| `telnet_silent_minutes` | 5 | **Reconnect a silent connection after** (Settings > Spots > Sources): RBN or a Telnet #1 - #5 that receives nothing at all this many minutes is dropped and connected again (a hung connection). 0 = off. TCP keepalive is always on (v0.7.241). |
| `skimmer_quiet_minutes` | 3 | Check line warns when a listed skimmer has sent nothing this long while RBN works (offline / its connection down). |
| `pause_on_phone` | true | No RBN in an SSB contest or while every radio is on SSB (in a team: while no POUNCer needs it). |
| `backup_spotters`, `backup_after_minutes` | (our continent), 5 | Skimmers used while `spotter` is quiet this long. |
| `history` | 30 | Last spots asked at login (SH/DX); 0 = off. |
| `sources` | rbn,telnet | Where the spots come in from, each on / off: `rbn`, `telnet`, `telnet2`, `telnet3`, `telnet4`, `http` - the *Spots* menu (older `cluster` = `telnet2`; older `source = rbn / telnet / http` is taken over + telnet). |
| `http_backup` | https://azure.s53m.com/cors/rbn/live | The **HTTP** source (RBN over HTTP); empty = none. |
| `follow_modes` | CW | Modes to show (`CW`, `RTTY`, `FT8`, `FT4`). |
| `hide_beacons` | true | Drop beacon spots as they come in - not in the list, not on port 10000: the 18 NCDXF beacons (4U1UN, W6WX, OH2B ...) on 14100 / 18110 / 21150 / 24930 / 28200 (±0.5 kHz; the same call elsewhere stays), type BEACON / NCDXF, calls ending in `/B`, or a skimmer's own `BCN` where the mode normally sits (v0.7.232). Traffic console: **BEACON**. Settings > Spots. |
| `hide_warc` | false | **Exclude WARC** (Spots menu > Exclude; Settings > Spots > Exclude): no spots on 30 m, 17 m and 12 m (no contests there) - not in the list or on the phone, not on port 10000, `EXCL WARC` in the traffic console. Off again = they show again (v0.7.205; 60 m on its own since v0.7.245). |
| `hide_60m` | as `hide_warc` | **Exclude 60 m** (Spots menu > Exclude; Settings > Spots > Exclude): the same for 60 m, `EXCL 60M` in the traffic console. Not set = follows `hide_warc`, as before v0.7.245. |
| `serve_own_spots` | false | **Allow my own spots** (Settings > Spots > Sources): a spot of your own call is never listed - off also keeps it off port 10000 (N1MM's Telnet window, other clients), though the SPOTTED pop-up still fires; on, it goes out there too. Traffic console: EXCL SELF while off (v0.7.233). |
| `backup_off` | false | **Disable backup spots** (Settings > Spots > Sources): only the chosen skimmers (the Spotters filter), always. Off: while they all send nothing for `backup_after_minutes`, the backup skimmers are used too (orange in the traffic console) (v0.7.206). |
| `cty` | POUNCer's download (S53M's cty.dat) | Country file for continent / DX / mults; a path here overrides it. |
| **[n1mm]** | | |
| `listen_ip`, `listen_port` | 0.0.0.0, 12060 | Where POUNCer listens for N1MM's RadioInfo, AppInfo and spots. The port is also in *Settings > N1MM & radios > N1MM connection* (12060 - 12069), applied at once; set the same `127.0.0.1:<port>` in N1MM's *Broadcast Data*. A port another program holds is reported in the status line (v0.7.243). |
| `control_ip`, `control_port` | 127.0.0.1, 13064 | N1MM's UDP control port (QSY, wipe, CAT). |
| `radionr`, `default_radio` | 1, A | Radio to QSY; SO2R/SO2V radio the main window works at start. |
| `radio_b_qsy` | udp-left | Radio B QSY: `udp-left` (UDP radio 2 + Left), `type` (frequency typed into Entry Window B), `udp` (Right). |
| `freq_decimal` | auto | Decimal sign of a typed frequency (`auto` = Windows setting, `.` or `,`). |
| `set_callsign`, `wipe_before_call`, `focus_n1mm` | true | Put the call in, wipe first, bring N1MM to the front. |
| `type_mode` | settext | `settext` = call in one go (checked), `keys` = typed key by key. |
| `qsy_wait_ms`, `qsy_settle_ms` | 2500, 250 | Wait (at most) for N1MM's new frequency, then this long before the call. A later report is still watched for 8 s ("reported it late"); 1500, the old default, is read as 2500. |
| `return_focus` | true | After a tap for the other radio: cursor back where it was. |
| `focus_back_to_a` | false | After every radio B tap: cursor to Entry Window A. |
| `cw_speed` | true | Read N1MM's CW speed (WPM) from the Entry Windows' speed box and show it. |
| `cw_speed_popup` | true | Short "CW 30 WPM" popup (window and phone) when the speed changes. |
| `ini` | auto | Path to `N1MM Logger.ini` (blank = Documents\N1MM Logger+). |
| **[worked]** | | |
| `db` | the open log | `.s3db` used for worked / mults. |
| `hide` | true | Hide spots worked on the same band + mode. |
| `refresh_seconds` | 10 | How often to re-check which log / contest is open (QSOs: ~0.5 s). |
| **[ui]** | | |
| `sort`, `trigger` | snr, single | Start sort; `single` or `double` click to QSY. |
| `min_snr` | 0 (off) | Hide spots weaker than this (dB) in the window and on the phone; 0 = all spots. |
| `min_snr_keep_mults` | true | New multipliers are listed even when weaker than `min_snr`. |
| `mark_tried`, `tried_minutes` | true, 30 | Mark stations you tapped (↻3m, ×2) for this many minutes. |
| `look` | dark | Window look: `dark` / `light` (Windows 11 style), `classic`; from the next start. |
| `spot_tiles` | false | Window list as tiles like the phone (Ctrl+T); false = the table. |
| `rate_line` | true | Rate / QSOs / mults per band line under the lights. |
| `self_spot_alert` | true | SPOTTED pop-up (3 s) and yellow bar when a person spots your call on a DX cluster (self-spots marked). |
| `internet_check` | true | Watch the internet: red "Internet down since …" bar, last spots kept greyed, every feed reconnects at once when it's back (from the next start). |
| `layout` | clean | Window: `clean` (spots first, one status row, readable list) or `detailed` (every status line, the old table). View > Detailed layout. |
| `self_spot_band_only` | true | SPOTTED pop-up only on the PC whose radio is on the spot's band; the others log it. |
| `check_line` | true | Pre-contest check line in the window; phone warns when something is wrong. |
| `band_lights` | true | Band open lights (window row, phone band menu dots) from skimmers on your continent. |
| `alert_popup` | true | Window: pop-up when a rare CQ that is a new mult appears (click = QSY and call). |
| `alert_sound` | false | Window: two beeps for the same alert. |
| `max_age_minutes`, `fade_minutes` | 10, 5 | Drop spots older than this; phone tiles fade when not re-spotted. |
| `fkeys` | F1 F2 F3 F4 F5 F7 F11 Enter SpotIt | TX/log buttons in the main window and phone page: `KEY[:label]` list (default `F1:CQ F2:RPRT F3:TU F4:CALL F5:HisCALL F7:? F11:.. Enter SpotIt:SPOTit`). Each F-key **transmits** its N1MM message; `Enter` logs the QSO; `SpotIt` = N1MM Alt+P (Spot It, no TX). Empty = no buttons. |
| `fkeys_half` | F1 F3 F5 F7 F11 SpotIt | Phone page: these keys are half as tall, so two share one key's place. Empty = all full size. |
| `forward_fkeys` | true | F1-F12 pressed in POUNCer go to N1MM. |
| `tune_step_hz` | 25 | Step of the −/+ Hz buttons. |
| `filter_narrow_cat`, `filter_wide_cat` | – | CAT strings for the RX filter buttons (else N1MM's Alt+'). |
| `run_history`, `warmup` | true | Run history from past logs; download the CW + SSB warm-up lists. |
| `run_server`, `run_list` | –, runlist.sqlite | Optional run list server / ready-made file. |
| `auto_update` | true | Exe: check GitHub, download a new version (SHA-256 checked). |
| `touch_view` | false | Open the phone page in the browser at start. |
| **[web]** | | |
| `enabled`, `host`, `port` | true, 0.0.0.0, 8080 | The phone / browser page. |
| `remote_settings` | false | Allow settings changes from other devices too. |
| `cw_keyboard` | true | Hold ENTER 1.3 s on the phone = CW keyboard (N1MM Ctrl+K window, transmits). |
| **[telnet1]** .. **[telnet5]** | | Telnet #1 - #5 (v0.7.213; #4 v0.7.215; #5 v0.7.235) |
| `host`, `port` | azure.s53m.com, 8000 (#1); empty (#2 - #4) | The server - a DX cluster or skimmer node; its skimmer and people's spots. Empty = not set. |
| `login`, `commands` | (your call), – | Login call (e.g. S55OO-2); commands after login, comma separated (e.g. set/skimmer). |
| | | Missing sections: #1 from `[rbn] backup_host` / `backup_port` / `backup_commands`, #2 from `[ssb] host` / `port` / `login` / `commands` (an older config.ini). |
| **[ssb]** | | |
| `mode`, `spotters` | auto, EU | Only read from an older config.ini (without `[rbn] sources` / `[filter]`). |
| `pskreporter` | true | A spot on 7074 - 7077 / 1840 - 1843 without a mode, or a CW spot in any FT8 / FT4 window: ask PSK Reporter about that one call; FT8 / FT4 reports there = not SSB / not CW. |
| `follow_radio_mode` | true | Radio on USB/LSB = SSB spots, CW = RBN CW spots. |
| **[team]** | | |
| `enabled`, `port`, `peers` | true, 12079, – | Several POUNCers on a network; extra IPs where broadcasts are dropped. |
| **[scp]** | | |
| `enabled` | true | "?" on calls not in Super Check Partial. |
| `url` | azure.s53m.com/cors/MASTER.DTA | Where the list comes from (MASTER.DTA, or a text MASTER.SCP); downloaded every Friday, only when it changed. |
| `update_n1mm` | false | Also write N1MM's SupportFiles\MASTER.SCP (as text). |

Most of these can also be changed in **Settings** (main window) or on the
**Settings** page; all connections and ports: [docs/NETWORK.md](docs/NETWORK.md).

## Tests

```
python -m unittest discover -s tests -v
```

## Thanks

The dark and light looks use the **Sun Valley ttk theme** by rdbende
([MIT](pouncer/sunvalley/LICENSE), github.com/rdbende/Sun-Valley-ttk-theme).

POUNCer is built on **S53ZO's** work: his public
[contest-log archive](https://github.com/s53zo/Hamradio-Contest-logs-Archives)
(run % / hours and the ⚡ rare CQ mark), his **RBN over HTTP** feed on Azure
(the **HTTP** spot source), the **macOS builds**, and the radio B
tuning method of his SP_Helper. See the [overview](docs/OVERVIEW.md#built-on-s53zos-work).

### Showing several bands in the browser

Tap the frequency at the top to open the band menu. Enable **Select multiple
bands**, tap the bands you want (for example **80m** and **40m**), then tap
**Show selected bands**. You can select two or more bands. Selected buttons
are highlighted; the list tag shows the bands joined by **+**.

The browser remembers the selection separately for radio A and B. It stays
active when you tune between bands. Tap the list tag to follow the radio's
current band again. With multiple selection off, band buttons show one band
immediately; **ALL bands** still shows every contest band. Selecting bands
only changes the spot list. Tapping a spot tunes the selected radio when
**Control N1MM** is enabled.

### Weekly contests and repeat-QSO periods

**Settings → Alerts & history → Contest session profile** (`[worked] profile`, restart
required) supports TTC-SPCWC, MINI40, MINI80 and OK1WC Memorial. The default
**auto** recognizes exact verified N1MM names; use **mini40** explicitly for
40m Mini-Test, or choose another explicit profile for a custom UDC name.
**off** restores ordinary whole-contest worked checks.

- **TTC:** Tuesday 19:30–20:30 UTC; four 15-minute stages, 80m and 40m.
- **MINI40:** Wednesday 17:00–18:00 UTC; six 10-minute periods, 40m.
- **MINI80:** Wednesday 18:00–19:00 UTC; six 10-minute periods, 80m.
- **MWC:** Monday 16:30–17:30 UTC; once per band for the whole hour, without
  any within-session reset.

At a new period, stations worked only in earlier periods become available
again automatically, including in Hide worked and combined-band browser
views. Session totals and unique-call multipliers do not reset at period
boundaries. MWC uses the final suffix character as a multiplier separately
on each band. Prior weekly rounds do not count in the current session.

A dedicated desktop session line (visible in clean and detailed layouts)
and a separate browser status line show the session, period (where
applicable) and countdown. With Hide worked off, browser
callsigns worked in the current period are grey. Outside the scheduled
session, status says so and repeat eligibility/multiplier recommendations
are inactive; totals refer to the displayed dated session.

Enable N1MM **App Info** and **Contacts** broadcasts. POUNCer uses actual QSO
UTC timestamps, not packet arrival times. Missing timestamps are excluded
with a warning. N1MM remains responsible for logging, serials and final
scoring; POUNCer does not change its database or configure its duplicate rules.
See [contest profiles](docs/CONTEST_PROFILES.md) for verified identifiers,
rule sources, session scopes and packet reconciliation limitations.

### Historical opportunity hints and contest duration

The ⚡ mark is a **historical heuristic**, with no departure probability or
predicted remaining operating time. It flags a run share below 30%, or
recorded operating hours below **25% of the full contest duration, capped
at six hours**. A one-hour contest therefore uses a 15-minute hours threshold;
participating for most of that hour does not automatically earn a ⚡.

The hours criterion requires verified matching-contest history. Fallback
history from other contests, mixed history, unknown durations and older
cache entries without source context do not trigger that criterion. Their
R%/hours can still be displayed, and known low run share can still flag a
historical hint. Reconstructed logs may have incomplete coverage.

**Settings → Alerts & history → History hint: contest duration** (`[ui]
urgency_contest_minutes`) accepts an explicit full-event duration in minutes;
**0** uses the verified duration table. Reset overrides when changing contests.
Tooltips and browser Debug explain the threshold and source-context limitation.
Sub-hour historical operating time is displayed in minutes (e.g. `~12m`).
See [the policy and rule sources](docs/URGENCY.md). This feature is independent
of repeat-QSO periods, logger scoring and click-to-tune behavior.

### ZO mode

Turn on **View → ZO mode** (**Ctrl+Z**, or **Settings → Display → ZO mode**) for three permanent callsign columns:
**⚡ Urgent**, **Medium**, and **Normal**, on the desktop and all browsers served
by that instance. The setting is live, defaults off, and is saved as `[ui] zo_mode`.
Disabling it restores the previous desktop table/tile preference. Phones keep
all three columns, with full callsigns wrapping as needed; there are no tabs.
Headings show counts; Normal's count includes the separately labelled Unknown
section at its bottom.

Urgent means historical run share below 30%, or verified matching-contest hours
below min(6 h, 25% of event duration). Medium uses 60% and min(12 h, 50%).
Normal has usable evidence without either flag; **Unknown means insufficient
usable evidence, not low risk**. These are historical hints, not departure
probabilities or promises that a station will remain available. Tooltips and
browser long-press details explain the evidence and limitations.

Existing sorting operates inside each group. NEXT follows Urgent → Medium →
Normal → Unknown. Calm list keeps its usual sorting delay; changed evidence can
move a station to its new group. Grouping never tunes or transmits. See
[the classification policy](docs/URGENCY.md) for provenance and duration rules.
