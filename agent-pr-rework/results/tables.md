# Generated tables: agent PR rework study

Frame: 200 repositories selected of 291 visited. Records: {'agent': 66767, 'baseline': 80901, 'bot': 9993, 'unknown': 39}.

## Outcome rates within 28 days (repository-resampled 95% intervals)

| Outcome | Agent | Strict baseline | Baseline |
|---|---|---|---|
| bad_merge | 13.7% [12.1, 15.2] (n=66767) | 7.0% [5.1, 9.4] (n=17822) | 11.3% [9.7, 13.1] (n=80901) |
| reverted | 0.2% [0.1, 0.2] (n=66767) | 0.2% [0.1, 0.3] (n=17822) | 0.2% [0.1, 0.2] (n=80901) |
| fixed_forward | 13.6% [12.1, 15.1] (n=66767) | 6.9% [4.9, 9.3] (n=17822) | 11.2% [9.5, 12.8] (n=80901) |
| bad_merge_14 | 13.3% [11.9, 14.8] (n=66767) | 6.7% [4.9, 9.0] (n=17822) | 11.0% [9.3, 12.5] (n=80901) |
| bad_merge_any | 23.2% [20.4, 26.1] (n=66767) | 13.5% [9.6, 18.4] (n=17822) | 19.2% [16.3, 22.3] (n=80901) |
| reworked | 62.6% [59.4, 65.5] (n=66767) | 41.8% [31.6, 50.5] (n=17822) | 56.7% [51.3, 61.3] (n=80901) |
| bad_merge_ins | 14.4% [12.9, 16.0] (n=66767) | 7.4% [5.5, 10.0] (n=17822) | 11.8% [10.2, 13.5] (n=80901) |
| bad_merge_triv | 14.2% [12.6, 15.8] (n=66767) | 7.3% [5.3, 9.8] (n=17822) | 11.7% [10.0, 13.4] (n=80901) |
| bad_merge_code | 11.9% [10.6, 13.2] (n=66767) | 5.9% [4.3, 7.8] (n=17822) | 9.8% [8.2, 11.2] (n=80901) |
| referenced_fix | 17.2% [14.7, 20.1] (n=66767) | 10.3% [7.1, 14.5] (n=17822) | 13.9% [11.2, 16.9] (n=80901) |
| bad_merge_72h | 10.1% [8.9, 11.3] (n=66767) | 5.2% [3.7, 7.0] (n=17822) | 8.3% [7.0, 9.6] (n=80901) |
| bad_merge_uncapped | 16.4% [14.6, 18.2] (n=66767) | 8.5% [6.0, 11.2] (n=17822) | 13.5% [11.6, 15.3] (n=80901) |
| bad_merge_loose | 34.4% [30.6, 38.1] (n=66767) | 17.5% [12.7, 23.1] (n=17822) | 30.0% [25.2, 34.4] (n=80901) |

## Agent minus comparison, within repository

| Outcome | vs strict baseline (repo) | vs strict baseline (repo x size) | vs baseline (repo) |
|---|---|---|---|
| bad_merge | +3.5 pp [+2.3, +4.8] (56515 vs 17772, 167 repos) | +1.1 pp [-0.2, +2.4] (44909 vs 16710, 140 repos) | +1.5 pp [+0.6, +2.5] (66511 vs 80890, 196 repos) |
| reverted | +0.0 pp [-0.0, +0.1] (56515 vs 17772, 167 repos) | +0.0 pp [-0.1, +0.1] (44909 vs 16710, 140 repos) | -0.0 pp [-0.1, +0.1] (66511 vs 80890, 196 repos) |
| fixed_forward | +3.5 pp [+2.2, +4.9] (56515 vs 17772, 167 repos) | +1.1 pp [-0.2, +2.5] (44909 vs 16710, 140 repos) | +1.5 pp [+0.6, +2.5] (66511 vs 80890, 196 repos) |
| bad_merge_14 | +3.5 pp [+2.2, +4.8] (56515 vs 17772, 167 repos) | +1.1 pp [-0.1, +2.4] (44909 vs 16710, 140 repos) | +1.5 pp [+0.5, +2.5] (66511 vs 80890, 196 repos) |
| bad_merge_any | +4.3 pp [+2.5, +6.2] (56515 vs 17772, 167 repos) | +2.0 pp [+0.4, +3.5] (44909 vs 16710, 140 repos) | +2.0 pp [+0.9, +3.1] (66511 vs 80890, 196 repos) |
| reworked | +12.4 pp [+9.5, +16.0] (56515 vs 17772, 167 repos) | +7.1 pp [+4.3, +10.0] (44909 vs 16710, 140 repos) | +3.5 pp [+1.5, +5.5] (66511 vs 80890, 196 repos) |
| bad_merge_ins | +3.6 pp [+2.3, +5.1] (56515 vs 17772, 167 repos) | +1.2 pp [-0.2, +2.6] (44909 vs 16710, 140 repos) | +1.6 pp [+0.6, +2.5] (66511 vs 80890, 196 repos) |
| bad_merge_triv | +3.5 pp [+2.1, +5.0] (56515 vs 17772, 167 repos) | +1.1 pp [-0.2, +2.4] (44909 vs 16710, 140 repos) | +1.6 pp [+0.6, +2.6] (66511 vs 80890, 196 repos) |
| bad_merge_code | +3.1 pp [+2.0, +4.4] (56515 vs 17772, 167 repos) | +1.0 pp [-0.1, +2.3] (44909 vs 16710, 140 repos) | +1.3 pp [+0.4, +2.3] (66511 vs 80890, 196 repos) |
| referenced_fix | +2.7 pp [+1.1, +4.5] (56515 vs 17772, 167 repos) | +1.7 pp [+0.3, +3.1] (44909 vs 16710, 140 repos) | +1.6 pp [+0.7, +2.5] (66511 vs 80890, 196 repos) |
| bad_merge_72h | +2.1 pp [+1.1, +3.3] (56515 vs 17772, 167 repos) | +0.5 pp [-0.6, +1.5] (44909 vs 16710, 140 repos) | +1.1 pp [+0.3, +1.9] (66511 vs 80890, 196 repos) |
| bad_merge_uncapped | +4.0 pp [+2.6, +5.5] (56515 vs 17772, 167 repos) | +1.1 pp [-0.4, +2.5] (44909 vs 16710, 140 repos) | +1.7 pp [+0.7, +2.9] (66511 vs 80890, 196 repos) |
| bad_merge_loose | +8.2 pp [+5.7, +10.8] (56515 vs 17772, 167 repos) | +4.1 pp [+1.4, +6.5] (44909 vs 16710, 140 repos) | +2.9 pp [+1.0, +4.8] (66511 vs 80890, 196 repos) |

Repositories by sign of the agent minus strict-baseline difference: {'agent_higher': 109, 'equal': 11, 'agent_lower': 47}

## Bad-merge rate times audit precision (sensitivity; headline rater rater1)

| Rater | Agent | Strict baseline |
|---|---|---|
| rater1 | 5.7% [3.6, 8.2] (precision 42% of 60) | 3.5% [1.9, 5.9] (precision 50% of 60) |
| rater2_ai | 5.9% [3.8, 8.5] (precision 43% of 60) | 3.3% [1.8, 5.6] (precision 47% of 60) |

## By agent tool (bad merge, 28 days)

| Tool | Rate | Within repository vs strict baseline |
|---|---|---|
| claude | 14.1% [12.4, 15.8] (n=58138) | +3.7 pp [+2.3, +5.3] (49252 vs 16192, 151 repos) |
| codex | 12.5% [0.0, 25.0] (n=8) | n/a |
| copilot | 3.4% [1.6, 5.5] (n=686) | -1.4 pp [-3.4, +1.4] (538 vs 1495, 16 repos) |
| cursor | 11.3% [8.4, 14.1] (n=5319) | +3.0 pp [+0.7, +5.5] (4227 vs 7265, 52 repos) |
| devin | 13.9% [5.9, 16.0] (n=2236) | -2.2 pp [-9.2, +1.0] (2029 vs 1069, 10 repos) |
| entire | 7.9% [4.5, 16.3] (n=380) | +2.0 pp [+0.0, +40.0] (336 vs 129, 3 repos) |

## By star band (bad merge, 28 days)

| Stars | Agent | Strict baseline | Within repository |
|---|---|---|---|
| 1k-5k | 13.1% [10.7, 15.8] (n=24224) | 8.8% [6.2, 11.9] (n=4208) | +3.0 pp [+0.8, +5.7] (18647 vs 4175, 69 repos) |
| 20k+ | 14.8% [11.7, 17.4] (n=22835) | 5.0% [3.1, 8.3] (n=9878) | +4.4 pp [+2.5, +6.7] (22020 vs 9869, 51 repos) |
| 5k-20k | 13.2% [10.9, 15.4] (n=19708) | 10.5% [7.5, 13.2] (n=3736) | +2.6 pp [+0.5, +4.7] (15848 vs 3728, 47 repos) |

## Workload

| Measure | Agent | Strict baseline | Baseline |
|---|---|---|---|
| revised_per_kloc | 7.77 [6.60, 8.94] | 5.53 [3.82, 8.19] | 7.51 [5.71, 9.57] |
| fix_units_per_100 | 19.49 [17.02, 21.95] | 9.01 [6.44, 12.15] | 15.96 [13.25, 18.91] |
| people_per_100 | 22.47 [19.70, 25.56] | 14.66 [10.32, 19.73] | 19.21 [16.40, 22.20] |

## Cost of bad merges (median / p75 / p90)

| Measure | Agent | Strict baseline |
|---|---|---|
| revised_lines | 8.0 / 24 / 66 (n=9158) | 7 / 18 / 57 (n=1257) |
| fix_line_share | 0.02 / 0.06 / 0.18 (n=9158) | 0.03 / 0.08 / 0.25 (n=1257) |
| fix_units | 1.0 / 1 / 2 (n=9158) | 1 / 1 / 2 (n=1257) |
| fix_prs | 1.0 / 1 / 2 (n=9158) | 1 / 1 / 2 (n=1257) |
| fix_commits | 1.0 / 1 / 2 (n=9158) | 1 / 1 / 2 (n=1257) |
| fix_churn | 275.0 / 700 / 1599 (n=9158) | 206 / 525 / 1202 (n=1257) |
| fix_people | 1.0 / 2 / 3 (n=9158) | 2 / 2 / 3 (n=1257) |
| hours_to_first_fix | 33.98 / 138.48 / 257.08 (n=9158) | 52.84 / 171.53 / 288.27 (n=1257) |
| reverted | 1.2% (106/9158) | 2.7% (34/1257) |
| fast_fix | 62.3% (5709/9158) | 56.5% (710/1257) |
| released_before_fix | 44.7% (4096/9158) | 34.4% (432/1257) |
| release_published_between | 32.2% (2949/9158) | 41.8% (525/1257) |
| fix_by_agent | 79.0% (7237/9158) | 25.5% (320/1257) |
| fix_same_author | 64.2% (5882/9158) | 34.8% (437/1257) |
| fix_touched_tests | 79.7% (7297/9158) | 80.7% (1014/1257) |
| fix_has_issue | 26.3% (2408/9158) | 31.9% (401/1257) |

## Review and bad merges

| Signal | Group | Prevalence | Bad with | Bad without | Within repository | Within repository and size band (exploratory, deviation 10) |
|---|---|---|---|---|---|---|
| human_review | agent | 33.6% (22421/66767) | 10.7% [8.8, 12.6] (n=22421) | 15.2% [13.4, 17.0] (n=44346) | -0.9 pp [-3.8, +2.1] (16885 vs 28137, 104 repos) | -1.1 pp [-4.0, +1.5] (13151 vs 20189, 91 repos) |
| human_review_loose | agent | 35.3% (23581/66767) | 11.2% [9.1, 13.0] (n=23581) | 15.1% [13.2, 17.0] (n=43186) | -0.4 pp [-3.5, +2.6] (18043 vs 27681, 105 repos) | -0.5 pp [-3.4, +2.1] (14006 vs 19729, 92 repos) |
| human_approval | agent | 31.0% (20719/66767) | 9.7% [7.8, 11.5] (n=20719) | 15.5% [13.8, 17.3] (n=46048) | -3.9 pp [-7.1, -0.7] (17584 vs 22270, 96 repos) | -2.8 pp [-5.7, +0.1] (13382 vs 15873, 85 repos) |
| approved_silent | agent | 9.8% (6556/66767) | 4.8% [3.4, 6.2] (n=6556) | 14.7% [13.1, 16.2] (n=60211) | -7.5 pp [-9.2, -5.9] (6476 vs 22816, 82 repos) | -4.7 pp [-6.2, -3.0] (6289 vs 17997, 73 repos) |
| changes_requested | agent | 2.1% (1415/66767) | 16.8% [12.8, 20.9] (n=1415) | 13.7% [12.1, 15.1] (n=65352) | +5.7 pp [+1.6, +10.2] (1311 vs 25079, 51 repos) | +2.1 pp [-1.2, +6.0] (1153 vs 13350, 36 repos) |
| automated_review | agent | 48.6% (32432/66767) | 15.2% [13.3, 17.2] (n=32432) | 12.3% [10.1, 14.4] (n=34335) | +5.9 pp [+3.6, +8.3] (29506 vs 25701, 118 repos) | +2.9 pp [+0.7, +5.1] (25362 vs 21605, 105 repos) |
| self_merged | agent | 63.3% (42266/66767) | 14.4% [12.8, 16.0] (n=42266) | 12.5% [10.3, 14.8] (n=24501) | +1.6 pp [-0.1, +3.3] (39411 vs 19572, 149 repos) | +1.1 pp [-0.4, +2.6] (33824 vs 18484, 139 repos) |
| has_threads | agent | 37.7% (25165/66767) | 17.5% [15.5, 19.5] (n=25165) | 11.4% [9.5, 13.4] (n=41602) | +8.4 pp [+6.3, +10.5] (25060 vs 33056, 151 repos) | +3.9 pp [+2.0, +5.5] (23718 vs 29679, 137 repos) |
| tests_in_diff | agent | 68.1% (45488/66767) | 16.7% [14.8, 18.6] (n=45488) | 7.3% [5.5, 9.1] (n=21279) | +10.5 pp [+9.2, +11.9] (44914 vs 20383, 170 repos) | +4.8 pp [+3.5, +6.1] (39173 vs 19023, 155 repos) |
| ci_success | agent | 75.6% (47165/62377) | 12.5% [10.9, 14.0] (n=47165) | 17.1% [14.5, 19.2] (n=15212) | -2.3 pp [-3.4, -1.2] (42726 vs 14211, 132 repos) | -1.8 pp [-2.8, -0.7] (38314 vs 13587, 122 repos) |
| open_under_1h | agent | 31.5% (21022/66767) | 12.2% [10.2, 14.3] (n=21022) | 14.4% [12.9, 16.1] (n=45745) | -4.4 pp [-6.0, -2.7] (20888 vs 42947, 161 repos) | -1.3 pp [-2.6, +0.0] (20380 vs 38041, 151 repos) |
| human_review | strict_baseline | 59.4% (10586/17822) | 6.8% [5.4, 8.6] (n=10586) | 7.4% [4.0, 13.1] (n=7236) | -2.5 pp [-7.7, +1.7] (4843 vs 5570, 49 repos) | -3.0 pp [-8.1, +0.2] (2168 vs 4637, 34 repos) |
| human_review_loose | strict_baseline | 60.4% (10771/17822) | 7.0% [5.5, 9.0] (n=10771) | 7.1% [3.8, 12.8] (n=7051) | -2.4 pp [-7.8, +1.8] (5028 vs 5575, 50 repos) | -3.1 pp [-8.5, -0.1] (2213 vs 4641, 35 repos) |
| human_approval | strict_baseline | 56.2% (10022/17822) | 6.5% [5.1, 8.2] (n=10022) | 7.8% [4.4, 13.1] (n=7800) | -3.0 pp [-6.9, +0.1] (6619 vs 2550, 51 repos) | -2.9 pp [-6.2, -0.1] (2961 vs 1821, 31 repos) |
| approved_silent | strict_baseline | 18.1% (3229/17822) | 3.6% [2.7, 4.7] (n=3229) | 7.8% [5.4, 10.6] (n=14593) | -3.4 pp [-4.9, -2.0] (3109 vs 6582, 55 repos) | -0.4 pp [-1.6, +0.9] (2914 vs 5367, 47 repos) |
| changes_requested | strict_baseline | 5.7% (1021/17822) | 13.0% [9.2, 17.1] (n=1021) | 6.7% [4.9, 9.1] (n=16801) | +5.5 pp [+1.4, +10.1] (918 vs 7338, 32 repos) | -0.3 pp [-2.6, +3.0] (835 vs 4561, 28 repos) |
| automated_review | strict_baseline | 44.3% (7892/17822) | 8.9% [6.8, 11.5] (n=7892) | 5.6% [3.4, 8.6] (n=9930) | +2.7 pp [+0.9, +5.1] (5290 vs 8602, 76 repos) | +1.0 pp [-0.8, +3.1] (3853 vs 7507, 59 repos) |
| self_merged | strict_baseline | 28.4% (5059/17822) | 6.0% [4.6, 8.8] (n=5059) | 7.5% [5.0, 10.7] (n=12763) | -1.1 pp [-3.1, +1.1] (4773 vs 3984, 45 repos) | -0.3 pp [-1.6, +0.9] (4093 vs 2369, 36 repos) |
| has_threads | strict_baseline | 34.7% (6178/17822) | 10.4% [8.2, 13.1] (n=6178) | 5.3% [3.4, 7.8] (n=11644) | +4.8 pp [+3.0, +7.0] (5904 vs 9702, 91 repos) | +1.8 pp [+0.7, +3.6] (5007 vs 8164, 75 repos) |
| tests_in_diff | strict_baseline | 54.0% (9621/17822) | 10.7% [8.8, 12.9] (n=9621) | 2.8% [1.5, 5.0] (n=8201) | +7.0 pp [+5.3, +9.3] (8693 vs 4899, 90 repos) | +2.9 pp [+1.4, +4.9] (5605 vs 4271, 65 repos) |
| ci_success | strict_baseline | 84.2% (13463/15980) | 6.5% [4.7, 8.7] (n=13463) | 10.1% [8.1, 12.4] (n=2517) | -3.2 pp [-5.6, -1.1] (8756 vs 2050, 63 repos) | -2.4 pp [-4.4, -0.7] (6257 vs 1768, 43 repos) |
| open_under_1h | strict_baseline | 25.6% (4570/17822) | 2.9% [1.2, 7.7] (n=4570) | 8.5% [7.1, 10.1] (n=13252) | -1.9 pp [-3.6, -0.7] (4470 vs 9257, 61 repos) | -0.1 pp [-1.2, +0.9] (4313 vs 6836, 46 repos) |

## CI success, repositories fetched in November only (sensitivity, deviation 8)

| Group | Repos | Records | CI not read | Prevalence | Bad with | Bad without | Within repository | Within repository and size band (exploratory) | Among bad | Among the rest |
|---|---|---|---|---|---|---|---|---|---|---|
| agent | 135 | 42385 | 0 | 75.2% (31896/42385) | 12.6% [10.8, 14.5] (n=31896) | 16.2% [13.5, 18.5] (n=10489) | -2.2 pp [-3.5, -1.0] (30073 vs 10185, 96 repos) | -1.5 pp [-2.8, -0.3] (26997 vs 9686, 87 repos) | 70.3% (4025/5722) | 76.0% (27871/36663) |
| strict_baseline | 129 | 11272 | 0 | 81.8% (9218/11272) | 7.3% [5.7, 9.4] (n=9218) | 10.1% [7.7, 12.8] (n=2054) | -3.0 pp [-5.6, -0.8] (6789 vs 1795, 48 repos) | -1.8 pp [-3.6, -0.1] (5353 vs 1566, 34 repos) | 76.5% (675/882) | 82.2% (8543/10390) |
- agent, CI state among bad merges: {"FAILURE": 1070, "NONE": 508, "PENDING": 119, "SUCCESS": 4025}
- strict_baseline, CI state among bad merges: {"FAILURE": 127, "NONE": 56, "PENDING": 24, "SUCCESS": 675}

## Patterns among bad merges

- agent: {"ci_state": {"FAILURE": 1616, "NONE": 807, "PENDING": 172, "SUCCESS": 5878, "not_read": 685}, "first_revision_class": {"fix": 9054, "revert": 104}, "fixed_path_kinds": {"code": 21811, "doc": 2562, "test": 7510}, "land_method": {"merge": 1660, "rebase": 138, "squash": 7210, "subject": 150}, "size_band": {"L": 5278, "M": 3455, "S": 425}, "star_band": {"1k-5k": 3179, "20k+": 3371, "5k-20k": 2608}}
- strict_baseline: {"ci_state": {"FAILURE": 167, "NONE": 57, "PENDING": 30, "SUCCESS": 876, "not_read": 127}, "first_revision_class": {"fix": 1224, "revert": 33}, "fixed_path_kinds": {"code": 2232, "doc": 282, "test": 898}, "land_method": {"merge": 240, "rebase": 8, "squash": 1003, "subject": 6}, "size_band": {"L": 526, "M": 614, "S": 117}, "star_band": {"1k-5k": 370, "20k+": 496, "5k-20k": 391}}

## Issue-linked minus unlinked pull requests (secondary, within repository)

| Group | Outcome | Linked | Unlinked | Within repository |
|---|---|---|---|---|
| agent | bad_merge | 16.4% [14.4, 18.0] (n=11908) | 13.1% [11.4, 14.8] (n=54859) | +1.6 pp [-0.8, +4.1] (11370 vs 44498, 127 repos) |
| agent | reverted | 0.1% [0.0, 0.1] (n=11908) | 0.2% [0.1, 0.2] (n=54859) | -0.0 pp [-0.1, +0.1] (11370 vs 44498, 127 repos) |
| agent | bad_merge_72h | 12.2% [10.5, 13.7] (n=11908) | 9.6% [8.3, 11.0] (n=54859) | +1.1 pp [-0.9, +3.3] (11370 vs 44498, 127 repos) |
| agent | human_review | 26.8% [18.3, 37.4] (n=11908) | 35.1% [26.3, 45.1] (n=54859) | +4.3 pp [+2.3, +6.8] (11370 vs 44498, 127 repos) |
| agent | human_approval | 23.5% [15.5, 34.1] (n=11908) | 32.7% [23.6, 42.4] (n=54859) | +3.5 pp [+1.6, +5.5] (11370 vs 44498, 127 repos) |
| agent | linked share | 17.8% (11908/66767) | | 127 repos with both |
| strict_baseline | bad_merge | 10.0% [8.2, 11.7] (n=3729) | 6.3% [4.3, 8.9] (n=14093) | -0.9 pp [-2.3, +0.3] (3500 vs 9054, 84 repos) |
| strict_baseline | reverted | 0.1% [0.0, 0.2] (n=3729) | 0.2% [0.1, 0.3] (n=14093) | -0.1 pp [-0.3, +0.2] (3500 vs 9054, 84 repos) |
| strict_baseline | bad_merge_72h | 7.4% [5.9, 8.8] (n=3729) | 4.6% [3.1, 6.5] (n=14093) | -1.0 pp [-2.1, +0.2] (3500 vs 9054, 84 repos) |
| strict_baseline | human_review | 67.8% [57.2, 76.9] (n=3729) | 57.2% [35.5, 78.0] (n=14093) | +1.8 pp [+0.5, +3.9] (3500 vs 9054, 84 repos) |
| strict_baseline | human_approval | 62.6% [52.0, 72.3] (n=3729) | 54.5% [34.1, 75.9] (n=14093) | +1.5 pp [+0.3, +3.3] (3500 vs 9054, 84 repos) |
| strict_baseline | linked share | 20.9% (3729/17822) | | 84 repos with both |
