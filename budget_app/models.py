"""입력 경로에 관계없이 동일한 거래 규칙을 사용한다."""
from dataclasses import dataclass, field
from datetime import date
import re
from uuid import uuid4


class BudgetError(ValueError):
    def __init__(self, reason: str, hint: str) -> None:
        self.hint = hint
        super().__init__(reason)


def check_date(value: str) -> str:
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        date.fromisoformat(value)
    except ValueError:
        raise BudgetError(f"잘못된 날짜 {value!r}", "실제 날짜를 2026-12-05처럼 입력하세요.") from None
    return value


def check_month(value: str) -> str:
    try:
        check_date(value + "-01")
    except BudgetError:
        raise BudgetError(f"잘못된 월 {value!r}", "2026-12처럼 연도와 월을 입력하세요.") from None
    return value


def positive(value: str | int, label: str = "금액") -> int:
    digits = str(value).strip()
    if not re.fullmatch("[0-9]+", digits):
        raise BudgetError(f"{label} 형식 오류", "쉼표나 소수점 없이 양의 정수로 입력하세요.")
    try:
        number = int(digits)
    except ValueError:
        raise BudgetError(f"{label}이 너무 깁니다.", "자릿수를 확인하세요.") from None
    if number <= 0:
        raise BudgetError(f"{label}은 0보다 커야 합니다.", "1 이상의 정수를 입력하세요.")
    return number


def check_type(value: str) -> str:
    if value not in ("income", "expense"):
        raise BudgetError("거래 유형 오류", "수입은 income, 지출은 expense로 입력하세요.")
    return value


def category_name(value: str) -> str:
    if not value.strip() or not value.strip().isprintable():
        raise BudgetError("카테고리 이름 오류", "빈칸이나 줄바꿈 없이 이름을 입력하세요.")
    return value.strip()


def split_tags(value: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(tag.strip() for tag in value.split(",") if tag.strip()))


@dataclass(frozen=True)
class Transaction:
    date: str
    type: str
    category: str
    amount: int
    memo: str = ""
    tags: tuple[str, ...] = ()
    id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self) -> None:
        check_date(self.date)
        check_type(self.type)
        if category_name(self.category) != self.category:
            raise ValueError("카테고리 앞뒤 공백")
        if type(self.amount) is not int or self.amount <= 0:
            raise BudgetError("잘못된 금액", "양의 정수로 입력하세요.")
        if not isinstance(self.id, str) or not self.id.strip() or not isinstance(self.memo, str):
            raise ValueError("id 또는 메모 오류")
        if not isinstance(self.tags, tuple) or not all(isinstance(t, str) for t in self.tags):
            raise ValueError("태그 형식 오류")


@dataclass(frozen=True)
class Filters:
    start: str | None = None
    end: str | None = None
    category: str | None = None
    type: str | None = None
    q: str | None = None
    tag: str | None = None
    month: str | None = None

    def __post_init__(self) -> None:
        if self.month is not None:
            check_month(self.month)
        if self.start is not None:
            check_date(self.start)
        if self.end is not None:
            check_date(self.end)
        if self.start and self.end and self.start > self.end:
            raise BudgetError("시작일이 종료일보다 늦습니다.", "-from과 -to 순서를 확인하세요.")
        if self.type is not None:
            check_type(self.type)

    def matches(self, tx: Transaction) -> bool:
        return (
            (self.month is None or tx.date[:7] == self.month)
            and (self.start is None or tx.date >= self.start)
            and (self.end is None or tx.date <= self.end)
            and (self.category is None or tx.category == self.category)
            and (self.type is None or tx.type == self.type)
            and (self.q is None or self.q.casefold() in tx.memo.casefold())
            and (self.tag is None or self.tag in tx.tags)
        )


@dataclass
class Summary:
    income: int = 0
    expense: int = 0
    by_category: dict[str, int] = field(default_factory=dict)
    budget: int | None = None

    @property
    def balance(self) -> int:
        return self.income - self.expense
