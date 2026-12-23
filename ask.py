"""터미널에서 질문해 보기: python ask.py  (빈 줄을 넣으면 끝)"""
import sys

import agent


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    app = agent.build()
    agent.client()
    while True:
        question = input("\n질문> ").strip()
        if not question:
            break
        s = app.invoke({"question": question})
        print(f"[{s['route']} / {s['action']} / 확신도 {s['confidence']:.2f}]")
        if s.get("escalate_reason"):
            print("넘긴 이유:", s["escalate_reason"])
        if s.get("sources"):
            print("근거:", ", ".join(s["sources"]))
        for call in s.get("schedule_calls") or []:
            print("일정 조회:", call)
        print(s["message"])


if __name__ == "__main__":
    main()
