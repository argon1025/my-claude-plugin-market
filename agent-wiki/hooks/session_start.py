#!/usr/bin/env python3
"""세션의 기본 도메인과 게시된 목록 경로를 안내한다."""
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
    context = f"서비스의 업무 규칙·정책을 확인할 때는 위키 도메인 목록 {index}에서 담당 도메인의 주제 목록을 여세요."
    result = subprocess.run(["git", "-C", project, "remote", "get-url", "origin"],
                            capture_output=True, text=True, timeout=3)
    if result.returncode == 0:
        origin = remote_key(result.stdout.strip())
        for repo in repos.values():
            if remote_key(repo["remote"]) == origin:
                domain = component(repo["domain"])
                context = (f"기본 도메인 {domain}의 주제 목록: {index.parent / domain / '_index.md'}\n"
                           f"여기서 답을 찾지 못했거나 다른 도메인이 담당하는 업무면 도메인 목록 {index}에서 "
                           "담당 도메인의 주제 목록을 열어 규칙과 출처를 확인하세요.")
                break
    context += "\n위키는 현재보다 이전 시점의 정보를 담고 있으니 중요한 사실은 다시 확인하세요."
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
