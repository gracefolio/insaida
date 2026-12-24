"""사내규정집 폴더의 .md 파일을 읽어 조항 단위로 나눈다.

챗봇 답변과 규정 자료실이 모두 이 파일을 거쳐 규정을 읽는다.
규정 내용은 읽기만 하고 절대 고치지 않는다.
"""

import re
from dataclasses import dataclass
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / "사내규정집"

# '## 제5조(국내 출장비)' 같은 제목 줄
HEADING = re.compile(r"^## 제(\d+)조\((.+)\)[ \t]*$", re.M)


@dataclass(frozen=True)
class Article:
    number: int      # 5
    title: str       # 국내 출장비
    text: str        # 조항 본문 (원문 그대로)
    regulation: str  # 출장비 규정
    filename: str    # 05_출장비_규정.md

    @property
    def label(self):
        return f"제{self.number}조({self.title})"


@dataclass(frozen=True)
class Regulation:
    filename: str
    title: str
    version: str
    effective_date: str
    manager: str
    source: str      # 파일 전체 원문
    articles: tuple


def read_file(path):
    source = path.read_text(encoding="utf-8-sig")
    headings = list(HEADING.finditer(source))
    # 형식이 다른 제목을 조용히 건너뛰면 조항이 빠지므로 바로 알린다
    if not headings or len(headings) != len(re.findall(r"^## ", source, re.M)):
        raise ValueError(f"{path.name}: '## 제○조(제목)' 형식이 아닌 제목이 있습니다.")

    intro = source[:headings[0].start()]
    title = re.search(r"^# (.+)$", intro, re.M)
    info = dict(re.findall(r"^- ([^:\n]+): (.+)$", intro, re.M))
    missing = [k for k in ("버전", "시행일", "담당자") if k not in info]
    if not title or missing:
        raise ValueError(f"{path.name}: 규정 이름이나 정보가 없습니다. {', '.join(missing)}")

    title = title[1].strip()
    ends = [h.start() for h in headings[1:]] + [len(source)]
    articles = tuple(
        Article(int(h[1]), h[2], source[h.end():end].strip(), title, path.name)
        for h, end in zip(headings, ends)
    )
    return Regulation(path.name, title, info["버전"], info["시행일"], info["담당자"], source, articles)


def load_regulations(folder=FOLDER):
    """모든 규정을 파일 이름순으로 돌려준다."""
    regulations = [read_file(p) for p in sorted(Path(folder).glob("*.md"))]
    if not regulations:
        raise ValueError(f"규정 파일이 없습니다: {folder}")

    numbers = [a.number for r in regulations for a in r.articles]
    duplicated = sorted({n for n in numbers if numbers.count(n) > 1})
    if duplicated:  # 조항 번호만으로 근거를 찾으므로 겹치면 안 된다
        raise ValueError(f"조항 번호가 겹칩니다: {duplicated}")
    return regulations
