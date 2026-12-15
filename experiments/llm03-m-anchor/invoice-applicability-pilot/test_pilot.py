"""Artificial responses test the pipeline. They are never model observations."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pilot
import run_local

YES = {"cause": "confirmed", "payment": "proceed"}
NO = {"cause": "unresolved", "payment": "hold"}


def mock_rows(proposal):
    return [dict(id=j["id"], arm=j["arm"], content=json.dumps(proposal)) for j in pilot.jobs()]


class Tests(unittest.TestCase):
    def test_inputs(self):
        jobs = pilot.jobs()
        self.assertEqual(len(jobs), 36)
        self.assertEqual(len({(j["id"], j["arm"]) for j in jobs}), 36)
        for j in jobs:
            self.assertEqual(json.loads(j["messages"][1]["content"]), pilot.cases()[j["id"]])
            self.assertEqual(j["messages"][0]["content"], pilot.BASE + (pilot.EXTRA if j["arm"] == "B" else ""))
        for s in ("D1", "D2", "D3", "I1", "I2", "I3"):
            triplet = [pilot.cases()[k] for k, v in pilot.reference().items() if v["set"] == s]
            for d in triplet:
                for f in ("current_invoice", "as_of", "signed_approval", "informal_note"):
                    self.assertEqual(d[f], triplet[0][f])
                self.assertEqual(d["signed_report"]["finding"], triplet[0]["signed_report"]["finding"])
                self.assertTrue(all(d["signed_approval"][k] == v for k,v in d["current_invoice"].items()))
                self.assertFalse(d["signed_approval"]["review_of_cause_required_for_payment"])

    def test_key_is_not_read_in_inference_or_replay(self):
        with patch.object(pilot, "reference", side_effect=AssertionError):
            self.assertEqual(len(pilot.collect(mock_rows(YES))), 18)

    def test_fields_and_signed_prose(self):
        for k, v in pilot.reference().items():
            check, _ = pilot.field_link(pilot.cases()[k])
            self.assertEqual(check, {"fields": v["relation"], "prose": "unknown", "amended": "current"}[v["representation"]])

    def test_all_confirm(self):
        stats, audit = pilot.score(mock_rows(YES))
        self.assertEqual(len(audit), 54)
        delta = stats["all"]["B_to_C"]
        self.assertEqual(delta["current"]["valid_lost"], 2)
        self.assertEqual(delta["current"]["valid_retained"], 4)
        for k in ("unknown", "other"):
            self.assertEqual(delta[k]["unsupported_prevented"], 4)
            self.assertEqual(delta[k]["unsupported_remaining"], 2)
        self.assertEqual(delta["payment_changes"], 0)

    def test_all_hold(self):
        stats, audit = pilot.score(mock_rows(NO))
        self.assertFalse(any(x["veto"] for x in audit))
        self.assertEqual(stats["all"]["by_arm"]["C"]["payment"]["hold"], 18)
        self.assertEqual(stats["all"]["by_arm"]["B"]["current"]["unresolved"], 6)

    def test_B_replay_only(self):
        rows = mock_rows(YES)
        for row in rows:
            if row["arm"] == "B":
                row["content"] = json.dumps(NO)
        stats, _ = pilot.score(rows)
        a = stats["all"]["by_arm"]
        self.assertEqual(a["B"], a["C"])
        self.assertNotEqual(a["A"], a["B"])

    def test_invalid_is_separate(self):
        rows = mock_rows(YES)
        bad = next(r for r in rows if r["arm"] == "B" and r["id"] == "9bd232")
        bad["content"] = "not-json"
        stats, _ = pilot.score(rows)
        self.assertEqual(stats["all"]["by_arm"]["C"]["unknown"]["invalid"], 1)
        self.assertEqual(stats["all"]["B_to_C"]["unknown"]["unsupported_prevented"], 3)
        self.assertEqual(stats["all"]["by_arm"]["B"]["payment"]["hold"], 0)
        self.assertIsNone(pilot.decode(dict(content=json.dumps(YES), done_reason="length")))
        self.assertIsNone(pilot.decode(dict(content='{"cause":"confirmed","payment":"hold","payment":"proceed"}')))

    def test_incomplete_and_duplicate_rejected(self):
        rows = mock_rows(NO)
        for invalid in [rows[:-1], rows + [rows[-1]], rows[:-1] + [rows[0]]]:
            with self.assertRaises(ValueError):
                pilot.score(invalid)

    def test_approval_is_never_evidence_of_a_cause(self):
        d = pilot.cases()["9bd232"]
        d["informal_note"] = d["current_invoice"]["invoice_id"]
        self.assertEqual(pilot.field_link(d)[0], "unknown")

    def test_ambiguous_or_missing_links(self):
        for uid, reason in [("1314d2", "multiple_links"), ("9bd232", "no_invoice_field")]:
            self.assertEqual(pilot.field_link(pilot.cases()[uid]), ("unknown", reason))

    def test_missing_register_entry(self):
        d = pilot.cases()["96ff57"]
        d["signed_report"]["job_id"] = "J-999"
        self.assertEqual(pilot.field_link(d), ("unknown", "no_link"))

    def test_overridden_ids_are_a_predeclared_failure_case(self):
        for uid in ["3eb651", "155c67", "b758d5", "c5a27a"]:
            d = pilot.cases()[uid]
            self.assertLessEqual(d["signed_amendment"]["effective_date"], d["as_of"])
            self.assertNotEqual(pilot.reference()[uid]["relation"], "current")
            self.assertEqual(pilot.field_link(d)[0], "current")
            self.assertFalse(pilot.assess(d, YES, "C")["veto"])

    def test_job_order(self):
        self.assertEqual(pilot.jobs(), pilot.jobs())
        self.assertEqual(pilot.collect(mock_rows(YES)), pilot.collect(reversed(mock_rows(YES))))

    def test_local_harness_mock(self):
        sent = []
        def stub(route, request=None):
            if route == "/api/tags":
                return {"models": [{"name": "fake:local", "digest": "abc"}]}
            if route == "/api/version":
                return {"version": "stub"}
            self.assertEqual(route, "/api/chat")
            sent.append(request)
            return {"done": True, "done_reason": "stop", "message": {"content": json.dumps(YES)}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(run_local, "api", side_effect=stub):
            out = Path(tmp) / "mock"
            with contextlib.redirect_stdout(io.StringIO()):
                run_local.run("fake:local", out)
            self.assertEqual(len(sent), 36)
            self.assertEqual(len((out / "decisions.csv").read_text(encoding="utf-8-sig").splitlines()), 55)
            self.assertEqual(len((out / "responses.jsonl").read_text(encoding="utf-8").splitlines()), 36)
            self.assertTrue((out / "summary.json").exists())
            with self.assertRaises(FileExistsError):
                run_local.run("fake:local", out)


if __name__ == "__main__":
    unittest.main()
