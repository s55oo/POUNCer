# POUNCer native processing

## Scope

The goal on `rust-rewrite` was to move contest processing into Rust while preserving
the behavior of POUNCer at `45ce0cf`. The app still owns Tk, sockets, N1MM, settings,
spot templates, delayed presentation and filter callbacks. The source checkout works
with Python alone. No service, remote repo or shared library installation is required.

- `native/engine` is a local MIT copy of the spot-collector engine at `54d38df`
  with POUNCer rules. The desktop path handles Q/V trust, conflicting calls, local
  deadlines, calibration, repeat episodes, evidence-only intake and replay.
- `native/src` binds it with PyO3 and implements display evidence, scoring and
  stable numeric ranking. Missing values stay last in both sort directions.
  Text and custom sort keys, pinning and display formatting stay in Python.
- `pouncer/native.py` selects once at import. `POUNCER_ENGINE=auto` uses Rust
  when importable and falls back on ImportError. Set `python` to force the
  reference implementation or `rust` to require the extension. Restart after a
  change. A runtime exception never replays input into a second engine.
- Collector owns each engine on the UI thread. Admission runs after correction
  and before repeat state changes. The callback is installed only for the
  operation. Previously released events survive a filter exception during drain.
  Live contest and trust settings pass through to the engine. Construct a new
  collector for changes to store sizes or time windows.
- The Python implementation remains the oracle for private data structures.
  Native diagnostics expose snapshots. Tests of Python heap indexes and other
  private helpers continue to exercise Python. Display confidence retains the
  existing refresh policy, including recalculation from current receiver counts.

## Build and verify

Use standard CPython with Tk, stable Rust and a linker. On Windows use the
MSVC Rust target and Visual Studio C++ Build Tools. Run from the repository root.
Rebuild when switching branches or changing Rust code. Automatic mode
falls back to Python when the binding API version is incompatible. Forced Rust
mode and PyInstaller fail early. Bump the API version in both native/src/lib.rs
and pouncer/native.py for incompatible changes. The version check cannot detect
an older implementation with the same API.

```sh
python tools/build_native.py
python pouncer_main.py --native-check
cargo test --locked --release -p spot-engine -- --include-ignored
cargo clippy --locked --workspace --all-targets -- -D warnings
POUNCER_ENGINE=rust python -m unittest discover -s tests
POUNCER_ENGINE=python python -m unittest discover -s tests
```

On PowerShell use `$env:POUNCER_ENGINE = "rust"` or `"python"` before a command.
`build.bat` and the release workflow build the extension before PyInstaller.
`POUNCer.spec` includes the extension and MIT notice in the executable.
The frozen `--native-check` runs one spot through Rust without opening the GUI
or connecting to a radio. It exits with code zero on success.

For a macOS one-file check, install `certifi` and `pyinstaller==6.22.2`
in the Python environment and run the following after building the extension.

```sh
python -m PyInstaller --noconfirm POUNCer.spec
dist/POUNCer --native-check
dist/POUNCer --help
```

## Differential replay

The two inputs are private local files, excluded from the changes. Keep traces
local because they contain original payloads. These commands use a POSIX shell.

```sh
mkdir -p .work
cq=../spot-collector/cqww-20261129-103544.txt.gz
python tools/replay.py session.zip --role gocluster --trace .work/session.pytrace
python tools/replay.py session.zip --role gocluster --native --trace .work/session.rtrace
cmp .work/session.pytrace .work/session.rtrace
python tools/replay.py "$cq" --trace .work/cq.pytrace
python tools/replay.py "$cq" --native --trace .work/cq.rtrace
cmp .work/cq.pytrace .work/cq.rtrace
python -m cProfile -s tottime tools/replay.py "$cq" --limit 10000
python -m cProfile -s tottime tools/replay.py session.zip --role gocluster --limit 10000
POUNCER_ENGINE=python python tools/replay_ui.py "$cq" --batch 32
POUNCER_ENGINE=rust python tools/replay_ui.py "$cq" --batch 32
```

For throughput, omit `--trace`. Use `/usr/bin/time -l` on macOS to measure
whole-process peak resident memory including loaded input and timing samples.
The Python profiler identified receiver grouping as the largest processing cost
by internal time in both 10,000-row samples.

The session replay uses retained December 2026 published and unpublished DX lines
ordered by logged seconds, with a single simulated GoCluster route. Log retention,
tied timestamps and lost route information prevent reconstruction of the complete
live contest. The CQWW input contains 100,000 consecutive CW reports from the RBN archive.
The harness supplies 10:35 UTC on 29 November 2026 and a fixed arrival time.
Both runs enable contest CW. Neither measures on-air callsign accuracy.

## Local measurements

Apple M5 arm64, CPython 3.14.11, Rust 1.100.1 release, 22 December 2026.
The following are individual runs. Other tests were active during the repeat run.
Timing varies with machine load.

| Workload | Python reports/s | Rust reports/s | Python / Rust p99 | Python / Rust peak MiB |
| --- | ---: | ---: | ---: | ---: |
| 68,632 retained session rows | 16,020 | 152,836 | 130 / 14 µs | 52.8 / 55.8 |
| 100,000 CQWW reports | 9,379 | 78,901 | 527 / 57 µs | 162.0 / 127.9 |
| CQWW through collector and Tcl | 5,853 | 26,278 | 9.89 / 1.53 ms | 196.1 / 157.3 |

The first two p99 values measure individual engine calls. The last measures
intervals between 1 ms Tcl timers while parsing and processing 32 reports per
batch with the spot dictionary and confidence updates. It excludes drawing,
network I/O and radio control. Both backends selected 1,753 spots and retained
1,704 visible keys through this path. An earlier collector measurement
gave 6,396 and 27,293 reports/s respectively.

All 168,632 engine evaluation and output traces matched byte for byte, including
7,149 session and 1,798 CQWW deliveries. Final engine counters matched.
`tests/test_native.py` adds a seeded 15,000-input comparison across all four
roles with reconnects, mixed ages, filters, replay and hold drains. Targeted
checks cover TK0C against ES9C, trusted GoCluster lines with a final LF,
post-deadline evidence, filter failures, confidence and ranking.

Five independent reviews covered CW and wire rules, local holds and corrections,
the bridge, packaging and display performance. Fixes include the final LF case,
late replay cutoff, release counters, callback recovery, atomic binary replacement,
bounded nearby display lookups and throttled evidence cleanup.

The macOS one-file smoke test and Windows x64 cross-target type check were
performed locally. For the latter, install the Rust target and run
`PYO3_CROSS=1 cargo check --locked --target x86_64-pc-windows-msvc`.
Linking and running the Windows executable, live N1MM interaction and a full
contest on operator hardware remain unverified. The Windows workflow checks
the packaged engine when run.

## Initial migration verification

Both backend runs discovered 1,055 tests and finished with no unexpected
failures. Rust skipped 12, Python skipped 19 including the seven extension
tests. Both retain the existing expected failure for S53E at the edge of a
sparsely observed S53F run. Migration preserves that decision. The Tk window
fixture now stretches only the callsign column as the app does, preserving
its exact width assertion. All 21 Rust tests passed including two stress
tests. Formatting and Clippy passed. PyInstaller 6.22.2 embedded both the
extension and engine license. The frozen native check passed even with
the parent shell forcing the Python fallback.

## Follow-up audit

Six independent reviews covered the wire parser, calibration, Python bridge,
UI queues, CW decisions and packaging. Admission exceptions keep failed holds
available for retry on both backends. Display confidence now uses the source
role and ignores replay as fresh evidence. At 20,000 call and band pairs, new
pairs evict the least recently updated pair.

The UI alternates direct and selected spots. It pauses selection at 500 pending
outputs and keeps the entire last batch, which can temporarily exceed 500.
The status field `selected_pending` reports that backlog. Incoming queues remain
bounded and can overflow under sustained overload. Filter replay runs in slices
even when the direct queue stays busy.

Run `python -m unittest tests.test_review_admit tests.test_review_queue
tests.test_review_pack tests.test_native tests.test_collector_regressions`
after rebuilding. The two replay traces still matched across 168,632 inputs.
On the local Mac the Tk queue harness drained 20,000 inputs in 1.78 seconds,
with 943 served and a 5.9 ms p99 callback duration. This measures the queue
harness without full window rendering or live radio traffic.
