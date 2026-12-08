"""게시 전에 위키의 참조 무결성을 검사한다."""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

from wiki import position, read, registry_repos, remote_key, validate_metadata

LINK = re.compile(r"\[([^\]]+)\]\((<[^>]+>|[^)\s]+)\)")


def links(path, root):
    fence = None
    for line in path.read_text().splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
            continue
        if fence:
            continue
        masked = re.sub(r"`[^`]*`", lambda m: " " * len(m[0]), line)
        for match in LINK.finditer(masked):
            url = urlsplit(match[2].strip("<>"))
            if url.scheme or url.netloc or not url.path:
                continue
            target = (path.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                raise ValueError(f"{path}: 링크 대상 없음 {match[2]}")
            yield target, line[match.end():].strip()


def topic_description(path):
    lines = path.read_text().splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError(f"{path}: frontmatter 없음")
    fields = {}
    for line in lines[1:lines.index("---", 1)]:
        key, sep, value = line.partition(":")
        if sep and key in ("name", "description"):
            if key in fields:
                raise ValueError(f"{path}: {key} 중복")
            value = value.strip()
            fields[key] = value[1:-1] if len(value) > 1 and value[0] in "'\"" and value[0] == value[-1] else value
    if fields.get("name") != path.stem or not fields.get("description"):
        raise ValueError(f"{path}: 파일명과 name 또는 description 확인")
    return fields["description"]


def validate(root):
    root = root.resolve()
    registry = read(root / "registry.json")
    repos = registry_repos(registry)
    for domain, group in registry["domains"].items():
        if not isinstance(group["description"], str) or not group["description"].strip():
            raise ValueError(f"{domain}: 도메인 설명 없음")
        if not (root / "knowledge" / domain).is_dir():
            raise ValueError(f"{domain}: 담당 도메인 폴더 없음")
    seen = set()
    for key, repo in repos.items():
        validate_metadata(repo)
        if "status" in repo:
            raise ValueError(f"{key}: 레포 등록에 status를 사용하지 않습니다")
        origin = remote_key(repo["remote"])
        if origin in seen or not repo["defaultBranch"]:
            raise ValueError(f"{key}: 원격 중복 또는 PR 대상 브랜치 없음")
        seen.add(origin)
        state = read(root / "state" / f"{key}.json")
        position(state["cursor"])
        if not isinstance(state["deferred"], list):
            raise ValueError(f"{key}: 보류한 PR 목록 형식 오류")
        for row in state["deferred"]:
            position(row)
            if not row["reason"] or not row["url"] or row["number"] <= 0:
                raise ValueError(f"{key}: 보류 사유·PR 주소·번호 확인")
    if {p.stem for p in (root / "state").glob("*.json")} != set(repos):
        raise ValueError("등록 레포와 상태 파일 불일치")
    pairs = set()
    for edge in read(root / "deps.json")["edges"]:
        if not isinstance(edge, dict) or not all(isinstance(edge.get(k), str) for k in ("from", "to", "reason")):
            raise ValueError("deps.json: 의존 관계 항목은 from·to·reason이 필요합니다")
        pair = edge["from"], edge["to"]
        if not set(pair) <= repos.keys() or pair[0] == pair[1] or pair in pairs or not edge["reason"].strip():
            raise ValueError(f"의존 방향·이유 확인 {pair}")
        pairs.add(pair)
    knowledge = root / "knowledge"
    index = knowledge / "_index.md"
    listed = list(links(index, root))
    domains = {p for p in knowledge.iterdir() if p.is_dir()}
    if set(knowledge.glob("*.md")) != {index}:
        raise ValueError("위키 문서는 도메인 폴더에 둡니다")
    for folder in domains:
        domain_index = folder / "_index.md"
        described = [text for target, text in listed if target == domain_index]
        if not described:
            raise ValueError(f"{domain_index}: 전체 인덱스에 링크 없음")
        if any(not text.startswith("— ") or not text[2:].strip() for text in described):
            raise ValueError(f"{index}: {folder.name} 담당 업무 설명 없음")
        entries = list(links(domain_index, root))
        if index not in {target for target, _ in entries}:
            raise ValueError(f"{domain_index}: 전체 인덱스로 돌아가는 링크 없음")
        for path in folder.iterdir():
            if path.is_dir():
                raise ValueError(f"{path}: 위키 문서는 도메인 폴더 바로 아래에 둡니다")
            if path == domain_index or path.suffix != ".md":
                continue
            expected = topic_description(path)
            descriptions = [text for target, text in entries if target == path]
            if not descriptions or any(text != "— " + expected for text in descriptions):
                raise ValueError(f"{domain_index}: {path.name} 링크 또는 설명 불일치")
            list(links(path, root))


if __name__ == "__main__":
    try:
        validate(Path(sys.argv[1]))
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        sys.exit(str(exc))
