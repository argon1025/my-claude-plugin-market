# agent-wiki 테스트

| 테스트 | 확인 범위 |
| --- | --- |
| Python | 위키 동기화, 저장소 등록, PR 수집·반영, 테스트 문서 형식 |
| [모델 회귀 테스트](regression/README.md) | 임시 위키의 문서 변경과 질문별 답변 |

Python 테스트는 저장소 루트에서 실행하며 모델을 호출하지 않습니다.

```sh
python3 -m unittest discover -s tests/agent-wiki
```
