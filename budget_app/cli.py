"""터미널 입력, 도움말, 결과 출력, 공통 예외 처리."""
import argparse
from collections.abc import Callable, Iterable
import csv
from decimal import Decimal
from functools import wraps
from itertools import islice
from pathlib import Path
import sys
from typing import Any, ParamSpec, TypeVar

from .models import (BudgetError, Filters, Summary, Transaction, check_date,
                     check_month, check_type, positive)
from .repository import Repository, data_lock
from .service import BudgetService

P = ParamSpec("P")
T = TypeVar("T")


def handle_errors(func: Callable[P, int]) -> Callable[P, int]:
    """모든 명령의 실행 오류를 원인, 해결 힌트, 종료 코드로 바꾼다."""
    @wraps(func)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return func(*args, **kwargs)
        except BudgetError as exc:
            reason, hint = str(exc), exc.hint
        except (KeyboardInterrupt, EOFError):
            reason, hint = "입력이 중단되었습니다.", "명령을 다시 실행하세요."
        except UnicodeError:
            reason, hint = "문자 인코딩 오류", "파일과 터미널의 UTF-8 설정을 확인하세요."
        except csv.Error as exc:
            reason, hint = f"CSV 형식 오류 ({exc})", "따옴표와 열 구분을 확인하세요."
        except OSError as exc:
            reason, hint = f"파일 처리 실패 ({exc})", "경로, 권한, 여유 공간과 파일 사용 여부를 확인하세요."
        except Exception as exc:
            reason, hint = f"처리 실패 ({exc})", "입력과 저장 파일을 확인하고 -help를 참고하세요."
        print(f"오류 · {reason}\n해결 · {hint}", file=sys.stderr)
        return 1
    return wrapped


class Parser(argparse.ArgumentParser):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs, add_help=False, allow_abbrev=False)
        self.add_argument("-h", "-help", "--help", action="help", help="사용 방법")
        self.add_argument("-data-dir", "--data-dir", type=Path, metavar="DIR",
                          default=argparse.SUPPRESS, help="저장 폴더 (기본 ./data)")

    def error(self, message: str) -> None:
        self.exit(2, f"입력 오류 · {message}\n해결 · {self.prog} -help 로 필요한 옵션을 확인하세요.\n")

    def option(self, name: str, help_text: str, **kwargs: Any) -> None:
        self.add_argument("-" + name, "--" + name, help=help_text, **kwargs)


def add_period(parser: Parser) -> None:
    parser.option("from", "시작일 포함", dest="start", metavar="YYYY-MM-DD")
    parser.option("to", "종료일 포함", dest="end", metavar="YYYY-MM-DD")


def build_parser() -> Parser:
    root = Parser(prog="python -m budget_app", description="나만의 용돈 기입장 · 원 단위")
    commands = root.add_subparsers(dest="command", required=True, title="명령")
    commands.add_parser("add", help="대화형 거래 추가",
                        description="날짜, 유형, 카테고리, 금액, 메모, 태그 순으로 입력합니다.")
    listing = commands.add_parser("list", help="최근 거래 조회")
    listing.option("limit", "표시할 건수 (기본 10)", default="10")
    search = commands.add_parser("search", help="조건을 모두 만족하는 거래 검색")
    add_period(search)
    search.option("category", "등록된 이름")
    search.option("type", "income 또는 expense")
    search.option("q", "메모에 포함된 단어")
    search.option("tag", "정확히 일치하는 태그")
    summary = commands.add_parser("summary", help="월별 결산")
    summary.option("month", "연월 YYYY-MM", required=True)
    summary.option("top", "지출 순위 개수 (기본 5)", default="5")

    budget = commands.add_parser("budget", help="월별 예산 설정과 조회")
    actions = budget.add_subparsers(dest="action", required=True)
    for action, label in (("set", "예산 설정"), ("get", "예산 조회")):
        sub = actions.add_parser(action, help=label)
        sub.option("month", "연월 YYYY-MM (생략 시 질문)")
        if action == "set":
            sub.option("amount", "예산 금액 (원, 생략 시 질문)")

    category = commands.add_parser("category", help="카테고리 관리")
    actions = category.add_subparsers(dest="action", required=True)
    actions.add_parser("list", help="목록 조회")
    for action, label in (("add", "추가"), ("remove", "삭제")):
        sub = actions.add_parser(action, help=label)
        sub.add_argument("name", nargs="?", help="이름 (생략 시 질문)")
        sub.option("name", "이름을 옵션으로 전달", dest="named")

    update = commands.add_parser("update", help="옵션으로 선택한 필드만 수정")
    update.option("id", "전체 거래 id", required=True)
    for name, label in (("date", "YYYY-MM-DD"), ("type", "income 또는 expense"),
                        ("category", "카테고리"), ("amount", "금액"),
                        ("memo", "메모"), ("tags", "쉼표로 구분한 태그")):
        update.option(name, label)
    delete = commands.add_parser("delete", help="거래 한 건 삭제")
    delete.option("id", "전체 거래 id", required=True)
    incoming = commands.add_parser("import", help="CSV 일괄 등록")
    incoming.option("from", "UTF-8 CSV 파일", dest="source", type=Path, required=True)
    outgoing = commands.add_parser("export", help="CSV 내보내기",
                                   description="-month 또는 -from과 -to 한 쌍을 지정하세요.")
    outgoing.option("out", "저장할 CSV 파일", type=Path, required=True)
    outgoing.option("month", "연월 YYYY-MM")
    add_period(outgoing)
    return root


def ask(label: str, validate: Callable[[str], T]) -> T:
    while True:
        try:
            return validate(input(label + " > ").strip())
        except BudgetError as exc:
            print(f"입력 오류 · {exc}  해결 · {exc.hint}", file=sys.stderr)


def interactive_add(service: BudgetService) -> None:
    day = ask("날짜 (YYYY-MM-DD)", check_date)
    kind = ask("유형 (수입 income / 지출 expense)", check_type)
    print("등록 목록 · " + ", ".join(sorted(service.categories)))
    category = ask("카테고리", service.require_category)
    amount = ask("금액 (원)", positive)
    memo = input("메모 (선택) > ")
    tags = input("태그 (선택, 쉼표 구분) > ")
    tx = service.add(day, kind, category, amount, memo, tags)
    print(f"저장 성공 · id={tx.id}")


def manage_budget(args: argparse.Namespace, service: BudgetService) -> None:
    """옵션으로 전달한 값은 검사하고, 빠진 값만 대화형으로 받는다."""
    month = check_month(args.month) if args.month is not None else ask("예산 월 (YYYY-MM)", check_month)
    if args.action == "set":
        amount = positive(args.amount) if args.amount is not None else ask("예산 금액 (원)", positive)
        service.set_budget(month, amount)
        print("예산 저장 성공")
    saved = service.get_budget(month)
    print(f"{month} 예산 {saved:,}원" if saved is not None else f"{month} 예산 미설정")


def show_items(items: Iterable[Transaction]) -> None:
    count = 0
    for count, tx in enumerate(items, 1):
        kind = "수입 +" if tx.type == "income" else "지출 -"
        print(f"{tx.date}  {kind}{tx.amount:,}원  {tx.category}  id={tx.id}")
        if tx.memo or tx.tags:
            tags = " ".join("#" + tag for tag in tx.tags)
            print(f"  {tx.memo}  {tags}".rstrip())
    print(f"표시 {count}건" if count else "데이터 없음")


def show_summary(month: str, result: Summary, top: int) -> None:
    print(f"[{month} 월별 요약]")
    if not (result.income or result.expense):
        print("데이터 없음")
    print(f"총수입 {result.income:,}원 | 총지출 {result.expense:,}원 | 잔액 {result.balance:,}원")
    if result.budget is not None:
        rate = Decimal(result.expense) * 100 / result.budget
        print(f"예산 {result.budget:,}원 | 사용률 {rate:.1f}%")
        remaining = result.budget - result.expense
        if remaining < 0:
            print(f"경고 · 예산 초과 {-remaining:,}원")
        else:
            print(f"남은 예산 {remaining:,}원")
    else:
        print("예산 미설정")
    print(f"카테고리별 지출 TOP {top}")
    ranking = sorted(result.by_category.items(), key=lambda pair: (-pair[1], pair[0]))
    if not ranking:
        print("지출 없음")
    for rank, (name, amount) in enumerate(ranking[:top], 1):
        print(f"{rank}. {name}  {amount:,}원")


def dispatch(args: argparse.Namespace, service: BudgetService) -> None:
    cmd = args.command
    if cmd == "add":
        interactive_add(service)
    elif cmd == "list":
        show_items(islice(service.search(Filters()), positive(args.limit, "건수")))
    elif cmd == "search":
        show_items(service.search(Filters(args.start, args.end, args.category, args.type, args.q, args.tag)))
    elif cmd == "summary":
        top = positive(args.top, "순위")
        show_summary(args.month, service.summary(args.month), top)
    elif cmd == "budget":
        manage_budget(args, service)
    elif cmd == "category":
        if args.action == "list":
            print("등록 목록 · " + ", ".join(sorted(service.categories)))
        else:
            if args.named is not None and args.name is not None:
                raise BudgetError("이름 중복 입력", "이름을 한 번만 입력하세요.")
            name = args.named if args.named is not None else args.name
            if name is None:
                name = input("카테고리 이름 > ")
            service.change_category(args.action, name)
            print("카테고리 추가 성공" if args.action == "add" else "카테고리 삭제 성공", name)
    elif cmd == "update":
        keys = ("date", "type", "category", "amount", "memo", "tags")
        changes = {key: vars(args)[key] for key in keys if vars(args)[key] is not None}
        tx = service.update(args.id, changes)
        print(f"수정 성공 · id={tx.id}")
    elif cmd == "delete":
        service.delete(args.id)
        print(f"삭제 성공 · id={args.id}")
    elif cmd == "import":
        print(f"가져오기 완료 · {service.import_file(args.source)}건")
    elif cmd == "export":
        filters = Filters(start=args.start, end=args.end, month=args.month)
        count = service.export_file(args.out, filters)
        print(f"내보내기 완료 · {count}건 · {args.out}")


@handle_errors
def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    folder = getattr(args, "data_dir", Path("data"))
    with data_lock(folder):
        dispatch(args, BudgetService(Repository(folder)))
    return 0
