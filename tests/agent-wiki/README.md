# agent-wiki 테스트

| 종류 | 위치 | 실행 |
|---|---|---|
| Python 테스트 | `test_*.py` | `python3 -m unittest discover -s tests/agent-wiki` |
| 모델 회귀 테스트 | [regression/](regression/README.md) | 메인 에이전트가 사례를 준비하고 서브에이전트가 한 번 실행한다. |

Python 테스트는 모델을 호출하지 않는다. 플러그인 스크립트의 구조·등록·수집·게시 동작과, 회귀 사례의 검사 함수와 문서 형식을 확인한다.
