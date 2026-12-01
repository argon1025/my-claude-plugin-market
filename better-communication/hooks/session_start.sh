#!/bin/bash
# 응답·문서 작성 원칙(rules/agent-guide.md)을 세션 컨텍스트로 주입한다. 작업 중 질문 규칙도 이 파일에 함께 있다.
# hooks.json의 SessionStart에 matcher가 없어 startup·resume·clear·compact 모두에서 다시 돈다.
# 한국어 본문의 JSON 이스케이프는 python3에 맡긴다.
set -euo pipefail

PLUGIN_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python3 - "$PLUGIN_DIR/rules/agent-guide.md" <<'PY'
import json
import sys

parts = []
for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as handle:
        parts.append(handle.read().strip())

print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": "\n\n".join(parts),
    }
}, ensure_ascii=False))
PY
