"""규정 파일 8개와 조항 44개를 빠짐없이 읽었는지 확인한다.

실행: .venv\\Scripts\\python check_regulations.py
"""

import sys

from regulations import FOLDER, load_regulations

sys.stdout.reconfigure(encoding="utf-8")

regulations = load_regulations()
articles = [a for r in regulations for a in r.articles]

for r in regulations:
    numbers = ", ".join(str(a.number) for a in r.articles)
    print(f"{r.filename}: {len(r.articles)}개 (제{numbers}조)")

checks = {
    "파일 8개": len(regulations) == 8,
    "조항 44개": len(articles) == 44,
    "제1조~제44조가 하나씩 있음": sorted(a.number for a in articles) == list(range(1, 45)),
    "내용이 빈 조항 없음": all(a.text for a in articles),
    "제목과 본문이 원본 파일과 같음": all(
        f"## {a.label}\n\n{a.text}\n" in (FOLDER / a.filename).read_text(encoding="utf-8-sig") + "\n"
        for a in articles),
}
print()
for name, ok in checks.items():
    print("통과" if ok else "실패", "-", name)
sys.exit(0 if all(checks.values()) else 1)
