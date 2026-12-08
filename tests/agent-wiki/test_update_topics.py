import json
import tempfile
import unittest
from pathlib import Path

from update_topics import check_catalog, check_plan, check_transcription


class TranscriptionTest(unittest.TestCase):
    def test_policy_and_code_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / "안내.md"
            page.write_text("감사 보존 대상은 정정 메모만 추가한다. [출처: demo-desk@abc123/desk.py#append_note]")
            check_transcription(page)

    def test_implementation_in_prose_or_code(self):
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / "안내.md"
            for text in ("이전 로그 접두사는 `deskTraceV1`이다.",
                         "```python\nreturn f'deskTraceV2:{receipt_id}:{desk_id}'\n```",
                         "로그 키는 영수증 번호 뒤에 창구 번호를 붙여 만든다."):
                with self.subTest(text=text):
                    page.write_text(text + " [출처: demo-desk#42]")
                    with self.assertRaises(SystemExit):
                        check_transcription(page)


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
