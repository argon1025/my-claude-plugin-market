#!/bin/bash
# 응답·문서 작성 규칙(rules/agent-guide.md)과 질문 규칙(rules/question-guide.md)을 이 순서로 이어 세션 컨텍스트로 주입한다.
# hooks.json의 SessionStart에 matcher가 없어 startup·resume·clear·compact 모두에서 다시 돈다.
# 한국어 본문의 JSON 이스케이프는 python3에 맡긴다.
set -euo pipefail

PLUGIN_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python3 - "$PLUGIN_DIR/rules/agent-guide.md" "$PLUGIN_DIR/rules/question-guide.md" <<'PY'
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
