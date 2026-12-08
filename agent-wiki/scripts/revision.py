"""등록한 서비스 레포의 PR 대상 브랜치를 fetch하고 읽을 커밋을 출력한다."""
import argparse
from pathlib import Path
from wiki import checkout_revision, read, registry_repos

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wiki", type=Path)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("repo")
    args = parser.parse_args()
    try:
        print(checkout_revision(args.workspace.expanduser(), args.repo,
                                registry_repos(read(args.wiki / "registry.json"))[args.repo]))
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
