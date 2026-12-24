"""질문과 뜻이 가까운 조항을 찾는다 (RAG의 검색 부분).

조항마다 뜻을 나타내는 숫자 목록(임베딩)을 만들어 두고, 질문의 숫자 목록과 비교한다.
단어가 달라도 찾을 수 있다. 예: '할아버지가 돌아가셨다' -> '조부모 사망'
"""

import hashlib
import json
from pathlib import Path

import numpy as np
from google.genai import types

from gemini import SEARCH_MODEL, client

CACHE_FILE = Path(__file__).resolve().parent / ".cache" / "embeddings.json"


def embed(texts):
    # 글마다 Content로 감싸야 하나로 합쳐지지 않고 따로 계산된다
    response = client().models.embed_content(
        model=SEARCH_MODEL,
        contents=[types.Content(parts=[types.Part(text=t)]) for t in texts],
        config=types.EmbedContentConfig(output_dimensionality=768),
    )
    return [e.values for e in response.embeddings]


class ArticleSearch:
    def __init__(self, regulations):
        self.articles = [a for r in regulations for a in r.articles]
        texts = [f"title: {a.regulation} {a.label} | text: {a.text}" for a in self.articles]
        self.vectors = np.array(self._load_or_embed(texts))

    @staticmethod
    def _load_or_embed(texts):
        """내용이 그대로인 조항은 저장해 둔 값을 쓰고, 바뀐 조항만 다시 계산한다."""
        keys = [hashlib.sha256(f"{SEARCH_MODEL}\n{t}".encode()).hexdigest() for t in texts]
        try:
            saved = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            saved = {}
        new = [(k, t) for k, t in zip(keys, texts) if k not in saved]
        if new:
            saved |= zip([k for k, _ in new], embed([t for _, t in new]), strict=True)
            CACHE_FILE.parent.mkdir(exist_ok=True)
            CACHE_FILE.write_text(json.dumps({k: saved[k] for k in keys}), encoding="utf-8")
        return [saved[k] for k in keys]

    def find(self, question, count=6):
        """가까운 순서로 조항을 돌려준다."""
        return self.find_many([question], count)[0]

    def find_many(self, questions, count=6):
        """질문마다 가까운 순서로 조항을 돌려준다. 질문이 여러 개여도 한 번에 요청한다."""
        queries = np.array(embed([f"task: question answering | query: {q}" for q in questions]))
        order = np.argsort(queries @ self.vectors.T, axis=1)[:, ::-1][:, :count]
        return [[self.articles[i] for i in row] for row in order]
