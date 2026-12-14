"""문제가 발생해도 저장 전 파일이 보존되는지 바이트 단위로 비교한다."""
import csv
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from budget_app.models import BudgetError, Filters
from budget_app.repository import Repository, data_lock
from budget_app.service import BudgetService


class SafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = Repository(self.root)
        self.service = BudgetService(self.repo)
        self.file = self.repo.transactions
        self.source = self.root / "sample.csv"
        self.tx = self.service.add("2026-12-05", "expense", "food", 8500, "점심", "친구,학교")
        self.before = self.file.read_bytes()

    def test_bom_and_optional_columns(self) -> None:
        self.source.write_text("date,type,category,amount\n2026-12-06,income,salary,5000\n",
                               encoding="utf-8-sig")
        self.assertEqual(self.service.import_file(self.source), 1)
        tx = next(self.repo.iter_transactions())
        self.assertEqual((tx.memo, tx.tags), ("", ()))

    def test_bad_csv_after_valid_chunk(self) -> None:
        header = "date,type,category,amount\n"
        good = "2026-12-07,expense,food,1000\n"
        for bad in ("2026-12-08,expense,unknown,1000", "2026-02-30,income,etc,1",
                    "2026-12-02,income,etc,0", "2026-12-03,other,etc,1",
                    "2026-12-04,income,etc,1,extra", "2026-12-04,income"):
            self.source.write_text(header + good + bad, encoding="utf-8")
            with patch("budget_app.csv_io.CHUNK_SIZE", 1):
                with self.assertRaisesRegex(BudgetError, "3행"):
                    self.service.import_file(self.source)
            self.assertEqual(self.file.read_bytes(), self.before)
            self.assertFalse(list(self.root.glob(".budget-sort-*")))

    def test_bad_headers_and_encoding(self) -> None:
        for data in (b"", b"date,amount\n", b"date,type,category,amount,amount\n",
                     b"date,type,category,amount,other\n", b"\xff\xff\xff",
                     b'date,type,category,amount\n"unterminated'):
            self.source.write_bytes(data)
            with self.assertRaises((BudgetError, UnicodeError, csv.Error)):
                self.service.import_file(self.source)
            self.assertEqual(self.file.read_bytes(), self.before)

    def test_external_merge_order(self) -> None:
        dates = [f"2026-12-{i % 9 + 1:02}" for i in range(31)]
        lines = [f"{day},expense,etc,1,{i}" for i, day in enumerate(dates)]
        self.source.write_text("date,type,category,amount,memo\n" + "\n".join(lines), encoding="utf-8")
        with patch("budget_app.csv_io.CHUNK_SIZE", 3):
            self.assertEqual(self.service.import_file(self.source), len(dates))
        actual = [(tx.date, tx.memo) for tx in self.repo.iter_transactions()]
        expected = [(day, str(i)) for i, day in reversed(list(enumerate(dates)))]
        expected.append((self.tx.date, self.tx.memo))
        self.assertEqual(actual, sorted(expected, key=lambda pair: pair[0], reverse=True))
        self.assertFalse(list(self.root.glob(".budget-sort-*")))

    def test_streaming_stops_at_limit(self) -> None:
        # 2행을 해석하려 하면 실패한다. 첫 건만 요청할 때는 2행을 건드리지 않는다.
        self.file.write_bytes(self.before + b"{broken}\n")
        result = self.service.search(Filters(category="food"))
        self.assertEqual(list(islice(result, 1)), [self.tx])
        with self.assertRaisesRegex(BudgetError, "2행"):
            next(result)

    def test_corruption_blocks_rewrite_and_export(self) -> None:
        broken = self.before + b"{broken}\n"
        self.file.write_bytes(broken)
        self.source.write_bytes(b"original")
        with self.assertRaises(BudgetError):
            self.service.delete(self.tx.id)
        with self.assertRaises(BudgetError):
            self.service.export_file(self.source, Filters(month="2026-12"))
        self.assertEqual(self.file.read_bytes(), broken)
        self.assertEqual(self.source.read_bytes(), b"original")

    def test_failed_replace_keeps_original(self) -> None:
        with patch("budget_app.repository.os.replace", side_effect=PermissionError("busy")):
            with self.assertRaises(PermissionError):
                self.service.update(self.tx.id, {"amount": "999"})
        self.assertEqual(self.file.read_bytes(), self.before)
        self.assertFalse(list(self.root.glob(".budget-*.tmp")))

    def test_duplicate_id_blocks_deletion(self) -> None:
        self.file.write_bytes(self.before * 2)
        with self.assertRaisesRegex(BudgetError, "중복"):
            self.service.delete(self.tx.id)
        self.assertEqual(self.file.read_bytes(), self.before * 2)

    def test_lock_released_after_failure(self) -> None:
        with data_lock(self.root):
            with self.assertRaises(BudgetError):
                with data_lock(self.root):
                    self.fail("이미 사용 중인 데이터 폴더")
        with data_lock(self.root):
            self.assertEqual(self.file.read_bytes(), self.before)
