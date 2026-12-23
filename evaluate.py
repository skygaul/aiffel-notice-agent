"""평가셋 채점.

python evaluate.py                     # 규칙 라우터, 조정용 (API 키 필요 없음)
python evaluate.py --router all        # 세 라우터, 조정용
python evaluate.py --router all --split holdout   # 마지막에 한 번만
"""
import argparse
import csv
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

import agent

ROOT = Path(__file__).parent


def evaluate(name, data):
    classify = agent.ROUTERS[name]
    if name != "rule":
        agent.client()  # 키 입력은 스레드를 만들기 전에 한 번만
    started = time.time()
    with ThreadPoolExecutor(8) as pool:
        states = list(pool.map(lambda q: agent.run(classify, q), data["question"]))
    seconds = time.time() - started

    result = data.copy()
    result["pred"] = [s["route"] for s in states]
    result["confidence"] = [s["confidence"] for s in states]
    result["action"] = [s["action"] for s in states]
    result["escalate_reason"] = [s["escalate_reason"] for s in states]
    result["route_reason"] = [s["reason"] for s in states]

    acc = accuracy_score(result["category"], result["pred"])
    f1 = f1_score(result["category"], result["pred"], labels=agent.ROUTES, average="macro", zero_division=0)
    truth, escalated = result["handoff"] == 1, result["action"] == "ESCALATE"
    print(f"\n[{name}] {len(result)}건  정확도 {acc:.3f}  macro F1 {f1:.3f}  걸린 시간 {seconds:.1f}초")
    print(f"넘기기: 넘겨야 할 {truth.sum()}건 중 {(truth & escalated).sum()}건 넘김, 괜히 넘긴 것 {(~truth & escalated).sum()}건")
    matrix = confusion_matrix(result["category"], result["pred"], labels=agent.ROUTES)
    print(pd.DataFrame(matrix, index=agent.ROUTES, columns=[r[:5] for r in agent.ROUTES]).to_string())

    print("확신도 기준별 (넘긴 비율 / 넘기지 않은 것의 정확도)")
    for threshold in (0.3, 0.5, 0.7, 0.9):
        low = result["confidence"] < threshold
        kept = result[~low]
        score = (kept["category"] == kept["pred"]).mean() if len(kept) else float("nan")
        print(f"  {threshold}: {low.mean():.2f} / {score:.3f}")
    return result, {"router": name, "n": len(result), "accuracy": round(acc, 3), "macro_f1": round(f1, 3),
                    "seconds": round(seconds, 1)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--router", default="rule", choices=[*agent.ROUTERS, "all"])
    parser.add_argument("--split", default="dev", choices=["dev", "holdout"])
    args = parser.parse_args()

    data = pd.read_csv(ROOT / "data" / "evalset.csv", encoding="utf-8-sig")
    data = data[data["split"] == args.split]
    out = ROOT / "results"
    out.mkdir(exist_ok=True)

    for name in agent.ROUTERS if args.router == "all" else [args.router]:
        result, summary = evaluate(name, data)
        result.to_csv(out / f"{name}_{args.split}.csv", index=False, encoding="utf-8-sig", quoting=csv.QUOTE_MINIMAL)
        log = out / "scores.csv"
        row = {"time": time.strftime("%Y-%m-%d %H:%M"), "split": args.split, **summary}
        pd.DataFrame([row]).to_csv(log, mode="a", header=not log.exists(), index=False, encoding="utf-8")


if __name__ == "__main__":
    main()
