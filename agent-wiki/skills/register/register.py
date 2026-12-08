"""등록과 추적 시작점을 같은 위키 커밋으로 준비한다."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from skeleton import create
from wiki import (checkout_revision, component, ensure_domain, read, registry_repos,
                  remote_key, utc_now, validate_metadata, write)


def read_metadata(path):
    metadata = read(path)
    if not isinstance(metadata, dict) or set(metadata) != {"stack", "summary", "responsibilities", "hosts"}:
        raise ValueError("--metadata에는 stack, summary, responsibilities, hosts를 지정하세요")
    validate_metadata(metadata)
    return metadata


def register(args):
    if not (args.wiki / "registry.json").exists():
        create(args.wiki)
    registry = read(args.wiki / "registry.json")
    repos = registry_repos(registry)
    domains = registry["domains"]
    domain = component(args.domain)
    key = component(args.id or remote_key(args.remote)[1].split("/")[-1])
    node = {"remote": args.remote, "defaultBranch": args.branch}
    matches = [k for k, r in repos.items() if remote_key(r["remote"]) == remote_key(args.remote)]
    if matches and matches != [key]:
        raise ValueError(f"이미 등록한 원격입니다. 기존 레포 ID {matches}를 사용하세요.")
    if key in repos:
        existing = repos[key]
        if (existing["domain"] != domain or existing["defaultBranch"] != args.branch
                or remote_key(existing["remote"]) != remote_key(args.remote)):
            raise ValueError("기존 등록과 다릅니다. 동명이면 --id를 지정하고, 이전이면 이력 연속성을 먼저 확인하세요.")
        if args.metadata:
            metadata = read_metadata(args.metadata)
            domains[domain]["repos"][key].update(metadata)
            write(args.wiki / "registry.json", registry)
        return key
    state = args.wiki / "state" / f"{key}.json"
    if state.exists():
        raise ValueError(f"기존 처리 이력이 있습니다 {state}")
    description = domains[domain]["description"] if domain in domains else " ".join((args.description or "").split())
    if not description:
        raise ValueError(f"새 도메인 {domain}: --description으로 담당 업무 한 줄이 필요합니다")
    if not args.metadata:
        raise ValueError("새 레포의 --metadata 파일이 필요합니다")
    node.update(read_metadata(args.metadata))
    # 등록 시각과 초 단위 호스트 시각이 같은 PR은 레포 등록 당시 커밋의 포함 여부로 구별한다.
    at = utc_now("seconds")
    head = checkout_revision(args.workspace.expanduser(), key, node)
    ensure_domain(args.wiki, domain, description)
    write(state, {"cursor": {"at": at, "number": 0}, "baseline": head, "baselineThrough": utc_now(), "deferred": []})
    domains.setdefault(domain, {"description": description, "repos": {}})["repos"][key] = node
    write(args.wiki / "registry.json", registry)
    return key


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("wiki", "workspace"):
        p.add_argument(name, type=Path)
    for name in ("remote", "domain", "branch"):
        p.add_argument(name)
    p.add_argument("--id")
    p.add_argument("--metadata", type=Path, help="레포의 스택·요약·책임·호스트 JSON")
    p.add_argument("--description", help="새 도메인의 담당 업무 한 줄")
    try:
        print(register(p.parse_args()))
    except (ValueError, KeyError, OSError) as e:
        p.exit(1, f"{e}\n")
