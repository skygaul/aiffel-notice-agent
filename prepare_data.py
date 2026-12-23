"""공지 zip을 범주별 근거 문서(data/notices)와 일정표(data/schedule.csv)로 바꾼다.

사용: python prepare_data.py "<주요_공지사항(3기).zip 경로>"
초대 링크·신청 폼 링크는 가리고, 원본 zip과 이미지는 저장소에 넣지 않는다.
"""
import csv
import io
import re
import sys
import zipfile
from pathlib import Path

DATA = Path(__file__).parent / "data"
MASK = "[링크는 운영진 공지에서 확인]"

# (저장 경로, zip 안 파일 이름에 들어 있는 ID)
DOCS = [
    ("ATTENDANCE/출결.md", "43f8820152dc80169889c009f456d2f4"),
    ("ATTENDANCE/제적_가이드.md", "43f8820152dc809ebfa9fd453749b3c8"),
    ("ATTENDANCE/훈련_참여_규칙.md", "43f8820152dc80c9a179dfe2cf5c57cd"),
    ("LEAVE/공가_및_휴가.md", "43f8820152dc8099bdb3c5e6e942fffb"),
    ("MONEY/훈련_장려금.md", "5bf8820152dc83c199a701842f71b763"),
    ("MONEY/고용_형태.md", "43f8820152dc80808593cf02789e9fb8"),
    ("SCHEDULE/훈련_정보.md", "43f8820152dc80c3a822ebc1f01ff839"),
    ("TOOLS/툴_세팅.md", "f438820152dc82a38d4f0167c7e82758"),
    ("TOOLS/LMS_사용법.md", "43f8820152dc80fb8dcae2025e68712b"),
    ("TOOLS/Claude_Code_설치.md", "43f8820152dc809a86acd82b124dae94"),
    ("TOOLS/Claude_Desktop_설치.md", "43f8820152dc8082a04efe185c078dc8"),
]
LEAVE_LIST = "1408820152dc83d292eb8162544a2640_all.csv"
CALENDAR = "9d68820152dc83fcb5b6816a7bdb56f9_all.csv"


def real_name(info):
    if info.flag_bits & 0x800:
        return info.filename
    return info.filename.encode("cp437").decode("utf-8")


def clean(text):
    text = re.sub(r"!\[[^\]]*\]\([^)\n]*(\([^)\n]*\))?[^)\n]*\)", "", text)  # 이미지
    text = re.sub(r"<img[^>]*>", "", text)
    # 노션 내부 링크(다른 페이지, 첨부)는 글자만 남긴다
    text = re.sub(r"\[([^\]\n]*)\]\((?!https?://)(?:[^()\n]|\([^()\n]*\))*\)", r"\1", text)
    text = re.sub(r"\[([^\n]*?)\]\(https?://app\.notion\.com[^)]*\)", r"\1", text)
    # 누구나 들어오거나 제출할 수 있는 링크는 가린다
    private = r"https?://(?:discord\.gg|forms\.gle|docs\.google\.com/forms)[^\s)\]*]*"
    text = re.sub(r"\[([^\]\n]*)\]\(" + private + r"\)", r"\1 " + MASK, text)
    text = re.sub(private, MASK, text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def main(zip_path):
    with zipfile.ZipFile(zip_path) as z:
        names = {real_name(i): i for i in z.infolist()}

        def read(key):
            found = [n for n in names if n.endswith(key) or n.endswith(key + ".md")]
            if len(found) != 1:
                sys.exit(f"파일을 하나로 정할 수 없음: {key} → {len(found)}개")
            return z.read(names[found[0]]).decode("utf-8-sig")

        def save(rel, text):
            path = DATA / "notices" / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print(f"{rel}: {len(text)}자")

        for rel, key in DOCS:
            text = clean(read(key))
            if rel == "ATTENDANCE/출결.md":
                # 공가 부분은 LEAVE 범주의 근거로 옮긴다
                head, sep, tail = text.partition("# 공가(출석인정요청)")
                if not sep:
                    sys.exit("출결 문서에서 공가 부분을 찾지 못함")
                text = head.strip() + "\n"
                save("LEAVE/출결_공지의_공가.md", (sep + tail).strip() + "\n")
            if rel == "SCHEDULE/훈련_정보.md":
                # 수료·졸업 기준은 ATTENDANCE 범주의 근거다
                block = re.search(r"<aside>(?:(?!</aside>).)*?수료 / 졸업 기준.*?</aside>", text, re.S)
                if not block:
                    sys.exit("훈련 정보에서 수료·졸업 기준을 찾지 못함")
                save("ATTENDANCE/수료_졸업_기준.md", "# 수료·졸업 기준\n\n" + block.group() + "\n")
                text = clean(text[:block.start()] + text[block.end():])
            save(rel, text)

        leave =["# 공가 리스트"]
        for row in csv.DictReader(io.StringIO(read(LEAVE_LIST))):
            leave.append(f"\n## {row['사유']}")
            for col in ("인정일", "증빙자료", "비고"):
                value = " / ".join(s.strip() for s in row[col].splitlines() if s.strip())
                if value:
                    leave.append(f"- {col}: {value}")
        save("LEAVE/공가_리스트.md", "\n".join(leave) + "\n")

        rows = []
        for row in csv.DictReader(io.StringIO(read(CALENDAR))):
            y, m, d = map(int, re.findall(r"\d+", row["날짜"]))
            rows.append((f"{y}-{m:02}-{d:02}", row["일정"], row["모듈"], row["유형"]))
        with open(DATA / "schedule.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "title", "module", "type"])
            w.writerows(sorted(rows))
        print(f"schedule.csv: {len(rows)}건")


if __name__ == "__main__":
    main(sys.argv[1])
