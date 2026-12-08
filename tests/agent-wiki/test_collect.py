"""호스트 페이지의 PR 대상 브랜치·머지 경계와 부분 실패를 검증한다."""
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

path = Path(__file__).resolve().parents[2] / "agent-wiki/skills/update/collect.py"
spec = importlib.util.spec_from_file_location("wiki_collect", path)
collect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collect)


class HostTests(unittest.TestCase):
    def test_github_pagination_and_closed_unmerged_pr(self):
        at = "2026-12-01T01:02:03Z"
        def pr(n, merged):
            return {"updated_at": at, "number": n, "merged_at": at if merged else None, "base": {"ref": "develop"},
                    "html_url": f"https://github.com/team/shop/pull/{n}", "merge_commit_sha": "a" * 40}
        pages = [[pr(n, n != 20) for n in range(1, 101)], [pr(101, True)]]
        def gh(args, **kwargs):
            self.assertIn("base=develop", args[-1])
            self.assertTrue(args[-1].endswith(f"page={3-len(pages)}"))
            return subprocess.CompletedProcess(args, 0, json.dumps(pages.pop(0)))
        with patch.object(collect.subprocess, "run", side_effect=gh):
            rows = collect.github("github.com", "team/shop", "develop", collect.instant(at))
        self.assertEqual(len(rows), 100)
        self.assertNotIn(20, [r["number"] for r in rows])
        self.assertEqual(rows[-1]["number"], 101)

    def test_bitbucket_branch_activity_and_next_page(self):
        def response(page):
            from io import BytesIO
            return BytesIO(json.dumps(page).encode())
        pr = {"state": "MERGED", "id": 5, "closedDate": 1800000000000, "toRef": {"id": "refs/heads/develop"},
              "links": {"self": [{"href": "https://host/pull-requests/5"}]}}
        client = Mock()
        client.open.side_effect = [
            response({"values": [dict(pr, toRef={"id": "refs/heads/main"})], "isLastPage": False, "nextPageStart": 7}),
            response({"values": [pr], "isLastPage": True}),
            response({"values": [{"action": "MERGED", "commit": {"id": "b" * 40}}], "isLastPage": True})]
        with patch.object(collect, "build_opener", return_value=client):
            rows = collect.bitbucket_server("https://host/scm/team/shop.git", "develop",
                                            collect.instant("2025-01-01T00:00:00Z"))
        self.assertIn("start=7", client.open.call_args_list[1].args[0].full_url)
        self.assertEqual([r["sha"] for r in rows], ["b" * 40])

    def test_independent_host_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repos = {}
            (root / "state").mkdir()
            for slug, remote in (("shop", "https://github.com/team/shop"), ("cms", "https://host/scm/team/shop")):
                repos[slug] = {"remote": remote, "defaultBranch": "develop"}
                (root / "state" / (slug + ".json")).write_text('{"cursor":{"at":"2025-01-01T00:00:00Z"},"deferred":[]}')
            (root / "registry.json").write_text(json.dumps({"domains": {"sales": {"description": "Sales", "repos": repos}}}))
            with patch.object(collect, "github", return_value=[]), patch.object(
                    collect, "bitbucket_server", side_effect=OSError("offline")):
                result = collect.collect(root, "2026-12-01T00:00:00Z")
            self.assertTrue(result["repos"]["shop"]["complete"])
            self.assertEqual(result["repos"]["cms"], {"error": "offline"})
            guide = collect.fallback(root, result, "수집.json")
            self.assertEqual(guide[0], "cms: offline")
            self.assertIn('"remote": "https://host/scm/team/shop", "branch": "develop", "complete": true, "pulls": []',
                          guide[1])
            self.assertIn("develop에 2025-01-01T00:00:00+00:00 이후(같은 시각 포함)", guide[1])
            self.assertEqual(len(guide), 3)
            result["repos"]["cms"] = result["repos"]["shop"]
            self.assertEqual(collect.fallback(root, result, "수집.json"), [])
