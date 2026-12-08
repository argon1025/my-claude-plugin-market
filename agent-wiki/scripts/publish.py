"""검증한 위키 작업 폴더의 커밋을 위키 기준 브랜치에 push하고 포함 여부를 확인한다."""
import argparse
import subprocess
from pathlib import Path

from validate import validate
from wiki import git


def publish(draft, branch, base):
    validate(draft)
    if git(draft, "status", "--porcelain"):
        raise ValueError("커밋하지 않은 변경이 있습니다. 검증한 변경을 먼저 커밋하세요.")
    ref = f"refs/heads/{branch}"
    current = git(draft, "ls-remote", "--refs", "origin", ref).split()
    if current:
        git(draft, "fetch", "origin", ref)
        landed = subprocess.run(["git", "-C", str(draft), "merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD"])
        if landed.returncode == 0:
            return git(draft, "rev-parse", "HEAD")
        if git(draft, "rev-parse", "FETCH_HEAD") != base:
            raise ValueError("위키 기준 브랜치가 바뀌었습니다. 최신 커밋에 변경을 적용하고 다시 검증하세요.")
        git(draft, "merge-base", "--is-ancestor", base, "HEAD")
    elif base != "empty":
        raise ValueError("원격에서 위키 기준 브랜치를 찾을 수 없습니다")
    git(draft, "push", "origin", f"HEAD:{ref}")
    git(draft, "fetch", "origin", ref)
    git(draft, "merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD")
    return git(draft, "rev-parse", "HEAD")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("draft", type=Path)
    p.add_argument("branch")
    p.add_argument("base")
    args = p.parse_args()
    try:
        print(publish(args.draft, args.branch, args.base))
    except (OSError, KeyError, ValueError) as exc:
        p.exit(1, f"{exc}\n")
