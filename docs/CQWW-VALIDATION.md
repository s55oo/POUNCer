# CQWW CW 2026 validation

> Historical comparison at `21d1688`. Use that revision for the trial commands
> below. [Live CW continuity](CW-CONTINUITY.md) is now the Contest CW default.

**Keep the additional one-edit rule experimental.** It preserved coverage of
announced operations and logged contacts. It also delayed a verified runner
and lost four DX Spider matches. The 118 calls removed entirely were absent
from the receipt list, but at least one appears in a station log. There is no
basis for treating all 118 as decoding errors.

## November 28–29 results

Both arms processed 15,780,787 in-contest reports. The current filter took
289.8 seconds and the trial took 290.9 seconds on the same Apple M5, running
concurrently. Both processed the same five-minute warm-up first.

| Observation | Current | Trial |
|---|---:|---:|
| Outputs including 161 passthroughs | 677,108 | 675,764 |
| Distinct calls in output | 10,038 | 9,920 |
| Distinct call and band pairs | 20,926 | 20,734 |
| Submitted calls appearing in output | 5,452 | 5,452 |
| Announced calls appearing in output | 55 of 59 | 55 of 59 |
| Calls from sparsely represented entities | 128 of 149 | 128 of 149 |
| DX Spider matches | 22,681 | 22,677 |
| S53M non-run matches | 1,140 of 1,388 | 1,140 of 1,388 |
| 9A7A non-run matches | 1,669 of 1,922 | 1,669 of 1,922 |
| S53M non-run multiplier matches | 336 of 459 | 336 of 459 |
| 9A7A non-run multiplier matches | 419 of 538 | 419 of 538 |

All 37,451 announcements-group outputs and all 47,015 sparse-group outputs
preserved their call, time and frequency. These groups can overlap. TK0C was
active this weekend and retained all 980 outputs. The four announcements
absent from both arms were HI7LT, TC7TR, EP5KXA and VK6VZ.

The extra rule held 4,031 inputs for 414 calls. In 3,756 cases the challenger
was unlisted and the rival submitted a log. The reverse happened 107 times.
Both submitted in 89 cases and neither submitted in 79. These are reports,
often multiple votes from a single incident. They cannot establish accuracy.

Relative to 677,108 baseline outputs, 675,236 found a same-second trial
match, 487 shifted later, 136 earlier and 1,249 had no nearby match.
Of those absent events, 21 involved submitted calls. Of 192 lost call/band
pairs, two involved submitted calls, S53O on 20 m and M8A on 15 m.
Band counts exclude 162 outputs outside the defined band limits in each arm.
All-call counts retain those rows. No new call or call/band pair appeared.

## Incidents worth hearing again

- **Nov 29, 17:57:37 UTC, 7,013.1 kHz.** POUNCer held S53M with four bases
  against 25 for S53X. S53M logged run contacts at 17:57:20 and 17:57:39 on
  7,013.09 kHz. The trial next selected S53M at 17:57:49 on 7,013.3 kHz.
  Both arms had already selected S53X at 17:56:06. The extra rule delayed
  a known active station and did not resolve the competing identity.
- **Nov 28, 12:17:58 UTC, 14,023.05 kHz.** S53O was held against S53M
  with five versus 61 receiver bases. Three nearby S53M run contacts within
  90 seconds support the decision. S53O also submitted a contest log.
- **Nov 28, 14:25:58 UTC, 21,033.4 kHz.** The only KM5M selection disappeared
  against KM5G. 9A7A logged KM5M earlier on 80 m. This establishes a reported
  contact elsewhere and leaves the 15 m identity unresolved.
- **Nov 28, 15:47:14 UTC, 1,820.0 kHz.** SO3O was delayed 12 seconds against
  S53O. Both calls submitted logs. Later at 22:35:20 on 1,839.0 kHz the
  trial delayed S51V by four seconds against S51W.
- The four unmatched DX Spider rows were AB3CX, R9LYY, RN3AM and LZ5RE.
  AB3CX submitted a log and appeared in both station logs. The match lost
  was at 00:29 UTC on the 28th on 7,011.3 kHz.

Three independent reviewers checked archive integrity, worked-contact changes,
and announced operations plus synthetic edge cases. They independently
confirmed the complete non-run and multiplier overlap and exact announced
outputs. A synthetic counterexample showed that one recent rival report can
keep fourteen older reports influential. Three independent PJ4T reports
100 Hz from PJ2T then require six. These were synthetic calls in a test,
not an incident attributed to either operator.

**Next experiment.** Require several recent independent bases for the rival,
and compare sustained activity of both stations before increasing the vote
threshold. Use the S53M/S53X incident as a regression case. Keep history and
submission lists out of live selection because new calls lack that evidence.

## Evidence and limits

Both arms used the Rust engine from f5ea227 with Contest CW on. Only the
experimental arm enabled the additional hold. The replay runs continuously
from 00:00 UTC on November 28 through the end of November 29, 2026. Warm-up
starts five minutes before the contest. Neither engine resets at midnight.
The wire input simulates one raw RBN feed in archive order. Both arms include
unparsed passthrough lines. The trial changes future repeat state, so a held
report need not mean a lost selection.

- [RBN archive](https://reversebeacon.net/raw_data/#202611) provided 7,959,909
  CW reports on Saturday and 7,820,878 on Sunday across the six contest bands.
  Independent input inspection found reports in every UTC second.
- [CQ WW receipt list](https://cqww.com/logs_received_cw.htm) supplied 8,083
  submitted calls including checklogs, as retrieved on December 22. A submission
  supports contest participation. It cannot verify a particular frequency or
  timestamp. The absence of a log does not disprove a call.
- [NG3K announcements](https://www.ng3k.com/Misc/cqcz2026.html) provided
  59 announced operations including expeditions and regular contest stations.
  Announcements are plans. They are distinct from proof of operation.
- To screen for sparse representation, the session CTY file assigned a prefix
  to 8,082 submitted calls. There were 149 calls in 95 entities with at most
  three entries. This proxy measures participation in this contest, not global
  DX rarity. Comparisons preserve portable suffixes and use exact calls.
- Two local ADIF exports provided second-level QSO times. For each non-run
  QSO per N1MM, look for the worked call in the preceding 180 seconds through
  the QSO second inclusive, within 200 Hz of logged frequency. Either N1MM
  multiplier flag qualifies. These are replay opportunities, not a reconstruction
  of either station's actual bandmap or an estimate of contacts lost.
- [DX Spider](https://azure.s53m.com/spots/2026/) contributed 56,779 records.
  From 54,484 six-band records, 24,842 contained the standalone word CW.
  Another 60 contained CW only inside a larger token. The comparison sorts
  by timestamp, then matches calls within ±180 seconds and ±200 Hz of selected
  output. DX Spider can share sources with RBN and has minute precision.
- Individual event changes use the nearest trial output within ±200 Hz and
  ±180 seconds of each baseline selection. Matches are many-to-one.
  Only exact call, time and rounded frequency matches to the additional hold
  trace receive direct rival and receiver counts. Blank fields can reflect a
  change in repeat state.

## Reproduce

Build the local extension with `python tools/build_native.py`. Put RBN files
`27.zip`, `28.zip`, `29.zip` from the November 2026 archive, DX Spider files
`332.dat`, `333.dat`, CQ WW receipt HTML `logs.html` and NG3K HTML `ops.html`
in `.work/cqww`. Use the 2026 snapshots because log receipts change over time.
Keep the ADIF and session files local.

```sh
d=.work/cqww
export POUNCER_ENGINE=rust
set -- "$d/27.zip" "$d/28.zip" "$d/29.zip" --hours 48 --start 2026-11-28T00:00:00
python tools/contest_replay.py "$@" --output "$d/base.csv" > "$d/base.json"
python tools/contest_replay.py "$@" --alias-trial --output "$d/trial.csv" > "$d/trial.json"
python tools/cqww_validate.py "$d" session.zip ~/Downloads/S53M_CQWWCW_2026.adi \
  ~/Downloads/wwcw2026_9a7a.adi > "$d/results.json"
python -m unittest tests.test_cqww_validation tests.test_native
```

The evaluator writes per-call changes to `review.csv`, changed baseline events
to `events.csv`, and individual DX Spider and non-run QSO differences to
`changed-matches.csv`. The replay records additional holds in `trial.holds.csv`.
