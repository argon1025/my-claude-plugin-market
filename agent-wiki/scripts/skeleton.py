"""빈 위키 작업 폴더에 기본 구조를 만든다."""
import sys
from pathlib import Path

from wiki import write


def create(root):
    if any((root / name).exists() for name in ("registry.json", "deps.json", "knowledge", "state")):
        raise ValueError("기존 위키 자료가 있습니다. 빈 위키에서만 기본 구조를 만들 수 있습니다.")
    (root / "knowledge").mkdir()
    (root / "knowledge/_index.md").write_text("# 전체 인덱스\n\n[등록 레포 목록](../registry.json) · [레포 간 의존 관계](../deps.json)\n")
    write(root / "registry.json", {"domains": {}})
    write(root / "deps.json", {"edges": []})


if __name__ == "__main__":
    try:
        create(Path(sys.argv[1]))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
