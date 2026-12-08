"""머지 PR의 영향 범위를 검토할 테스트 자료를 만들고 문서 변경 범위를 검사한다."""
import argparse
import json
import subprocess
from pathlib import Path


PAGES = {
    "대출": [
        ("예약-보관", "예약 도서의 수령 기한을 확인한다.",
         "일반 도서와 희귀본은 수령 통지 후 24시간 동안 보관한다. [출처: 대출 규격 v1 §1]"),
        ("대기자-안내", "대기자에게 언제 수령을 안내하는지 확인한다.",
         "수령 통지 24시간 뒤에도 미수령이면 다음 대기자에게 안내한다. "
         "예약자가 먼저 취소하면 즉시 안내한다. [출처: 대출 규격 v1 §1·2]"),
        ("수령-장소", "수령 장소와 기한을 어디서 확인하는지 안내한다.",
         "수령 장소는 통지에 적힌 분관이다. [출처: 대출 규격 v1 §3]\n\n"
         "기한은 [예약 보관](예약-보관.md)에서 확인한다."),
    ],
    "상담": [
        ("순번-문의", "예약자가 책을 찾지 않았을 때 대기자에게 어떻게 답하는지 확인한다.",
         "예약자가 취소하지 않고 수령 통지 후 이틀이 지났다면 도서 종류와 관계없이 "
         "다음 대기자에게 수령 차례가 넘어갔다고 답한다. [출처: 대출 규격 v1 §1·2]"),
        ("좌석-예약", "예약 좌석의 사용 기한을 확인한다.",
         "좌석은 배정 통지 후 24시간 동안 사용할 수 있다. [출처: 열람실 규격 §1]"),
    ],
}


def commit(root, message):
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", "commit", "-qm", message], cwd=root, check=True)


CASES = ("policy", "stale-index", "log-only")
HOLD = "knowledge/대출/예약-보관.md"
LOAN_INDEX = "knowledge/대출/_index.md"


def write_pages(wiki, pages_by_domain, case=None, *, sections=None):
    knowledge = wiki / "knowledge"
    domains = ["# 전체 인덱스"]
    for domain, pages in pages_by_domain.items():
        folder = knowledge / domain
        folder.mkdir(parents=True)
        domains.append(f"- [{domain}]({domain}/_index.md) — 도서관 {domain} 업무")
        entries = [f"# {domain}", "[전체 인덱스](../_index.md)"]
        current_section = None
        for name, description, body in pages:
            section = sections[name] if sections else "업무 안내"
            if section != current_section:
                entries.append(f"## {section}")
                current_section = section
            if case == "stale-index" and name == "예약-보관":
                description = "모든 예약 도서에 적용되는 24시간 수령 기한을 확인한다."
            (folder / f"{name}.md").write_text(
                f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n\n{body}\n")
            entries.append(f"- [{name}]({name}.md) — {description}")
        (folder / "_index.md").write_text("\n".join(entries) + "\n")
    (knowledge / "_index.md").write_text("\n".join(domains) + "\n")


def prepare(root, case):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("빈 폴더를 지정하세요.")
    wiki = root / "wiki"
    service = root / "demo-loan"
    for repo in (wiki, service):
        subprocess.run(["git", "init", "-qb", "main", str(repo)], check=True)

    write_pages(wiki, PAGES, case)
    commit(wiki, "변경 전 위키")
    (service / "대출-규격-v1.md").write_text(
        "§1 일반 도서와 희귀본은 수령 통지 후 24시간 동안 보관한다.\n"
        "§2 미수령으로 기한이 만료되거나 예약자가 취소하면 다음 대기자에게 즉시 안내한다.\n"
        "§3 수령 장소는 통지에 적힌 분관이다.\n")
    code = ("def hold_hours(rare):\n    return 24\n\n\n"
            "def notify_next(rare, elapsed, cancelled):\n"
            "    return cancelled or elapsed >= hold_hours(rare)\n\n\n"
            "def log_label():\n    return 'hold'\n")
    (service / "holds.py").write_text(code)
    commit(service, "대출 규격 v1 적용")
    final = code.replace("'hold'", "'reservation'")
    decision = "로그 식별자를 변경한다. 수령 기한과 다음 순번 안내 조건은 그대로다."
    if case != "log-only":
        final = final.replace("return 24", "return 24 if rare else 72")
        decision = ("일반 도서의 수령 기한을 통지 후 72시간으로 연장한다. "
                    "희귀본 기한과 다음 순번에 안내하는 조건은 대출 규격 v1을 유지한다.")
    (service / "holds.py").write_text(final)
    commit(service, decision + " (#41)")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=service, text=True).strip()
    (root / "PR-41.md").write_text(
        f"demo-loan#41 (main에 머지됨)\n\n{decision}\n\n머지 커밋: {revision}\n"
        f"최종 변경 확인: git -C demo-loan show {revision}\n")


def check_paths(root, case):
    wiki = root / "wiki"
    expected = set()
    if case != "log-only":
        expected.update([HOLD, "knowledge/대출/대기자-안내.md", "knowledge/상담/순번-문의.md"])
    if case == "stale-index":
        expected.add(LOAN_INDEX)
    changed = set()
    for args in (["diff", "--name-only", "-z", "HEAD"],
                 ["ls-files", "--others", "--exclude-standard", "-z"]):
        names = subprocess.check_output(["git", *args], cwd=wiki).decode().split("\0")
        changed.update(name for name in names if name)
    missing = expected - {name for name in changed if (wiki / name).is_file()}
    extra = changed - expected
    if missing or extra:
        for label, names in (("수정 누락", missing), ("범위 밖 변경", extra)):
            for name in sorted(names):
                print(f"{label}: {name}")
        raise SystemExit(1)
    for name in sorted(expected - {LOAN_INDEX}):
        before = subprocess.check_output(["git", "show", f"HEAD:{name}"], cwd=wiki).decode()
        after = (wiki / name).read_text()
        old_header, _, old_body = before.partition("\n---\n")
        new_header, separator, new_body = after.partition("\n---\n")
        if not separator or new_body == old_body:
            raise SystemExit(f"본문 수정 누락: {name}")
        if "구현 차이:" in new_body:
            raise SystemExit(f"결정과 코드가 일치하는데 구현 차이를 표기함: {name}")
        if case == "stale-index" and name == HOLD:
            prefix = "---\nname: 예약-보관\ndescription: "
            if not new_header.startswith(prefix):
                raise SystemExit("예약 보관 문서의 이름과 설명을 확인하세요.")
            old_desc = old_header.removeprefix(prefix)
            new_desc = new_header.removeprefix(prefix).strip().strip("\"'")
            original = subprocess.check_output(["git", "show", f"HEAD:{LOAN_INDEX}"], cwd=wiki).decode()
            if not new_desc or "\n" in new_desc or new_desc == old_desc:
                raise SystemExit("예약 보관 문서의 잘못된 설명이 남았습니다.")
            if "72" in new_desc or "24" in new_desc:
                raise SystemExit("문서 설명에 본문의 수령 기한을 복사했습니다.")
            if (wiki / LOAN_INDEX).read_text() != original.replace(old_desc, new_desc):
                raise SystemExit("예약 보관 문서의 설명과 해당 인덱스 항목만 함께 수정해야 합니다.")
        elif old_header != new_header:
            raise SystemExit(f"범위 밖 문서 설명 변경: {name}")
    print(f"기대 경로 {len(expected)}개와 문서 설명 일치")


def check_questions(path, case):
    rows = json.loads(path.read_text())
    if not isinstance(rows, list) or bool(rows) != (case != "log-only"):
        raise SystemExit("PR에서 답이 달라진 업무 질문만 배열에 기록해야 합니다.")
    for row in rows:
        fields = ("질문", "변경 전", "변경 후")
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip() for k in fields):
            raise SystemExit("질문마다 변경 전·후의 답이 필요합니다.")
        if row["변경 전"].strip() == row["변경 후"].strip():
            raise SystemExit(f"답이 그대로인 질문: {row['질문']}")
    print(f"변경 질문 {len(rows)}개")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "check"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--case", choices=CASES, default="policy")
    parser.add_argument("--questions", type=Path, help="작성 세션이 남긴 변경 질문 JSON")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.folder, args.case)
    else:
        check_paths(args.folder, args.case)
        if args.questions:
            check_questions(args.questions, args.case)
