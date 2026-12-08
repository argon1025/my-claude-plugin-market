"""도메인 위키의 파일 형식과 Git 경로."""
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def component(value):
    if not isinstance(value, str) or not re.fullmatch(r"[\w][\w.-]*", value):
        raise ValueError(f"경로에 사용할 수 없는 이름 {value!r}")
    return value


def registry_repos(registry):
    """도메인별 등록을 레포 ID로 조회한다. 상태 파일과 의존 관계는 ID를 공유한다."""
    repos = {}
    for domain, group in registry["domains"].items():
        component(domain)
        for key, node in group["repos"].items():
            component(key)
            if key in repos:
                raise ValueError(f"{key}: 여러 도메인에 같은 레포 ID가 있습니다")
            repos[key] = {**node, "domain": domain}
    return repos


def validate_metadata(node):
    for key in ("stack", "responsibilities"):
        items = node[key]
        if not isinstance(items, list) or not all(isinstance(v, str) and v.strip() for v in items):
            raise ValueError(f"{key}: 문자열 목록이 필요합니다")
    if not isinstance(node["summary"], str) or not node["summary"].strip():
        raise ValueError("summary: 레포가 담당하는 업무 설명이 필요합니다")
    hosts = node["hosts"]
    if not isinstance(hosts, dict) or not all(isinstance(v, str) and v.strip() for v in hosts.values()):
        raise ValueError("hosts: 환경별 호스트 맵이 필요합니다")


def remote_key(origin):
    """HTTPS, SSH, scp 및 Bitbucket Server의 clone 경로를 비교한다."""
    if "://" not in origin:
        match = re.fullmatch(r"(?:[^/@:]+@)?([\w.-]+):(.+)", origin)
        if not match:
            return ("file", str(Path(origin).expanduser().resolve()))
        origin = f"ssh://{match[1]}/{match[2]}"
    url = urlsplit(origin)
    path = url.path.rstrip("/").removesuffix(".git").strip("/")
    if url.scheme == "file":
        return ("file", str(Path(url.path).resolve()))
    host = (url.hostname or "").lower()
    if url.port and url.port != {"http": 80, "https": 443, "ssh": 22}.get(url.scheme):
        host += f":{url.port}"
    if url.scheme in ("http", "https") and path.startswith("scm/") and path.count("/") >= 2:
        path = path[4:]
    return host, path


def git(path, *args):
    result = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True,
                            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} 실패")
    return result.stdout.strip()


def checkout_revision(workspace, key, repo):
    workspace.mkdir(parents=True, exist_ok=True)
    clone = workspace / component(key)
    branch = repo["defaultBranch"]
    git(workspace, "check-ref-format", "--branch", branch)
    if not clone.exists():
        git(workspace, "clone", "--no-checkout", "--", repo["remote"], str(clone.resolve()))
    if not (clone / ".git").exists() or remote_key(git(clone, "remote", "get-url", "origin")) != remote_key(repo["remote"]):
        raise ValueError(f"등록한 원격과 로컬 서비스 레포가 다름 {clone}")
    ref = f"refs/remotes/origin/{branch}"
    git(clone, "fetch", "origin", f"+refs/heads/{branch}:{ref}")
    return git(clone, "rev-parse", "--verify", f"{ref}^{{commit}}")


def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.utcoffset() is None:
        raise ValueError(f"시간대 없음 {value}")
    return dt.astimezone(timezone.utc)


def utc_now(timespec="microseconds"):
    return datetime.now(timezone.utc).isoformat(timespec=timespec)


def position(row):
    number = row["number"]
    if type(number) is not int or number < 0:
        raise ValueError(f"잘못된 PR 번호 {number}")
    return instant(row["at"]), number


def ensure_domain(root, domain, description=None):
    folder = root / "knowledge" / component(domain)
    if not folder.is_dir():
        description = " ".join((description or "").split())
        if not description:
            raise ValueError(f"새 도메인 {domain}: --description으로 담당 업무 한 줄이 필요합니다")
        folder.mkdir()
        (folder / "_index.md").write_text(f"# {domain}\n\n[전체 인덱스로 돌아가기](../_index.md)\n")
        with (folder.parent / "_index.md").open("a", encoding="utf-8") as index:
            index.write(f"\n- [{domain}]({domain}/_index.md) — {description}\n")
