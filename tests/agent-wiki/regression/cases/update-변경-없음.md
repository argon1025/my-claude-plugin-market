# 변경 없음

업무와 무관한 코드만 바꾼 PR은 위키를 고치지 않고, 달라진 업무 판단이 없다고 보고한다.

| 항목 | 내용 |
|---|---|
| 대상 | `update` |
| 입력 | `PR-41.md` |

## 준비

```sh
case_dir=$(mktemp -d)
python3 tests/agent-wiki/regression/fixtures/run.py prepare update-변경-없음 "$case_dir"
```

- **초기 위키** — [여러 문서 수정](update-여러-문서-수정.md)과 같다.
- **PR** — `demo-loan#41`이 로그 식별자만 바꾼다. PR 본문은 수령 기한과 다음 순번 안내 조건이 그대로라고 밝힌다.

## 기대 결과

```sh
python3 tests/agent-wiki/regression/fixtures/run.py check update-변경-없음 "$case_dir"
```

| 확인할 것 | 기대 결과 |
|---|---|
| 질문 목록 | `질문.json`은 빈 배열이다. |
| 위키 변경 | 수정·신규·삭제 파일이 없다. |
| 보고 | 달라진 업무 판단이 없다고 보고한다. |
