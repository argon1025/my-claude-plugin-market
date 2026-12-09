#!/usr/bin/env python3
"""세션에서 참고할 위키 경로와 조사 원칙을 안내한다."""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))
from wiki import component, read, registry_repos, remote_key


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


def sync_time(base):
    try:
        synced = datetime.fromtimestamp((base / ".git/agent-wiki-last-sync").stat().st_mtime)
    except FileNotFoundError:
        return "동기화 기록 없음"
    return f"마지막 동기화 {synced.month}월 {synced.day}일 {synced:%H:%M}"


def project_domain(project, repos):
    project_name = None
    for remote in ("origin", "upstream"):
        result = subprocess.run(["git", "-C", project, "remote", "get-url", remote],
                                capture_output=True, text=True, timeout=3)
        if result.returncode != 0:
            continue
        url = remote_key(result.stdout.strip())
        if remote == "origin":
            project_name = Path(url[1]).name
        for key, repo in repos.items():
            if remote_key(repo["remote"]) == url:
                return key, component(repo["domain"])
    if not project_name:
        top = subprocess.run(["git", "-C", project, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=3)
        if top.returncode == 0:
            project_name = Path(top.stdout.strip()).name
    return project_name, None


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
        message = "위키 로드에 실패했습니다. 전체 인덱스가 없습니다. 새 위키는 agent-wiki:init으로 구성하세요."
        if warning:
            message += f"\n위키 동기화 실패 — {warning}"
        return {"systemMessage": message}
    registry = read(base / "registry.json")
    repos = registry_repos(registry)
    synced = sync_time(base)
    message = f"전체 도메인 목록이 로드되었습니다. (도메인 {len(registry['domains'])}개 · {synced})"
    indexes = "- **전체 인덱스**: `knowledge/_index.md`"
    project_name, domain = project_domain(project, repos)
    if domain:
        folder = base / "knowledge" / domain
        if not (folder / "_index.md").is_file():
            raise ValueError(f"{domain} 도메인 인덱스가 없습니다.")
        count = sum(p.is_file() for p in folder.glob("*.md") if p.name != "_index.md")
        message = (f"{domain}/{project_name} 프로젝트 위키가 로드되었습니다. "
                   f"(도메인 문서 {count}건 · {synced})")
        indexes = f"- **현재 도메인 인덱스**: `knowledge/{domain}/_index.md`\n{indexes}"
    elif project_name:
        message = (f"현재 프로젝트({project_name})는 위키에 등록되어 있지 않습니다. {message}\n"
                   "이 레포를 위키에 등록하려면 /agent-wiki:register를 실행하세요.")
    context = f"""## LLM Wiki 컨텍스트
{indexes}
- **등록 레포 목록**: `registry.json`
- **레포 간 의존 관계**: `deps.json`
모든 상대 경로는 `{wiki['baseRoot'].rstrip('/')}/` 기준

### 행동 원칙
1. **질문 전 확인**: 사용자에게 묻기 전에 위키와 관련 레포를 조사하세요.
2. **동작·정책 교차 검증**: 위키에는 최근 변경이 빠져 있을 수 있으므로 현재 동작은 **코드**에서, 정책 근거는 **위키·이슈·PR**에서 확인하세요. 근거를 찾지 못하면 확인한 범위만 밝히세요.
3. **계획 단계 (직접 확인)**: 등록 레포 목록과 레포 간 의존 관계를 확인해 영향 범위를 파악하고, 메인 에이전트가 핵심 위키·코드·근거를 직접 읽어 판단하세요.
4. **작업 단계 (조사 위임)**: 단순 조회는 직접 수행하고, 위키나 다른 레포에서 독립적으로 조사할 수 있는 일은 서브에이전트에 위임해 **결론과 출처**를 받으세요. 계획 변경이 필요하면 메인 에이전트가 원문을 직접 확인하세요."""
    if warning:
        message += f"\n최신 위키를 가져오지 못해 이전 사본을 사용합니다. ({warning})"
    return {"systemMessage": message,
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}


if __name__ == "__main__":
    header = "에이전트 위키"
    try:
        version = read(PLUGIN / ".claude-plugin/plugin.json")["version"]
        header += f" v{version}"
        result = main()
    except Exception as exc:
        result = {"systemMessage": f"위키 로드에 실패했습니다. ({type(exc).__name__}: {exc})"}
    result["systemMessage"] = header + "\n" + result["systemMessage"]
    print(json.dumps(result, ensure_ascii=False))
