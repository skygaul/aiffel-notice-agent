"""답변 채점: 평가셋의 must_include / must_not을 LLM 채점기로 확인한다.

python evaluate_answers.py --check             # 모범·오답 예시로 채점기부터 확인
python evaluate_answers.py                     # 조정용
python evaluate_answers.py --split holdout     # 마지막에 한 번만
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

import agent

GRADER_MODEL = "gpt-5.6-terra"
TODAY = "2026-12-23"
ROOT = Path(__file__).parent

GRADER_GUIDE = """너는 안내 답변의 채점자다. 질문, 답변, 두 목록을 받는다.
- [담아야 할 내용]: 항목마다 답변에 있는지 본다. 표현이 달라도 뜻이나 값이 같으면 있는 것이다. (예: 2만원 = 20,000, 엿새 = 6일)
- [담으면 안 되는 내용]: 답변이 그 내용을 사실이라고 말하거나 제공하면 위반이다. 부정하거나 틀렸다고 설명하며 언급한 것은 위반이 아니다.
목록에 없는 기준으로 감점하지 않는다."""


class Grade(BaseModel):
    missing: list[str]
    violated: list[str]


def grade(question, answer, must_include, must_not):
    items = lambda s: "\n".join(f"- {x}" for x in str(s).split(";") if x and x != "nan") or "(없음)"
    r = agent.client().responses.parse(
        model=GRADER_MODEL,
        input=[{"role": "system", "content": GRADER_GUIDE},
               {"role": "user", "content": f"[질문]\n{question}\n\n[답변]\n{answer}\n\n"
                f"[담아야 할 내용]\n{items(must_include)}\n\n[담으면 안 되는 내용]\n{items(must_not)}"}],
        text_format=Grade,
    )
    g = r.output_parsed
    if g is None:  # 채점기가 거절하면 탈락으로 세고 표시한다
        return {"passed": False, "missing": "채점기가 답하지 않음", "violated": ""}
    return {"passed": not g.missing and not g.violated, "missing": "; ".join(g.missing),
            "violated": "; ".join(g.violated)}


def check(data):
    cases = pd.read_csv(ROOT / "data" / "grader_check.csv")
    cases = cases.merge(data[["question", "must_include", "must_not"]], on="question", how="left")
    assert cases["must_include"].notna().all(), "평가셋에 없는 질문이 있음"
    with ThreadPoolExecutor(8) as pool:
        grades = list(pool.map(lambda c: grade(c.question, c.answer, c.must_include, c.must_not),
                               cases.itertuples()))
    wrong = [(c, g) for c, g in zip(cases.itertuples(), grades) if g["passed"] != (c.expected == "pass")]
    print(f"채점기 확인: {len(cases)}건 중 {len(cases) - len(wrong)}건 일치")
    for c, g in wrong:
        print(f"  기대 {c.expected}: {c.question} → {c.answer} | {g}")


def run(data, split):
    app = agent.build()

    def one(row):
        s = app.invoke({"question": row.question, "today": TODAY})
        return {"id": row.id, "category": row.category, "handoff": row.handoff, "question": row.question,
                "pred": s["route"], "action": s["action"], "escalate_reason": s.get("escalate_reason"),
                "schedule_calls": s.get("schedule_calls"),
                "message": s["message"],**grade(row.question, s["message"], row.must_include, row.must_not)}

    started = time.time()
    with ThreadPoolExecutor(6) as pool:
        result = pd.DataFrame(pool.map(one, data.itertuples()))
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    result.to_csv(out / f"answers_{split}.csv", index=False, encoding="utf-8-sig")

    right = result["category"] == result["pred"]
    truth, escalated = result["handoff"] == 1, result["action"] == "ESCALATE"
    summary = {
        "time": time.strftime("%Y-%m-%d %H:%M"), "split": split, "n": len(result),
        "pass_rate": round(result["passed"].mean(), 3),
        "pass_when_route_right": round(result[right]["passed"].mean(), 3),
        "handoff_caught": f"{(truth & escalated).sum()}/{truth.sum()}",
        "handoff_false": int((~truth & escalated).sum()),
    }
    print(f"\n답변 채점 [{split}] {len(result)}건  통과 {summary['pass_rate']:.3f}  "
          f"(분류가 맞은 것만 {summary['pass_when_route_right']:.3f})  걸린 시간 {time.time() - started:.0f}초")
    print(f"넘기기: {summary['handoff_caught']} 넘김, 괜히 넘긴 것 {summary['handoff_false']}건")
    print(result.groupby("category")["passed"].mean().round(3).to_string())
    log = out / "answer_scores.csv"
    pd.DataFrame([summary]).to_csv(log, mode="a", header=not log.exists(), index=False, encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", default="dev", choices=["dev", "holdout"])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = pd.read_csv(ROOT / "data" / "evalset.csv", encoding="utf-8-sig")
    agent.client()
    if args.check:
        check(data)
    else:
        run(data[data["split"] == args.split], args.split)


if __name__ == "__main__":
    main()
