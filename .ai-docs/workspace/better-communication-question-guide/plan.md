# better-communication-question-guide 응답 규칙 보강과 질문 규칙 추가

## 의도

여러 에이전트를 병렬로 돌리는 사용자는 작업마다 맥락을 다시 떠올려야 해서 인지 부하가 큽니다. 에이전트가 작업 중에 던지는 질문은 그 메시지만 읽고는 답할 수 없고, 새 모델의 응답에는 번역투와 어색한 순우리말 표현이 섞입니다. better-communication이 주입하는 규칙만으로 응답이 짧고 자연스럽게 유지되고, 작업 중 질문이 첫 두 줄만 읽고 번호로 답할 수 있는 형태로 나오면 끝납니다.

## 확인한 사실

- 4.3.0은 `better-communication/rules/agent-guide.md` 한 파일을 SessionStart 훅이 주입하고, 질문을 쓰는 방법은 "확인이 필요한 답변" 문단 하나뿐임 (`better-communication/hooks/session_start.sh`)
- 사용자가 처음 낸 초안(고정 보고 흐름, 줄글 금지, 모든 질문에 쓰는 고정 템플릿)으로 규칙 전체를 바꾸면 같은 입력 8개의 응답 길이 합계가 2,683자에서 7,496자가 됨 (같은 폴더 `responses.json`의 cur·draft 조건)
- plan-workflow의 질문 기준은 한 메시지에 물음 하나, 선택지 하나에 결정 하나를 요구함 (`plan-workflow/references/question-guide.md`)

## 합의

### 응답 규칙 보강

- **바꾸는 것**: 응답 규칙에 되묻기, 완료 보고 구성, 짧은 문단과 단문, 절제된 강조, 번역투·평가 부사 금지, 개발 용어 표기, 괄호 풀이 기준을 더하고 문단형 서술을 굵은 라벨이 붙은 불릿으로 바꿈
- **모양**: 절은 `필요한 만큼만 답하기`, `읽기 쉽고 구체적으로 쓰기`, `짧아도 의미는 보존하기`, `짧은 답변 예시` 넷이고, 길이·문단 기준은 채팅 응답에만 적용한다는 적용 범위 문단을 머리에 둠
- **이유**: 초안처럼 고정 보고 목차와 금지어 목록을 두는 방식은 짧은 답을 보고서로 만들어 제외했고, 4.3.0의 간결함 규칙을 유지한 채 필요한 규칙만 더함
- **적용 범위**: `better-communication/rules/agent-guide.md`

### 질문 규칙 추가와 훅 주입

- **바꾸는 것**: 작업 중 사용자의 결정이 필요해 멈출 때 쓰는 질문 규칙을 새 파일로 두고, SessionStart 훅이 응답 규칙 뒤에 이어 한 번에 주입함
- **모양**: 첫 줄에 작업 이름·진행 단계·정해야 할 내용, 이어서 추천과 이유, 번호 선택지(추천안이 1번), 형태가 달라질 때의 선택지별 미리보기, 사전 확인 근거 순서임. 독립적인 결정 2~3개는 `A`, `B` 라벨로 묶어 `A1, B2`처럼 답하게 하고, 사용자의 의도나 사용자만 아는 사실을 묻는 질문에는 이 형식을 쓰지 않음
- **이유**: 모든 질문에 고정 템플릿을 쓰는 방식은 한 줄 확인 질문까지 길게 만들고 추측한 추천을 넣어 제외했고, 질문 절차가 따로 있는 작업은 그 절차를 먼저 따르게 해 plan-workflow와 충돌하지 않게 함
- **적용 범위**: `better-communication/rules/question-guide.md`, `better-communication/hooks/session_start.sh`, `better-communication/hooks/user_prompt_submit.sh`, `tests/test_plugins.py`의 훅 출력 단언

### 버전과 안내 문서

- **바꾸는 것**: better-communication을 4.4.0으로, 마켓플레이스를 4.22.0으로 올리고 플러그인 설명과 README에 질문 규칙을 반영함
- **모양**: 플러그인 설명은 "간결하고 이해하기 쉬운 한국어 응답과, 그 메시지만 읽고 답할 수 있는 작업 중 질문 — 응답·질문 규칙을 세션에 자동 주입"임
- **이유**: 주입 내용과 적용 범위가 늘어 마이너 버전을 올림
- **적용 범위**: `better-communication/.claude-plugin/plugin.json`, `better-communication/.codex-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `better-communication/README.md`, `README.md`

## 연결

- 사내판 `onestore-devcenter-claude-plugin-marketplace`의 `plugins/devcenter-comms`가 이 플러그인을 버전 그대로 미러링함. 이 저장소의 PR을 먼저 머지하고 사내판 PR을 머지함

## 검증

- `python3 -m unittest discover -s tests -p 'test_*.py'` — 모든 테스트 통과
- `python3 tests/check_codex.py` — 종료 코드 0
- Claude Code에 `--plugin-dir`로 로드해 같은 입력에 대한 응답을 조건별로 한 번씩 생성하고 사람이 읽어 판단함. 결과는 같은 폴더 `responses.json`

## 범위 밖

- plan-workflow 문서의 `버린 대안`·`고른 이유`·`업무 낱말` 표현 수정
- 질문 도구로 물을 때의 형식과 긴 세션에서의 준수 확인
