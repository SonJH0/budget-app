"""별도 프로세스로 실행해 종료 코드와 재시작 후의 저장 상태를 확인한다."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class ProcessTest(unittest.TestCase):
    def test_restart_and_exit_codes(self) -> None:
        with TemporaryDirectory() as temp:
            def run(*args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [sys.executable, "-X", "utf8", "-m", "budget_app", *args, "-data-dir", temp],
                    cwd=Path(__file__).resolve().parents[1], input=stdin, encoding="utf-8",
                    capture_output=True, timeout=15,
                )

            added = run("add", stdin="2026-12-05\nexpense\nfood\n8500\n점심\n학교\n")
            self.assertEqual(added.returncode, 0, added.stderr)
            key = added.stdout.split("id=")[1].strip()
            listed = run("list")
            self.assertEqual(listed.returncode, 0, listed.stderr)
            self.assertIn(key, listed.stdout)
            self.assertIn("점심", listed.stdout)
            for code, args in ((1, ["delete", "--id", "unknown"]), (2, ["summary"])):
                result = run(*args)
                self.assertEqual(result.returncode, code)
                self.assertIn("해결", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
