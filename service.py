"""정식 화면(app.py)과 A안 데모(app_a.py)가 함께 쓰는 부분. 화면이 달라도 답변과 기록은 같다."""

import streamlit as st

import records
from applications import BY_ARTICLE
from chatbot import ANSWERED, APPROVAL, ASK, CALCULATION, CHAT, GRIEVANCE, NOT_FOUND, PRIVACY, build_chatbot
from contacts import CONTACTS, draft
from gemini import CONNECTION_ERRORS, MissingKeyError
from regulations import load_regulations

QUICK_QUESTIONS = {
    "결혼 준비": "다음 달에 결혼해요. 뭘 챙기면 좋을까요?",
    "연차 일수 계산": "근속 5년이면 연차가 며칠이에요?",
    "출장비 계산": "부산 1박 2일 출장비가 얼마예요?",
}


def plain(text):
    """'9시~18시'의 물결표가 취소선으로 바뀌지 않게 한다. 원본은 그대로 둔다."""
    return text.replace("~", r"\~")


TEXTS = {
    NOT_FOUND: "현재 규정에서 명확한 기준을 찾지 못했어요. 아래 담당자에게 확인해 주세요.",
    CALCULATION: "제가 아직 계산해 드릴 수 없는 질문이에요. 아래 조항을 보거나 담당자에게 확인해 주세요.",
    CHAT: "안녕하세요, 인사 규정을 안내하는 톡이예요. '재택은 일주일에 몇 번 돼요?'처럼 궁금한 것을 묻거나, "
          "'곧 결혼해요'처럼 상황을 말해 주세요. 근거 조항과 함께 알려드릴게요.",
    PRIVACY: "다른 직원의 개인정보는 알려드릴 수 없어요. 인사 규정에 대한 질문이라면 도와드릴게요.",
    APPROVAL: "저는 규정을 안내하는 역할이라 승인하거나 대신 처리할 권한이 없어요. "
              "필요한 기준이나 절차를 물어보시면 알려드릴게요.",
    GRIEVANCE: "말씀해 주셔서 고마워요. 여기에 자세한 내용을 적지 않으셔도 돼요. "
               "고충 담당자가 직접 도와드릴게요. 이 대화는 기록이나 리포트에 남기지 않아요.",
}


GUIDE_GROUPS = {"benefit": "받을 수 있어요", "todo": "챙기세요", "condition": "조건을 확인하세요"}


MOODS = {ASK: "asking", NOT_FOUND: "sorry", CALCULATION: "sorry", PRIVACY: "firm", APPROVAL: "firm",
         GRIEVANCE: "care", CHAT: "happy"}
HARD_TIMES = ("돌아가", "사망", "장례", "아파", "아프", "편찮", "병원", "다쳐", "다쳤", "유산", "사산", "힘들")


def mood(status, question, answer):
    """톡이의 표정. 슬프거나 아픈 일을 말한 직원에게 웃는 얼굴로 답하지 않게 한다. 빈 값이면 기본 표정"""
    if status != ANSWERED:
        return MOODS[status]
    if any(word in question for word in HARD_TIMES):
        return "care"
    return "happy" if "축하" in answer else ""


GUIDE_COUNT = 10  # 처음에 보여줄 항목 수. 나머지는 접어 둔다


def guide_text(guide, unknown=()):
    """상황 안내 항목을 묶음별 목록으로 만든다. 항목마다 근거 조항을 붙인다."""
    blocks = []
    for group, title in GUIDE_GROUPS.items():
        if items := [f"- {plain(i['text'])} :gray[(제{i['article']}조)]" for i in guide if i["group"] == group]:
            blocks.append(f"**{title}**\n" + "\n".join(items))
    if unknown:
        blocks.append("**규정에 없어서 담당자 확인이 필요해요**\n" + "\n".join(f"- {plain(u)}" for u in unknown))
    return "\n\n".join(blocks)


@st.cache_resource(show_spinner="규정을 준비하고 있어요")
def chatbot(sources):
    """규정 원문(sources)이 바뀌면 자동으로 새로 만든다."""
    return build_chatbot(load_regulations())


def ask(question):
    """질문의 결과를 화면에 보여줄 모양으로 돌려준다."""
    try:
        bot = chatbot(tuple(r.source for r in load_regulations()))
        # 되물은 뒤라면 그때까지의 대화를 함께 넘겨 이어서 답한다
        previous = st.session_state.get("waiting", "")
        asked = st.session_state.get("asked", []) + [question]
        result = bot.invoke({"question": question, "previous": previous})
    except MissingKeyError:
        return {"text": "API 키가 없어요. `.env` 파일에 `GEMINI_API_KEY`를 넣고 다시 실행해 주세요.", "articles": [], "mood": "sorry"}
    except CONNECTION_ERRORS as e:
        if getattr(e, "code", None) == 429:  # 무료 사용 한도 초과
            if "PerDay" in str(getattr(e, "details", "")):  # 하루 한도는 한국 시간 오후 4~5시쯤 다시 채워진다
                return {"text": "오늘 쓸 수 있는 AI 사용량을 모두 썼어요. 규정 자료실에서는 규정을 계속 볼 수 있어요.",
                        "articles": [], "mood": "sorry"}
            return {"text": "질문이 많아 잠시 쉬고 있어요. 1분 뒤에 다시 질문해 주세요.", "articles": [], "mood": "sorry"}
        return {"text": "지금 AI에 연결하지 못했어요. 잠시 뒤 다시 질문해 주세요.", "articles": [], "mood": "sorry"}

    # 답을 받은 뒤에 지운다. 연결 오류가 나면 이어서 다시 물을 수 있다
    st.session_state.pop("waiting", None)
    st.session_state.pop("asked", None)
    if result["status"] == ASK:
        st.session_state["waiting"] = f"{previous}\n직원: {question}\n톡이: {result['answer']}".strip()
        st.session_state["asked"] = asked

    # 고충은 기록하지 않고, 개인정보 질문은 다른 직원의 이름이 있을 수 있어 내용을 비운다
    status, record = result["status"], None
    if status not in (GRIEVANCE, ASK, CHAT):
        record = records.save_question("" if status == PRIVACY else " / ".join(asked), status, result["topic"])

    contact = None
    if result["status"] == GRIEVANCE:
        contact = CONTACTS["grievance"]
    elif result["status"] in (NOT_FOUND, CALCULATION) or result.get("deferred"):
        contact = CONTACTS[result["topic"]]
    text = TEXTS.get(result["status"]) or result["answer"]
    if result.get("deferred"):
        text += " 정확한 내용은 아래 담당자에게 확인해 주세요."
    return {
        "text": text,
        "mood": mood(status, " ".join(asked), result["answer"]),
        "articles": result["articles"],
        "steps": result.get("steps", []),
        "details": result.get("details", []) if status == ANSWERED else [],
        "guide": guide_text(result.get("guide", [])[:GUIDE_COUNT], result.get("unknown", [])),
        "more": guide_text(result.get("guide", [])[GUIDE_COUNT:]),
        "contact": contact,
        "draft": draft(contact, " / ".join(asked)) if contact else "",
        "record": record,
        # 답의 근거 조항으로 바로 쓸 수 있는 신청 초안과, 출장 질문에서 이미 읽은 값
        "forms": list(dict.fromkeys(BY_ARTICLE[a.title] for a in result["articles"] if a.title in BY_ARTICLE)),
        "trip": result.get("calculation") if result.get("steps") else None,
        "backup": None if contact or not record else (CONTACTS[result["topic"]], " / ".join(asked)),
    }


def rate(message, rating, reason=None):
    message["rating"] = rating
    message["reason"] = reason
    records.save_rating(message["record"], rating, reason)
