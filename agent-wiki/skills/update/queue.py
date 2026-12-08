"""호스트에서 수집한 머지된 PR을 고르고 검증 결과를 레포별 처리 상태에 반영한다."""
import argparse
import copy
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from wiki import component, instant, position, read, registry_repos, write


def in_baseline(workspace, key, sha, baseline):
    result = subprocess.run(["git", "-C", str(workspace / key), "merge-base",
                             "--is-ancestor", sha, baseline], capture_output=True, text=True)
    if result.returncode not in (0, 1):
        raise ValueError(f"{key}: 레포 등록 당시 커밋을 확인할 수 없음 {result.stderr.strip()}")
    return result.returncode == 0


def candidates(workspace, key, repo, state, page, cutoff):
    if page.get("complete") is not True or page["remote"] != repo["remote"] or page["branch"] != repo["defaultBranch"]:
        raise ValueError(f"{key}: 등록한 원격·PR 대상 브랜치의 전체 PR 목록 필요")
    cursor = position(state["cursor"])
    rows = {row["number"]: dict(row) for row in state["deferred"]}
    seen = {}
    for raw in page["pulls"]:
        when, number = position(raw)
        if number == 0 or not raw["url"]:
            raise ValueError(f"{key}: PR 번호·원문 주소 필요")
        if ((when, number) <= cursor and number not in rows) or when >= cutoff:
            continue
        row = {field: raw[field] for field in ("number", "at", "url", "sha")}
        if number in seen and row != seen[number]:
            raise ValueError(f"{key}: PR {number}의 수집 정보가 서로 다릅니다")
        seen[number] = row
        previous = rows.get(number, {})
        baseline = previous.get("baseline")
        if state.get("baseline") and when <= instant(state["baselineThrough"]):
            baseline = state["baseline"]
        if baseline and row["sha"]:
            try:
                if in_baseline(workspace, key, row["sha"], baseline):
                    if previous:
                        rows[number] = {**previous, **row, "alreadyIncluded": True}
                    continue
            except ValueError:
                row["sha"] = None
        rows[number] = {**previous, **row}
        if baseline and not row["sha"]:
            rows[number]["baseline"] = baseline
    return rows


def select(wiki, workspace, snapshot, limit=None):
    if limit is not None and limit < 0:
        raise ValueError("상한은 0 이상이어야 합니다")
    repos = registry_repos(read(wiki / "registry.json"))
    pages = snapshot["repos"]
    cutoff = instant(snapshot["until"]).replace(microsecond=0)
    if set(pages) != set(repos):
        raise ValueError("모든 등록 레포의 수집 결과 또는 오류가 필요합니다")
    work = {"until": snapshot["until"], "states": {}, "items": [], "skipped": {}}
    for key, repo in repos.items():
        component(key)
        page = pages[key]
        if page.get("error"):
            work["skipped"][key] = page["error"]
            continue
        state = read(wiki / "state" / f"{key}.json")
        try:
            rows = candidates(workspace, key, repo, state, page, cutoff)
        except (ValueError, KeyError, TypeError) as exc:
            work["skipped"][key] = str(exc)
            continue
        work["states"][key] = state
        for row in rows.values():
            work["items"].append({**row, "repo": key})
    # 보류 재시도는 마지막 시도 시각으로 정렬해 같은 항목이 상한을 계속 차지하지 않게 한다.
    work["items"].sort(key=lambda r: (instant(r.get("attemptedAt", r["at"])), r["repo"], position(r)))
    work["items"] = work["items"][:limit]
    return work


def apply(wiki, work, reviews):
    expected = {(item["repo"], item["number"]) for item in work["items"]}
    results = {(r["repo"], r["number"]): r for r in reviews}
    if len(results) != len(reviews) or set(results) != expected:
        raise ValueError("선택한 각 PR의 검증 결과가 필요합니다")
    changed = {}
    for item in work["items"]:
        key, number = component(item["repo"]), item["number"]
        if key not in changed:
            changed[key] = copy.deepcopy(work["states"][key])
        state = changed[key]
        review = results[key, number]
        deferred = [r for r in state["deferred"] if r["number"] != number]
        if not item["sha"] and review["status"] == "done":
            raise ValueError(f"{key} #{number}: PR 머지 결과 커밋 미확인, 보류 필요")
        if review["status"] == "deferred" and review.get("reason", "").strip():
            deferred.append({**{k: item[k] for k in ("number", "at", "url", "sha")},
                             **({"baseline": item["baseline"]} if item.get("baseline") else {}),
                             "reason": review["reason"], "attemptedAt": work["until"]})
        elif review["status"] != "done":
            raise ValueError(f"{key} #{number}: 검증 완료 또는 보류 사유 필요")
        state["deferred"] = deferred
        if position(item) > position(state["cursor"]):
            state["cursor"] = {k: item[k] for k in ("at", "number")}
            if state.get("baseline") and position(item)[0] > instant(state["baselineThrough"]):
                del state["baseline"], state["baselineThrough"]
    for key in changed:
        if read(wiki / "state" / f"{key}.json") != work["states"][key]:
            raise ValueError(f"{key}: 수집 뒤 처리 상태가 바뀌었습니다. 최신 위키 커밋에서 다시 수집하세요.")
    for key, state in changed.items():
        write(wiki / "state" / f"{key}.json", state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("select")
    for arg in ("wiki", "workspace", "snapshot", "output"):
        plan.add_argument(arg, type=Path)
    plan.add_argument("--limit", type=int)
    finish = commands.add_parser("apply")
    for arg in ("wiki", "work", "reviews"):
        finish.add_argument(arg, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "select":
            write(args.output, select(args.wiki, args.workspace.expanduser(), read(args.snapshot), args.limit))
        else:
            apply(args.wiki, read(args.work), read(args.reviews))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
