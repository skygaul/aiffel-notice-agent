"""3기 공지 안내 에이전트 데모: streamlit run app.py"""
import csv
import os
from datetime import date, datetime
from pathlib import Path

import streamlit as st

import agent

ROOT = Path(__file__).parent
QUEUE = ROOT / "results" / "handoff_queue.csv"  # 넘긴 질문 기록. 저장소에 올리지 않는다
LABELS = {
    "ATTENDANCE": "출결·규칙", "LEAVE": "공가·휴가", "MONEY": "장려금·고용형태",
    "SCHEDULE": "일정", "TOOLS": "도구·접속", "OTHER": "범위 밖",
}
ACTIONS = {"HANDLE": "✅ 답변", "ESCALATE": "🙋 넘김", "OUT_OF_SCOPE": "🚫 범위 밖"}
EXAMPLES = ["오늘 수업 뭐예요?", "병가는 총 며칠까지 쓸 수 있어?", "저 이번 달 장려금 얼마 들어와요?",
            "장모님 상인데 며칠 쉴 수 있나요", "서울 날씨 알려줘"]


@st.cache_resource
def graph():
    return agent.build()


def md(text):
    """'~'가 취소선으로 바뀌지 않게 한다."""
    return (text or "").replace("~", "\\~")


def record_handoff(state):
    QUEUE.parent.mkdir(exist_ok=True)
    new = not QUEUE.exists()
    with open(QUEUE, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(["time", "question", "route", "reason"])
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), state["question"], state["route"],
                         state.get("escalate_reason")])


def show(s):
    a, b, c = st.columns(3)
    a.metric("고른 범주", LABELS[s["route"]])
    b.metric("확신도", f"{s['confidence']:.2f}")
    c.metric("처리", ACTIONS[s["action"]])
    if s["action"] == "ESCALATE":
        st.warning(md(s["message"]))
        st.caption(f"넘긴 이유: {s.get('escalate_reason')}")
    elif s["action"] == "OUT_OF_SCOPE":
        st.info(md(s["message"]))
    else:
        st.markdown(md(s["message"]))
    with st.expander("판단 근거"):
        st.write(f"**분류 근거:** {s['reason']}")
        for call in s.get("schedule_calls") or []:
            st.write(f"**일정표 조회:** `{call['args']}` → {call['count']}건")
        for name in s.get("sources") or []:
            st.write(f"**읽은 문서:** `{name}`")
        if not s.get("sources"):
            st.write("읽은 문서 없음")


st.set_page_config(page_title="3기 공지 안내 에이전트", page_icon="📌")
st.title("📌 AI 에이전트 3기 공지 안내")
st.caption("질문을 범주로 나눈 뒤 그 범주의 공지만 읽고 답합니다. 질문은 하나씩 따로 처리합니다(앞 대화를 기억하지 않음).")

with st.sidebar:
    key = os.environ.get("OPENAI_API_KEY") or st.text_input("OpenAI API 키", type="password")
    today = st.date_input("오늘 날짜", date.today())
    st.divider()
    st.subheader("예시 질문")
    picked = None
    for example in EXAMPLES:
        if st.button(example, use_container_width=True):
            picked = example
    st.divider()
    queue_box = st.container()  # 이번 질문을 기록한 뒤에 채운다

history = st.session_state.setdefault("history", [])
question = st.chat_input("과정에 관해 물어보세요") or picked

if question:
    if not key:
        st.error("왼쪽에 OpenAI API 키를 먼저 입력해 주세요.")
    else:
        os.environ["OPENAI_API_KEY"] = key
        try:
            with st.spinner("공지를 확인하는 중..."):
                state = graph().invoke({"question": question, "today": today.isoformat()})
        except Exception as error:  # 키 오류·한도 초과 등을 화면에 알린다
            st.error(f"답변을 만들지 못했습니다: {type(error).__name__}")
            agent._client = None
            os.environ.pop("OPENAI_API_KEY", None)
        else:
            history.append(state)
            if state["action"] == "ESCALATE":
                record_handoff(state)

if QUEUE.exists():
    with open(QUEUE, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    with queue_box:
        st.subheader(f"확인 대기 {len(rows)}건")
        for row in rows[-5:][::-1]:
            st.caption(f"{row['time']} · {row['question']}")

for item in reversed(history):
    with st.chat_message("user"):
        st.write(item["question"])
    with st.chat_message("assistant"):
        show(item)
