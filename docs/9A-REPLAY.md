# 9A DX 2026 CW replay

> Historical comparison at `21d1688`. Use that revision for the trial commands
> below. [Live CW continuity](CW-CONTINUITY.md) is now the Contest CW default.

**Recommendation** Keep Contest CW enabled and leave the additional one-edit rule
in replay only. It cut the flagged case matches by 49% and preserved the individual
SEARCH and DX Spider matches. It also removed 28 distinct calls entirely, including
S51D and HA5MI with earlier SH6 records. The review set comes from this same
contest. Test another weekend and check the removed calls before a live rollout.

## What was measured

19 December 14:00 through 20 December 14:00 UTC, end exclusive. The RBN
input contains 3,011,537 CW reports across six contest bands. The collector
also learned from five minutes before the start. The log and SH6 role table
matched on all 2,576 in-window QSOs. UA3XFO at precisely 14:00 on the 20th
fell outside. CW accounts for 1,795 contacts, including 227 INBAND.

Python took 377.6 s and Rust took 47.9 s on an Apple M5, including ZIP input,
wire synthesis, JSON hashing and CSV output. Both produced identical decision
and output digests, selected CSVs, reasons and final counters. Process peak
RSS was 72.8 and 79.2 MiB respectively. All timings are local single runs.

| Measure | Standard | Contest CW | Alias trial |
| --- | ---: | ---: | ---: |
| Outputs including 13 passthrough lines | 132,490 | 116,048 | 115,872 |
| Worked call near SEARCH, out of 334 | 321 | 317 | 317 |
| Worked call strictly before SEARCH | 254 | 252 | 252 |
| First CW band entity from SEARCH with prior spot, out of 139 | 104 | 104 | 104 |
| S53M near RUN, out of 1,234 | 1,192 | 1,192 | 1,192 |
| Worked call near INBAND, out of 227 | 219 | 217 | 217 |
| CW DX Spider matches on output frequency, out of 3,887 | 3,584 | 3,571 | 3,571 |
| Previously flagged one-edit matches, out of 1,614 | 259 | 258 | 132 |
| Of 1,433 where GoCluster chose the rival | 225 | 224 | 110 |

- Near means within 600 Hz and 180 s either side of the logged minute midpoint.
  Strictly before uses the 180 s preceding the start of the minute. The latter
  excludes spots from the contact minute because Cabrillo has no seconds.
  First CW band entity uses the archived cty.dat prefix, a proxy for opportunity.
  It cannot establish missed multipliers, reception or the official score.
- DX Spider uses CW-labelled comments, same call within 200 Hz and ±180 s.
  Median absolute frequency difference was 0 Hz among matches. Median time
  difference was −7 s for Contest CW. These feeds may share upstream reports.
  At input frequency the corresponding Contest CW match count was 3,572.
- For 6,020 call/band first selections within 200 Hz of their first in-window
  raw report, median elapsed time was 2 s and p90 was 69 s. This excludes
  unselected stations, warm-up sightings and first selections elsewhere.
- The flagged cases use original input frequency and the earlier review's
  ±180 s, 200 Hz window. GoCluster decisions came from that archived review.
  A match is a potential conflict, never proof of a false call. RBN order and
  one simulated feed cannot recreate live routing, noise, filters or operator actions.

## Operator checks

- TK0C remained absent. S53R at 14,012.0 kHz on the 20th at 11:34:01
  remained selected, consistent with the brief CQ before S53M returned.
- RZ9LR went from 100 selections to 74, OM2KL from 25 to 14 and R9LYY from
  24 to 11. At 14:00:27 on the 19th, OM2X near OM2XW was delayed one second.
- At 12:30:41 on the 20th, S51D on 14,022.4 kHz disappeared near S51DI.
  The independent raw window counted three versus fifteen receiver bases.
  Both have SH6 history. K4U near K4UX on 7,026.0 kHz at 14:22:38 on the
  19th disappeared too. Neither had qualifying history.
- CW5W at 16:20 on the 19th had a standard spot 56 s before the minute.
  Contest CW missed that prior window. PJ2ND at 00:24 on the 20th had a
  Contest CW spot 138 s before the minute, with no standard prior match.
  The alias trial changed none of the 334 SEARCH prior times.

## Trial design

Only the explicit Rust replay switch enables the extra hold. When the best
active competing call differs by one edit and has at least ten bases and
at least triple the support, the challenger needs more than a third of that
support. Trusted reports bypass this extra hold. A quiet runner yields.
The rule never changes the reported callsign. The full trial held 615 inputs,
and later reports could still qualify. No desktop setting enables it.

The separate SH6 screen uses raw input within 100 Hz over the previous 180 s,
a rival heard in the previous 60 s and distinct bases. It only masks selected
rows offline. Of 273 flags, 202 had a rival present and challenger absent
from the 256 SH6 shards for 2020–25 CW or mixed logs. Masking those 202
retained 135 flagged review matches. Missing history can mean a new station,
a rare operation or incomplete coverage. The screen does not feed live votes.
It differs from the stateful trial in frequency grouping, timing and repeat state.

## Reliability and packaging

The 48-hour simulated-clock test replayed 1,728,000 reports at ten per simulated
second, with hourly source resets. Peak memory reached 85.9 MiB and stayed
there through hour 48. This took 74 s of wall time, so long-lived system
resources and real connection outages still need an operator-machine test.

A 20,000-report backlog through the desktop queue and Tcl callbacks cleared in
1.57 s with Rust and 6.38 s with Python. Both served 943 records. The Rust
p99 callback took 5.36 ms. The harness stubs radio and team endpoints and
excludes window rendering. The desktop now limits work per queue, schedules
continuations during bursts and reports collector and team queue depths plus
raw collector drops. Filter-change replay remains synchronous.

Windows x64 type checking passed. The local build checks all nonzero exit
codes and explains locked extension replacement. The macOS one-file check
passed. Windows packaging and real N1MM operation remain untested locally.

## Reproduce

Build the module using [the Rust guide](RUST.md). Input files stay local.
The two daily [RBN archives](https://reversebeacon.net/raw_data/#202612)
contain 13-column raw CSV. Use day 353 and 354 [DX Spider files](https://azure.s53m.com/spots/).
The existing review directory supplies S53M-QSOs.csv and 9A-tables.zip.
Adjust the archive directory and Python executable to the local installation.

```sh
mkdir -p .work
archive=/path/to/archives
set -- "$archive/19.zip" "$archive/20.zip"
for e in python rust; do
  POUNCER_ENGINE=$e python tools/contest_replay.py "$@" --output .work/9a-$e.csv >.work/9a-$e.json
done
cmp .work/9a-python.csv .work/9a-rust.csv
POUNCER_ENGINE=rust python tools/contest_replay.py "$@" --standard --output .work/9a-standard.csv
POUNCER_ENGINE=rust python tools/contest_replay.py "$@" --alias-trial --output .work/9a-trial.csv
python tools/contest_shadow.py session.zip .work/9a-rust.csv .work/flags.csv "$@"
python tools/contest_quality.py --log ~/Downloads/S53M_9ADX_2026.log \
  --review 9A-2026-review --session session.zip --contest .work/9a-rust.csv \
  --standard .work/9a-standard.csv --trial .work/9a-trial.csv --flags .work/flags.csv \
  --dx "$archive/353.dat" "$archive/354.dat" --output .work/contacts.csv >.work/quality.json
cq=../spot-collector/cqww-20261129-103544.txt.gz
POUNCER_ENGINE=rust python tools/contest_soak.py "$cq"
for e in python rust; do
  POUNCER_ENGINE=$e python tools/contest_queue.py "$cq"
done
```

The soak tool uses the Unix resource module. The queue benchmark uses the
repository test fixture. The comparison writes all SEARCH contacts plus
contacts.changes.csv. The latter lists baseline outputs without a same-second
match within 200 Hz in the trial. A shifted row has a match within ±180 seconds.
Blank rival columns mean the raw screen did not flag that output.
