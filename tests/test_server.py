"""Unit tests for Shorts Studio server, activity log, locking, and external sync."""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import seed
import server


def _future_ts(minutes: int) -> str:
    return (datetime.now() + timedelta(minutes=minutes)).isoformat(timespec="seconds")


class ShortsStudioTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.data_dir = self.tmp_dir / "data"
        self.rec_dir = self.tmp_dir / "recordings"
        self.ren_dir = self.tmp_dir / "renders"
        self.rec_dir.mkdir(parents=True, exist_ok=True)
        self.ren_dir.mkdir(parents=True, exist_ok=True)
        server.configure_paths(
            data_dir=self.data_dir,
            recordings_dir=self.rec_dir,
            renders_dir=self.ren_dir,
        )
        seed.seed_demo_library(server.DB_PATH)

    def tearDown(self):
        self._tmp.cleanup()

    def test_seed_and_reconcile_backfill(self):
        db = server.reconcile_and_enrich_db(server.read_db())
        scripts = db["scripts"]
        self.assertEqual(len(scripts), 10)
        for s in scripts:
            self.assertTrue(s.get("last_updated_at"), s["id"])
            self.assertTrue(s.get("activity_log"), s["id"])
            self.assertIsNotNone(s.get("last_activity"), s["id"])
            self.assertEqual(
                server._norm_ts(s["last_updated_at"]),
                server._norm_ts(s["last_activity"]["at"]),
                s["id"],
            )

    def test_external_disk_ai_edit_detection(self):
        db = server.reconcile_and_enrich_db(server.read_db())
        s5_before = next(s for s in db["scripts"] if s["number"] == 5)
        old_count = len(s5_before["activity_log"])

        raw_db = server.read_db()
        t5 = next(s for s in raw_db["scripts"] if s["number"] == 5)
        edit_ts = _future_ts(5)
        t5["edited_videos"].insert(0, {
            "path": str(self.ren_dir / "s05-cut-v1.mp4"),
            "filename": "s05-cut-v1.mp4",
            "style": "linen",
            "size_mb": 14.2,
            "gate_status": "PASS",
            "linked_at": edit_ts,
        })
        t5["status"] = "ready_to_post"
        server.write_db(raw_db)

        db2 = server.reconcile_and_enrich_db(server.read_db())
        s5_after = next(s for s in db2["scripts"] if s["number"] == 5)
        self.assertEqual(len(s5_after["activity_log"]), old_count + 2)
        self.assertEqual(s5_after["last_updated_at"], edit_ts)
        self.assertEqual(s5_after["latest_edit_at"], edit_ts)
        self.assertEqual(s5_after["status_timestamps"]["ready_to_post"], edit_ts)

    def test_external_edit_preserved_before_api_mutation(self):
        server.reconcile_and_enrich_db(server.read_db())

        # External AI edits library.json directly on disk
        raw_db = server.read_db()
        t6 = next(s for s in raw_db["scripts"] if s["number"] == 6)
        ext_ts = _future_ts(6)
        api_ts = _future_ts(7)
        t6["title"] = "Updated Title On Disk"
        t6["updated_at"] = ext_ts
        server.write_db(raw_db)

        # User immediately edits notes without refreshing first
        with server.DB_LOCK, server.ACTIVITY_LOCK:
            db_m = server.read_db()
            target = next(s for s in db_m["scripts"] if s["number"] == 6)
            store = server._read_activity_unlocked()
            pre_dirty = server._reconcile_single_unlocked(store, target)
            self.assertTrue(pre_dirty)
            target["notes"] = "Looks sharp!"
            target["updated_at"] = api_ts
            target["last_updated_at"] = api_ts
            server.write_db(db_m)
            en = server._commit_script_events_unlocked(store, target, [
                server._mk_event(api_ts, "script_edited", "Notes updated", actor="you", detail="Looks sharp!", source="api")
            ], pre_dirty=pre_dirty)

        summaries = [e["summary"] for e in en["activity_log"][:2]]
        self.assertEqual(summaries, ["Notes updated", "Record updated"])

    def test_oldest_tie_breaking_uses_monotonic_seq(self):
        db = server.reconcile_and_enrich_db(server.read_db())
        s1 = next(s for s in db["scripts"] if s["number"] == 1)
        asc = sorted(s1["activity_log"], key=lambda x: (server._norm_ts(x.get("at")), server._ev_seq(x)))
        self.assertEqual(asc[0]["type"], "created")
        self.assertEqual(asc[-1]["to_status"], "ready_to_post")
        self.assertEqual(asc[-2]["type"], "edited_updated")

    def test_utc_timestamp_normalization(self):
        # Compute local 14:30 expressed in UTC 'Z' so test is timezone-agnostic (CI UTC or local EST/PST)
        earlier_utc = datetime(2026, 12, 1, 14, 30, 0).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        snap = {
            "status": "recorded",
            "style": "onyx",
            "raw_path": None,
            "raw_attached_at": None,
            "edited_keys": [],
            "platforms": {},
            "notes": "",
            "updated_at": "2026-12-01T10:00:00",
        }
        s_mix = {
            "status": "ready_to_post",
            "style": "onyx",
            "notes": "",
            "updated_at": "2026-12-01T10:00:00",
            "edited_videos": [
                {"path": "/tmp/b.mp4", "filename": "b.mp4", "linked_at": "2026-12-01T15:00:00"},
                {"path": "/tmp/a.mp4", "filename": "a.mp4", "linked_at": earlier_utc},
            ],
        }
        diffs = server._diff_external_changes(s_mix, snap, 0)
        st_ev = next(e for e in diffs if e["type"] == "status_changed")
        self.assertEqual(st_ev["at"], "2026-12-01T15:00:00")

    def test_corrupt_activity_file_creates_backup(self):
        server.ACTIVITY_PATH.write_text("{corrupt json", encoding="utf-8")
        store = server._read_activity_unlocked()
        self.assertEqual(store["events"], {})
        backups = list(self.data_dir.glob("activity.json.corrupt.*"))
        self.assertEqual(len(backups), 1)

    def test_concurrent_locked_writes(self):
        server.reconcile_and_enrich_db(server.read_db())
        errs = []

        def worker(i: int):
            try:
                with server.DB_LOCK, server.ACTIVITY_LOCK:
                    d = server.read_db()
                    st = server._read_activity_unlocked()
                    s = next(x for x in d["scripts"] if x["number"] == 6)
                    pd = server._reconcile_single_unlocked(st, s)
                    s["notes"] = f"concurrent-{i}"
                    server.write_db(d)
                    server._commit_script_events_unlocked(st, s, [
                        server._mk_event(_future_ts(10 + i), "script_edited", "Notes updated", actor="you", source="api")
                    ], pre_dirty=pd)
            except Exception as exc:
                errs.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()

        self.assertEqual(errs, [])
        final_db = server.reconcile_and_enrich_db(server.read_db())
        s6 = next(x for x in final_db["scripts"] if x["number"] == 6)
        self.assertGreaterEqual(len(s6["activity_log"]), 11)


if __name__ == "__main__":
    unittest.main()
