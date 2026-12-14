"""CSV는 교환용이다. 가져올 때 일정량씩 임시 정렬한 뒤 합친다."""
import csv
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory

from .models import BudgetError, Transaction, positive, split_tags
from .repository import (Repository, atomic_writer, decode_transaction,
                         newest_first, read_rows, write_rows)

COLUMNS = ("date", "type", "category", "amount", "memo", "tags")
CHUNK_SIZE = 1000


def read_csv(path: Path, categories: set[str]) -> Iterator[Transaction]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        header = reader.fieldnames or []
        if (len(header) != len(set(header)) or not set(COLUMNS[:4]) <= set(header)
                or set(header) - set(COLUMNS)):
            raise BudgetError("CSV 헤더 오류", "date,type,category,amount,memo,tags 순서를 권장합니다. 뒤 두 열은 선택입니다.")
        for row in reader:
            try:
                if None in row or any(row[key] is None for key in COLUMNS[:4]):
                    raise BudgetError("열 개수 오류", "쉼표가 있는 값은 큰따옴표로 감싸세요.")
                name = row["category"].strip()
                if name not in categories:
                    raise BudgetError(f"미등록 카테고리 {name!r}", "먼저 category add로 등록하세요.")
                yield Transaction(row["date"].strip(), row["type"].strip(), name,
                                  positive(row["amount"]), row.get("memo") or "",
                                  split_tags(row.get("tags") or ""))
            except BudgetError as exc:
                raise BudgetError(f"CSV {reader.line_num}행 오류 · {exc}", exc.hint) from exc


def sorted_import(repo: Repository, path: Path, categories: set[str]) -> int:
    # 각 단계에 최대 한 파일만 둔다. 같은 크기의 두 묶음이 생길 때마다 병합한다.
    count = 0
    with TemporaryDirectory(dir=repo.folder, prefix=".budget-sort-") as tmp:
        levels: dict[int, Path] = {}
        rows = read_csv(path, categories)
        while batch := list(islice(rows, CHUNK_SIZE)):
            count += len(batch)
            batch.reverse()  # 같은 날짜라면 CSV의 뒤쪽 행을 먼저 표시
            batch.sort(key=lambda tx: tx.date, reverse=True)
            part = Path(tmp) / f"{count}-0.jsonl"
            write_rows(part, (asdict(tx) for tx in batch))
            level = 0
            while level in levels:
                older = levels.pop(level)
                combined = Path(tmp) / f"{count}-{level + 1}.jsonl"
                merged = newest_first(read_rows(part, decode_transaction),
                                      read_rows(older, decode_transaction))
                write_rows(combined, (asdict(tx) for tx in merged))
                part.unlink()
                older.unlink()
                part = combined
                level += 1
            levels[level] = part
        if count:
            streams = [read_rows(levels[i], decode_transaction) for i in sorted(levels)]
            repo.insert(newest_first(*streams))
    return count


def export_csv(path: Path, items: Iterable[Transaction]) -> int:
    if path.suffix.lower() != ".csv" or path.is_symlink():
        raise BudgetError("출력 경로 오류", "일반 파일 이름으로 지정하세요. 예: report.csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with atomic_writer(path) as out:
        writer = csv.writer(out)
        writer.writerow(COLUMNS)
        for tx in items:
            writer.writerow((tx.date, tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)))
            count += 1
    return count
