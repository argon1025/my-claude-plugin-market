# better-communication-question-guide 작업 기록

- `why` better-communication 4.4.0은 사용자가 낸 초안(고정 보고 흐름, 3줄 이상 줄글 금지, 모든 질문에 쓰는 고정 템플릿으로 규칙 전체를 교체)을 그대로 쓰지 않고, 4.3.0 규칙에 어휘 규칙·완료 보고 순서·질문 규칙을 더하는 절충안으로 정함 — 같은 입력 8개를 Fable 5.2로 한 번씩 실행하니 응답 길이 합계가 4.3.0은 2,683자, 초안은 7,496자, 4.4.0은 3,546자였고, 초안은 "작업 다 됐어?"에 굵은 제목 4개를 붙이고 한 줄 범위 확인(111자)에도 A/B/C 템플릿(923자)을 적용함
  - source: 사용자 확인 2026-11-30
  - evidence: 같은 폴더 `responses.json`, 초안 원문은 같은 폴더 `rules-draft.md`
- `why` better-communication의 질문 규칙은 `rules/question-guide.md`로 나누고 SessionStart 훅이 `rules/agent-guide.md` 뒤에 이어 한 번에 주입함 — 사용자 문장 "응답, 질문 지침을 추가하고 훅에서 같이 넣어주던지"이며, 파일을 둘로 나누는 구성은 이 문장을 근거로 에이전트가 정함
  - source: 사용자 확인 2026-11-30
- `constraint` better-communication의 질문 형식에 추천 칸을 고정으로 두면 사용자의 뜻이나 사용자만 아는 사실을 묻는 질문에서도 모델이 의도를 추측해 추천하고 입력에 없는 동작을 선택지에 채움 — 초안 조건의 범위 확인 응답에 "'검증'은 보통 입력값 검사를 가리킵니다"라는 추천 이유와 "기존에 쌓인 이력은 삭제하지 않고 그대로 둡니다"가 들어갔고, 그래서 4.4.0은 추천·선택지 형식을 에이전트가 검토한 방식 중에서 고르는 결정에만 적용함
  - evidence: 같은 폴더 `responses.json`의 draft·ambiguous_removal
- `constraint` 초안의 `연쇄 질문 금지`(이어질 세부 결정을 추천안에 묶어 한 번에 승인)는 plan-workflow `references/question-guide.md`의 "선택지 하나에는 결정 하나"와 충돌함 — 초안 조건에서 "첫 번째 질문 하나만" 요청에 선택지 하나가 ID 발급 방식과 변경 허용 범위를 함께 담았고, 4.4.0은 한 메시지에 결정 하나를 기본으로 하고 서로 독립적인 결정 2~3개가 동시에 막혔을 때만 한 번에 묻으며(사용자가 직접 고친 규칙), 선택지에 따라오는 필드 이름·기본값·화면 문구만 선택지에 적고 질문 절차가 따로 있는 작업은 그 절차를 먼저 따르게 함
  - evidence: 같은 폴더 `responses.json`의 draft·planning_question
- `constraint` better-communication 4.4.0의 응답 검증은 조건·입력마다 한 번 실행한 결과(Fable 5.2와 Opus 5.5, 가상 기록, 도구 없음, `--plugin-dir` 로드)이며, 질문 도구(AskUserQuestion)로 물을 때의 형식과 긴 세션에서의 준수, Codex에서의 응답은 확인하지 못함 — `claude -p --tools AskUserQuestion`은 초기화 이벤트의 도구 목록이 비어 있어 본문으로 물었음
  - evidence: 같은 폴더 `responses.json`의 final-tool·escalation
- `constraint` plan-workflow 문서(`references/plan-format.md`, `references/question-guide.md`, `references/record-format.md`)는 `버린 대안`·`고른 이유`·`업무 낱말`을 직접 쓰며, 응답에 나오는 어색한 순우리말이 이 어휘를 따라 쓴 결과인지는 확인하지 않았고 4.4.0은 이 문서들을 고치지 않음 — 4.3.0 조건의 입력 8개에서는 `고른 안`·`버린 안`이 나오지 않아 4.4.0 어휘 규칙의 효과도 측정하지 못함
  - evidence: plan-workflow/references/plan-format.md, 같은 폴더 `responses.json`의 cur 조건
- `constraint` 한국어 응답에서 괄호·따옴표·백틱으로 끝나는 구절을 굵게 감싸고 조사를 바로 붙이면(`**1번(주문 기록 유지)**을`, ``**`refundSummary`**를``) CommonMark의 닫는 강조 규칙에 걸려 굵게 표시되지 않고 `**`가 그대로 보임 — better-communication 질문 규칙의 추천 문구와 예시가 이 모양이어서 Opus 5.5 응답 4건에서 8곳, Fable 5.2 응답 1건에서 3곳이 나왔고, `**1번**(주문 기록 유지)을`이나 `**1번(주문 기록 유지)을**`은 굵게 표시되며, 규칙의 추천 문구와 예시를 앞의 형태로 고친 뒤 재실행 6건에서는 나오지 않음
  - evidence: `npx marked`·`npx markdown-it`으로 렌더링 확인, 같은 폴더 `responses.json`의 paste-opus·paste-fable 조건
