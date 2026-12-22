# CW continuity replay, 22 December 2026

**Decision after independent validation.** Contest CW now uses the revised
continuity rule on both Rust and Python. Only live evidence counts. The
existing `[cluster] contest_cw = false` setting also disables the extra hold.
Other SH6 features are unchanged.

The independent ARRL DX CW, WAE CW and LZ DX windows covered 9,383,494 RBN
reports and 3,844 S53M QSOs after removing WAE QTC rows. All three policies
matched the same 1,114 non-run QSOs, 308 non-run multipliers, 2,093 run QSOs
and 12,709 CW DX Spider reports. The SH6 variant added six outputs versus
live continuity. Two examples were S54A and LY5A while the competing S53A
and LY5R logged contacts at the same times and frequencies. This supports
leaving historical calls out of admission. It does not establish the identity
of every signal.

## Earlier experiments

In the following tables “Desktop” means the pre-continuity baseline and
“Revised” is the policy now used by the desktop.

## CQWW CW, 15,780,787 reports

| Measure | Desktop | First trial | Revised | Revised with SH6 |
|---|---:|---:|---:|---:|
| Outputs | 677,108 | 675,764 | 676,875 | 676,890 |
| Additional hold decisions | 0 | 4,031 | 919 | 889 |
| Calls absent all weekend relative to desktop | 0 | 118 | 37 | 36 |
| Absent calls previously worked in CW by S53M | 0 | 7 | 3 | 2 |
| Submitted call/band pairs lost | 0 | 2 | 0 | 0 |
| DX Spider matches | 22,681 | 22,677 | 22,681 | 22,681 |
| S53M spotted before run QSOs, out of 6,980 | 6,306 | 6,299 | 6,306 | 6,306 |
| Non-run matches across S53M and 9A7A | 2,809 | 2,809 | 2,809 | 2,809 |
| Non-run multiplier matches across both logs | 755 | 755 | 755 | 755 |

The two revised trials each preserved all 37,451 selected reports of
announced operations and 47,015 reports of stations in sparsely represented
entities, by call, time and output frequency. All 980 TK0C selections
remained. See [the CQWW validation](CQWW-VALIDATION.md) for definitions.

On November 29 the first trial favored S53X over S53M. It delayed the
17:57:37 UTC 7,013.1 kHz selection until 17:57:49 on 7,013.3 kHz. N1MM
logged a run contact at 17:57:39 on 7,013.09 kHz. The later spot was 210 Hz
from that frequency, outside the 200 Hz comparison window. The seven lost
run matches reflect timing and frequency together. Both revised arms restored
the original output and all seven matches. They did not resolve every
competing S53X report.

The SH6 arm retained R4WT, previously worked 42 times by S53M. SM0N and
SN1A still disappeared against SM0D and SN1T. Their five and one pre-2026
contacts respectively show why absence from this year's submission list
cannot prove a bad decode. Three individual selections for submitted calls
had no nearby trial match, N3AM, RK6HG and UC5D. All three remained on
their respective bands. The S51V delay against S51W fell from four to two
seconds. S53O reappeared 60 seconds later near a logged S53M run. These
are cases to review before considering deployment.

## 9A DX, 3,011,537 reports

| Measure | Desktop | First trial | Revised | Revised with SH6 |
|---|---:|---:|---:|---:|
| Outputs | 116,048 | 115,872 | 116,011 | 116,012 |
| Flagged one-edit matches out of 1,614 | 258 | 132 | 226 | 227 |
| Where GoCluster favored the rival, out of 1,433 | 224 | 110 | 196 | 197 |
| Calls absent relative to desktop | 0 | 28 | 5 | 5 |
| RZ9LR selections | 100 | 74 | 98 | 98 |
| DX Spider matches | 3,571 | 3,571 | 3,571 | 3,571 |

All versions retained S53R at 11:34:01 on December 20 and kept TK0C out.
N1MM puts the last preceding run QSO at 11:32:03 on 14,012.00 kHz and
the next at 11:37:11 on 14,011.49 kHz, consistent with the operator's account
of a temporary handover. All versions matched exactly the same 1,071 run
contacts, 476 non-run contacts and 182 non-run multiplier contacts under
the second-level check. No S53M output changed in this comparison.

RZ9LR is a warning that repeated errors can also look continuous. S53M
worked RZ9L 49 times before 2026, with no matching RZ9LR in that CW history.
The earlier [9A review](9A-REPLAY.md) supplies the flagged cases. These are
proxies, not confirmed errors. Both weekends informed development and should
be treated as regression data. A further independent contest is needed to
assess generalization.

## Policy

The engine first applies the same checks as ordinary Contest CW. The extra
hold applies only to a one-edit rival. It never substitutes a call or
bypasses the original confirmation requirement.

- Count the freshest report per receiver base in each coherent rival frequency
  group. A group must include at least ten bases, at least three heard within
  60 seconds. Mirrored copies cannot multiply votes.
- Weight rival reports aged under 60 seconds at full strength, 60–119 seconds
  at half and older retained evidence at one quarter. Use the older age implied
  by arrival and the minute-level wire time. A challenger needs more than
  one third of the strongest qualifying group's weighted support.
- Protect an apparent runner if the call was heard on the same band in two
  earlier UTC minutes, 90–420 seconds ago, within 250 Hz of the candidate.
  An intervening move beyond 500 Hz breaks continuity. This uses retained
  observations, so a recurring decode error can also look continuous.
- The retired SH6 arm accepted one such earlier minute for a call seen in the
  archived 2020–25 SH6 CW or mixed logs. The 256 shards supplied 50,665
  distinct calls. History alone cannot qualify a station. No 2026 records,
  received-log list or operator QSOs were used for selection.

## N1MM checks

The supplied Downloads file was a SQLite write-ahead log without the base file.
A private reconstruction used page images from the prior generation and
overlaid the current generation through its last commit. SQLite integrity
checking passed. Structural consistency cannot establish the history of
every row, so the two contest extracts were separately verified.

The snapshot held 358,287 rows from 2017 through 2026. Only positive contest
numbers, S53M, CW and the exact contest windows were eligible. All 8,368
CQWW contacts matched the ADIF export on call, UTC second, frequency, run flag
and combined multiplier status. All 1,795 in-window 9A CW contacts matched
Cabrillo at minute and rounded kHz resolution. For 9A, the exact timestamps,
frequencies and flags come from N1MM. Its 1,204 run flags are distinct from
the earlier SH6 classification of 1,234 runs. The N1MM non-run group includes
in-band contacts.

For a run contact the target was S53M, otherwise the worked call. A match
required a selection in the preceding 180 seconds through the QSO second
inclusive, within 200 Hz. The historical comparison used 23,219 distinct
calls worked by S53M in CW before 2026. A prior contact supports identity
only. It cannot confirm operation at a specific contest time or frequency.

## Reproduction

For the active rule, run `tools/contest_replay.py` with the archive paths,
time window and output path. Contest CW is the default. The adjacent
`.holds.csv` lists extra holds. The `--standard` flag disables Contest CW.

The following historical comparison commands require commit `21d1688`
and a native extension built at that revision.

Use the inputs and commands in [9A](9A-REPLAY.md) and [CQWW](CQWW-VALIDATION.md).
Keep separate output folders. For both contests replace the original
`--alias-trial` switch with `--continuity-trial` and then repeat with
`--continuity-trial --history session.zip`. Preserve the 48-hour option and
November start for CQWW. Use the current desktop replay as the base for every
comparison. Rerun the same quality evaluators on each output. For the
additional log checks use a closed, consistent SQLite snapshot.

```sh
python tools/n1mm_validation.py snapshot.sqlite 9ADX "$cabrillo" "$base9" "$trial9"
python tools/n1mm_validation.py snapshot.sqlite CQWWCW "$adif" "$basecq" "$trialcq"
```

Additional trial paths may follow the first. The tool opens the snapshot
read-only and refuses to score an extract that differs from its export.
No private database, ADIF or Cabrillo files are part of the repository.
