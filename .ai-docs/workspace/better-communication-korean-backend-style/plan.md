# better-communication-korean-backend-style 점진적 공개와 실무 한국어 문체로 응답 원칙 개편

## 의도

4.7.0 응답 원칙은 결론 → 위험·조치 → 전체 요약 → 세부 순서만 정하고, 어느 단계에서 읽기를 멈춰도 되는지와 한국 백엔드 실무 문체(용어, 번역투·관료투·AI 상투구)를 정하지 않습니다. 여러 에이전트를 병렬로 돌리는 사용자가 결론과 조치만 읽거나 요약 표까지만 읽고 판단할 수 있고, 응답이 실무 슬랙·PR 문체로 나오면 끝납니다.

## 확인한 사실

- 4.7.0의 SessionStart 훅은 `rules/agent-guide.md` 한 파일(3,132자)을 그대로 주입함 (`better-communication/hooks/session_start.sh`)
- `tests/test_plugins.py`의 훅 출력 단언은 주입 내용이 `rules/agent-guide.md` 본문과 같은지만 확인하므로 본문 교체로 바뀌지 않음

## 합의

### 응답 원칙 교체

- **바꾸는 것**: `rules/agent-guide.md`를 사용자가 준 수정안 2차로 바꿈
- **모양**: 절은 `점진적 공개`(결론과 조치 → 전체 지도 → 선택적 상세), `문장 호흡과 밀도`, `정확성과 맥락 자급`, `자연스러운 실무 한국어`, `작업 중 결정이 필요할 때`(질문 형식 예시 포함)이며 4,302자임. 원문 끝 `markdown` 예시 블록에 닫는 펜스가 없어 추가함
- **이유**: 사용자가 4.7.0, 수정안 1차, 수정안 2차의 응답을 같은 입력 20개로 비교한 뒤 2차를 고름. 1차는 `[확인 필요]` 태그를 9회 붙이고 2문장 불릿이 10개에서 28개로 늘어 버림
- **적용 범위**: `better-communication/rules/agent-guide.md`

### 버전과 안내 문서

- **바꾸는 것**: better-communication을 4.8.0으로, 마켓플레이스를 4.34.0으로 올리고 README의 소개·응답 작성 기준·질문 작성 기준을 새 원칙에 맞춤
- **모양**: 플러그인 설명 문구와 훅 안내 문구는 4.7.0 그대로임
- **이유**: 주입하는 원칙의 구성이 바뀌어 마이너 버전을 올림
- **적용 범위**: `better-communication/.claude-plugin/plugin.json`, `better-communication/.codex-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `better-communication/README.md`

## 연결

- 사내판 `onestore-devcenter-claude-plugin-marketplace`의 `plugins/devcenter-comms`가 이 플러그인을 버전 그대로 미러링함. 이 저장소의 PR을 먼저 머지하고 사내판 PR을 머지함

## 검증

- `python3 -m unittest discover -s tests -p 'test_*.py'` — 모든 테스트 통과
- `python3 tests/check_codex.py` — 종료 코드 0
- Claude Code에 `--plugin-dir`로 4.7.0·수정안 1차·수정안 2차 규칙을 로드해 같은 폴더 `cases.json`의 입력 20개를 Sonnet 5.5로 한 번씩 실행함. 결과는 같은 폴더 `responses.json`, 사람이 읽을 비교는 `comparison.md`

## 범위 밖

- 사내판 `devcenter-comms` 반영
- Opus·Fable과 Codex에서의 응답 확인, 긴 실제 세션에서의 준수 확인
