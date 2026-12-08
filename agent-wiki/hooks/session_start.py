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
    lines = ["## LLM Wiki 컨텍스트", ""]
    result = subprocess.run(["git", "-C", project, "remote", "get-url", "origin"],
                            capture_output=True, text=True, timeout=3)
    if result.returncode == 0:
        origin = remote_key(result.stdout.strip())
        for repo in repos.values():
            if remote_key(repo["remote"]) == origin:
                domain = component(repo["domain"])
                lines.append(f"- **현재 도메인 문서 목록**: `knowledge/{domain}/_index.md`")
                break
    lines.extend([
        "- **전체 도메인 목록**: `knowledge/_index.md`",
        "- **전체 프로젝트 목록**: `registry.json`",
        "- **프로젝트 간 의존 관계**: `deps.json`",
        "",
        f"모든 경로는 `{base}` 기준입니다.",
        "",
        "### 행동 원칙",
        "",
        "1. 사용자에게 묻기 전에 위키와 관련 프로젝트의 코드에서 답을 찾으세요.",
        "2. 위키는 코드보다 늦게 갱신될 수 있습니다. 실제 동작은 현재 코드로, 정책은 결정을 기록한 문서·이슈·PR로 확인하세요.",
        "3. 간단한 조회는 직접 하세요. 읽을 자료가 많고 나눠서 조사할 수 있으면 서브에이전트에 맡기세요. "
        "결론과 근거 경로를 받아 핵심 조건은 원문과 대조하세요.",
    ])
    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(lines)}}
    if warning:
        out["systemMessage"] = f"위키 동기화 실패, 이전 내용 사용 — {warning}"
    return out


if __name__ == "__main__":
    try:
        result = main()
    except Exception as exc:
        result = {"systemMessage": f"위키 조회 실패 — {type(exc).__name__}: {exc}"}
    print(json.dumps(result, ensure_ascii=False))
