"""Gemini 연결. API 키는 .env 파일이나 컴퓨터의 환경 변수에서만 읽는다."""

import os
from functools import cache
from threading import Lock

import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

ANSWER_MODEL = "gemini-3.5-flash-lite"  # 응답이 1초대로 가장 빨라서 선택 (2026-12-23 측정)
SEARCH_MODEL = "gemini-embedding-2"

# 화면에서 "잠시 후 다시" 안내로 처리할 오류
CONNECTION_ERRORS = (errors.APIError, httpx.TransportError)


class MissingKeyError(Exception):
    """API 키가 없다."""


_lock = Lock()


def client():
    with _lock:  # 여러 명이 동시에 처음 질문해도 연결은 하나만 만든다
        return _connect()


@cache
def _connect():
    load_dotenv()
    if not os.environ.get("GEMINI_API_KEY"):
        raise MissingKeyError
    return genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=20_000, retry_options=types.HttpRetryOptions(attempts=3)),
    )
