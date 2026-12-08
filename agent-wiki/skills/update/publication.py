"""열린 위키 PR, 원격의 위키 기준 브랜치 커밋, 실제 변경 파일로 게시 방식을 결정한다."""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from validate import validate
from wiki import git, read


def overlap(draft, branch, head):
    """위키 PR과 기준 브랜치에서 모두 수정한 문서 경로. 위키 작업 시작 커밋의 SHA를 알 수 없으면 비운다."""
    start = re.fullmatch(r"wiki-update/([0-9a-f]{40})(?:-after-\d+)?", head)
    if not start:
        return []
    try:
        changed = []
        for ref in (branch, head):
            git(draft, "fetch", "origin", f"refs/heads/{ref}")
            changed.append(set(git(draft, "diff", "--name-only", "-z", start[1], "FETCH_HEAD").split("\0")))
    except ValueError:
        return []
    return sorted(p for p in changed[0] & changed[1] if p.startswith("knowledge/") and not p.endswith("/_index.md"))


def decide(draft, branch, base, page, ready):
    if page.get("complete") is not True or not isinstance(page["pulls"], list):
        raise ValueError("위키 호스트의 열린 PR 목록 조회를 완료하세요")
    for row in page["pulls"]:
        if row["base"] == branch and row["head"].startswith("wiki-update/") and row["sameRepo"]:
            return "\n".join(["open " + row["url"], *("overlap " + p for p in overlap(draft, branch, row["head"]))])
    ref = f"refs/heads/{branch}"
    head = git(draft, "ls-remote", "--exit-code", "origin", ref).split()[0]
    if head != base:
        raise ValueError("위키 기준 브랜치가 바뀌었습니다. 최신 커밋에서 다시 검토하세요.")
    if not ready:
        return "collect"
    validate(draft)
    if git(draft, "status", "--porcelain"):
        raise ValueError("커밋하지 않은 변경이 있습니다. 검증한 변경을 먼저 커밋하세요.")
    git(draft, "merge-base", "--is-ancestor", base, "HEAD")
    paths = git(draft, "diff", "--name-only", "-z", base, "HEAD").split("\0")
    paths = [p for p in paths if p]
    if not paths:
        return "unchanged"
    if all(p.startswith("state/") for p in paths):
        return "state"
    if any(not (p == "deps.json" or p.startswith(("knowledge/", "state/"))) for p in paths):
        raise ValueError("업데이트 범위 밖의 파일이 변경됐습니다")
    return f"pr wiki-update/{base}"


def reserve(draft, source, base):
    ref = f"refs/heads/{source}"
    if not git(draft, "ls-remote", "--refs", "origin", ref):
        try:
            git(draft, "push", f"--force-with-lease={ref}:", "origin", f"HEAD:{ref}")
            return
        except ValueError:
            if not git(draft, "ls-remote", "--refs", "origin", ref):
                raise
    git(draft, "fetch", "origin", ref)
    git(draft, "merge-base", "--is-ancestor", base, "FETCH_HEAD")
    if git(draft, "rev-parse", "FETCH_HEAD^{tree}") != git(draft, "rev-parse", "HEAD^{tree}"):
        raise ValueError(f"{source}: 같은 이름의 기존 브랜치와 파일 내용이 다릅니다. 열린 PR을 다시 확인하세요.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("draft", type=Path)
    p.add_argument("branch")
    p.add_argument("base")
    p.add_argument("open_prs", type=Path)
    p.add_argument("--ready", action="store_true")
    p.add_argument("--reserve", action="store_true", help="검증이 끝난 위키 PR 브랜치를 확보한다")
    p.add_argument("--after", type=int, help="머지 없이 닫힌 이전 PR 번호")
    a = p.parse_args()
    try:
        action = decide(a.draft, a.branch, a.base, read(a.open_prs), a.ready or a.reserve)
        if a.reserve and action.startswith("pr "):
            source = action.split()[1]
            if a.after is not None:
                source += f"-after-{a.after}"
            reserve(a.draft, source, a.base)
            action = "pr " + source
        print(action)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(1, f"{exc}\n")
