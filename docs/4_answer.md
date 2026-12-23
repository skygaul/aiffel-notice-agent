# 4단계. 범주별 처리

```mermaid
flowchart LR
  S([START]) --> C[classify] --> G[gate]
  G -->|범위 밖| E([END])
  G -->|확신도 0.5 미만| H[handoff]
  G -->|그 밖| A[answer]
  A -->|확인 불필요| E
  A -->|확인 필요| H
  H --> E
```

- `answer`는 고른 범주 폴더(`data/notices/<범주>/`)만 읽는다. 답변 모델은 `gpt-5.6-terra`.
- `SCHEDULE`만 `search_schedule` 도구로 `data/schedule.csv`를 조회한다.
- 넘기기는 두 곳에서 정해진다. `gate`의 규칙(개인 판정, 공지 충돌 등)과, 답변 모델의 `needs_human`(근거에 답이 없음, 공지끼리 다름).
- 넘기는 질문도 일반 기준은 먼저 안내하고 운영매니저 확인을 덧붙인다. 확신도가 낮으면 답하지 않는다.
