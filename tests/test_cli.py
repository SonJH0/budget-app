"""화면에 보이는 결과와 디스크에 남는 값을 함께 확인한다."""
import csv
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from budget_app.cli import main

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample.csv"


class CliTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "내 가계부"
        self.ledger = self.data / "transactions.jsonl"

    def cli(self, *args: str, stdin: str = "", code: int = 0) -> str:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), patch("sys.stdin", io.StringIO(stdin)):
            try:
                actual = main(["-data-dir", str(self.data), *args])
            except SystemExit as exc:
                actual = exc.code
        text = out.getvalue() + err.getvalue()
        self.assertEqual(actual, code, text)
        self.assertNotIn("Traceback", text)
        if code:
            self.assertIn("해결", err.getvalue())
        return text

    def sample(self) -> None:
        self.assertIn("6건", self.cli("import", "--from", str(SAMPLE)))

    def rows(self) -> list[dict]:
        return [json.loads(s) for s in self.ledger.read_text(encoding="utf-8").splitlines()]

    def test_help_for_every_command(self) -> None:
        names = ("", "add", "list", "search", "summary", "budget", "budget set",
                 "budget get", "category", "category add", "category list",
                 "category remove", "update", "delete", "import", "export")
        for name in names:
            with self.subTest(name=name):
                self.assertIn("-help", self.cli(*name.split(), "-help"))
        self.assertFalse(self.data.exists())

    def test_initialize_and_restore_empty_categories(self) -> None:
        self.assertIn("데이터 없음", self.cli("list"))
        self.assertEqual({p.stem for p in self.data.glob("*.jsonl")},
                         {"transactions", "categories", "budgets"})
        (self.data / "categories.jsonl").write_text("", encoding="utf-8")
        self.assertIn("food", self.cli("category", "list"))

    def test_interactive_retry_and_persistence(self) -> None:
        text = self.cli("add", stdin="2026-02-29\n2024-02-29\n수입\nexpense\n없음\nfood\n"
                        "0\n-7\n1.2\n8500\n오늘 점심\n학교, 친구,학교\n")
        tx = self.rows()[0]
        self.assertIn("id=" + tx["id"], text)
        self.assertEqual(text.count("입력 오류"), 6)
        self.assertEqual(tx["tags"], ["학교", "친구"])
        self.assertIn("8,500원", self.cli("list"))

    def test_cancel_before_save(self) -> None:
        self.cli("add", stdin="2026-12-05\nexpense\nfood\n", code=1)
        self.assertEqual(self.ledger.read_bytes(), b"")

    def test_newest_limit_and_default(self) -> None:
        self.sample()
        text = self.cli("list", "--limit", "2")
        self.assertLess(text.index("12-12"), text.index("12-10"))
        self.assertNotIn("12-05", text)
        self.sample()
        self.assertIn("표시 10건", self.cli("list"))
        self.assertEqual(len({row["id"] for row in self.rows()}), 12)

    def test_combined_inclusive_search(self) -> None:
        self.sample()
        text = self.cli("search", "-from", "2026-12-05", "--to", "2026-12-05",
                        "-category", "food", "-type", "expense", "-q", "김치", "-tag", "학교")
        self.assertIn("표시 1건", text)
        self.assertIn("점심, 김치찌개", text)
        self.assertIn("데이터 없음", self.cli("search", "-tag", "학"))
        ordered = self.cli("search", "-tag", "친구")
        self.assertLess(ordered.index("12-10"), ordered.index("12-05"))
        for key, value, count in (("-from", "2026-12-10", 2), ("-to", "2026-12-01", 2),
                                  ("-type", "income", 1), ("-category", "food", 2),
                                  ("-q", "점심", 1), ("-tag", "학교", 3)):
            with self.subTest(key=key):
                self.assertIn(f"표시 {count}건", self.cli("search", key, value))

    def test_summary_budget_and_top(self) -> None:
        self.sample()
        self.cli("budget", "set", "--month", "2026-12", "--amount", "25000")
        self.assertIn("25,000원", self.cli("budget", "get", "-month", "2026-12"))
        result = self.cli("summary", "-month", "2026-12", "-top", "2")
        for token in ("총수입 100,000원", "총지출 28,000원", "잔액 72,000원",
                      "112.0%", "예산 초과 3,000원", "1. food  13,000원", "2. books  12,000원"):
            self.assertIn(token, result)
        self.assertNotIn("transport", result)
        self.cli("budget", "set", "-month", "2026-12", "-amount", "28000")
        equal = self.cli("summary", "--month", "2026-12")
        self.assertIn("100.0%", equal)
        self.assertNotIn("경고", equal)
        self.assertIn("잔액 -2,000원", self.cli("summary", "-month", "2026-11"))

    def test_interactive_budget_and_retries(self) -> None:
        saved = self.cli("budget", "set", stdin="2026-13\n2026-12\n0\n-1\n25000\n")
        self.assertEqual(saved.count("입력 오류"), 3)
        self.assertIn("예산 저장 성공", saved)
        self.assertIn("2026-12 예산 25,000원", self.cli("budget", "get", stdin="2026-12\n"))
        self.assertIn("예산 미설정", self.cli("budget", "get", stdin="2027-01\n"))

    def test_budget_prompts_only_for_missing_fields(self) -> None:
        first = self.cli("budget", "set", "-month", "2026-12", stdin="18000\n")
        self.assertNotIn("예산 월", first)
        self.assertIn("2026-12 예산 18,000원", first)
        second = self.cli("budget", "set", "--amount", "25000", stdin="2026-11\n")
        self.assertNotIn("예산 금액", second)
        self.assertIn("2026-11 예산 25,000원", second)

    def test_cancelled_budget_keeps_previous_value(self) -> None:
        self.cli("budget", "set", "--month", "2026-12", "--amount", "25000")
        before = (self.data / "budgets.jsonl").read_bytes()
        self.cli("budget", "set", stdin="2026-12\n0\n", code=1)
        self.assertEqual((self.data / "budgets.jsonl").read_bytes(), before)

    def test_empty_month(self) -> None:
        self.assertIn("데이터 없음", self.cli("summary", "--month", "2026-01"))
        self.cli("budget", "set", "-month", "2026-01", "-amount", "5000")
        self.assertIn("사용률 0.0%", self.cli("summary", "-month", "2026-01"))

    def test_category_lifecycle(self) -> None:
        self.cli("category", "add", stdin="문구\n")
        self.cli("category", "add", "문구", code=1)
        self.assertIn("문구", self.cli("category", "list"))
        self.cli("category", "remove", "-name", "문구")
        self.assertNotIn("문구", self.cli("category", "list"))
        self.sample()
        self.assertIn("사용 중", self.cli("category", "remove", "food", code=1))
        self.assertIn("food", self.cli("category", "list"))

    def test_update_all_fields_and_delete(self) -> None:
        self.sample()
        key = self.rows()[-1]["id"]
        self.cli("update", "--id", key, "-date", "2027-01-01", "--type", "income",
                 "-category", "salary", "-amount", "6000", "-memo", "일당", "-tags", "주말,알바")
        self.assertEqual(self.rows()[0], dict(id=key, date="2027-01-01", type="income",
                         category="salary", amount=6000, memo="일당", tags=["주말", "알바"]))
        self.cli("update", "-id", key, "-amount", "8000")
        self.assertEqual(self.rows()[0]["memo"], "일당")
        self.cli("delete", "--id", key)
        self.assertEqual(len(self.rows()), 5)
        before = self.ledger.read_bytes()
        for cmd in (("delete", "-id", key), ("update", "-id", key, "-amount", "1")):
            self.assertIn("없는 데이터", self.cli(*cmd, code=1))
        self.assertEqual(before, self.ledger.read_bytes())

    def test_same_day_order_on_edit(self) -> None:
        for memo in ("먼저", "나중"):
            self.cli("add", stdin=f"2026-12-01\nexpense\nfood\n900\n{memo}\n\n")
        self.cli("update", "-id", self.rows()[1]["id"], "-amount", "1000")
        self.assertEqual([row["memo"] for row in self.rows()], ["나중", "먼저"])

    def test_invalid_options_leave_data_intact(self) -> None:
        self.sample()
        before = self.ledger.read_bytes()
        key = self.rows()[0]["id"]
        for args in (f"update -id {key}", f"update -id {key} -date 2026-04-31",
                     f"update -id {key} -category unknown", f"update -id {key} -amount 0",
                     f"update -id {key} -type other", "search -from 2026-12-02 -to 2026-12-01",
                     "summary -month 2026-13", "summary -month 2026-12 -top 0", "list -limit -2",
                     "budget set -month 2026-12 -amount -1", "search -from 2026-1-01"):
            with self.subTest(args=args):
                self.cli(*args.split(), code=1)
                self.assertEqual(before, self.ledger.read_bytes())
        self.cli("delete", code=2)
        self.cli("list", "-wrong", code=2)

    def test_export_month_range_and_reimport(self) -> None:
        self.sample()
        path = self.root / "내보내기.csv"
        self.assertIn("5건", self.cli("export", "-out", str(path), "-month", "2026-12"))
        with path.open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            self.assertEqual(reader.fieldnames, ["date", "type", "category", "amount", "memo", "tags"])
            self.assertEqual(list(reader)[2]["tags"], "학교,친구")
        self.assertIn("1건", self.cli("export", "--out", str(path), "-from", "2026-12-05",
                                      "-to", "2026-12-05"))
        self.cli("import", "-from", str(path))
        self.assertEqual(len(self.rows()), 7)
        self.assertIn("표시 2건", self.cli("search", "-q", "점심, 김치찌개"))

    def test_period_required_and_protect_storage(self) -> None:
        self.sample()
        path = self.root / "결과.csv"
        self.cli("export", "-out", str(path), code=1)
        self.cli("export", "-out", str(path), "-from", "2026-12-01", code=1)
        self.assertFalse(path.exists())
        self.cli("export", "-out", str(self.ledger), "-month", "2026-12", code=1)
        self.assertEqual(len(self.rows()), 6)
