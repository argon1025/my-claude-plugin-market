# better-communication-unified-format 응답 규칙과 질문 규칙 통합

## 의도

4.5.1은 응답 규칙(`rules/agent-guide.md`)과 질문 규칙(`rules/question-guide.md`)을 두 파일로 나눠 주입하고, 작업 보고를 짧은 보고·긴 보고 두 형식으로, 짧은 답변을 목록 없는 문단으로 나눠 씁니다. 여러 에이전트를 병렬로 돌리는 사용자는 상황마다 다른 형식을 읽어야 합니다. 겹치는 규칙을 한 파일로 합치고, 모든 출력이 "두괄식 1줄 + 1불릿 1문장 + 하위 불릿" 한 패턴으로 나오면 끝납니다.

## 확인한 사실

- 4.5.1의 SessionStart 훅은 `agent-guide.md`와 `question-guide.md`를 이어 7,295자를 주입함 (`better-communication/hooks/session_start.sh`)
- `tests/test_plugins.py`의 `test_communication_context_and_prompt_reminder`가 두 파일을 이은 주입 내용을 단언함

## 합의

### 규칙 파일 통합

- **바꾸는 것**: `rules/agent-guide.md`를 사용자가 준 통합 지침(2차)으로 바꾸고, 내용이 그 안으로 들어간 `rules/question-guide.md`를 지움
- **모양**: 절은 `공통 원칙`, `공통 형식`, `문체와 표기`, `상황별 구성`(작업 보고·작업 중 질문), `출력 예시`이며 SessionStart 훅은 `agent-guide.md` 하나(5,975자)만 주입함. 단순 Q&A도 결론 한 줄 아래 불릿을 쓰고, 작업 보고와 문서는 변경이 1건이어도 `###`(PR·문서는 `##`) 소제목으로 나눔
- **이유**: 사용자가 4.5.1, 통합안 1차(단순 Q&A는 문단, 묶음이 2개 이상일 때만 소제목), 통합안 2차의 응답을 같은 입력 17개로 비교한 뒤 2차를 고름
- **적용 범위**: `better-communication/hooks/session_start.sh`, `better-communication/hooks/user_prompt_submit.sh`의 안내 문구, `tests/test_plugins.py`의 훅 출력 단언

### 버전과 안내 문서

- **바꾸는 것**: better-communication을 4.6.0으로, 마켓플레이스를 4.24.0으로 올리고 README의 동작 방식·응답 작성 기준·질문 작성 기준을 새 규칙에 맞춤
- **모양**: 플러그인 설명 문구는 4.5.1 그대로임
- **이유**: 주입 파일 구성과 출력 형식이 바뀌어 마이너 버전을 올림
- **적용 범위**: `better-communication/.claude-plugin/plugin.json`, `better-communication/.codex-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `better-communication/README.md`

## 연결

- 사내판 `onestore-devcenter-claude-plugin-marketplace`의 `plugins/devcenter-comms`가 이 플러그인을 버전 그대로 미러링함. 이 저장소의 PR을 먼저 머지하고 사내판 PR을 머지함

## 검증

- `python3 -m unittest discover -s tests -p 'test_*.py'` — 모든 테스트 통과
- `python3 tests/check_codex.py` — 종료 코드 0
- Claude Code에 `--plugin-dir`로 현재·통합안 1차·통합안 2차 규칙을 로드해 같은 폴더 `cases.json`의 입력을 Opus 5.5로 실행함. 결과는 같은 폴더 `responses.json`, 사람이 읽을 비교는 `comparison.md`

## 범위 밖

- 사내판 `devcenter-comms` 반영
- Fable 5.2와 Codex에서의 응답 확인, 긴 실제 세션에서의 준수 확인
