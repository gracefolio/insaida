"""질문, 처리 결과, 평가를 SQLite 파일(records.db)에 남긴다.

직원의 이름이나 접속 정보는 저장하지 않는다. 고충 상담은 이 파일을 부르지 않으므로 남지 않는다.
"""

import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

REASONS = ("답이 틀렸어요", "이해하기 어려워요", "찾던 내용이 아니에요")


def connect():
    # 자동 검사는 INSAIDA_DB로 다른 파일을 써서 실제 기록과 섞이지 않게 한다
    path = os.environ.get("INSAIDA_DB") or Path(__file__).resolve().parent / "records.db"
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS questions (
        id INTEGER PRIMARY KEY,
        created_at TEXT NOT NULL,
        question TEXT NOT NULL,
        status TEXT NOT NULL,
        topic TEXT NOT NULL,
        rating TEXT,
        reason TEXT)""")
    return db


def save_question(question, status, topic):
    with closing(connect()) as db, db:
        return db.execute("INSERT INTO questions (created_at, question, status, topic) VALUES (?, ?, ?, ?)",
                          (datetime.now().isoformat(timespec="seconds"), question, status, topic)).lastrowid


def save_rating(record_id, rating, reason=None):
    with closing(connect()) as db, db:
        db.execute("UPDATE questions SET rating = ?, reason = ? WHERE id = ?", (rating, reason, record_id))
