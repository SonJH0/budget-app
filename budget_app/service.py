"""화면 출력과 파일 형식에 의존하지 않는 업무 규칙."""
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

from .csv_io import export_csv, sorted_import
from .models import (BudgetError, Filters, Summary, Transaction, category_name,
                     check_month, positive, split_tags)
from .repository import Repository


class BudgetService:
    def __init__(self, repo: Repository) -> None:
        self.repo = repo
        self.categories = repo.load_categories()

    def require_category(self, name: str) -> str:
        name = category_name(name)
        if name not in self.categories:
            raise BudgetError(f"미등록 카테고리 {name!r}", "category list로 확인하거나 category add로 등록하세요.")
        return name

    def change_category(self, action: str, name: str) -> None:
        name = category_name(name)
        updated = self.categories.copy()
        if action == "add":
            if name in updated:
                raise BudgetError("이미 등록된 카테고리입니다.", "다른 이름을 입력하세요.")
            updated.add(name)
        else:
            self.require_category(name)
            if any(tx.category == name for tx in self.repo.iter_transactions()):
                raise BudgetError("사용 중인 카테고리입니다.", "해당 거래의 카테고리를 먼저 변경하세요.")
            if len(updated) == 1:
                raise BudgetError("마지막 카테고리입니다.", "다른 카테고리를 하나 추가하세요.")
            updated.remove(name)
        self.repo.save_categories(updated)
        self.categories = updated

    def add(self, date: str, kind: str, category: str, amount: int,
            memo: str, tags: str) -> Transaction:
        tx = Transaction(date, kind, self.require_category(category), amount, memo, split_tags(tags))
        self.repo.insert([tx])
        return tx

    def update(self, tx_id: str, changes: dict[str, Any]) -> Transaction:
        original = self.repo.find(tx_id)
        if not changes:
            raise BudgetError("수정할 항목이 없습니다.", "-amount 5000처럼 바꿀 값을 지정하세요.")
        fields = changes.copy()
        if "amount" in fields:
            fields["amount"] = positive(fields["amount"])
        if "category" in fields:
            fields["category"] = self.require_category(fields["category"])
        if "tags" in fields:
            fields["tags"] = split_tags(fields["tags"])
        updated = replace(original, **fields)
        self.repo.rewrite(tx_id, updated, date_changed=original.date != updated.date)
        return updated

    def delete(self, tx_id: str) -> None:
        self.repo.rewrite(tx_id, None)

    def search(self, filters: Filters) -> Iterator[Transaction]:
        if filters.category is not None:
            filters = replace(filters, category=self.require_category(filters.category))
        for tx in self.repo.iter_transactions():
            if filters.matches(tx):
                yield tx

    def set_budget(self, month: str, amount: int) -> None:
        budgets = self.repo.load_budgets()
        budgets[check_month(month)] = positive(amount)
        self.repo.save_budgets(budgets)

    def get_budget(self, month: str) -> int | None:
        return self.repo.load_budgets().get(check_month(month))

    def summary(self, month: str) -> Summary:
        result = Summary(budget=self.get_budget(month))
        for tx in self.search(Filters(month=month)):
            if tx.type == "income":
                result.income += tx.amount
            else:
                result.expense += tx.amount
                totals = result.by_category
                totals[tx.category] = totals.get(tx.category, 0) + tx.amount
        return result

    def import_file(self, path: Path) -> int:
        return sorted_import(self.repo, path, self.categories)

    def export_file(self, path: Path, filters: Filters) -> int:
        if not filters.month and not (filters.start and filters.end):
            raise BudgetError("내보낼 기간이 부족합니다.", "-month 또는 -from과 -to를 함께 지정하세요.")
        return export_csv(path, self.search(filters))
