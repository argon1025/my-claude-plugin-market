"""Inject the skill instructions without its discovery metadata or test cases."""
import json
from pathlib import Path

skill = Path(__file__).resolve().parents[1] / 'skills' / 'requirements' / 'SKILL.md'
_, body = skill.read_text(encoding='utf-8').split('\n---\n', 1)
print(json.dumps({'hookSpecificOutput': {
    'hookEventName': 'SessionStart',
    'additionalContext': body.strip(),
}}, ensure_ascii=False))
