"""등록한 원격에서 머지된 PR 메타데이터를 수집한다. 코드로 수집하지 못한 호스트는 같은 JSON에 보완한다."""
import argparse
import base64
import json
import os
import ssl
import subprocess
import sys
from datetime import datetime, timezone
from itertools import count
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from wiki import component, instant, read, registry_repos, remote_key, write


def github(host, project, branch, since):
    pulls = []
    for page in count(1):
        params = urlencode(dict(base=branch, state="closed", sort="updated", direction="desc",
                                per_page=100, page=page))
        response = subprocess.run(["gh", "api", "--hostname", host, f"repos/{project}/pulls?{params}"],
                                  text=True, capture_output=True)
        if response.returncode:
            raise ValueError(f"{host}의 gh 조회 실패")
        rows = json.loads(response.stdout)
        for row in rows:
            if instant(row["updated_at"]) < since:
                return pulls
            if row["merged_at"] and row["base"]["ref"] == branch:
                pulls.append(dict(number=row["number"], at=row["merged_at"],
                                  url=row["html_url"], sha=row["merge_commit_sha"]))
        if len(rows) < 100:
            return pulls


class NoRedirect(HTTPRedirectHandler):
    # Git 인증을 원래 서버에만 사용한다.
    def redirect_request(self, *args):
        return None


def bitbucket_server(remote, branch, since):
    url = urlsplit(remote)
    prefix, project_path = url.path.rsplit("/scm/", 1)
    project, slug = project_path.rstrip("/").removesuffix(".git").split("/")
    base = f"https://{url.netloc}{prefix}/rest/api/1.0/projects/{quote(project)}/repos/{quote(slug)}/pull-requests"
    tls = ssl.create_default_context()
    if sys.platform == "darwin" and Path("/etc/ssl/cert.pem").is_file():
        tls.load_verify_locations("/etc/ssl/cert.pem")
    client = build_opener(NoRedirect, HTTPSHandler(context=tls))
    headers = {"Accept": "application/json"}

    def get(endpoint):
        try:
            with client.open(Request(endpoint, headers=headers), timeout=30) as result:
                return json.load(result)
        except HTTPError as exc:
            if exc.code != 401 or "Authorization" in headers:
                raise
        auth = subprocess.run(["git", "-c", "credential.interactive=false", "credential", "fill"],
                              input=f"url={remote}\n\n", capture_output=True, text=True,
                              env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        fields = dict(line.split("=", 1) for line in auth.stdout.splitlines() if "=" in line)
        if auth.returncode or "password" not in fields:
            raise ValueError("Bitbucket 읽기 인증이 필요합니다. 인증된 커넥터로 수집하세요.")
        basic = f'{fields["username"]}:{fields["password"]}'.encode()
        headers["Authorization"] = "Basic " + base64.b64encode(basic).decode()
        with client.open(Request(endpoint, headers=headers), timeout=30) as result:
            return json.load(result)

    def values(endpoint, params):
        start = 0
        while True:
            page = get(endpoint + "?" + urlencode({**params, "limit": 100, "start": start}))
            yield from page["values"]
            if page["isLastPage"]:
                return
            following = page["nextPageStart"]
            if following <= start:
                raise ValueError("Bitbucket 다음 페이지 확인 실패")
            start = following

    found = []
    ref = f"refs/heads/{branch}"
    for row in values(base, {"state": "MERGED", "direction": "INCOMING", "at": ref}):
        if row["toRef"]["id"] != ref or row["state"] != "MERGED":
            continue
        merged = datetime.fromtimestamp(row["closedDate"] / 1000, timezone.utc)
        if merged < since:
            continue
        sha = row.get("properties", {}).get("mergeCommit", {}).get("id")
        if not sha:
            activities = values(f'{base}/{row["id"]}/activities', {})
            try:
                sha = next((e["commit"]["id"] for e in activities if e["action"] == "MERGED" and e.get("commit")), None)
            except (OSError, KeyError, ValueError):
                sha = None
        found.append(dict(number=row["id"], at=merged.isoformat(), url=row["links"]["self"][0]["href"], sha=sha))
    return found


def since(state):
    return min(instant(row["at"]) for row in [state["cursor"], *state["deferred"]])


def fallback(root, result, output):
    """PR 수집에 실패한 레포를 인증된 도구로 보완할 때 채울 형식과 범위."""
    repos = registry_repos(read(root / "registry.json"))
    lines = []
    for key, page in result["repos"].items():
        if "error" not in page:
            continue
        branch = repos[key]["defaultBranch"]
        shape = json.dumps(dict(remote=repos[key]["remote"], branch=branch, complete=True, pulls=[]), ensure_ascii=False)
        start = since(read(root / "state" / f"{key}.json")).isoformat()
        lines += [f'{key}: {page["error"]}', f"  {shape} ← {branch}에 {start} 이후(같은 시각 포함) 머지된 PR 전부"]
    if lines:
        lines.append(f"보완 방법: {output}에서 위 레포의 항목을 같은 형식으로 바꾼다. pulls의 각 항목은 "
                     '{"at": "머지 시각", "number": 42, "url": "PR 주소", "sha": "PR 머지 결과 커밋"}이다. '
                     "값은 호스트의 PR 기록에서 읽고 수정 시각이나 커밋 제목으로 추측하지 않는다. "
                     "squash·rebase 머지도 PR 단위다. 목록을 끝까지 읽지 못한 레포는 오류로 둔다.")
    return lines


def collect(root, until):
    instant(until)
    result = {"until": until, "repos": {}}
    for key, repo in registry_repos(read(root / "registry.json")).items():
        component(key)
        remote, branch = repo["remote"], repo["defaultBranch"]
        state = read(root / "state" / f"{key}.json")
        start = since(state)
        host, project = remote_key(remote)
        url = urlsplit(remote)
        try:
            if host == "github.com":
                pulls = github(host, project, branch, start)
            elif url.scheme == "https" and "/scm/" in url.path and not url.username:
                pulls = bitbucket_server(remote, branch, start)
            else:
                raise ValueError("해당 원격의 인증된 PR 커넥터로 수집하세요")
            page = dict(remote=remote, branch=branch, complete=True, pulls=pulls)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            page = {"error": str(exc)}
        result["repos"][key] = page
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wiki", type=Path)
    p.add_argument("until", help="실행 시작 UTC")
    p.add_argument("output", type=Path)
    a = p.parse_args()
    result = collect(a.wiki, a.until)
    write(a.output, result)
    guide = fallback(a.wiki, result, a.output)
    if guide:
        print("\n".join(guide))
