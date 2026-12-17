"""Tests for the CI retention rule (PROTOCOL.md, deviation 4). Run: python3 -m unittest test_analyze_rework"""

import unittest

import analyze_rework as an


def rec(merged_at, fetched_at, ci_state, bad=False, repo="o/r", size_band="M"):
    r = {s: False for s in an.REVIEW_SIGNALS}
    r.update({
        "merged_at": merged_at, "fetched_at": fetched_at, "ci_state": ci_state, "review_threads": 0,
        "hours_open": 2, "fixed_lines": 0, "reverted_lines": 0, "fix_closing_issues": 0,
        "group": "agent", "strict_baseline": False, "repo": repo, "bad_merge": bad, "size_band": size_band,
    })
    return an.derive(r)


class SizeBandSignal(unittest.TestCase):
    """Deviation 10: a signal that only comes with larger changes differs within repository, not within band."""

    def test_size_confounded_signal_vanishes_within_band(self):
        def make(band, signal, n, bad):
            out = []
            for i in range(n):
                r = rec("2026-10-02T00:00:00Z", "2026-11-26T05:00:00Z", "SUCCESS", bad=i < bad, size_band=band)
                r["tests_in_diff"] = signal
                out.append(r)
            return out
        members = (make("S", True, 5, 0) + make("S", False, 5, 0)
                   + make("L", True, 15, 9) + make("L", False, 5, 3))
        block = an.signal_block(members, "tests_in_diff", "t")
        self.assertAlmostEqual(block["adjusted"]["diff"], 0.15)
        self.assertAlmostEqual(block["adjusted_size"]["diff"], 0.0)


class CiRetention(unittest.TestCase):
    def test_november_fetch_reads_whole_window(self):
        r = rec("2026-09-01T00:00:00Z", "2026-11-26T05:39:56Z", "NONE")
        self.assertTrue(r["ci_readable"])
        self.assertIs(r["ci_success"], False)

    def test_late_fetch_drops_old_merges_whatever_the_state(self):
        for state in ("SUCCESS", "FAILURE", "NONE"):
            r = rec("2026-09-10T00:00:00Z", "2026-12-16T17:00:00Z", state)
            self.assertFalse(r["ci_readable"])
            self.assertIsNone(r["ci_success"])
        self.assertIs(rec("2026-09-20T00:00:00Z", "2026-12-16T17:00:00Z", "SUCCESS")["ci_success"], True)

    def test_unread_rows_leave_both_sides_of_the_review_split(self):
        members = [rec("2026-09-10T00:00:00Z", "2026-12-16T17:00:00Z", "NONE", bad=True),
                   rec("2026-10-10T00:00:00Z", "2026-12-16T17:00:00Z", "NONE"),
                   rec("2026-10-11T00:00:00Z", "2026-12-16T17:00:00Z", "SUCCESS")]
        block = an.review_block(members, "t")["ci_success"]
        self.assertEqual(block["prevalence"], {"k": 1, "n": 2, "p": 0.5})
        self.assertEqual(block["bad_without"]["value"], 0.0)


class PrecisionWeighted(unittest.TestCase):
    def test_rate_times_precision_per_rater(self):
        rates = {"agent": {"bad_merge": {"value": 0.2, "lo": 0.1, "hi": 0.3}},
                 "strict_baseline": {"bad_merge": {"value": 0.1, "lo": 0.05, "hi": 0.2}}}
        audit = {"headline_rater": "rater1", "raters": {
            "rater1": {"agent:bad_merge": {"confirmed": {"p": 0.5, "lo": 0.4, "hi": 0.6, "n": 60}},
                       "strict_baseline:bad_merge": {"confirmed": {"p": 0.25, "lo": 0.2, "hi": 0.3, "n": 60}}},
            "rater2": {"agent:bad_merge": {"confirmed": {"p": 0, "lo": 0, "hi": 0, "n": 0}}}}}
        out = an.precision_weighted(rates, audit)
        self.assertEqual(out["rater1"]["agent"], {"value": 0.1, "lo": 0.04, "hi": 0.18, "precision": 0.5, "audited": 60})
        self.assertEqual(out["rater1"]["strict_baseline"]["value"], 0.025)
        self.assertEqual(out["rater2"], {"agent": None, "strict_baseline": None})
        self.assertIsNone(an.precision_weighted(rates, None))


class CiNovemberOnly(unittest.TestCase):
    """Deviation 8: the CI analyses again on repositories fetched in November."""

    def test_cutoff_splits_fetch_dates(self):
        self.assertTrue(an.fetched_before_ci_cutoff({"fetched_at": "2026-11-26T05:39:56Z"}))
        self.assertFalse(an.fetched_before_ci_cutoff({"fetched_at": "2026-12-16T17:00:00Z"}))
        self.assertFalse(an.fetched_before_ci_cutoff({"fetched_at": None}))

    def test_block_keeps_only_november_repositories(self):
        members = [rec("2026-09-02T00:00:00Z", "2026-11-26T05:00:00Z", "SUCCESS", bad=True, repo="a/nov"),
                   rec("2026-10-02T00:00:00Z", "2026-11-26T05:00:00Z", "NONE", repo="a/nov"),
                   rec("2026-09-10T00:00:00Z", "2026-12-17T05:00:00Z", "NONE", bad=True, repo="b/dec"),
                   rec("2026-10-10T00:00:00Z", "2026-12-17T05:00:00Z", "SUCCESS", repo="b/dec")]
        block = an.ci_november_block(members, "t")
        self.assertEqual((block["repos"], block["records"], block["ci_not_read"]), (1, 2, 0))
        self.assertEqual(block["prevalence"], {"k": 1, "n": 2, "p": 0.5})
        self.assertEqual(block["miss"]["bad"], {"k": 1, "n": 1, "p": 1.0})
        self.assertEqual(block["ci_state_bad"], {"SUCCESS": 1})

    def test_review_block_is_unchanged_by_the_split(self):
        members = [rec("2026-10-02T00:00:00Z", "2026-11-26T05:00:00Z", "SUCCESS", bad=True),
                   rec("2026-10-03T00:00:00Z", "2026-11-26T05:00:00Z", "NONE")]
        self.assertEqual(an.review_block(members, "t")["ci_success"],
                         an.signal_block(members, "ci_success", "t"))


if __name__ == "__main__":
    unittest.main()
