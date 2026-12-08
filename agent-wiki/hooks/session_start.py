#!/usr/bin/env python3
"""세션에서 참고할 위키 경로와 조사 원칙을 안내한다."""
import json
import os
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))
from wiki import component, read, remote_key


def read_event():
    try:
        event = json.loads(sys.stdin.read() or "{}")
        return event if isinstance(event, dict) else {}
    except (ValueError, AttributeError):
        return {}


def sync_wiki(base, wiki):
    p = subprocess.Popen([sys.executable, str(PLUGIN / "hooks/sync_wiki.py"), str(base), wiki["remote"], wiki["baseBranch"]],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=3)
    except subprocess.TimeoutExpired:
        return "3초 초과"
    if p.returncode == 0:
        return None
    return next((l.removeprefix("fail ").strip() for l in out.splitlines() if l.strip()), "") or f"exit {p.returncode}"


def main():
    wiki = read(PLUGIN / "config.json")["wiki"]
    base = Path(wiki["baseRoot"]).expanduser()
    event = read_event()
    project = event.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    warning = None
    if event.get("source", "startup") in ("startup", "resume", "clear"):
        warning = sync_wiki(base, wiki)
    index = base / "knowledge/_index.md"
    if not index.is_file():
        return {"systemMessage": warning or "위키 도메인 목록이 없습니다. 새 위키는 agent-wiki:init으로 구성하세요."}
    repos = read(base / "registry.json")["repos"]
    indexes = "`knowledge/_index.md` (전체)"
    result = subprocess.run(["git", "-C", project, "remote", "get-url", "origin"],
                            capture_output=True, text=True, timeout=3)
    if result.returncode == 0:
        origin = remote_key(result.stdout.strip())
        for repo in repos.values():
            if remote_key(repo["remote"]) == origin:
                domain = component(repo["domain"])
                indexes = f"`knowledge/{domain}/_index.md` (현재 도메인) | {indexes}"
                break
    context = f"""## LLM Wiki 컨텍스트
- **인덱스**: {indexes}
- **메타데이터**: `registry.json` (프로젝트 목록) | `deps.json` (레포 의존성)
모든 상대 경로는 `{wiki['baseRoot'].rstrip('/')}/` 기준

### 행동 원칙
1. **선 조사, 후 질문**: 질문 전 위키와 관련 레포를 먼저 조사하세요.
2. **동작·정책 교차 검증**: 위키는 후행적이므로 현재 동작은 **코드**에서, 정책 근거는 **위키·이슈·PR**에서 확인하세요.
3. **계획 단계 (직접 독해)**: 프로젝트 목록과 의존성으로 영향 범위를 파악하고, 메인 에이전트가 핵심 위키·코드·근거를 직접 읽어 판단하세요.
4. **수행 단계 (위임 후 재검증)**: 단순 조회는 직접 수행하고, 독립적인 위키·타 레포 조사는 서브에이전트에 위임해 **결론과 근거 경로**를 받으세요. 계획 변경이 필요하면 메인 에이전트가 원문을 직접 확인하세요."""
    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}
    if warning:
        out["systemMessage"] = f"위키 동기화 실패, 이전 내용 사용 — {warning}"
    return out


if __name__ == "__main__":
    try:
        result = main()
    except Exception as exc:
        result = {"systemMessage": f"위키 조회 실패 — {type(exc).__name__}: {exc}"}
    print(json.dumps(result, ensure_ascii=False))
