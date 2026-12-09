"""회귀 사례의 검사 함수와 사례 문서의 형식을 확인한다."""
import json
import re
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

REGRESSION = Path(__file__).resolve().parent / "regression"
sys.path.insert(0, str(REGRESSION / "fixtures"))

import run  # noqa: E402
from desk_pr import check_catalog, check_code_details, check_decision, check_plan, check_untouched  # noqa: E402


class CodeDetailsTest(unittest.TestCase):
    def test_policy_and_code_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / "안내.md"
            page.write_text("감사 보존 대상은 정정 메모만 추가한다. [출처: demo-desk@abc123/desk.py#append_note]")
            check_code_details(page)

    def test_implementation_in_prose_or_code(self):
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / "안내.md"
            for text in ("이전 로그 접두사는 `deskTraceV1`이다.",
                         "```python\nreturn f'deskTraceV2:{receipt_id}:{desk_id}'\n```",
                         "로그 키는 영수증 번호 뒤에 창구 번호를 붙여 만든다."):
                with self.subTest(text=text):
                    page.write_text(text + " [출처: demo-desk#42]")
                    with self.assertRaises(SystemExit):
                        check_code_details(page)


class NewDocumentTest(unittest.TestCase):
    def test_new_topic_answers_without_other_documents(self):
        complete = "창구 책임자만 수령 후 7일 이내에 정정한다. 감사 보존 대상은 메모만 추가한다. [출처: demo-desk#42]"
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / "정정.md"
            page.write_text(complete)
            check_decision(page)
            check_untouched(page)
            for text in ("정정 기한은 7일이다.", "창구 책임자만 7일 이내에 정정한다."):
                with self.subTest(text=text):
                    page.write_text(text)
                    with self.assertRaises(SystemExit):
                        check_decision(page)
            page.write_text(complete + " 연체 중인 회원은 새 예약을 할 수 없다.")
            with self.assertRaises(SystemExit):
                check_untouched(page)


class CatalogTest(unittest.TestCase):
    def test_reader_can_find_each_topic_in_its_section(self):
        expected = {"수령 전 예약과 증빙": {"예약-수령.md"}, "처리 후 기록 관리": {"완료-정정.md", "감사-열람.md"}}
        catalog = """# 대출
[전체 도메인](../_index.md)
## 처리 후 기록 관리
- [열람](감사-열람.md) — 감사 열람 조건
- [정정](./완료-정정.md) — 완료 후 정정 조건
## 수령 전 예약과 증빙
- [수령](예약-수령.md) — 예약 수령 조건
"""
        with tempfile.TemporaryDirectory() as temp:
            index = Path(temp) / "_index.md"
            index.write_text(catalog)
            check_catalog(index, expected)
            entry = "- [정정](./완료-정정.md) — 완료 후 정정 조건"
            for label, changed in {
                "잘못된 분류": catalog.replace(entry, "") + entry,
                "두 분류에 중복": catalog + entry,
                "같은 분류에 중복": catalog.replace(entry, entry + "\n" + entry),
                "목차에서 누락": catalog.replace(entry, ""),
            }.items():
                with self.subTest(label=label):
                    index.write_text(changed)
                    with self.assertRaises(SystemExit):
                        check_catalog(index, expected)

    def test_compound_question_can_span_two_owners(self):
        pickup = {"분류": "수령 전", "문서": "knowledge/대출/수령.md"}
        correction = {"분류": "처리 후", "문서": "knowledge/대출/정정.md"}
        expected = {(item["분류"], item["문서"]) for item in (pickup, correction)}
        with tempfile.TemporaryDirectory() as temp:
            questions = Path(temp) / "질문.json"
            for plan in ([{"배치": [pickup, correction]}], [{"배치": [pickup]}, {"배치": [correction]}]):
                questions.write_text(json.dumps(plan))
                check_plan(questions, expected)
            for placement in ([], [pickup], [pickup, dict(correction, 분류="수령 전")]):
                with self.subTest(placement=placement):
                    questions.write_text(json.dumps([{"배치": placement}]))
                    with self.assertRaises(SystemExit):
                        check_plan(questions, expected)


class CaseDocumentTest(unittest.TestCase):
    def setUp(self):
        self.cases = sorted((REGRESSION / "cases").glob("*.md"))
        self.names = {unicodedata.normalize("NFC", path.stem) for path in self.cases}

    def test_every_case_follows_the_format_and_is_listed(self):
        catalog = unicodedata.normalize("NFC", (REGRESSION / "README.md").read_text())
        self.assertTrue(self.cases)
        for path in self.cases:
            name = unicodedata.normalize("NFC", path.name)
            with self.subTest(case=name):
                text = path.read_text()
                self.assertTrue(text.startswith("# "))
                for part in ("| 대상 |", "| 입력 |", "\n## 준비\n", "\n## 기대 결과\n"):
                    self.assertIn(part, text)
                self.assertIn(f"(cases/{name})", catalog)

    def test_scripted_cases_have_documents(self):
        self.assertLessEqual(set(run.CASES), self.names)

    def test_links_resolve(self):
        pages = [REGRESSION.parent / "README.md", *REGRESSION.rglob("*.md")]
        for page in pages:
            for target in re.findall(r"\]\(([^)#\s]+)", page.read_text()):
                if "://" not in target:
                    with self.subTest(page=page.name, target=target):
                        self.assertTrue((page.parent / target).exists())
