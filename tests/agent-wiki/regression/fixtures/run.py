"""모델 호출 없이 회귀 사례 하나의 작업 폴더를 준비하거나 결과를 검사한다."""
import argparse
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import desk_pr
import loan_pr

ROOT = Path(__file__).resolve().parents[4]
CASES = (*loan_pr.CASES, *desk_pr.CASES)


def case_name(value):
    """사례 이름과 사례 문서 경로를 모두 받는다."""
    return unicodedata.normalize("NFC", Path(value).stem)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "check"))
    parser.add_argument("case", type=case_name, choices=CASES)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    fixture = loan_pr if args.case in loan_pr.CASES else desk_pr
    if args.action == "prepare":
        fixture.prepare(folder, args.case)
        plugin = next(p for p in (ROOT / "agent-wiki", ROOT / "plugins/agent-wiki") if p.is_dir())
        shutil.copytree(plugin, folder / "plugin")
        if fixture is desk_pr:
            subprocess.run([sys.executable, folder / "plugin/scripts/validate.py", folder / "wiki"], check=True)
    elif fixture is desk_pr:
        desk_pr.check(folder, args.case)
    else:
        loan_pr.check_paths(folder, args.case)
        loan_pr.check_questions(folder / "질문.json", args.case)


if __name__ == "__main__":
    main()
