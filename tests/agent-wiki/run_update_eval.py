"""모델 호출 없이 update 사례 하나의 작업 폴더를 준비하거나 결과를 검사한다."""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import update_scope
import update_topics

ROOT = Path(__file__).resolve().parents[2]
CASES = (*update_scope.CASES, "keep", "split", "reuse")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "check"))
    parser.add_argument("case", choices=CASES)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    fixture = update_scope if args.case in update_scope.CASES else update_topics
    if args.action == "prepare":
        fixture.prepare(folder, args.case)
        plugin = next(p for p in (ROOT / "agent-wiki", ROOT / "plugins/agent-wiki") if p.is_dir())
        shutil.copytree(plugin, folder / "plugin")
        if fixture is update_topics:
            subprocess.run([sys.executable, folder / "plugin/scripts/validate.py", folder / "wiki"], check=True)
    elif fixture is update_topics:
        update_topics.check(folder, args.case)
    else:
        update_scope.check_paths(folder, args.case)
        update_scope.check_questions(folder / "질문.json", args.case)


if __name__ == "__main__":
    main()
