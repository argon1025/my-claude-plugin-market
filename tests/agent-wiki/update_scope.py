"""머지 PR의 영향 범위를 검토할 테스트 자료를 만들고 문서 변경 범위를 검사한다."""
import argparse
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


def prepare(root):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("빈 폴더를 지정하세요.")
    wiki = root / "wiki"
    service = root / "demo-loan"
    for repo in (wiki, service):
        subprocess.run(["git", "init", "-qb", "main", str(repo)], check=True)

    knowledge = wiki / "knowledge"
    domains = ["# 전체 인덱스"]
    for domain, pages in PAGES.items():
        folder = knowledge / domain
        folder.mkdir(parents=True)
        domains.append(f"- [{domain}]({domain}/_index.md) — 도서관 {domain} 업무")
        entries = [f"# {domain}", "[전체 인덱스](../_index.md)", "## 업무 안내"]
        for name, description, body in pages:
            (folder / f"{name}.md").write_text(
                f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n\n{body}\n")
            entries.append(f"- [{name}]({name}.md) — {description}")
        (folder / "_index.md").write_text("\n".join(entries) + "\n")
    (knowledge / "_index.md").write_text("\n".join(domains) + "\n")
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
    (service / "holds.py").write_text(code.replace("return 24", "return 24 if rare else 72")
                                          .replace("'hold'", "'reservation'"))
    commit(service, "일반 도서 수령 기한 변경 (#41)")
    (root / "PR-41.md").write_text(
        "demo-loan#41 (main에 머지됨)\n\n일반 도서의 수령 기한을 통지 후 72시간으로 연장한다. "
        "희귀본 기한과 다음 순번에 안내하는 조건은 대출 규격 v1을 유지한다.\n"
        "최종 변경과 기준 커밋은 demo-loan의 main에서 확인할 수 있다.\n")


def check_paths(root):
    wiki = root / "wiki"
    expected = {"knowledge/대출/예약-보관.md", "knowledge/대출/대기자-안내.md",
                "knowledge/상담/순번-문의.md"}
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
    print("대상 문서 3개만 변경됨")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "check"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.folder)
    else:
        check_paths(args.folder)
