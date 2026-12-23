"""3기 공지 안내 에이전트 데모: streamlit run app.py"""
import os
import time
from datetime import datetime, timedelta, timezone
from html import escape

import streamlit as st

import agent

KST = timezone(timedelta(hours=9))  # 배포 서버의 시계는 한국 시간이 아니다
LABELS = {
    "ATTENDANCE": "출결·규칙", "LEAVE": "공가·휴가", "MONEY": "장려금",
    "SCHEDULE": "일정", "TOOLS": "도구·접속", "OTHER": "범위 밖",
}
BADGES = {  # 처리 결과: (표시 문구, 색)
    "HANDLE": ("답변 완료", "done"),
    "ESCALATE": ("운영매니저 확인 필요", "wait"),
    "OUT_OF_SCOPE": ("범위 밖", "out"),
}
EXAMPLES = ["오늘 수업 뭐예요?", "병가는 총 며칠까지 쓸 수 있어?", "저 이번 달 장려금 얼마 들어와요?",
            "장모님 상인데 며칠 쉴 수 있나요", "서울 날씨 알려줘"]
WEEKDAYS = "월화수목금토일"
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap');
.stApp, .stApp p, .stApp h1, .stApp h2, .stApp h3, .stApp input, .stApp button p {font-family:'Noto Sans KR',sans-serif}
[data-testid="stHeader"] {background:transparent}
[data-testid="stMainBlockContainer"] {max-width:760px; padding-top:3.2rem}
[data-testid="stForm"] {border:0; padding:0; scroll-margin-top:4rem}
[data-testid="stTextInputRootElement"] {background:#fff; border:1px solid #dcd8d0; border-radius:8px}
.brand {font-size:14px; font-weight:700; letter-spacing:.08em; padding-top:8px}
.st-key-topbar {border-bottom:1px solid #e7e4de; padding-bottom:10px}
.date {font-size:13px; color:#6b655d; margin-top:14px}
.hello {font-size:28px; font-weight:700; margin:2px 0 6px}
[class*="st-key-card"] {background:#fff; border:1px solid #e7e4de; border-radius:12px; padding:20px}
.meta {display:flex; justify-content:space-between; font-size:12px; color:#6b655d}
.meta b {color:#1c1917}
.question {font-size:18px; font-weight:700; margin:8px 0 10px; padding-bottom:10px; border-bottom:3px solid #1c1917}
.badge {display:inline-block; border-radius:6px; padding:7px 14px; font-size:13px; font-weight:700; margin-right:10px}
.done {background:#e6efe8; color:#1f5133}
.wait {background:#fbefd5; color:#6e4700}
.out {background:#eeebe5; color:#57514a}
.why {font-size:13px; color:#6b655d}
.label {font-size:12px; color:#6b655d; margin-top:8px}
.st-key-examples {background:#fff; border:1px solid #e7e4de; border-radius:12px; gap:0}
.st-key-examples button {border:0; border-bottom:1px solid #efece7; border-radius:0; background:transparent;
                         min-height:52px; justify-content:space-between; padding:0 20px}
.st-key-examples button > div {width:100%; justify-content:space-between}
.st-key-examples button > div::after {content:"→"}
.guide {display:grid; grid-template-columns:repeat(3,1fr); border-top:1px solid #e7e4de; padding-top:20px; margin-top:12px}
.guide div {padding:0 16px; border-left:1px solid #e7e4de; font-size:13px; line-height:1.7; color:#57514a}
.guide div:first-child {border-left:0; padding-left:0}
.guide b {display:block; font-size:14px; color:#1c1917; margin-bottom:4px}
@media (max-width:640px) {.guide {grid-template-columns:1fr; gap:14px} .guide div {border-left:0; padding:0}}
</style>
"""


@st.cache_resource
def graph():
    return agent.build()


def md(text):
    """'~'가 취소선으로 바뀌지 않게 한다."""
    return (text or "").replace("~", "\\~")


def html(text):
    st.markdown(text, unsafe_allow_html=True)


def ask(slot, question, today, key):
    """그래프를 실행하면서 고른 범주를 먼저 보여 준다. (마지막 상태, (분류 초, 전체 초))를 돌려준다."""
    started = time.time()
    classified = 0.0
    state = None
    with slot.status("질문을 분류하는 중...") as status, agent.use_key(key):
        for mode, chunk in graph().stream({"question": question, "today": today},
                                          stream_mode=["updates", "values"]):
            if mode == "values":
                state = chunk
            elif "classify" in chunk:
                classified = time.time() - started
                route = LABELS[chunk["classify"]["route"]]
                status.update(label=f"'{route}' 범주로 분류했습니다. 공지를 읽고 답을 쓰는 중...")
    return state, (classified, time.time() - started)


def show(s, number):
    """답 하나를 카드로 보여 준다. 사용자와 모델이 쓴 글은 HTML로 해석하지 않는다."""
    label, color = BADGES[s["action"]]
    with st.container(key=f"card{number}"):
        html(f'<div class="meta"><span>고른 범주 <b>{LABELS[s["route"]]}</b></span>'
             f'<span>확신도 <b>{s["confidence"]:.0%}</b></span></div>'
             f'<div class="question">「{escape(s["question"])}」</div>')
        st.markdown(md(s["message"]))
        why = escape(s.get("escalate_reason") or "") if s["action"] == "ESCALATE" else ""
        html(f'<span class="badge {color}">{label}</span><span class="why">{why}</span>')
        with st.expander("판단 근거"):
            classify_seconds, total_seconds = s["seconds"]
            st.write(f"**걸린 시간:** 전체 {total_seconds:.1f}초 (분류 {classify_seconds:.1f}초 · "
                     f"답변 {total_seconds - classify_seconds:.1f}초)")
            st.write(f"**분류 근거:** {s['reason']}")
            for call in s.get("schedule_calls") or []:
                st.write(f"**일정표 조회:** `{call['args']}` → {call['count']}건")
            for name in s.get("sources") or []:
                st.write(f"**읽은 문서:** `{name}`")
            if not s.get("sources"):
                st.write("읽은 문서 없음")


def pick(example):
    st.session_state["picked"] = example


def scroll_to_answer(slot, step):
    """입력창이 화면 맨 위에 오게 올려 바로 아래의 답이 보이게 한다. step이 달라야 다시 실행된다."""
    slot.html(f"<script>/* {step} {datetime.now().timestamp()} */"
              "document.querySelector('[data-testid=\"stForm\"]').scrollIntoView({behavior: 'smooth'})</script>",
              unsafe_allow_javascript=True)


st.set_page_config(page_title="3기 공지 안내 에이전트", page_icon="📌")
html(CSS)

with st.container(key="topbar"):
    left, right = st.columns([3, 1])
    with left:
        html('<div class="brand">3기 공지 안내</div>')
    with right.popover("API 키 설정", use_container_width=True):
        key = os.environ.get("OPENAI_API_KEY") or st.text_input("OpenAI API 키", type="password")
        st.caption("입력한 키는 이 화면에서 질문할 때만 쓰고 저장하지 않습니다.")
        today = st.date_input("오늘 날짜", datetime.now(KST).date())

html(f'<div class="date">{today.year}년 {today.month}월 {today.day}일 {WEEKDAYS[today.weekday()]}요일</div>'
     '<div class="hello">무엇이 궁금하세요?</div>')

with st.form("ask", clear_on_submit=True):
    box, button = st.columns([4, 1])
    typed = box.text_input("질문", placeholder="과정에 관해 물어보세요", label_visibility="collapsed")
    sent = button.form_submit_button("질문하기 →", type="primary", use_container_width=True)

history = st.session_state.setdefault("history", [])
queue = st.session_state.setdefault("queue", [])  # 넘긴 질문. 방문자마다 따로 둔다
picked = st.session_state.pop("picked", None)
question = typed.strip() if sent else picked
scroller = st.empty()

if question:
    scroll_to_answer(scroller, "start")
    if not key:
        st.error("오른쪽 위 'API 키 설정'에 OpenAI API 키를 먼저 입력해 주세요.")
    else:
        progress = st.empty()
        try:
            state, seconds = ask(progress, question, today.isoformat(), key)
        except Exception as error:  # 키 오류·한도 초과 등을 화면에 알린다
            progress.empty()
            st.error(f"답변을 만들지 못했습니다: {type(error).__name__}")
        else:
            progress.empty()
            state["seconds"] = seconds
            history.append(state)
            if state["action"] == "ESCALATE":
                queue.append((datetime.now(KST).strftime("%H:%M"), state["question"]))

for number in reversed(range(len(history))):  # 최신 답이 위에 온다
    show(history[number], number)

html('<div class="label">자주 묻는 질문</div>')
with st.container(key="examples"):
    for example in EXAMPLES:
        st.button(example, use_container_width=True, on_click=pick, args=(example,))

if queue:
    html(f'<div class="label">확인 대기 <b>{len(queue)}건</b></div>'
         + "".join(f'<div class="why">{when} · {escape(asked)}</div>' for when, asked in queue[-5:][::-1]))

if question:
    scroll_to_answer(scroller, "done")  # 답이 붙어 화면이 길어진 뒤 한 번 더 맞춘다

html('<div class="guide">'
     '<div><b>01 범주 분류</b>질문이 어느 범주인지 먼저 고릅니다.</div>'
     '<div><b>02 공지 근거</b>고른 범주의 공지만 읽고 답합니다. 앞 대화는 기억하지 않습니다.</div>'
     '<div><b>03 사람 확인</b>개인 판정이 필요하면 운영매니저 확인을 안내합니다.</div>'
     '</div>')
