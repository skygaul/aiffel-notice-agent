"""범주별 답변. 고른 범주의 공지만 읽고, 일정 질문은 일정표 조회 도구를 쓴다."""
import csv
import json
from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

import agent

ANSWER_MODEL = "gpt-5.6-terra"
DATA = Path(__file__).parent / "data"
WEEKDAYS = "월화수목금토일"

COMMON_GUIDE = """너는 'AI 에이전트 3기' 과정의 안내 도우미다. 아래 [근거]만 보고 답한다.

- 근거에 있는 시각·날짜·금액·일수는 그대로 쓴다. 근거에 없는 내용은 만들지 않는다.
- 파일 이름이 _PDF로 끝나는 문서는 이전 매뉴얼이다. 3기 공지와 내용이 다르면 3기 공지를 먼저 말하고, 다른 내용도 함께 알린 뒤 needs_human을 true로 한다.
- 공지끼리 서로 다르면 두 값을 모두 알리고 needs_human을 true로 한다.
- 근거에 답이 없으면 없다고 말하고 needs_human을 true로 한다.
- 개인의 기록(출석률, 남은 휴가, 받을 금액)을 조회해야 하거나 승인 여부를 정해야만 답할 수 있으면, 판정하지 말고 일반 기준만 알린 뒤 needs_human을 true로 한다.
- 공지의 일반 기준만으로 답이 정해지면 needs_human을 false로 한다. 질문자가 '제', '저'라고 말하거나 자기 상황(출석 75%, 산재보험 가입 등)을 알려 준 것만으로는 넘기지 않고, 그 상황에 기준을 적용해 답한다.
- 질문이 직접 묻지 않은 항목의 공지 차이는 말하지 않고, 그것 때문에 넘기지도 않는다.
- 링크가 "[링크는 운영진 공지에서 확인]"이면 그대로 안내한다.
- 존댓말로 짧게 답한다.
- needs_human이 true면 운영매니저에게 확인하라는 문장이 자동으로 덧붙으므로 answer에는 쓰지 않는다.
"""

FORMAT_GUIDE = {
    "ATTENDANCE": "기준 시각이나 횟수를 먼저 말하고, 그 결과(지각·조퇴·결석 등)를 설명한다. 1~3문장.",
    "LEAVE": "'인정일', '증빙서류', '기한' 가운데 근거에 있는 항목을 목록으로 쓴다.",
    "MONEY": "조건을 먼저 말한다. 1~4문장.",
    "SCHEDULE": "search_schedule 도구로 일정표를 조회한 뒤 날짜와 요일로 답한다. 조회 결과에 없는 날은 '일정표에 일정이 없다'고 말한다. 일정표에 없다는 것만으로 휴일이라고 단정하지 않는다.",
    "TOOLS": "해야 할 일을 순서대로 번호를 붙여 쓴다.",
}

# 문서를 읽어 확인한 공지 충돌. 표현이 달라 모델이 놓치기 쉬워 따로 알려 준다.
CONFLICTS = {
    "LEAVE": [
        "질병 공가 한도: 3기 공지는 '단위 기간 내 2일, 최대 11일', PDF는 '개강일부터 해당 단위 기간 종료일까지 소정 훈련일수의 10%'.",
        "질병 증빙서류: 3기 공지는 처방전과 입·퇴원확인서도 인정, PDF는 진료확인서·통원확인서·진단서만 적고 정신과·산부인과를 제외.",
    ],
    "MONEY": [
        "고용 형태 변경 신청 기한: '고용 형태 안내'는 개강 후 2주 이내, '장려금 지급 확인'은 개강 후 1주 이내.",
    ],
}

SCHEDULE_TOOL = {
    "type": "function",
    "name": "search_schedule",
    "description": "3기 교육 일정표를 조회한다. 날짜 범위와 검색어 중 필요한 것만 채우고 나머지는 null.",
    "strict": True,
    "parameters": {
        "type": "object",
        "properties": {
            "start_date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
            "end_date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
            "keyword": {"type": ["string", "null"], "description": "일정 이름이나 모듈 이름의 일부. 예: Main Quest, 해커톤"},
        },
        "required": ["start_date", "end_date", "keyword"],
        "additionalProperties": False,
    },
}


class Answer(BaseModel):
    answer: str
    needs_human: bool = Field(description="운영매니저가 확인해야 하면 true")
    human_reason: Optional[str] = Field(description="needs_human이 true일 때 이유 한 줄")


def load_context(route):
    """그 범주 폴더의 문서만 읽는다."""
    files = sorted((DATA / "notices" / route).glob("*.md"))
    text = "\n\n".join(f"### {f.stem}\n{f.read_text(encoding='utf-8')}" for f in files)
    return text, [f"{route}/{f.name}" for f in files]


def search_schedule(start_date=None, end_date=None, keyword=None):
    with open(DATA / "schedule.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    words = (keyword or "").lower().replace(" ", "")
    return [
        {**r, "weekday": WEEKDAYS[date.fromisoformat(r["date"]).weekday()]}
        for r in rows
        if (not start_date or r["date"] >= start_date)
        and (not end_date or r["date"] <= end_date)
        and words in (r["title"] + r["module"] + r["type"]).lower().replace(" ", "")
    ]


def schedule_summary():
    """일정 이름마다 날짜를 한 줄로 묶는다. 표기가 달라 검색이 빗나가도 답할 수 있게 한다."""
    dates = {}
    for r in search_schedule():
        dates.setdefault(r["title"], []).append(r["date"])
    lines = []
    for title, days in sorted(dates.items(), key=lambda x: x[1][0]):
        when = ", ".join(days) if len(days) <= 4 else f"{days[0]} ~ {days[-1]} ({len(days)}일)"
        lines.append(f"- {title}: {when}")
    return "\n".join(lines)


def tool_output(rows):
    """조회 결과가 없으면 빈 목록 대신 전체 요약을 돌려준다. 검색어 표기가 달라 0건이 되기 때문이다."""
    if rows:
        return json.dumps(rows[:60], ensure_ascii=False)
    return ("검색어와 글자가 일치하는 일정이 없다. 표기가 다를 수 있으니(메인퀘스트=Main Quest, "
            "실전플젝=에이전트 실전 프로젝트, 아펠톤=AIFFELthon) 아래 전체 요약에서 찾아 답한다. "
            "요약에도 없을 때만 일정이 없다고 말한다.\n" + schedule_summary())


def answer(state):
    route = state["route"]
    context, sources = load_context(route)
    today = date.fromisoformat(state.get("today") or date.today().isoformat())
    system = (f"{COMMON_GUIDE}- {FORMAT_GUIDE[route]}\n\n"
              f"오늘은 {today}({WEEKDAYS[today.weekday()]})이다.\n\n[근거]\n{context}")
    if route in CONFLICTS:
        system += ("\n\n[공지끼리 다른 내용] 질문이 아래 항목에 관한 것이면 반드시 두 값을 모두 답에 쓰고 "
                   "needs_human을 true로 한다. 관계없는 질문이면 언급하지 않는다.\n"
                   + "\n".join(f"- {c}" for c in CONFLICTS[route]))
    tools =[SCHEDULE_TOOL] if route == "SCHEDULE" else []
    if tools:
        system += ("\n\n[일정 요약] 질문의 표현이 달라도(예: 메인퀘 8 → Main Quest 08, 실전플젝 → 에이전트 실전 프로젝트, "
                   "아펠톤 → AIFFELthon) 같은 일정으로 본다. 조회 결과가 없어도 이 요약에 있으면 요약의 날짜로 답하고, "
                   "'일정이 없다'는 요약에도 없을 때만 말한다. '언제부터', '기간'을 물으면 시작일과 끝일을 함께 답한다.\n"
                   + schedule_summary())
    # 지침을 다 만든 뒤에 담아야 [일정 요약]까지 모델에게 간다
    messages = [{"role": "system", "content": system}, {"role": "user", "content": state["question"]}]
    calls = []

    for turn in range(4):
        r = agent.client().responses.parse(
            model=ANSWER_MODEL, input=messages, text_format=Answer, tools=tools,
            # 일정 질문은 첫 번째에 반드시 일정표를 조회한다
            tool_choice="none" if turn == 3 or not tools else "required" if turn == 0 else "auto",
        )
        requested = [item for item in r.output if item.type == "function_call"]
        if not requested:
            break
        messages += r.output
        for item in requested:
            args = json.loads(item.arguments)
            rows = search_schedule(**args)
            calls.append({"args": args, "count": len(rows)})
            messages.append({"type": "function_call_output", "call_id": item.call_id,
                             "output": tool_output(rows)})

    if calls:
        sources.append("schedule.csv")
    d = r.output_parsed
    if d is None:
        return {"answer": "", "needs_human": True, "human_reason": "모델이 답하지 않음",
                "sources": sources, "schedule_calls": calls}
    return {"answer": d.answer, "needs_human": d.needs_human, "human_reason": d.human_reason,
            "message": d.answer, "sources": sources, "schedule_calls": calls}
