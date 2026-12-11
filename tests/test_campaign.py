"""Replay the published copy, exported evidence and booked-work handoff."""

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mktgkit import campaign_output, cli, ledger, scaffold


class CampaignTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = scaffold.init(self.base / "client", example=True, after_launch=True)
        self.data = self.root / "campaigns/routes-nov"
        self.brief = self.data / "brief.json"
        self.requests = self.data / "requests.csv"
        self.bookings = self.data / "bookings.csv"

    def command(self, *args, expected=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        code = cli.main([*args, "-w", str(self.root)], stdout=stdout, stderr=stderr, env={})
        self.assertEqual(code, expected, stderr.getvalue() or stdout.getvalue())
        return stderr.getvalue() if expected in (1, 3) else stdout.getvalue()

    def read(self, *args, expected=0):
        return json.loads(
            self.command("campaign", "routes-nov", "--format", "json", *args, expected=expected)
        )

    def modify(self, **changes):
        data = json.loads(self.brief.read_text(encoding="utf-8"))
        data.update(changes)
        self.brief.write_text(json.dumps(data), encoding="utf-8")

    def replace(self, path, old, new):
        before = path.read_text(encoding="utf-8")
        self.assertIn(old, before)
        path.write_text(before.replace(old, new), encoding="utf-8")

    def refused(self, part):
        message = self.command("campaign", "routes-nov", expected=1)
        self.assertIn(part, message)

    def test_complete_join_and_cent_totals(self):
        result = self.read("--require-ready", expected=5)
        self.assertTrue(result["fictional"])
        self.assertIn("Monday morning", result["publication"]["copy"])
        self.assertEqual(result["publication"]["version"], 2)
        self.assertEqual(result["publication"]["item"], "Q-0002")
        self.assertEqual(
            result["summary"],
            {
                "status": "needs_review",
                "eligible": 6,
                "booked": 4,
                "booked_cents": 349995,
                "matched_cents": 214995,
                "held_cents": 135000,
                "tests_excluded": 1,
                "duplicate_requests": 1,
                "duplicate_events": 0,
                "matched": 2,
                "held": 2,
                "cancelled": 1,
                "open": 1,
                "late": 0,
                "pending": 0,
            },
        )
        rows = {row["request_id"]: row for row in result["worklist"]}
        self.assertEqual(rows["R1"]["latest_event"], "rescheduled")
        self.assertEqual(rows["R1"]["booked_cents"], 125000)
        self.assertEqual(rows["R7"]["booked_cents"], 0)
        self.assertEqual(rows["R3"]["owner"], "Tracking")
        self.assertIn("source", rows["R3"]["next_step"])
        self.assertIn("campaign IDs", rows["R4"]["next_step"])
        self.assertEqual(rows["R5"]["owner"], "Sales operations")
        self.assertNotIn("R6", rows)
        self.assertEqual(result["summary"]["booked_cents"], sum(r["booked_cents"] for r in rows.values()))

    def test_reviewed_corrections_change_attribution_only(self):
        self.replace(self.requests, "routes-nov,,false", "routes-nov,linkedin,false")
        self.replace(self.bookings, "R4,autumn,", "R4,routes-nov,")
        summary = self.read("--require-ready")["summary"]
        self.assertEqual(summary["status"], "ready")
        self.assertEqual(summary["matched_cents"], summary["booked_cents"])
        self.assertEqual(summary["held_cents"], 0)
        self.assertEqual(summary["booked_cents"], 349995)

    def test_demo_option_is_explicit_and_the_original_view_stays_prelaunch(self):
        self.command("init", str(self.base / "pilot"), "--after-launch", expected=1)
        self.assertFalse((self.base / "pilot").exists())
        self.root = scaffold.init(self.base / "before", example=True)
        self.assertFalse(any(e["event"] == "went_live" for e in ledger.read(self.root)))
        self.command("campaign", "routes-nov", expected=1)
        self.assertIn(
            "expected a live post", self.command("campaign", "routes-nov", "--now", "2026-12-05", expected=1)
        )

    def test_report_rebuilds_evidence_from_the_current_export(self):
        self.command("warehouse", "build")
        self.command("check")
        self.replace(self.root / "warehouse/seed/posts.csv", "/posts/routes-nov", "/posts/other")
        self.refused("matching receipt")

    def test_exact_approved_version_and_batch_required(self):
        self.modify(version=1)
        self.refused("matching the brief")
        self.modify(version=2, batch="B-002")
        self.refused("matching the brief")
        self.modify(batch="B-001")
        self.replace(self.root / "queue/Q-0002-route-planning-launch-post.md", "Monday morning", "Other day")
        self.refused("text changed")

    def test_removing_approval_or_flagging_a_dependency_blocks_the_report(self):
        self.command("queue", "incident", "Q-0001", "--note", "broken page", "--by", "reviewer")
        self.assertIn("incident", self.command("campaign", "routes-nov", expected=3))
        events = [
            e
            for e in ledger.read(self.root)
            if e["event"] != "incident" and not (e.get("item") == "Q-0002" and e["event"] == "approved")
        ]
        (self.root / "log/ledger.jsonl").write_text(
            "".join(json.dumps(e) + "\n" for e in events), encoding="utf-8"
        )
        self.replace(self.root / "queue/Q-0001-route-planning-feature-page.md", "flagged: true\n", "")
        self.refused("recorded approval")

    def test_id_must_match_landing_link_and_directory_exactly(self):
        for suffix in ["?utm_id=Routes-Nov", "?utm_id=routes-nov&utm_id=", "", "?utm_campaign=routes-nov"]:
            self.modify(landing_url="https://example.org/" + suffix)
            self.refused("utm_id")
        self.modify(campaign_id="wrong")
        self.refused("directory name")
        self.command("campaign", "../routes-nov", expected=1)

    def test_landing_page_must_match_the_approved_copy_even_with_a_valid_id(self):
        self.modify(landing_url="https://example.org/other?utm_id=routes-nov")
        self.refused("standalone link")

    def test_extra_client_notes_cannot_leak_into_the_public_report(self):
        self.modify(internal_notes="confidential")
        self.refused("unexpected fields")

    def test_partial_or_unparseable_exports_stop_the_handoff(self):
        self.modify(request_rows=9)
        self.refused("expected 9 exported rows")
        self.modify(request_rows=8)
        self.replace(self.requests, "is_test", "is_test,source")
        self.refused("expected columns")
        self.replace(self.requests, "is_test,source", "is_test")
        self.replace(self.requests, "R5,", "R2,")
        self.refused("conflicting request")

    def test_amounts_and_flags_are_validated_without_rounding(self):
        original = self.bookings.read_text(encoding="utf-8")
        for amount in ("-9.00", "1.002", "Infinity", "1e3", "=5+1", ""):
            self.bookings.write_text(original.replace("899.95", amount), encoding="utf-8")
            self.refused("booked_usd")
        self.replace(self.requests, "true", "y")
        self.refused("is_test")

    def test_conflicting_and_orphan_bookings_are_refused(self):
        original = self.bookings.read_text(encoding="utf-8")
        for old, new, reason in [
            ("B7,R7,", "B7,R99,", "unmatched request"),
            ("B2,R2,", "B2,R1,", "multiple booking IDs"),
            ("rescheduled,1250", "rescheduled,1150", "changed its contract"),
            ("26,rescheduled", "21,rescheduled", "conflicting updates"),
            ("2026-11-23,2026-11-23", "2026-11-21,2026-11-21", "dates in order"),
            ("2026-12-01", "2026-12-04", "export cutoff"),
            ("booked,899.95", "cancelled,899.95", "original booked event"),
        ]:
            with self.subTest(reason=reason):
                self.assertIn(old, original)
                self.bookings.write_text(original.replace(old, new), encoding="utf-8")
                self.refused(reason)

    def test_empty_cohort_never_implies_ready(self):
        for path in (self.requests, self.bookings):
            path.write_text(path.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
        self.modify(request_rows=0, booking_rows=0)
        self.assertEqual(self.read("--require-ready", expected=5)["summary"]["status"], "empty")

    def test_unfinished_windows_and_boundary_days(self):
        self.modify(window_days=8)
        s = self.read("--require-ready", expected=5)["summary"]
        self.assertEqual((s["status"], s["pending"], s["eligible"]), ("provisional", 1, 5))
        self.modify(window_days=1)
        self.assertEqual(self.read()["summary"]["booked"], 4)
        self.modify(window_days=0)
        self.assertEqual(self.read()["summary"]["late"], 3)
        self.modify(through="2026-12-04")
        self.refused("completed UTC day")

    def test_replayed_events_and_out_of_order_export_count_once(self):
        before = self.read()["summary"]
        header, *rows = self.bookings.read_text(encoding="utf-8").splitlines()
        self.bookings.write_text("\n".join([header, *reversed(rows), rows[0]]), encoding="utf-8")
        self.modify(booking_rows=8)
        self.assertEqual(self.read()["summary"], dict(before, duplicate_events=1))

    def test_untrusted_input_does_not_become_markup_or_spreadsheet_formulas(self):
        self.modify(question="<script>alert('copy')</script>")
        self.read("--out", "out/check")
        markup = (self.root / "out/check/report.html").read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", markup)
        self.assertNotIn("<script>", markup)
        self.replace(self.requests, ",linkedin,", ",=sum(A1),")
        self.refused("source must be")

    def test_missing_ids_and_case_differences_hold_revenue(self):
        self.replace(self.bookings, "B2,R2,routes-nov", "B2,R2,  ")
        self.replace(self.requests, "R1,2026-11-21,routes-nov", "R1,2026-11-21,Routes-Nov")
        s = self.read()["summary"]
        self.assertEqual((s["held_cents"], s["matched_cents"]), (349995, 0))

    def test_handoff_files_are_consistent_repeatable_and_protected(self):
        out = self.root / "out/review"
        result = self.read("--out", "out/review")
        self.assertEqual(json.loads((out / "report.json").read_text(encoding="utf-8")), result)
        with (out / "worklist.csv").open(encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(sum(int(row["booked_cents"]) for row in rows), 349995)
        html = (out / "report.html").read_text(encoding="utf-8")
        for excerpt in ("$2,149.95", "$1,350.00", "Fictional example", "Q-0002", "R4", "Monday morning"):
            self.assertIn(excerpt, html)
        self.assertEqual(self.read("--out", "out/review"), result)
        (out / "report.html").write_text("client copy", encoding="utf-8")
        self.command("campaign", "routes-nov", "--out", "out/review", expected=1)
        self.assertEqual((out / "report.html").read_text(encoding="utf-8"), "client copy")
        for path in ("out", "queue/test", "../escape"):
            self.command("campaign", "routes-nov", "--out", path, expected=1)

    def test_interrupted_handoff_never_leaves_a_partial_report(self):
        original = campaign_output.atomic_write

        def interrupt(path, text):
            if path.name == "report.html":
                raise OSError("simulated failure")
            original(path, text)

        with patch.object(campaign_output, "atomic_write", side_effect=interrupt):
            self.command("campaign", "routes-nov", "--out", "out/partial", expected=1)
        self.assertEqual(list((self.root / "out/partial").glob("*")), [])
        self.read("--out", "out/partial")
        self.assertTrue((self.root / "out/partial/report.html").is_file())
