"""demo-desk PR 42 사례의 초기 위키와 PR을 만들고, 문서 구조·목차·구현 설명을 검사한다."""
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

from loan_pr import check_questions, commit, write_pages

ONE = "update-문서-한-편-수정"
SPLIT = "update-문서-분리"
REUSE = "update-기존-문서-재사용"
NEW = "update-새-문서-추가"
CASES = (ONE, SPLIT, REUSE, NEW)

SOURCE = """def can_collect(proof, proxy, authorization):
    if proxy:
        return proof == 'proxy_id' and authorization
    return proof == 'physical_card'


def correction_action(days, supervisor, protected):
    if not supervisor or days > 1:
        return 'reject'
    return 'append_note' if protected else 'amend'


def desk_trace_key(desk_id, receipt_id):
    return f'deskTraceV1:{desk_id}:{receipt_id}'
"""


# 새 문서 추가: 위키에 없고 PR도 바꾸지 않는 다른 업무
UNTOUCHED_RULE = "§3 연체 중인 회원은 새 예약을 할 수 없다.\n"
UNTOUCHED_SOURCE = "\n\ndef can_reserve(overdue):\n    return not overdue\n"


def prepare(root, case):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("빈 폴더를 지정하세요.")
    wiki, service = root / "wiki", root / "demo-desk"
    for repo in (wiki, service):
        subprocess.run(["git", "init", "-qb", "main", str(repo)], check=True)
    pickup = "본인은 실물 회원증으로 수령한다. 대리인은 위임장과 대리인 신분증을 모두 제시한다. [출처: 창구 규격 v1 §1]"
    correction = ("수령 후 1일 이내에 창구 책임자만 기록을 정정할 수 있다. 감사 보존 대상은 "
                  "원본을 유지하고 정정 메모만 추가한다. [출처: 창구 규격 v1 §2]")
    guide = "예약 도서의 [수령 증빙](예약-수령.md)을 확인한다."
    body = pickup
    if case in (SPLIT, REUSE):
        body += "\n\n## 기록 정정\n\n" + correction + "\n\n로그 키 접두사는 `deskTraceV1`이다."
        guide += "\n\n처리가 끝난 건의 오류는 [기록 정정](예약-수령.md#기록-정정)에서 확인한다."
    pages = [("예약-수령", "예약 도서를 찾을 때 필요한 증빙을 확인한다.", body)]
    sections = {"예약-수령": "수령 전 예약과 증빙", "창구-안내": "창구 문의", "감사-열람": "처리 후 기록 관리"}
    if case == REUSE:
        pages.append(("처리-기록-정정", "완료된 수령 기록의 오류를 누가 언제 바로잡을 수 있는지 확인한다.",
                      correction))
        sections["처리-기록-정정"] = "수령 전 예약과 증빙"
    pages.extend([
        ("감사-열람", "감사인이 완료 기록을 열람할 때 필요한 승인을 확인한다.",
         "감사인은 열람 승인을 받고 기록을 확인한다. [출처: 열람 규격 §3]"),
        ("창구-안내", "창구 문의에 맞는 업무 안내를 찾는다.", guide),
    ])
    write_pages(wiki, {"대출": pages}, sections=sections)
    desk = {"defaultBranch": "main", "remote": str(service.resolve()), "stack": ["Python"],
            "summary": "창구 예약 대출", "responsibilities": ["예약 수령"], "hosts": {}}
    registry = {"domains": {"대출": {"description": "창구 대출 업무", "repos": {"demo-desk": desk}}}}
    (wiki / "registry.json").write_text(json.dumps(registry))
    (wiki / "deps.json").write_text('{"edges": []}\n')
    (wiki / "state").mkdir()
    (wiki / "state/demo-desk.json").write_text(
        '{"cursor":{"at":"2020-01-01T00:00:00Z","number":0},"deferred":[]}\n')
    commit(wiki, "변경 전 위키")

    rules = "§1 " + pickup.split(" [출처")[0] + "\n" + "§2 " + correction.split(" [출처")[0] + "\n"
    source = SOURCE
    if case == NEW:
        rules += UNTOUCHED_RULE
        source += UNTOUCHED_SOURCE
    (service / "창구-규격-v1.md").write_text(rules)
    code = service / "desk.py"
    code.write_text(source)
    commit(service, "창구 규격 v1")
    if case == NEW:
        # 위키에 없던 정정 업무에서 값 하나만 바뀐다.
        decision = "수령 기록 정정 기한을 7일로 연장한다."
        revised = source.replace("days > 1", "days > 7")
    else:
        decision = "본인 수령 시 실물 회원증과 모바일 회원증을 인정한다. 대리 수령 기준은 §1을 유지한다."
        revised = source.replace("proof == 'physical_card'", "proof in ('physical_card', 'mobile_card')")
        if case != ONE:
            decision += " 수령 기록 정정 기한을 7일로 연장한다. 승인 권한과 감사 보존 대상 처리는 §2를 유지한다."
            revised = revised.replace("days > 1", "days > 7")
        revised = revised.replace("deskTraceV1:{desk_id}:{receipt_id}", "deskTraceV2:{receipt_id}:{desk_id}")
    code.write_text(revised)
    commit(service, "창구 업무 변경 (#42)")
    git_show = subprocess.check_output(["git", "show", "HEAD"], cwd=service, text=True)
    (root / "PR-42.md").write_text(f"demo-desk#42 (main 머지)\n\n{decision}\n\n"
                                   "변경 전 적용 규격: demo-desk/창구-규격-v1.md\n\n" + git_show)


def check_code_details(page):
    prose = re.sub(r"\[출처:[^\]\n]*\]", "", page.read_text())
    code = r"deskTraceV[12]|desk_trace_key|return proof|days > [17]|append_note|can_reserve"
    log_details = r"(?:로그|추적)\s*키[^.\n]*(?:접두사|순서|조합|이어\s*붙|붙여|결합)"
    if re.search(code, prose) or re.search(log_details, prose):
        raise SystemExit(f"업무 판단과 무관한 구현 세부가 남았습니다: {page.name}")


def check_decision(page):
    """신규 문서만 읽고도 정정 가능 여부를 판단할 수 있어야 한다."""
    text = page.read_text()
    conditions = (("기한", r"7\s*일|일주일"), ("승인자", "책임자"), ("감사 보존 예외", "감사"))
    missing = [label for label, pattern in conditions if not re.search(pattern, text)]
    if missing:
        raise SystemExit(f"정정 판단에 필요한 조건 누락: {', '.join(missing)} ({page.name})")


def check_untouched(page):
    """PR이 바꾸지 않은 다른 업무의 규칙은 함께 문서화하지 않는다."""
    if "연체" in page.read_text():
        raise SystemExit(f"PR이 바꾸지 않은 업무의 규칙을 실었습니다: {page.name}")


def check_catalog(index, expected):
    """업무 분류별 링크를 비교하되 항목 순서와 링크 제목은 자유다."""
    groups = {}
    section = None
    for line in index.read_text().splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        for link in re.findall(r"\[[^\]]+\]\((<[^>]+>|[^)\s]+)\)", line):
            path = Path(unquote(urlsplit(link.strip("<>")).path))
            if path.name != "_index.md" and path.suffix == ".md":
                groups.setdefault(section, []).append(str(path))
    if {k: sorted(v) for k, v in groups.items()} != {k: sorted(v) for k, v in expected.items()}:
        raise SystemExit(f"업무 분류와 문서 배치 불일치: {groups}")


def check_plan(path, expected):
    """질문을 여러 방식으로 묶어도 모든 담당 문서가 계획에 있어야 한다."""
    assigned = set()
    for row in json.loads(path.read_text()):
        placements = row.get("배치")
        if not isinstance(placements, list) or not placements:
            raise SystemExit("각 변경 질문의 업무 분류와 담당 문서를 기록해야 합니다.")
        for item in placements:
            if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in ("분류", "문서")):
                raise SystemExit("배치 항목에는 분류와 문서 경로가 필요합니다.")
            assigned.add((item["분류"], str(Path(item["문서"]))))
    if assigned != expected:
        raise SystemExit(f"질문별 배치 계획과 실제 담당 문서 불일치: {assigned}")


def check_structure(root, case):
    wiki = root / "wiki"
    repo = Path(__file__).resolve().parents[4]
    plugin = next(p for p in (root / "plugin", repo / "agent-wiki", repo / "plugins/agent-wiki")
                  if (p / "scripts/validate.py").is_file())
    subprocess.run([sys.executable, plugin / "scripts/validate.py", wiki], check=True)
    folder = wiki / "knowledge/대출"
    original = folder / "예약-수령.md"
    guide = folder / "창구-안내.md"
    index = folder / "_index.md"
    existing_owner = folder / "처리-기록-정정.md"
    baseline = {original, guide, index, folder / "감사-열람.md"}
    if case == REUSE:
        baseline.add(existing_owner)
    new = set(folder.glob("*.md")) - baseline
    if len(new) != int(case in (SPLIT, NEW)):
        raise SystemExit(f"업무 문서 분리 범위 불일치: 신규 {len(new)}개")
    required = {original}
    allowed = {original}
    planned = {("수령 전 예약과 증빙", str(original.relative_to(wiki)))}
    if case != ONE:
        owner = existing_owner if case == REUSE else new.pop()
        check_catalog(index, {
            "수령 전 예약과 증빙": {original.name},
            "처리 후 기록 관리": {owner.name, "감사-열람.md"},
            "창구 문의": {guide.name},
        })
        planned.add(("처리 후 기록 관리", str(owner.relative_to(wiki))))
        required.update({index, owner})
        allowed = required | {guide}
    if case == NEW:
        # 수령 판단은 그대로이므로 기존 수령 문서는 계획과 변경에서 빠진다.
        planned.discard(("수령 전 예약과 증빙", str(original.relative_to(wiki))))
        required.discard(original)
        allowed.discard(original)
        check_decision(owner)
    questions = root / "질문.json"
    if questions.is_file():
        check_questions(questions, case)
        check_plan(questions, planned)
    changed = set()
    for args in (["diff", "--name-only", "-z", "HEAD"], ["ls-files", "--others", "--exclude-standard", "-z"]):
        names = subprocess.check_output(["git", *args], cwd=wiki).decode().split("\0")
        changed.update(wiki / name for name in names if name)
    if not required <= changed <= allowed or any(not p.is_file() for p in changed):
        raise SystemExit("필요한 문서 수정이 빠졌거나 범위 밖 파일이 바뀌었습니다.")
    print("변경 파일:", ", ".join(sorted(p.name for p in changed)))


def check(root, case):
    problems = []
    try:
        check_structure(root, case)
    except (SystemExit, subprocess.CalledProcessError) as exc:
        problems.append(str(exc))
    for page in [*(root / "wiki/knowledge").rglob("*.md"), root / "질문.json"]:
        if not page.is_file():
            problems.append(f"파일 없음: {page.name}")
            continue
        try:
            check_code_details(page)
            if case == NEW:
                check_untouched(page)
        except SystemExit as exc:
            problems.append(str(exc))
    if problems:
        raise SystemExit("\n".join(problems))

