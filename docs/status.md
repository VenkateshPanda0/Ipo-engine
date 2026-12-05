# Status

Latest first. Every number below was printed by `ipo parse`, `ipo analyze` or `ipo eval` on the nine
filings in `data/sources.toml`; nothing is estimated.

## 2026-12-05 (`ipo parse` survives a damaged cache; outputs written whole)

Computed today on the 40 filings with the 39th one's cached parse cut in half: before, 38 read from cache then a
traceback, the 40th never reached, no `parse_report.md`, exit status 1 (and the same on every later run until the file
is deleted or `--force` is used); after, 39 read from cache and 1 parsed again (12 pages, 4.7 s; 7.5 s in all),
`parse_report.md` with 40 rows, exit status 0, no side files left. Parsed, tagged-text and analysis files are now
written to a `.part` file and renamed. `ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version
33; ruleset 2.0.0. Tests collected 1241 to 1243 (2 new, both failing without the change); gate green.

## 2026-12-04 (faster recovery after a killed worker; reproducibility checked further)

Computed today on the 40 filings with the worker analysing the fifth one killed, `--workers 4`, three alternating
before/after runs: before 22.4, 23.0, 22.3 s (median 22.4), after 7.2, 7.3, 7.0 s (median 7.2), 3.1 times faster
(a clean run takes about 4.8 s); the same 39 of 40 reports and the same table in both. Reproducibility (D-070's open
item): `ipo brief` and `ipo report` on the 40 analyses, 81 HTML files, byte-identical under hash seeds 0 to 5 (0 of 5
comparisons differ); `ipo parse` of two filings, one through the parallel path, identical under seeds 0, 1 and 2
(parse time excluded). `ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version 33; ruleset
2.0.0. Tests collected 1240 to 1241 (1 new, failing without the change); gate green.

## 2026-12-03 (a killed worker no longer ends `ipo analyze`)

Computed today on the 40 filings with the worker analysing the fifth filing killed (`os._exit(137)`), `--workers 4`:
before, 0 of 40 analysed, no `summary.md`, a `BrokenProcessPool` traceback; after, 39 of 40, `summary.md` written, one
`FAIL` line, no traceback, exit status 1, the 39 reports byte-identical to a clean run and in the same order. The
recovery takes 45.6 s against about 5 s for a clean run (the filings left are retried one process at a time).
`ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version 33; ruleset 2.0.0. Tests collected
1239 to 1240 (1 new, failing without the change); gate green.

## 2026-12-02 (one bad filing no longer stops `ipo analyze`)

Computed today on the 40 filings with the fifth filing's parsed file truncated: before, 4 of 40 analysed, no
`summary.md`, a traceback, exit status 1; after, in both `--workers 1` and `--workers 4`, 39 of 40 analysed,
`summary.md` written, one `FAIL` line, exit status 1, and the 39 reports byte-identical to a clean run.
`ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version 33; ruleset 2.0.0. Tests collected
1237 to 1239 (2 new, both failing without the change); gate green. A worker process killed by the system still
ends the whole run (`BrokenProcessPool`): not handled yet.

## 2026-12-01 (analyze in parallel)

Computed today on one 4-CPU development machine, `ipo analyze` over the 40 parsed filings, hash seed fixed, three
alternating before/after pairs: before 17.7, 17.1, 17.4 s (median 17.43), after 4.9, 4.7, 4.8 s (median 4.78), 3.6
times faster (`--workers`, default 4; `--workers 1` is the serial path). All 41 output files and the printed table
byte-identical to the serial run in all six runs. Largest single process 134 MB at peak (181 MB serial).
`ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version 33; ruleset 2.0.0. Tests collected
1235 to 1237 (2 new, both failing without the change); gate green. The speed-up needs spare CPUs: on one CPU it
runs the filings one after the other as before.

## 2026-11-30 (one open of the PDF per analysis)

Computed today on one development machine (faster than yesterday: the same code that took a median of 24.7 s then
takes 18.2 s now, so only the pairs below are comparable), `ipo analyze` over the 40 parsed filings, hash seed
fixed, four alternating before/after pairs: before 18.3, 18.2, 18.2, 18.3 s (median 18.24), after 17.8, 17.9, 17.8,
17.8 s (median 17.80), 2.4% less, every pair faster. All 41 output files byte-identical in all eight runs. `ipo eval`
unchanged at 521/525 values and 449/521 citations; analysis version 33; ruleset 2.0.0. Tests collected 1234 to
1235; gate green. Measured with a timer around the reader on a warm run: 40 opens 0.27 s, 1,811 page loads 6.77 s
(3.7 ms each) of a 17.6 s run, 38%.

## 2026-11-29 (analyze, second pass)

Computed today on one development machine (slower than yesterday: the same code that took a median of 19.2 s
yesterday took 26.9 s today, so only the pairs below are comparable), `ipo analyze` over the 40 parsed filings,
hash seed fixed, four alternating before/after pairs: before 26.7, 26.2, 27.2, 29.1 s (median 26.9), after 24.1,
23.4, 25.2, 25.8 s (median 24.7), 8% less, every pair faster. All 41 output files byte-identical in all eight runs.
`ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version 33; ruleset 2.0.0. Tests collected
1230 to 1234 (4 new, 3 of them failing without the change); gate green. Two remembered computations: a page's
squashed text in the citation re-read, and `parse_period`. Still the largest in yesterday's profile: pypdfium2 page
loading for the citation re-read (3.9 s), `_header_by_cell` (its own dictionary of 399 entries per call).

## 2026-11-28 (faster analyze, reproducible output)

Computed today on one development machine, `ipo analyze` over the 40 parsed filings, three runs each: before
21.7, 22.0 and 23.0 s (median 22.0), after 18.8, 19.2 and 19.5 s (median 19.2), 13% less; the monitoring-agency
scan alone 3.46 to 3.60 s before, 0.38 s after. All 41 output files byte-identical to before the speed change.
Found on the way: the order of two issue facts depended on the Python hash seed (Runwal, 14 of 25 seeds one
order, 11 the other; one of 41 files differed between two ordinary runs). Fixed; all 41 files are now identical
under seeds 7, 11 and 123. `ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version 33;
ruleset 2.0.0. Tests collected 1220 to 1230 (10 new, 2 of them failing without the change); gate green.
Still slow, from the profile (cumulative, 40 filings, under the profiler so about 1.4 times the real time):
citation re-reads `check_cited_number` 7.8 s, `_header_by_cell` 4.0 s, page loading in pypdfium2 3.9 s.

## 2026-11-27 (one pure ASGI layer)

Computed today, in process on one development machine, median of three runs of seven (400 requests each):
health 1.55 to 1.31 ms, `/me` 2.95 to 2.52 ms, case list 3.87 to 3.59 ms per request (the earlier merge of three
layers into one took them from 2.1, 3.9 and 5.1). 700 application tests pass unchanged; 3 new ones added.
`ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version 33; ruleset 2.0.0.

## 2026-11-26 (request body limit)

Computed today, same 30 MB JSON request on one development machine: before, HTTP 422 after 446 ms and 127 MB of
extra memory (the body was read and parsed first); after, HTTP 413 in 28 ms. 8 new tests, 6 failing without the
change. `ipo eval` unchanged at 521/525 values and 449/521 citations; analysis version 33; ruleset 2.0.0.

## 2026-11-26 (no-store on API responses)

Computed today: readable API routes sending no `Cache-Control`: 33 of 33 before, 0 of 33 after (the walk
also covers an error response and an unknown path). Nothing under the extraction code changed: `ipo eval`
521/525 values and 449/521 citations, analysis version 33, ruleset 2.0.0.

## 2026-11-26 (dialog keyboard behaviour)

Computed today: frontend unit tests 49 of 49 (42 before); the 7 new dialog tests failed 3 of 7 before the fix
and pass 7 of 7 after. Browser: accessibility audit 3 of 3, accounts flow 1 of 1, and the 4 existing local-mode
workflow tests all pass against the rebuilt web app. Nothing under `src/` changed: `ipo eval` 521/525 values and
449/521 citations, analysis version 33, ruleset 2.0.0.

## 2026-11-26 (accessibility audit)

Computed today with axe-core (WCAG 2 A and AA) in a real browser against an accounts-mode server: before the
fix 6 of 14 signed-in pages had a colour-contrast violation in the light theme (16 elements) and 9 of 14 in the
dark theme; after, **0 violations on 14 pages x 2 themes plus the 3 public pages**. Behaviour freeze unchanged:
`ipo eval` 521/525 values and 449/521 citations; analysis version 33; ruleset 2.0.0 (nothing in `src/` changed).
Frontend unit tests 42 of 42. Automated checks find mechanical failures only; no person has yet reviewed the
pages with a keyboard or a screen reader.

## 2026-11-25 (D-068, D-069: accounts mode and operations)

Nothing in this work touches extraction or rules, and the numbers show it: `ipo eval` 521/525 values and
449/521 citations (unchanged); `tools/lit_score.py` sets 1, 2, 3: 20/20, 20/20, 12/12; `tools/rp_score.py` plain
numbers 7 right / 0 wrong / 0 silent misses; analysis version 33; ruleset 2.0.0. Tests collected: **1190**
(951 before the accounts work); the whole suite also ran against PostgreSQL 16 (**1183 passed, 7 skipped**:
Tesseract not installed here). Browser: the existing workflow tests (4) pass against local mode and the accounts
spec (1) passes against an accounts-mode API.

`tools/loadtest.py --selfhost` (three organisations, 4 threads each, mixed reads, creates, comments and exports;
one 4-core development machine, SQLite, one server process, so not a capacity figure): 12 threads gave about 70
requests/second with p50 100 to 200 ms and p95 up to 300 ms; 3 threads gave about 98 requests/second with p50 25
to 33 ms; **0 requests with an unexpected status and 0 cross-organisation leaks** in every run. A request's handler
takes about 3 ms in process; the rest is the framework and the client sharing the machine.

## 2026-11-25 (D-067)

Computed today: `tools/lit_score.py` set 1 20 of 20, set 2 20 of 20, set 3 12 of 12, 0 wrong, 0 missed
(all development data; the D-066 code scored 6 right / 6 missed on set 3 before the patterns were
extended). Over the 40 parsed filings the check shows 31 litigation and 25 creditor thresholds (26 and
24 before today); the before/after comparison across all 40 showed exactly the six intended changes.
`ipo eval` unchanged: 521/525 values, 449/521 citations; related-party plain-number set 7 right / 0
wrong / 0 silent misses; analysis version 33; 951 tests collected.

## 2026-11-24 (D-066)

Computed today: `tools/lit_score.py` first set 20 of 20, second set 20 of 20, 0 wrong, 0 missed (both
development data; the earlier code scored 8 right / 9 missed on the second set before the patterns
were extended). Over the 40 parsed filings: 26 litigation and 24 creditor thresholds shown; statuses 22
ok, 6 partial, 6 not found, 6 no litigation section in the map. Correction: the 2026-11-23 entry said
all shown thresholds matched their pages; Laxmi India Finance showed 49.14 million where the filing
concludes 12.41 million (fixed). `ipo eval` unchanged: 521/525 values, 449/521 citations; related-party
plain-number set 7 right / 0 wrong / 0 silent misses; analysis version 32; 914 tests collected.

## 2026-11-23 (D-065)

Computed today: `tools/lit_score.py` 20 of 20 thresholds right, 0 wrong, 0 missed on the ten labelled
filings (development data). On the 28 other parsed filings the check shows 22 thresholds (8 litigation,
14 creditor); all 22 hand-checked against their pages after one fix (two were wrong before it). 10 of
28 print no figure the patterns read, 6 have no section map entry. `ipo eval` unchanged: 521/525 values,
449/521 citations; related-party plain-number set 7 right / 0 wrong / 0 silent misses; analysis
version 31; 911 tests collected.

## 2026-11-19 (clean rebuild, no code change)

Computed today from a fresh container (`ipo ingest`, `parse`, `analyze` over all filings):
`tools/rp_score.py`: plain-number set 7 right / 0 wrong / 0 silent misses (Nityas Gems 3 of 3; Tonbo
withheld); pilot 2 right / 0 wrong / 0 silent misses / 1 withheld; blind set 1 0 wrong / 0 silent
misses. Same as 2026-11-17. Note: `ipo ingest` appended manifest rows for filings already listed; fixed 2026-11-22 (see CHANGELOG).

## 2026-11-17 (D-064)

Computed today: summary pages whose figures the table reader did not fully capture: 6 of 111 over the
38 parsed filings. `tools/rp_score.py`: plain-number set 7 rows right / 0 wrong / 0 silent misses
(Nityas Gems 3 of 3, Runwal 4 of 4); pilot 2 right / 0 wrong / 0 silent misses; blind set 1 0 wrong /
0 silent misses. `ipo eval` unchanged: 521/525, 4 withheld.

## 2026-11-15 (D-062)

Computed today: `tools/rp_score.py`: pilot 2 right / 0 wrong / 0 silent misses; blind set 1 0 wrong /
0 silent misses; plain-number set 4 right / 0 wrong / 0 silent misses / 3 withheld (Nityas Gems, whose
rows the table reader dropped on pp.113 and 115; the new page-coverage guard names this). `ipo eval`
unchanged at 521/525, 4 withheld.

## 2026-11-14 (D-061)

Computed today: related-party check, `tools/rp_score.py` on all three label sets: pilot 2 rows right /
0 wrong / 0 silent misses / 1 withheld; blind set 1 0 wrong / 0 silent misses; plain-number set 4 rows
right / 0 wrong / 0 silent misses / 3 withheld (Nityas Gems). `ipo eval` unchanged: 521/525 correct,
4 withheld, analysis version 30.

## 2026-11-13 (release 0.3.0, D-059)

Computed today: gate green (ruff, strict mypy, pytest); `ipo eval` 521/525 correct, 0 wrong, 4
withheld, 1/122 disputed absent value (analysis version 29, unchanged from 28); related-party check
`tools/rp_score.py`: development labels 2 rows found, 0 wrong, 0 silent misses, 1 withheld; blind set
0 wrong, 0 silent misses; frontend typecheck, 20 unit tests and production build pass.

## 2026-11-07 (after merging into one project, D-051)

Computed today: `pytest` 849 passed, 7 skipped (Tesseract binary absent); `ipo eval` unchanged at
521/525 correct, 0 wrong, 4 withheld, 1/122 disputed absent value; frontend typecheck, 15 unit
tests and production build pass; section map 29/29 labelled start pages (`labels/sections/`).

## 2026-11-03

### Benchmark (`ipo eval`, 647 labelled fields over thirty-eight filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out sets 1 to 11, **first runs** | 31 | | 76%, 76%, 97%, 54%, 87%, 87%, 100%, 100%, 89%, 95%, 57% | | | | |
| held-out set 12, **first run** (a full lender draft; extractor unchanged) | 1 | 20 (17/3) | 17/17 (100%) | 17/17 | 0 | 0 | 0/3 |
| development, 34 filings | 34 | 567 (462/105) | 458/462 (99%) | 390/458 | 4 | 0 | 1/105 |
| held out: sets 8 and 12 (not used for any fix) | 4 | 80 (63/17) | 63/63 (100%) | 59/63 | 0 | 0 | 0/17 |
| all thirty-eight filings | 38 | 647 (525/122) | 521/525 (99%) | 449/521 | 4 | 0 | 1/122 |

Set 12 needed no code change and stays held out, as set 8 does. It is one lender with three
clean fiscal-year columns: it does not test the structures that cost accuracy in earlier sets.
Remaining abstentions: Spinaroo general corporate purposes, Tata Capital profit after tax FY2024,
Zetwerk profit after tax FY2026 and FY2025.

## 2026-11-02

### Benchmark (`ipo eval`, 627 labelled fields over thirty-seven filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out sets 1 to 10, **first runs** | 30 | | 76%, 76%, 97%, 54%, 87%, 87%, 100%, 100%, 89%, 95% | | | | |
| held-out set 11, **first run** (a lender's abridged prospectus) | 1 | 9 (7/2) | 4/7 (57%) | 4/4 | 3 | 0 | 0/2 |
| set 11 after its fix (no longer held out) | 1 | 9 (7/2) | 7/7 (100%) | | 0 | 0 | 0/2 |
| development, 34 filings | 34 | 567 (462/105) | 458/462 (99%) | 390/458 | 4 | 0 | 1/105 |
| held out: set 8 (not used for any fix) | 3 | 60 (46/14) | 46/46 (100%) | 42/46 | 0 | 0 | 0/14 |
| all thirty-seven filings | 37 | 627 (508/119) | 504/508 (99%) | 432/504 | 4 | 0 | 1/119 |

Set 11 is one 12-page document, so its 57% is noisy: the rupee sign was a backtick and all three
issue amounts were withheld (`docs/history/heldout-run-11.md`). Remaining abstentions: Spinaroo general
corporate purposes (unitless table), Tata Capital profit after tax FY2024, Zetwerk profit after tax
FY2026 and FY2025.

## 2026-11-01

### Benchmark (`ipo eval`, 618 labelled fields over thirty-six filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out sets 1 to 9, **first runs** | 27 | | 76%, 76%, 97%, 54%, 87%, 87%, 100%, 100%, 89% | | | | |
| held-out set 10, **first run** (three unseen sectors) | 3 | 52 (41/11) | 39/41 (95%) | 31/39 | 2 | 0 | 1/11 (disputed label) |
| set 10 after its fix (no longer held out) | 3 | 52 (41/11) | 41/41 (100%) | | 0 | 0 | 1/11 |
| development, 33 filings | 33 | 558 (455/103) | 451/455 (99%) | 385/451 | 4 | 0 | 1/103 |
| held out: set 8 (not used for any fix) | 3 | 60 (46/14) | 46/46 (100%) | 42/46 | 0 | 0 | 0/14 |
| all thirty-six filings | 36 | 618 (501/117) | 497/501 (99%) | 427/497 | 4 | 0 | 1/117 |

The one counted invention is Bombay Coated's fresh issue, a judgement call on a cover table that
prints the whole issue's amount in the fresh-issue row while page 3 prints [●] (`docs/history/heldout-run-10.md`).
Remaining abstentions: Spinaroo general corporate purposes (unitless table), Tata Capital profit
after tax FY2024 and Zetwerk profit after tax FY2026 and FY2025 (definitional conflicts).

## 2026-10-31

### Benchmark (`ipo eval`, 566 labelled fields over thirty-three filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out sets 1 to 8, **first runs** | 24 | | 76%, 76%, 97%, 54%, 87%, 87%, 100%, 100% | | | | |
| held-out set 9, **first run** (two lenders, two SME drafts) | 3 | 54 (47/7) | 42/47 (89%) | 31/42 | 4 | 1 | 0/7 |
| set 9 after its fixes (no longer held out) | 3 | 54 (47/7) | 46/47 (98%) | | 1 | 0 | 0/7 |
| development, 30 filings | 30 | 506 (414/92) | 410/414 (99%) | 352/410 | 4 | 0 | 0/92 |
| held out: set 8 (not used for any fix) | 3 | 60 (46/14) | 46/46 (100%) | 42/46 | 0 | 0 | 0/14 |
| all thirty-three filings | 33 | 566 (460/106) | 456/460 (99%) | 394/456 | 4 | 0 | 0/106 |

Set 9 was the first lender and SME set since set 3 and read worse again (89%, one wrong value from a
lost header cell). Remaining abstentions: Spinaroo general corporate purposes (unitless table),
Tata Capital profit after tax FY2024 and Zetwerk profit after tax FY2026 and FY2025 (definitional
conflicts). `docs/history/heldout-run-9.md`.

## 2026-10-30

### Benchmark (`ipo eval`, 512 labelled fields over thirty filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out sets 1 to 7, **first runs** | 21 | | 76%, 76%, 97%, 54%, 87%, 87%, 100% | | | | |
| held-out set 8, **first run** (extractor unchanged since set 7) | 3 | 60 (45/15) | 45/45 (100%) | 41/45 | 0 | 0 | 1/15 |
| set 8 with the label corrected (still held out: no extractor change) | 3 | 60 (46/14) | 46/46 (100%) | 42/46 | 0 | 0 | 0/14 |
| development, 27 filings | 27 | 452 (367/85) | 362/367 (99%) | 317/362 | 5 | 0 | 0/85 |
| all thirty filings | 30 | 512 (413/99) | 408/413 (99%) | 359/408 | 5 | 0 | 0/99 |

The single first-run "hallucination" was a labelling error (third in four runs): a draft says
"shall appoint" on one page and "has appointed [●]" on another. Set 8 caused no code change, so it
remains a held-out set. Drafts only; no lender or SME prospectus in SEBI's current listings
(`docs/history/heldout-run-8.md`).

## 2026-10-29

### Benchmark (`ipo eval`, 452 labelled fields over twenty-seven filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out sets 1 to 6, **first runs** | 18 | | 76%, 76%, 97%, 54%, 87%, 87% | | | | |
| held-out set 7, **first run** (after set-6 fixes) | 3 | 60 (49/11) | 49/49 (100%) | 41/49 | 0 | 0 | 2/11 |
| set 7 after its fix (no longer held out) | 3 | 60 (49/11) | 49/49 (100%) | 41/49 | 0 | 0 | 0/11 |
| all twenty-seven filings now (every one has driven a fix) | 27 | 452 (367/85) | 362/367 (99%) | 317/362 | 5 | 0 | 0/85 |

Set 7 had no lender and no SME-platform prospectus (none in SEBI's current listing), so it says
little about those. Its two inventions were one defect: an amount from a pre-IPO placement entry
read as the offer for sale in a run-on glossary (`docs/history/heldout-run-7.md`).

## 2026-10-28 (evening)

### Benchmark (`ipo eval`, 392 labelled fields over twenty-four filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out sets 1 to 5, **first runs** | 15 | see below | 76%, 76%, 97%, 54%, 87% | | | | |
| held-out set 6, **first run** (after set-5 fixes) | 3 | 58 (46/12) | 40/46 (87%) | 33/40 | 6 | 0 | 0/12 |
| set 6 after its fixes (no longer held out) | 3 | 58 (46/12) | 46/46 (100%) | 43/46 | 0 | 0 | 0/12 |
| all twenty-four filings now (every one has driven a fix) | 24 | 392 (318/74) | 313/318 (98%) | 276/313 | 5 | 0 | 0/74 |

Set 6 was the first run with the "re-read every absent label" check and found no labeller error.
All six first-run misses were one filing whose summary statements put row labels in the fourth
cell. Remaining abstentions are unchanged (Synoptics FY2022 total income; Tata Capital and
Zetwerk profit after tax, each a definitional conflict). See `docs/history/heldout-run-6.md`.

## 2026-10-28

### Benchmark (`ipo eval`, 334 labelled fields over twenty-one filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out set 1, **first run** | 3 | 51 (41/10) | 31/41 (76%) | 29/31 | 6 | 4 | 0/10 |
| held-out set 2, **first run** (after set-1 fixes) | 3 | 49 (42/7) | 32/42 (76%) | 30/32 | 8 | 2 | 0/7 |
| held-out set 3, **first run** (after set-2 fixes) | 3 | 50 (39/11) | 38/39 (97%) | 35/38 | 1 | 0 | 0/11 |
| held-out set 4, **first run** (after set-3 fixes) | 3 | 51 (39/12) | 21/39 (54%) | 16/21 | 15 | 3 | 3/12 |
| held-out set 5, **first run** (after set-4 fixes) | 3 | 51 (38/13) | 33/38 (87%) | 27/33 | 4 | 1 | 2/13 |
| set 5 after its fixes and two label corrections (no longer held out) | 3 | 51 (40/11) | 38/40 (95%) | 30/38 | 2 | 0 | 0/11 |
| all twenty-one filings now (every one has driven a fix) | 21 | 334 (272/62) | 267/272 (98%) | 233/267 | 5 | 0 | 0/62 |

First runs: 76%, 76%, 97%, 54%, 87%. Two of the "hallucinations" in set 5 and one in set 4 were
the labeller's own errors (disclosed in `docs/history/heldout-run-4.md`, `-5.md`); labels still have no
second reader. Five abstentions remain: Synoptics FY2022 total income (duplicate header typo),
Tata Capital profit after tax FY2025 and FY2024 and Zetwerk profit after tax FY2026 and FY2025
(each a definitional conflict: owners' share vs total, or continuing vs total operations).

## 2026-10-27

### Benchmark (`ipo eval`, 283 labelled fields over eighteen filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out set 1, **first run** | 3 | 51 (41/10) | 31/41 (76%) | 29/31 | 6 | 4 | 0/10 |
| held-out set 2, **first run** (after set-1 fixes) | 3 | 49 (42/7) | 32/42 (76%) | 30/32 | 8 | 2 | 0/7 |
| held-out set 3, **first run** (after set-2 fixes) | 3 | 50 (39/11) | 38/39 (97%) | 35/38 | 1 | 0 | 0/11 |
| held-out set 4, **first run** (after set-3 fixes) | 3 | 51 (39/12) | 21/39 (54%) | 16/21 | 15 | 3 | 3/12 |
| set 4 after its fixes (no longer held out) | 3 | 51 (40/11) | 38/40 (95%) | 33/38 | 2 | 0 | 0/11 |
| all eighteen filings now (every one has driven a fix) | 18 | 283 (232/51) | 229/232 (99%) | 203/229 | 3 | 0 | 0/51 |

Set 4 is the worst first run so far: three 1,000-page filings with subsidiary statements that also
foot, wrapped and kerned labels, and a cover table with a placeholder column. Three flagged
hallucinations of which one was a labeller error (disclosed and corrected in
`docs/history/heldout-run-4.md`). Honest reading of the first-run column: 76%, 76%, 97%, 54%; the extractor
does not yet generalise reliably to long, complex filings, and each batch has still exposed new
failure modes. Three abstentions remain (Synoptics FY2022 total income, Tata Capital PAT FY2025
and FY2024, where the filing's KPI tables print owners' profit and the statement total includes
minority interests: a definitional conflict the tool declines to guess).
Labels were written by the maintainer, an AI, with no second reader (`labels/README.md`).

## 2026-10-24 (evening)

### Benchmark (`ipo eval`, 232 labelled fields over fifteen filings)
| set | docs | fields (present/absent) | value accuracy | citation accuracy | abstained | wrong | hallucinated |
|---|---|---|---|---|---|---|---|
| held-out set 1, **first run** | 3 | 51 (41/10) | 31/41 (76%) | 29/31 | 6 | 4 | 0/10 |
| held-out set 2, **first run** (after set-1 fixes) | 3 | 49 (42/7) | 32/42 (76%) | 30/32 | 8 | 2 | 0/7 |
| held-out set 3, **first run** (after set-2 fixes) | 3 | 50 (39/11) | 38/39 (97%) | 35/38 | 1 | 0 | 0/11 |
| all fifteen filings now (every one has driven a fix) | 15 | 232 (192/40) | 191/192 (99%) | 179/191 | 1 | 0 | 0/40 |

Read the first three rows, not the last. A filing stops being held out the moment a defect it
exposed is fixed. Sets 1 and 2 both scored 76%; set 3 scored 97% after the fixes from sets 1 and 2,
which says the earlier failure modes are gone, on a small and non-random sample. `docs/history/heldout-run-*.md` list every miss and its cause.
Labels were written by the maintainer, an AI, with no second reader (`labels/README.md`).

### Rules
Twelve rules. Regulatory ones now start on 10 Nov 2018 (ICDR 2018) unless a later amendment date
applies, so a 2005 draft is not judged by 2018 law. The cash-flow rule is not applied to lenders or
real-estate developers (sector detected from the front of the document). Flags currently raised
across twelve filings: Paytm trade receivables vs revenue (FY2020 to FY2021, checked against source
rows) and the Tanla 2005 draft's operating cash flow below profit in two of three years.

### Parser, twelve documents (parser v14)
| doc | pages | sec | OCR pages | err pages | % OCR | blocks | raw tbl | logical tbl | multi-pg | transposed? | % tbl w/ unit | printed pg # |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| varyaa_prospectus_2024 | 295 | 20.72 | 0 | 0 | 0.0 | 3111 | 196 | 178 | 18 | 15 | 34.3 | 10 |
| synoptics_dp_2023 | 304 | 19.9 | 1 | 0 | 0.3 | 2584 | 286 | 226 | 45 | 4 | 44.7 | 4 |
| runwal_rhp_2026 | 611 | 49.37 | 0 | 0 | 0.0 | 6407 | 589 | 537 | 46 | 71 | 41.2 | 592 |
| moneyview_prospectus_2026 | 537 | 72.28 | 0 | 0 | 0.0 | 5132 | 320 | 306 | 14 | 0 | 45.4 | 530 |
| paytm_drhp_2021 | 497 | 50.1 | 1 | 0 | 0.2 | 5324 | 349 | 324 | 24 | 10 | 47.5 | 378 |
| sebi_draft_2010_probe | 214 | 9.33 | 0 | 0 | 0.0 | 2398 | 128 | 117 | 9 | 6 | 37.6 | 214 |
| indiqube_rhp_2025 | 607 | 59.58 | 4 | 0 | 0.7 | 5795 | 446 | 419 | 20 | 24 | 37.7 | 354 |
| vishal_mega_mart_udrhp_2024 | 366 | 34.85 | 0 | 0 | 0.0 | 3904 | 308 | 288 | 19 | 23 | 50.0 | 361 |
| laxmi_india_finance_rhp_2025 | 527 | 47.32 | 0 | 0 | 0.0 | 4643 | 537 | 503 | 32 | 20 | 57.5 | 515 |
| leap_india_rhp_2026 | 474 | 56.42 | 0 | 0 | 0.0 | 4760 | 433 | 387 | 44 | 36 | 37.2 | 461 |
| shiprocket_udrhp_2025 | 543 | 76.67 | 0 | 0 | 0.0 | 5639 | 428 | 372 | 44 | 17 | 50.8 | 535 |
| indong_tea_prospectus_2022 | 259 | 20.62 | 0 | 0 | 0.0 | 2367 | 245 | 221 | 19 | 34 | 17.6 | 0 |

### Extraction and checks (`ipo analyze`, analysis v15)
| doc | values | citation-verified | footing passed | multi-source groups | unanimous | no period | no unit | issue facts verified | rules decisive | flags |
|---|---|---|---|---|---|---|---|---|---|---|
| varyaa_prospectus_2024 | 180 | 180/180 (100%) | 6/6 (100%) | 26 | 24/26 (92%) | 25 | 8 | 4/4 (100%) | 3/4 | 0 |
| synoptics_dp_2023 | 259 | 259/259 (100%) | 7/7 (100%) | 45 | 37/45 (82%) | 40 | 0 | 6/6 (100%) | 4/4 | 0 |
| runwal_rhp_2026 | 436 | 436/436 (100%) | 18/22 (82%) | 45 | 38/45 (84%) | 27 | 46 | 4/4 (100%) | 2/5 | 0 |
| moneyview_prospectus_2026 | 345 | 345/345 (100%) | 30/30 (100%) | 67 | 64/67 (96%) | 112 | 19 | 6/6 (100%) | 3/5 | 0 |
| paytm_drhp_2021 | 237 | 237/237 (100%) | 3/3 (100%) | 22 | 10/22 (45%) | 87 | 33 | 3/3 (100%) | 2/4 | 1 |
| sebi_draft_2010_probe | 148 | 148/148 (100%) | 0/0 | 23 | 12/23 (52%) | 55 | 6 | 1/1 (100%) | 1/2 | 1 |
| indiqube_rhp_2025 | 335 | 335/335 (100%) | 21/21 (100%) | 45 | 39/45 (87%) | 138 | 60 | 5/5 (100%) | 3/6 | 0 |
| vishal_mega_mart_udrhp_2024 | 379 | 379/379 (100%) | 22/22 (100%) | 33 | 33/33 (100%) | 171 | 102 | 4/4 (100%) | 2/6 | 0 |
| laxmi_india_finance_rhp_2025 | 592 | 592/592 (100%) | 12/12 (100%) | 33 | 24/33 (73%) | 445 | 130 | 1/1 (100%) | 0/5 | 0 |
| leap_india_rhp_2026 | 296 | 296/296 (100%) | 24/24 (100%) | 43 | 43/43 (100%) | 129 | 24 | 5/5 (100%) | 3/6 | 0 |
| shiprocket_udrhp_2025 | 552 | 552/552 (100%) | 15/15 (100%) | 38 | 38/38 (100%) | 273 | 82 | 4/4 (100%) | 2/6 | 0 |
| indong_tea_prospectus_2022 | 160 | 160/160 (100%) | 9/9 (100%) | 36 | 36/36 (100%) | 35 | 21 | 4/4 (100%) | 4/4 | 0 |

### Known defects (all measured, none hidden)
- Synoptics prints "31-Mar-22" over two columns of one table (a typo in the filing), so its FY2022
  total income is withheld as ambiguous.
- Several readings of "net worth", "total borrowings" and group-subsidiary lines make those
  concepts unreliable; the report lists the figures withheld.
- Many tables have no detectable unit; such values are never converted.
- Amounts with misplaced digit-group commas are rejected rather than guessed (about 1 in 7,900).
- OCR is not implemented. Indiqube has 4 pages with almost no text layer (flagged `needs_ocr`);
  they are skipped, not guessed.
- The sector detector and the "withheld" logic were calibrated on nine filings only.
- Citations use the PDF page index; printed page numbers are found on few SME pages.

---

(older entries below)

## 2026-10-24 (morning)

### What changed since the M0 report
- Parser v8: statement columns anchored by x-position with whole-phrase headers, ruled header bands
  folded into the statement below, continuation tables inheriting headers (recorded in
  `header_inherited_from`), fused ruled cells rebuilt row by row, prose never turned into a table,
  per-row page numbers, parallel page parsing (4 workers; Runwal 259 s to 41 s).
- Extraction: period parsing, statement extractor with label-column detection (SME layouts put a
  serial first), issue sizes / objects / monitoring-agency facts, `verify/` (re-read every cited
  number from the PDF text layer; footing identities; cross-table consensus).
- Rules: TOML specs, engine with per-rule audit, validity windows so a filing is judged by the
  rule versions in force when it was filed; eleven rules, regulatory thresholds taken from SEBI's
  consolidated ICDR text "Amended upto March 21, 2026".

### Parser, six documents (2,458 pages)
| doc | pages | sec | OCR pages | err pages | blocks | raw tbl | logical tbl | multi-pg | % tbl w/ unit |
|---|---|---|---|---|---|---|---|---|---|
| varyaa_prospectus_2024 | 295 | 16.79 | 0 | 0 | 3111 | 196 | 154 | 33 | 33.8 |
| synoptics_dp_2023 | 304 | 15.8 | 1 | 0 | 2584 | 286 | 191 | 52 | 44.5 |
| runwal_rhp_2026 | 611 | 41.47 | 0 | 0 | 6407 | 589 | 489 | 69 | 35.0 |
| moneyview_prospectus_2026 | 537 | 56.19 | 0 | 0 | 5132 | 320 | 306 | 14 | 38.2 |
| paytm_drhp_2021 | 497 | 41.19 | 1 | 0 | 5324 | 349 | 322 | 26 | 33.9 |
| sebi_draft_2010_probe | 214 | 8.49 | 0 | 0 | 2398 | 128 | 116 | 10 | 37.9 |

### Extraction and checks (`ipo analyze`)
| doc | values | citation-verified | footing passed | multi-source groups | unanimous | no period | no unit | issue facts verified | rules decisive | flags |
|---|---|---|---|---|---|---|---|---|---|---|
| varyaa_prospectus_2024 | 179 | 179/179 (100%) | 8/8 (100%) | 41 | 39/41 (95%) | 14 | 22 | 3/3 (100%) | 2/4 | 0 |
| synoptics_dp_2023 | 258 | 258/258 (100%) | 8/8 (100%) | 59 | 53/59 (90%) | 36 | 8 | 4/4 (100%) | 2/4 | 0 |
| runwal_rhp_2026 | 415 | 415/415 (100%) | 8/10 (80%) | 51 | 33/51 (65%) | 27 | 52 | 1/1 (100%) | 1/6 | 0 |
| moneyview_prospectus_2026 | 312 | 312/312 (100%) | 20/20 (100%) | 64 | 56/64 (88%) | 109 | 19 | 5/5 (100%) | 3/6 | 0 |
| paytm_drhp_2021 | 234 | 234/234 (100%) | 3/3 (100%) | 37 | 27/37 (73%) | 85 | 38 | 3/3 (100%) | 2/4 | 1 |
| sebi_draft_2010_probe | 148 | 148/148 (100%) | 0/0 | 17 | 8/17 (47%) | 55 | 6 | 1/1 (100%) | 0/6 | 0 |

How to read it:
- **citation-verified**: the printed number is found in the PDF's own text layer on the cited page,
  and in the cited row. 100% is expected by construction for values the table builder located; the
  check exists to catch regressions and any future LLM-sourced value.
- **footing passed**: total income = revenue + other income, PAT = PBT − tax, assets = equity +
  liabilities, per table and period. 47 of 49 pass across the six documents; the two failures are
  Runwal subsidiary tables where the tax sign convention differs.
- **unanimous**: among figures found in at least two tables, how often every reading agrees. Low
  numbers (Runwal 65%, Tanla probe 47%) point at subsidiary/segment tables and definitional
  differences (for example several definitions of "net worth"), not necessarily wrong values.
- **rules decisive**: rules that could be evaluated (flagged or clear) out of those in force for
  the platform and filing date. Most rules still lack inputs, so *zero flags is mostly "not
  enough extracted", not "clean"*. The per-rule reasons are in each `*.financials.json` under
  `rule_audit`.
- The one flag (Paytm: trade receivables +13% vs revenue −15%, FY2020 to FY2021) was checked
  against the source rows on pages 79 and 271.

### Known defects (all measured, none hidden)
- Amounts with misplaced digit-group commas (one example: `10,254,4.96` for `1,02,544.96`) are
  rejected rather than guessed; about 1 in 7,900 comma-numbers.
- "Trade receivables" appears in several balance-sheet sections; where one table shows different
  numbers for the same concept and period, those values are dropped as ambiguous.
- Many tables have no detectable unit (`no unit` column); such values are never converted.
- Runwal has no issue size extracted (its cover is a multi-column table with `[●]`
  placeholders); the 2010 Tanla probe states no price, hence no amount.
- Printed page numbers are found on few SME pages (harmless: citations use the PDF page).
- No scanned document has been tested; OCR is not implemented.
- Twelve rules exist; only those whose inputs were extracted can run (see `rules decisive`).

### Next
Label tooling and an evaluation harness; an LLM layer behind a cost cap (no API key exists in this
environment, so it will be built against a fake provider); segmenter; HTML report; red-team set for
prompt injection; CI step running the offline checks.
