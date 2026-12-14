"""JSONL 파일과 잠금, 원자적 교체, 정렬된 거래 병합."""
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import asdict
from heapq import merge
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TextIO, TypeVar

from .models import BudgetError, Transaction, category_name, check_month, positive

DEFAULTS = ("allowance", "salary", "food", "transport", "rent", "books", "etc")
T = TypeVar("T")


@contextmanager
def data_lock(folder: Path) -> Iterator[None]:
    """같은 폴더에 두 명령이 동시에 쓰는 것을 막는다. 닫히면 OS가 잠금을 푼다."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".budget.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise BudgetError("데이터 폴더 잠금 실패", "다른 실행을 마치고 쓰기 권한을 확인하세요.") from exc
        yield


@contextmanager
def atomic_writer(path: Path) -> Iterator[TextIO]:
    """저장이 모두 끝난 뒤에만 같은 폴더의 원본을 교체한다."""
    temp = NamedTemporaryFile(mode="w", encoding="utf-8", newline="", delete=False,
                              prefix=".budget-", suffix=".tmp", dir=path.parent)
    try:
        with temp:
            yield temp
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def write_rows(path: Path, rows: Iterable[dict]) -> None:
    with atomic_writer(path) as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_rows(path: Path, decode: Callable[[dict], T]) -> Iterator[T]:
    with path.open("r", encoding="utf-8") as source:
        for line_no, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("JSON 객체가 필요합니다.")
                yield decode(row)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise BudgetError(f"{path.name} {line_no}행 오류 ({exc})",
                                  "파일을 백업하고 해당 행의 JSON과 필드를 확인하세요.") from exc


def decode_transaction(row: dict) -> Transaction:
    if "id" not in row or not isinstance(row.get("tags", []), list):
        raise ValueError("id 또는 tags 확인 필요")
    row["tags"] = tuple(row.get("tags", []))
    return Transaction(**row)


def decode_category(row: dict) -> str:
    return category_name(row["name"])


def decode_budget(row: dict) -> tuple[str, int]:
    return check_month(row["month"]), positive(row["amount"])


def newest_first(*streams: Iterable[Transaction]) -> Iterator[Transaction]:
    # 같은 날이면 앞쪽 스트림이 우선이다. 입력 전체를 리스트로 만들지 않는다.
    return merge(*streams, key=lambda tx: tx.date, reverse=True)


class Repository:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.transactions = folder / "transactions.jsonl"
        self.categories = folder / "categories.jsonl"
        self.budgets = folder / "budgets.jsonl"
        for path in (self.transactions, self.categories, self.budgets):
            if not path.exists():
                path.touch(exist_ok=False)
        if not self.load_categories():
            self.save_categories(DEFAULTS)

    def load_categories(self) -> set[str]:
        return set(read_rows(self.categories, decode_category))

    def save_categories(self, names: Iterable[str]) -> None:
        write_rows(self.categories, ({"name": name} for name in sorted(names)))

    def load_budgets(self) -> dict[str, int]:
        return dict(read_rows(self.budgets, decode_budget))

    def save_budgets(self, budgets: dict[str, int]) -> None:
        write_rows(self.budgets, ({"month": key, "amount": budgets[key]} for key in sorted(budgets)))

    def iter_transactions(self) -> Iterator[Transaction]:
        previous = None
        for tx in read_rows(self.transactions, decode_transaction):
            if previous is not None and tx.date > previous:
                raise BudgetError("거래 파일의 날짜 순서가 잘못되었습니다.",
                                  "백업을 확인하고 최신 날짜부터 정렬하세요.")
            previous = tx.date
            yield tx

    def save_transactions(self, items: Iterable[Transaction]) -> None:
        write_rows(self.transactions, (asdict(tx) for tx in items))

    def insert(self, items: Iterable[Transaction]) -> None:
        self.save_transactions(newest_first(items, self.iter_transactions()))

    def find(self, tx_id: str) -> Transaction:
        for tx in self.iter_transactions():
            if tx.id == tx_id:
                return tx
        raise BudgetError(f"없는 데이터 (id={tx_id})", "list 또는 search로 id 전체를 확인하세요.")

    def rewrite(self, tx_id: str, replacement: Transaction | None,
                *, date_changed: bool = False) -> None:
        """날짜가 그대로면 기존 줄에서 교체한다. 삭제할 때는 그 줄만 건너뛴다."""
        def remaining() -> Iterator[Transaction]:
            found = False
            for tx in self.iter_transactions():
                if tx.id == tx_id:
                    if found:
                        raise BudgetError("중복된 거래 id", "백업에서 거래 파일을 복원하세요.")
                    found = True
                    if replacement is not None and not date_changed:
                        yield replacement
                else:
                    yield tx
            if not found:
                raise BudgetError(f"없는 데이터 (id={tx_id})", "list 또는 search로 id를 확인하세요.")

        if replacement is not None and date_changed:
            self.save_transactions(newest_first([replacement], remaining()))
        else:
            self.save_transactions(remaining())
