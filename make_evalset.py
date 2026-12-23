"""data/evalset_source.txt → data/evalset.csv (조정용 dev / holdout 절반씩, 범주별 층화)."""
import csv
import random
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path(__file__).parent / "data"
COLUMNS = ["category", "difficulty", "handoff", "group", "question", "must_include", "must_not"]


def load():
    rows = []
    for line in (DATA / "evalset_source.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("|")
        assert len(parts) == len(COLUMNS), f"칸 수가 다름: {line}"
        row = dict(zip(COLUMNS, parts))
        row["id"] = f"q{len(rows) + 1:03}"
        if row["group"] == "-":
            row["group"] = row["id"]
        rows.append(row)
    return rows


def split(rows, seed=42):
    """같은 묶음은 한쪽에만 두면서 범주마다 절반씩 나눈다."""
    rng = random.Random(seed)
    by_category = defaultdict(lambda: defaultdict(list))
    for row in rows:
        by_category[row["category"]][row["group"]].append(row)

    extra_to_holdout = False  # 홀수 범주의 남는 1건은 번갈아 배정
    for groups in by_category.values():
        total = sum(len(g) for g in groups.values())
        room = {"dev": total // 2, "holdout": total // 2}
        if total % 2:
            room["holdout" if extra_to_holdout else "dev"] += 1
            extra_to_holdout = not extra_to_holdout
        order = list(groups.values())
        rng.shuffle(order)
        order.sort(key=len, reverse=True)  # 큰 묶음부터 넣어야 딱 맞는다
        for group in order:
            side = max(room, key=lambda s: (room[s], rng.random()))
            room[side] -= len(group)
            for row in group:
                row["split"] = side


def main():
    rows = load()
    split(rows)

    questions = Counter(r["question"] for r in rows)
    assert not [q for q, n in questions.items() if n > 1], "같은 질문이 있음"
    sides = defaultdict(set)
    for r in rows:
        sides[r["group"]].add(r["split"])
    assert all(len(s) == 1 for s in sides.values()), "묶음이 두 쪽으로 갈림"

    with open(DATA / "evalset.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, ["id", "split"] + COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print("전체", len(rows), dict(Counter(r["split"] for r in rows)))
    for key in ("category", "handoff", "difficulty"):
        for value in dict.fromkeys(r[key] for r in rows):
            c = Counter(r["split"] for r in rows if r[key] == value)
            print(f"{key}={value}: {sum(c.values())} (dev {c['dev']}, holdout {c['holdout']})")


if __name__ == "__main__":
    main()
