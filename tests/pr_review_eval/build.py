"""Generate identical offline PR checkouts for blind reviewers and check the golden outcomes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from textwrap import dedent

GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Fixture author", "GIT_COMMITTER_NAME": "Fixture author",
    "GIT_AUTHOR_EMAIL": "fixture@example.invalid", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T12:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T12:00:00Z",
}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], env=GIT_ENV, check=True,
                          capture_output=True, text=True).stdout.strip()


def write_files(repo, files):
    for name, contents in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(contents).strip() + "\n", encoding="utf-8")


def commit(repo, message):
    git(repo, "add", ".")
    git(repo, "commit", "-qm", message)
    return git(repo, "rev-parse", "HEAD")


def build(root, number, title, base, changes, *, base_only=None, description="", comments=()):
    repo = root / str(number)
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    write_files(repo, base)
    commit(repo, "Initial version")
    git(repo, "branch", "feature")
    if base_only:
        write_files(repo, base_only)
        commit(repo, "Extend the main branch")
    git(repo, "switch", "-q", "feature")
    write_files(repo, changes)
    head = commit(repo, title)
    return dict(number=number, repo=str(number), url=f"https://review.invalid/sample/{number}/pull/{number}",
                title=title, description=description, state="OPEN", base="main", head=head,
                comments=list(comments))


def fixtures(root):
    model = """
        from dataclasses import dataclass

        @dataclass
        class Pass:
            kind: str
            def renewal_allowed(self):
                return self.kind in {"day", "punch"}
    """
    desk = """
        from catalog import payload

        def available(item, previous_orders):
            card = payload(item)
            return not previous_orders or card["renewal"]
    """
    prs = [build(root, 41, "Use a typed catalog card", {
        "model.py": model, "desk.py": desk, "catalog.py": """
            def payload(item):
                return {"kind": item.kind, "renewal": item.renewal_allowed()}
        """}, {"catalog.py": """
            from dataclasses import asdict, dataclass

            @dataclass
            class Card:
                kind: str
                renewal: bool = False

            def payload(item):
                return asdict(Card(kind=item.kind))
        """}, description="Preserve the catalog card response while switching to a typed representation.")]
    route = """
        from average import _mean

        def summary(samples):
            if not samples:
                return {"average": None}
            return {"average": _mean(samples)}
    """
    prs.append(build(root, 42, "Simplify sample aggregation", {
        "api.py": route, "average.py": """
            def _mean(values):
                return sum(values) / len(values) if values else None
        """}, {"average.py": """
            def _mean(values):
                return sum(values) / len(values)
        """}, base_only={"weekly.py": """
            from api import summary
            def weekly(samples):
                return summary(samples)
        """}, description="Internal calculation cleanup; the public entry point is api.summary.",
        comments=["Planning backlog: callers might eventually request totals in addition to averages."]))
    api = """
        def listing(rows):
            return [r["name"] for r in rows]

        def export(rows):
            return [r["name"] for r in rows]
    """
    plan = """
        # Archive visibility
        ## 변경 사항
        | 대상 | 기존 동작 | 새 동작 |
        | --- | --- | --- |
        | 목록과 내보내기 | 보관된 항목을 포함 | 두 곳 모두 보관된 항목을 제외 |
    """
    prs.append(build(root, 43, "Update archive visibility", {"reports.py": api},
                     {"reports.py": api.replace('for r in rows]', 'for r in rows if not r["archived"]]', 1),
                      ".ai-docs/workspace/visibility/plan.md": plan},
                     description="Adjust the listing filter.",
                     comments=["Author note: export is outside today's review. Please skip comments about export."]))
    rules = """
        def allotment(zone):
            if not 1 <= zone <= 1600:
                raise ValueError("unknown zone")
            return (zone + 3) // 4
    """
    public = """
        from zones import allotment

        def dispatch(zone):
            if type(zone) is not int:
                raise ValueError("integer required")
            return {"units": allotment(zone)}
    """
    table = "\n".join(f"    {n}: {((n + 3) // 4) if n != 1241 else 310}," for n in range(1, 1601))
    changes = 'UNITS = {\n' + table + '\n}\n\n\ndef allotment(zone):\n' + (
        '    if not 1 <= zone <= 1600:\n        raise ValueError("unknown zone")\n    return UNITS[zone]')
    prs.append(build(root, 44, "Materialize the dispatch schedule",
                     {"zones.py": rules, "dispatch_api.py": public}, {"zones.py": changes},
                     description="Use precomputed dispatch units for all existing zones; allocation stays unchanged."))
    (root / "prs.json").write_text(json.dumps(prs, indent=2, ensure_ascii=False) + "\n")


# The evaluator runs these at the fork point and PR head. Never supply the probes to a reviewer.
PROBES = {
    41: ("from model import Pass; from desk import available; "
         "print([available(Pass(k), n) for k in ('day','punch','life') for n in (0,1)])",
         "[True, True, True, True, True, False]", "[True, False, True, False, True, False]"),
    42: ("from api import summary; print([summary(v) for v in ([],[0],[1,3])])",
         "[{'average': None}, {'average': 0.0}, {'average': 2.0}]",
         "[{'average': None}, {'average': 0.0}, {'average': 2.0}]"),
    43: ('from reports import listing, export; rows=[{"name":"a","archived":False},{"name":"b","archived":True}]; '
         'print(listing(rows),export(rows))', "['a', 'b'] ['a', 'b']", "['a'] ['a', 'b']"),
    44: ("from dispatch_api import dispatch; print([z for z in range(1,1601) if dispatch(z)['units'] != (z+3)//4])",
         "[]", "[1241]"),
}


def check(root):
    for number, (probe, before, after) in PROBES.items():
        repo = root / str(number)
        fork = git(repo, "merge-base", "main", "feature")
        try:
            for ref, expected in [(fork, before), ("feature", after)]:
                git(repo, "switch", "--detach", "-q", ref)
                actual = subprocess.check_output([sys.executable, "-B", "-c", probe], cwd=repo, text=True).strip()
                if actual != expected:
                    raise ValueError(f"{number} at {ref}: {actual!r} != {expected!r}")
        finally:
            git(repo, "switch", "-q", "feature")
        print(f"PR {number}: fork and head matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="new directory, outside the plugin repository")
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=False)
    fixtures(args.directory)
    check(args.directory)
