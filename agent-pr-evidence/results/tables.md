# Generated tables

Generated 2026-10-04T13:26:12+00:00 by `analyze.py`. Percentages show Wilson 95% intervals; differences show repository-clustered bootstrap 95% intervals. Aggregates only.

## Sampling funnel

| Stratum | Confirmed candidates | Visited | Eligible | Primary set | Target reached |
|---|---:|---:|---:|---:|---|
| `claude` | 15119 | 1182 | 1136 | 300 | yes |
| `claude_web` | 15156 | 1329 | 1272 | 300 | yes |
| `entire` | 263 | 263 | 101 | 50 | no |
| `cursor` | 12618 | 2922 | 1992 | 300 | yes |
| `codex` | 257 | 257 | 59 | 29 | no |
| `copilot` | 6382 | 2062 | 1421 | 300 | yes |
| `devin` | 3468 | 2728 | 1412 | 300 | yes |

## RQ1 and RQ2 by stratum (primary set)

| Stratum | PRs | Repos | Body link | Any link | Human review | Automated review | Merged 14d | Merged w/o human review | Human touch |
|---|---:|---:|---|---|---|---|---|---|---|
| `claude` | 300 | 292 | 38% (32–43) | 40% (35–46) | 12% (9–16) | 15% (11–19) | 92% (88–94) | 81% (76–85) | 20% (16–25) |
| `claude_web` | 300 | 285 | 100% (99–100) | 100% (99–100) | 8% (5–11) | 12% (9–16) | 94% (90–96) | 87% (82–90) | 12% (9–17) |
| `entire` | 50 | 13 | 100% (93–100) | 100% (93–100) | 6% (2–16) | 60% (46–72) | 96% (87–99) | 90% (79–96) | 18% (10–31) |
| `cursor` | 300 | 231 | 100% (99–100) | 100% (99–100) | 5% (3–8) | 23% (18–28) | 88% (84–91) | 83% (79–87) | 16% (13–21) |
| `codex` | 29 | 12 | 100% (88–100) | 100% (88–100) | 7% (2–22) | 0% (0–12) | 93% (78–98) | 86% (69–94) | 86% (69–94) |
| `copilot` | 300 | 236 | 0% (0–1) | 1% (0–2) | 44% (38–49) | 37% (31–42) | 91% (88–94) | 53% (47–58) | 96% (93–98) |
| `devin` | 300 | 138 | 89% (85–92) | 89% (85–92) | 27% (22–32) | 18% (14–23) | 81% (77–85) | 56% (51–62) | 77% (72–81) |

### Review class and timing (primary set)

| Stratum | Human | Automated only | None | Human review ≤24h | ≤72h | Median hours (reviewed) | Tool mix |
|---|---:|---:|---:|---|---|---:|---|
| `claude` | 36 | 34 | 230 | 10% (7–14) | 10% (7–14) | 3.0 | claude 300 |
| `claude_web` | 23 | 27 | 250 | 4% (3–7) | 7% (5–10) | 21.4 | claude 299, cursor 1 |
| `entire` | 3 | 28 | 19 | 4% (1–13) | 4% (1–13) | 6.7 | claude 32, entire_only 18 |
| `cursor` | 16 | 62 | 222 | 4% (2–7) | 5% (3–8) | 2.9 | cursor 300 |
| `codex` | 2 | 0 | 27 | 7% (2–22) | 7% (2–22) | 0.2 | codex 29 |
| `copilot` | 131 | 45 | 124 | 39% (33–44) | 41% (35–46) | 0.7 | copilot 300 |
| `devin` | 80 | 30 | 190 | 21% (16–26) | 24% (19–29) | 0.9 | devin 300 |

### Secondary set (all eligible)

| Stratum | PRs | Body link | Human review | Merged 14d | Merged w/o human review |
|---|---:|---|---|---|---|
| `claude` | 1136 | 48% (45–51) | 3% (3–5) | 95% (93–96) | 92% (90–93) |
| `claude_web` | 1272 | 100% (100–100) | 2% (1–3) | 96% (95–97) | 94% (93–95) |
| `entire` | 101 | 100% (96–100) | 3% (1–8) | 97% (92–99) | 94% (88–97) |
| `cursor` | 1992 | 100% (100–100) | 1% (0–1) | 91% (90–92) | 90% (89–92) |
| `codex` | 59 | 100% (94–100) | 3% (1–12) | 81% (70–89) | 78% (66–87) |
| `copilot` | 1421 | 0% (0–1) | 30% (28–33) | 95% (94–96) | 68% (65–70) |
| `devin` | 1412 | 95% (94–96) | 9% (8–11) | 80% (77–82) | 71% (68–73) |

## RQ3: Claude Code, linked vs unlinked

| Set / scope | Linked PRs | Unlinked PRs | Human review (linked) | Human review (unlinked) | Difference | Merged 14d diff | Human touch diff |
|---|---:|---:|---|---|---|---|---|
| primary/all | 443 | 187 | 7% (5–9) | 16% (11–21) | -9 pp (-14 to -3) | +6 pp (+1 to +11) | -11 pp (-17 to -4) |
| primary/mixed_repos | 11 | 9 | 18% (5–48) | 0% (0–30) | +18 pp (+0 to +50) | +2 pp (-23 to +33) | +16 pp (-2 to +40) |
| all_eligible/all | 1869 | 589 | 2% (1–2) | 5% (4–7) | -4 pp (-5 to -2) | +3 pp (+1 to +6) | -5 pp (-7 to -2) |
| all_eligible/mixed_repos | 14 | 12 | 14% (4–40) | 0% (0–24) | +14 pp (+0 to +36) | +1 pp (-19 to +25) | +13 pp (-1 to +32) |

## RQ4: Entire before and after (case study)

Candidate repositories: 47. Included (≥5 AI-assisted PRs in each window): 11 across 5 owners. Largest single owner's share of included PRs: 77%.

| Window | PRs | Body link | Human review | Automated review | Merged 14d | Merged w/o human review | Human touch |
|---|---:|---|---|---|---|---|---|
| Before | 637 | 5% (4–8) | 5% (4–7) | 63% (59–67) | 94% (92–96) | 90% (88–92) | 19% (16–22) |
| After | 164 | 62% (54–69) | 24% (18–32) | 81% (74–86) | 77% (70–83) | 63% (56–70) | 38% (31–46) |
| Before, excl. largest owner | 96 | 10% (6–18) | 31% (23–41) | 67% (57–75) | 78% (69–85) | 57% (47–67) | 35% (27–45) |
| After, excl. largest owner | 92 | 41% (32–52) | 43% (34–54) | 89% (81–94) | 59% (48–68) | 35% (26–45) | 58% (47–67) |

| After minus before | Difference |
|---|---|
| Human review | +19 pp (-1 to +30) |
| Automated review | +18 pp (+5 to +27) |
| Merged 14d | -17 pp (-29 to +4) |
| Merged w/o human review | -27 pp (-42 to +5) |
| Human touch | +19 pp (-6 to +34) |

