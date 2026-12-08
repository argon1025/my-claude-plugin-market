"""플러그인의 조회 전용 clone을 원격 브랜치에 맞춘다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from wiki import git, remote_key


def sync(root, remote, branch):
    if not root.exists():
        root.parent.mkdir(parents=True, exist_ok=True)
        git(root.parent, "clone", "--branch", branch, "--", remote, str(root))
        return
    if not (root / ".git").is_dir() or remote_key(git(root, "remote", "get-url", "origin")) != remote_key(remote):
        raise ValueError(f"위키 조회 폴더와 설정한 원격이 다릅니다 {root}")
    git(root, "fetch", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}")
    git(root, "checkout", "-f", "-B", branch, f"refs/remotes/origin/{branch}")
    git(root, "clean", "-fd")


if __name__ == "__main__":
    try:
        root = Path(sys.argv[1]).expanduser().resolve()
        sync(root, sys.argv[2], sys.argv[3])
        (root / ".git/agent-wiki-last-sync").touch()
    except (OSError, ValueError) as exc:
        print(f"fail {exc}")
        sys.exit(1)
