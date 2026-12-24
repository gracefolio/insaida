"""질문 목록에서 자주 묻는 질문을 찾아 faq.json에 저장한다.

실행: .venv\\Scripts\\python make_faq.py   (약 1분)
이미 답한 대표 질문은 다시 묻지 않는다. 규정이나 챗봇을 바꿨다면 faq.json을 지우고 실행한다.

1. 질문마다 뜻을 나타내는 숫자 목록을 만들고, 뜻이 가까운 질문끼리 묶는다.
2. 묶음마다 대표 질문을 실제 챗봇에 물어 답할 수 있는지, 규정에 없는지 확인한다.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np

from chatbot import NOT_FOUND, build_chatbot
from gemini import CONNECTION_ERRORS
from regulations import load_regulations
from search import embed

FOLDER = Path(__file__).resolve().parent
QUESTIONS_FILE, FAQ_FILE = FOLDER / "faq_questions.txt", FOLDER / "faq.json"
SIMILAR = 0.925             # 두 묶음의 평균 유사도가 이 값 이상이면 합친다
SECONDS_PER_QUESTION = 4.5  # 무료 한도 1분 15회


def group(vectors, limit=SIMILAR):
    """가장 비슷한 두 묶음을 합치는 일을, 충분히 비슷한 묶음이 없을 때까지 되풀이한다."""
    vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    similar = vectors @ vectors.T
    groups = [[i] for i in range(len(vectors))]
    while len(groups) > 1:
        score, a, b = max((similar[np.ix_(groups[a], groups[b])].mean(), a, b)
                          for a in range(len(groups)) for b in range(a + 1, len(groups)))
        if score < limit:
            break
        groups[a] += groups.pop(b)
    # 묶음 안에서 다른 질문들과 가장 가까운 질문을 맨 앞에 둔다 (대표 질문)
    return [sorted(g, key=lambda i: -similar[i, g].mean()) for g in groups]


def ask(bot, question, tries=3):
    for left in reversed(range(tries)):
        try:
            result = bot.invoke({"question": question})
        except CONNECTION_ERRORS as e:
            if not left:
                raise
            print(f"잠시 뒤 다시 시도 ({getattr(e, 'code', type(e).__name__)})", flush=True)
            time.sleep(25)
        else:
            return {"status": result["status"], "topic": result["topic"],
                    "articles": [a.label for a in result["articles"]]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    lines = QUESTIONS_FILE.read_text(encoding="utf-8").splitlines()
    questions = [q.strip() for q in lines if q.strip() and not q.startswith("#")]
    groups = [[questions[i] for i in g] for g in group(np.array(embed([f"task: clustering | query: {q}" for q in questions])))]
    if "--groups" in sys.argv:  # 묶음만 확인
        for g in groups:
            print(len(g), g)
        return
    saved = json.loads(FAQ_FILE.read_text(encoding="utf-8")) if FAQ_FILE.exists() else []
    answers = {f["question"]: {k: f[k] for k in ("status", "topic", "articles")} for f in saved}
    bot, faq = build_chatbot(load_regulations()), []
    try:
        for g in groups:
            if g[0] not in answers:
                answers[g[0]] = ask(bot, g[0])
                time.sleep(SECONDS_PER_QUESTION)
            faq.append({"question": g[0], "count": len(g), "similar": g[1:], **answers[g[0]]})
            print(len(g), faq[-1]["status"], g[0], faq[-1]["articles"], flush=True)
    finally:  # 중간에 멈춰도 답한 것까지는 남긴다
        faq.sort(key=lambda f: -f["count"])
        FAQ_FILE.write_text(json.dumps(faq, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"질문 {len(questions)}개 → 묶음 {len(faq)}개 "
          f"(규정에 없음 {sum(f['status'] == NOT_FOUND for f in faq)})")


if __name__ == "__main__":
    main()
