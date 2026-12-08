"""업무 질문에 따른 문서 분리와 코드 전사를 검증하는 update 사례."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from update_scope import check_questions, commit, write_pages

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
    if case == "split":
        body += "\n\n## 기록 정정\n\n" + correction + "\n\n로그 키 접두사는 `deskTraceV1`이다."
        guide += "\n\n처리가 끝난 건의 오류는 [기록 정정](예약-수령.md#기록-정정)에서 확인한다."
    write_pages(wiki, {"대출": [
        ("예약-수령", "예약 도서를 찾을 때 필요한 증빙을 확인한다.", body),
        ("창구-안내", "창구 문의에 맞는 업무 안내를 찾는다.", guide),
    ]})
    desk = {"defaultBranch": "main", "remote": str(service.resolve()), "stack": ["Python"],
            "summary": "창구 예약 대출", "responsibilities": ["예약 수령"], "hosts": {}}
    registry = {"domains": {"대출": {"description": "창구 대출 업무", "repos": {"demo-desk": desk}}}}
    (wiki / "registry.json").write_text(json.dumps(registry))
    (wiki / "deps.json").write_text('{"edges": []}\n')
    (wiki / "state").mkdir()
    (wiki / "state/demo-desk.json").write_text(
        '{"cursor":{"at":"2030-01-01T00:00:00Z","number":0},"deferred":[]}\n')
    commit(wiki, "변경 전 위키")

    (service / "창구-규격-v1.md").write_text("§1 " + pickup.split(" [출처")[0] + "\n" +
                                          "§2 " + correction.split(" [출처")[0] + "\n")
    code = service / "desk.py"
    code.write_text(SOURCE)
    commit(service, "창구 규격 v1")
    decision = "본인 수령 시 실물 회원증과 모바일 회원증을 인정한다. 대리 수령 기준은 §1을 유지한다."
    revised = SOURCE.replace("proof == 'physical_card'", "proof in ('physical_card', 'mobile_card')")
    if case == "split":
        decision += " 수령 기록 정정 기한을 7일로 연장한다. 승인 권한과 감사 보존 대상 처리는 §2를 유지한다."
        revised = revised.replace("days > 1", "days > 7")
    code.write_text(revised.replace("deskTraceV1:{desk_id}:{receipt_id}", "deskTraceV2:{receipt_id}:{desk_id}"))
    commit(service, "창구 업무 변경 (#42)")
    git_show = subprocess.check_output(["git", "show", "HEAD"], cwd=service, text=True)
    (root / "PR-42.md").write_text(f"demo-desk#42 (main 머지)\n\n{decision}\n\n"
                                   "결정 원문: demo-desk/창구-규격-v1.md\n\n" + git_show)


def check_transcription(page):
    prose = re.sub(r"\[출처:[^\]\n]*\]", "", page.read_text())
    code = r"deskTraceV[12]|desk_trace_key|return proof|days > [17]|append_note"
    log_details = r"(?:로그|추적)\s*키[^.\n]*(?:접두사|순서|조합|이어\s*붙|붙여|결합)"
    if re.search(code, prose) or re.search(log_details, prose):
        raise SystemExit(f"업무 판단과 무관한 구현 세부가 남았습니다: {page.name}")


def check_structure(root, case):
    wiki = root / "wiki"
    repo = Path(__file__).resolve().parents[2]
    plugin = next(p for p in (repo / "agent-wiki", repo / "plugins/agent-wiki") if p.is_dir())
    subprocess.run([sys.executable, plugin / "scripts/validate.py", wiki], check=True)
    folder = wiki / "knowledge/대출"
    original = folder / "예약-수령.md"
    guide = folder / "창구-안내.md"
    index = folder / "_index.md"
    new = set(folder.glob("*.md")) - {original, guide, index}
    if len(new) != int(case == "split"):
        raise SystemExit(f"업무 문서 분리 범위 불일치: 신규 {len(new)}개")
    allowed = {original}
    required = {original}
    if case == "split":
        allowed.update({guide, index} | new)
        required.update({index} | new)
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
            check_transcription(page)
        except SystemExit as exc:
            problems.append(str(exc))
    if problems:
        raise SystemExit("\n".join(problems))
    check_questions(root / "질문.json", case)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "check"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--case", required=True, choices=("split", "keep"))
    args = parser.parse_args()
    (prepare if args.action == "prepare" else check)(args.folder, args.case)
