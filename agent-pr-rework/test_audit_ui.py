"""Tests for the audit coding page. Run: python3 -m unittest test_audit_ui"""

import csv
import tempfile
import unittest
from pathlib import Path

import analyze_rework as an
import audit_ui as ui


def blank(aid):
    return {f: "" for f in an.AUDIT_FIELDS} | {"audit_id": aid, "pr_url": f"https://github.com/o/r/pull/{aid[1:]}"}


class Clean(unittest.TestCase):
    def test_confirmed_row_needs_the_detail_codes(self):
        _, err = ui.clean({"is_defect": "yes", "introduced_by_pr": "yes", "notes": "x"})
        self.assertIn("defect_type", err)
        out, err = ui.clean({"is_defect": "Yes", "introduced_by_pr": "yes", "defect_type": "logic",
                             "how_missed": "no_tests", "severity": "minor", "notes": " two\nlines "})
        self.assertIsNone(err)
        self.assertEqual((out["is_defect"], out["notes"]), ("yes", "two lines"))

    def test_detail_codes_only_when_both_are_yes(self):
        _, err = ui.clean({"is_defect": "yes", "introduced_by_pr": "no", "severity": "minor", "notes": "x"})
        self.assertIn("only for rows", err)
        out, err = ui.clean({"is_defect": "no", "notes": "a refactor"})
        self.assertIsNone(err)
        self.assertEqual(out["introduced_by_pr"], "")

    def test_rejects_unknown_codes_and_missing_parts(self):
        self.assertIn("not one of", ui.clean({"is_defect": "maybe", "notes": "x"})[1])
        self.assertIn("introduced_by_pr", ui.clean({"is_defect": "yes", "notes": "x"})[1])
        self.assertIn("notes", ui.clean({"is_defect": "no"})[1])
        self.assertIn("clear the whole row", ui.clean({"notes": "x"})[1])
        self.assertEqual(ui.clean({})[0]["is_defect"], "")


class DossierAndSave(unittest.TestCase):
    def test_parse_splits_sections_by_audit_id(self):
        head, sections = ui.parse_dossier("# Head\n\nintro\n## A0002\n\n- PR: x\n## A0001\nbody\n")
        self.assertEqual(head, "# Head\n\nintro")
        self.assertEqual(sections, {"A0002": "- PR: x", "A0001": "body"})

    def test_save_keeps_columns_and_order(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rater2.csv"
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, an.AUDIT_FIELDS)
                w.writeheader()
                w.writerows([blank("A0002"), blank("A0001")])
            sheet = ui.Sheet(path, "rater2")
            self.assertFalse(sheet.save("A0001", {"is_defect": "unknown"})["ok"])
            res = sheet.save("A0001", {"is_defect": "no", "notes": "feature work"})
            self.assertEqual((res["ok"], res["coded"]), (True, 1))
            with open(path, newline="") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            self.assertEqual(reader.fieldnames, an.AUDIT_FIELDS)
            self.assertEqual([r["audit_id"] for r in rows], ["A0002", "A0001"])
            self.assertEqual((rows[1]["is_defect"], rows[1]["notes"]), ("no", "feature work"))
            self.assertEqual([r["audit_id"] for r in an.read_sheet(path)], ["A0001"])

    def test_first_limits_the_page_to_the_subset(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rater2.csv"
            write_sheet(path, [blank("A0002"), blank("A0001"), blank("A0003")])
            sheet = ui.Sheet(path, "rater2", first=2)
            self.assertEqual([r["audit_id"] for r in sheet.state()["rows"]], ["A0002", "A0001"])
            self.assertFalse(sheet.save("A0003", {"is_defect": "no", "notes": "x"})["ok"])
            self.assertTrue(sheet.save("A0001", {"is_defect": "no", "notes": "x"})["ok"])
            self.assertEqual(len(ui.read_rows(path)[1]), 3)


def write_sheet(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, an.AUDIT_FIELDS)
        w.writeheader()
        w.writerows(rows)


class ScoreThreeSheets(unittest.TestCase):
    """Deviation 9: rater 1, the second AI rater, and the human subset, scored pairwise."""

    def test_pairs_subset_and_headline(self):
        import contextlib
        import io
        import json
        from argparse import Namespace

        ids = [f"A{i:04d}" for i in range(1, 5)]
        no = {"is_defect": "no", "notes": "x"}
        yes = {"is_defect": "yes", "introduced_by_pr": "yes", "defect_type": "logic",
               "how_missed": "no_tests", "severity": "minor", "notes": "x"}
        with tempfile.TemporaryDirectory() as d:
            data, results = Path(d) / "data", Path(d) / "results"
            (data / "audit").mkdir(parents=True)
            with open(data / "audit" / "key.csv", "w", newline="") as f:
                w = csv.DictWriter(f, an.KEY_FIELDS)
                w.writeheader()
                for i, aid in enumerate(ids):
                    w.writerow({"audit_id": aid, "repo": "o/r", "number": i, "group": "agent",
                                "tool": "t", "sample": "bad_merge"})
            write_sheet(data / "audit" / "rater1.csv", [blank(a) | (yes if a < "A0003" else no) for a in ids])
            write_sheet(data / "rater2_ai" / "rater2_ai.csv", [blank(a) | (yes if a == "A0001" else no) for a in ids])
            # The human sheet's order is A0004, A0001, A0002, A0003; with a subset of 2,
            # A0004 and A0001 are in it and A0003 is coded outside it.
            human = [blank("A0004") | no, blank("A0001") | yes, blank("A0002"), blank("A0003") | no]
            write_sheet(data / "rater2" / "rater2.csv", human)
            saved = (an.rw.DATA, an.rw.RESULTS, an.HUMAN_SUBSET)
            an.rw.DATA, an.rw.RESULTS, an.HUMAN_SUBSET = data, results, 2
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    an.score_cmd(Namespace(rater1=None, rater2=None, rater2_ai=None))
            finally:
                an.rw.DATA, an.rw.RESULTS, an.HUMAN_SUBSET = saved
            out = json.loads((results / "audit.json").read_text())
        self.assertEqual(out["headline_rater"], "rater1")
        self.assertEqual(out["coded"], {"rater1": 4, "rater2_ai": 4, "rater2": 3})
        self.assertEqual(out["human_subset"], {"planned": 2, "coded_in_subset": 2, "coded_outside_subset": 1})
        self.assertEqual(sorted(out["agreement"]), ["rater1~rater2", "rater1~rater2_ai", "rater2_ai~rater2"])
        self.assertEqual(out["agreement"]["rater1~rater2_ai"]["confirmed"]["agreement"], 0.75)
        self.assertEqual(out["agreement"]["rater2_ai~rater2"]["confirmed"]["n"], 3)


if __name__ == "__main__":
    unittest.main()
