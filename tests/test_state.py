import tempfile
import unittest
from pathlib import Path

from common import Posting
from state import Store


def mk(sid, url="https://example.invalid/1"):
    return Posting("zighang", sid, url, "회사", "제목", "본문", None, None, "", "", None)


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / "sub" / "state.db")
        self.addCleanup(self.store.close)  # 정리는 역순: DB 먼저 닫음

    def test_mark_seen(self):
        self.store.mark_seen([mk("1", "https://example.invalid/1"), mk("2", "https://example.invalid/2")], "2026-11-30")
        self.assertIn("zighang:1", self.store.seen_keys())
        self.assertEqual(self.store.seen_urls(), {"https://example.invalid/1", "https://example.invalid/2"})
        self.store.mark_seen([mk("1", "https://example.invalid/1")], "2026-12-01")  # 중복 허용
        self.assertEqual(len(self.store.seen_keys()), 2)

    def test_next_rid(self):
        self.assertEqual(self.store.next_rid("2026-11-30"), "R-1130-01")
        self.store.save_recommend({"rid": "R-1130-01", "day": "2026-11-30"})
        self.assertEqual(self.store.next_rid("2026-11-30"), "R-1130-02")
        self.assertEqual(self.store.next_rid("2026-12-01"), "R-1201-01")

    def test_next_rid_ignores_passed_rows(self):
        for i in range(1, 5):
            self.store.save_recommend({"rid": f"R-1130-{i:02d}", "day": "2026-11-30"})
        for i in range(1, 126):
            self.store.save_recommend({"rid": f"X-1130-{i:02d}", "day": "2026-11-30"})
        self.assertEqual(self.store.next_rid("2026-11-30"), "R-1130-05")

    def test_mark_seen_urls(self):
        u = "https://example.invalid/recruitment/abc-1"
        self.store.mark_seen_urls([u], "2026-11-30")
        self.assertIn(u, self.store.seen_urls())
        self.assertIn("zighang-miss:abc-1", self.store.seen_keys())

    def test_alt_urls_roundtrip_and_migration(self):
        import sqlite3
        path = Path(self.tmp.name) / "old.db"
        c = sqlite3.connect(str(path))  # 칼럼 추가 전 스키마
        c.execute("CREATE TABLE recommend(rid TEXT PRIMARY KEY, day TEXT, key TEXT, company TEXT, "
                  "title TEXT, url TEXT, origin_url TEXT, deadline TEXT, score INTEGER, "
                  "industry TEXT, role TEXT, employment TEXT, reason TEXT, risks TEXT, body TEXT, "
                  "status TEXT)")
        c.execute("INSERT INTO recommend(rid, day) VALUES ('R-1130-01', '2026-11-30')")
        c.commit()
        c.close()
        s = Store(path)
        self.addCleanup(s.close)
        self.assertEqual(s.get_recommend("R-1130-01")["alt_urls"], [])
        s.save_recommend({"rid": "R-1130-02", "day": "2026-11-30", "alt_urls": ["https://example.invalid/1"],
                          "already_applied_company": True})
        got = s.get_recommend("R-1130-02")
        self.assertEqual(got["alt_urls"], ["https://example.invalid/1"])
        self.assertIs(got["already_applied_company"], True)

    def test_recommend_roundtrip(self):
        row = {"rid": "R-1130-01", "day": "2026-11-30", "key": "zighang:1", "company": "A",
               "title": "T", "url": "u", "origin_url": None, "deadline": "2026-12-10",
               "score": 80, "industry": "금융", "role": "개발", "employment": "정규직",
               "reason": "r", "risks": ["a", "b"], "body": "본문", "status": "new"}
        self.store.save_recommend(row)
        got = self.store.get_recommend("R-1130-01")
        self.assertEqual(got["company"], "A")
        self.assertEqual(got["score"], 80)
        self.assertEqual(got["risks"], ["a", "b"])
        row["score"] = 90
        self.store.save_recommend(row)
        self.assertEqual(self.store.get_recommend("R-1130-01")["score"], 90)
        self.assertEqual(len(self.store.list_day("2026-11-30")), 1)
        self.assertIsNone(self.store.get_recommend("nope"))


class MemoryTest(unittest.TestCase):
    def test_recommended_since_returns_recent_r_rows_newest_first(self):
        with tempfile.TemporaryDirectory() as t:
            store = Store(Path(t) / "state.db")
            self.addCleanup(store.close)
            for rid, day in [("R-1101-01", "2026-11-01"), ("R-1208-01", "2026-12-08"), ("R-1210-01", "2026-12-10"),
                             ("X-1210-01", "2026-12-10")]:
                store.save_recommend({"rid": rid, "day": day, "key": rid, "company": "가나", "title": "채용"})
            self.assertEqual([r["rid"] for r in store.recommended_since("2026-12-01")], ["R-1210-01", "R-1208-01"])
            store.close()


if __name__ == "__main__":
    unittest.main()
