import tempfile
import unittest
from pathlib import Path

from update_topics import check_transcription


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
