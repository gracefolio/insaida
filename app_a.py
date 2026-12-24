"""인사이다 A안(첫 디자인) 데모. 실행: start_web_a.bat 더블클릭

포트폴리오의 제작 과정을 보여주기 위해 남겨 둔 화면이다. 정식 화면은 app.py이고 답변은 서로 같다.
"""

from datetime import date
from pathlib import Path

import streamlit as st

import records
from contacts import draft
from news import NEWS
from regulations import load_regulations
from service import QUICK_QUESTIONS, ask, plain, rate

ASSETS = Path(__file__).resolve().parent / "assets"
TOKI = str(ASSETS / "toki.svg")


def show_article(article):
    with st.container(border=True):
        st.markdown(f"**{article.label}**")
        st.markdown(plain(article.text))


# ── 홈 ───────────────────────────────────────────────────────────────

def go_chat(question):
    st.session_state["to_ask"] = question
    st.switch_page(CHAT)


def show_news(news):
    with st.container(border=True, height="stretch"):
        badge = news.badge(date.today())
        color = "yellow" if badge == "새 소식" else "blue"
        st.markdown(f"{news.effective:%Y.%m.%d} 시행" + (f" :{color}-badge[{badge}]" if badge else ""))
        st.markdown(f"**{news.title}**  \n{news.summary}")
        st.caption(news.note)
        st.space("stretch")
        st.markdown(f"[공식 사이트 보기 :material/open_in_new:]({news.url})  \n:small[:gray[확인한 날짜 {news.checked:%Y.%m.%d}]]")


def show_home():
    st.set_page_config(layout="wide")  # 소식 카드 4개가 한 줄에 들어가도록
    st.html("<style>.stMainBlockContainer {padding-top: 3.5rem; padding-bottom: 2rem; max-width: 1080px}</style>")
    with st.container(horizontal=True, vertical_alignment="center"):
        with st.container():
            st.title("안녕하세요, 톡이예요")
            st.write("어떤 인사 규정이 궁금하세요? 근거 조항과 함께 시원하게 알려드릴게요.")
        st.image(TOKI, width=96)

    st.subheader("바뀐 노동법")
    for column, news in zip(st.columns(len(NEWS)), NEWS):
        with column:
            show_news(news)
    st.caption("법이 바뀐 소식이에요. 우리 회사의 기준은 상담이나 규정 자료실에서 확인하세요.")

    st.subheader("자주 묻는 질문")
    for column, (label, question) in zip(st.columns(len(QUICK_QUESTIONS)), QUICK_QUESTIONS.items()):
        if column.button(label, help=question, width="stretch"):
            go_chat(question)

    # container 안에 두어야 화면이 맨 아래로 내려간 채 열리지 않는다
    if question := st.container().chat_input("규정에 대해 물어보세요", max_chars=500):
        go_chat(question)


# ── 상담 ─────────────────────────────────────────────────────────────

def open_article(article):
    st.session_state["opened"] = article.number
    st.session_state["regulation"] = article.regulation
    st.session_state["go_library"] = True


def show_contact(contact, text):
    with st.container(border=True):
        st.markdown(f"**{contact.name}** · {contact.duty}")
        st.markdown(f":material/call: 내선 {contact.extension}  \n:material/mail: {contact.email}")
        st.caption("문의 초안 (오른쪽 위 버튼으로 복사) · 담당자는 가상 정보예요")
        st.code(text, language=None, wrap_lines=True)


def show_rating(index, message):
    rating = message.get("rating")
    if rating is None:
        with st.container(horizontal=True):
            st.button("도움이 됐어요", key=f"good_{index}", icon=":material/thumb_up:", type="tertiary",
                      on_click=rate, args=(message, "good"))
            st.button("아쉬워요", key=f"bad_{index}", icon=":material/thumb_down:", type="tertiary",
                      on_click=rate, args=(message, "bad"))
    elif rating == "good":
        st.caption("평가해 주셔서 고마워요!")
    elif message.get("reason") is None:
        st.write("어떤 점이 아쉬웠나요?")
        with st.container(horizontal=True):
            for reason in records.REASONS:
                st.button(reason, key=f"reason_{index}_{reason}", on_click=rate, args=(message, "bad", reason))
    else:
        st.caption(f"'{message['reason']}' 의견을 남겼어요. 고마워요!")
        if message["backup"]:
            contact, question = message["backup"]
            st.write("담당자에게 직접 확인하실 수 있어요.")
            show_contact(contact, draft(contact, question))


def show_message(index, message):
    with st.chat_message(message["role"], avatar=TOKI if message["role"] == "assistant" else ":material/person:"):
        st.markdown(plain(message["text"]))
        if message.get("guide"):
            st.markdown(message["guide"])
        if message.get("more"):
            with st.expander("더 보기"):
                st.markdown(message["more"])
        if message.get("details"):
            st.markdown("\n".join(f"- {plain(detail)}" for detail in message["details"]))
        if message.get("steps"):
            st.markdown("계산식\n" + "\n".join(f"- {step}" for step in message["steps"]))
        if message.get("articles"):
            st.caption("근거 조항 (누르면 원문으로 이동)")
            for a in message["articles"]:
                st.button(f"{a.regulation} {a.label}", key=f"basis_{index}_{a.number}",
                          icon=":material/description:", on_click=open_article, args=(a,))
        if message.get("contact"):
            show_contact(message["contact"], message["draft"])
        if message.get("record"):
            show_rating(index, message)


def show_chat():
    if st.session_state.pop("go_library", False):
        st.switch_page(LIBRARY)

    st.title("상담")
    st.write("궁금한 인사 규정을 물어보세요. 근거 조항과 함께 알려드려요.")
    st.caption("시연용 가상 데이터 · 질문은 답변을 위해 Google Gemini로 전송돼요. 질문은 서비스 개선을 위해 이름 없이 기록하니 개인정보는 적지 마세요.")

    messages = st.session_state.setdefault("messages", [])
    for i, message in enumerate(messages):
        show_message(i, message)

    typed = st.chat_input("규정에 대해 물어보세요", max_chars=500)
    if question := st.session_state.pop("to_ask", None) or typed:
        messages.append({"role": "user", "text": question})
        show_message(len(messages) - 1, messages[-1])
        with st.spinner("규정을 찾고 있어요"):
            messages.append({"role": "assistant", **ask(question)})
        show_message(len(messages) - 1, messages[-1])


# ── 규정 자료실 ──────────────────────────────────────────────────────

def show_library():
    regulations = load_regulations()
    articles = {a.number: a for r in regulations for a in r.articles}

    st.title("규정 자료실")
    if opened := articles.get(st.session_state.get("opened")):
        st.subheader("답변의 근거 조항")
        show_article(opened)
        if st.button("상담으로 돌아가기", icon=":material/arrow_back:"):
            st.switch_page(CHAT)
        st.divider()

    st.write(f"에이컴퍼니의 규정 {len(regulations)}개, 조항 {len(articles)}개의 원문입니다.")
    st.caption("시연용 가상 데이터")
    st.dataframe(
        [{"규정": r.title, "조항 수": len(r.articles), "버전": r.version,
          "시행일": r.effective_date, "담당자": r.manager.removesuffix(", 가상 정보")}
         for r in regulations],
        hide_index=True, width="stretch",
    )

    by_title = {r.title: r for r in regulations}
    selected = by_title[st.selectbox("원문을 볼 규정", list(by_title), key="regulation",
                                     on_change=lambda: st.session_state.pop("opened", None))]
    st.download_button("원문 파일 내려받기", selected.source.encode("utf-8"),
                       file_name=selected.filename, mime="text/markdown")
    for article in selected.articles:
        show_article(article)


HOME = st.Page(show_home, title="홈", icon=":material/home:", default=True)
CHAT = st.Page(show_chat, title="상담", icon=":material/chat:", url_path="chat")
LIBRARY = st.Page(show_library, title="규정 자료실", icon=":material/folder_open:", url_path="library")

st.set_page_config(page_title="인사이다 A안 데모", page_icon=TOKI, layout="centered")
st.logo(str(ASSETS / "logo.svg"), size="large")
st.navigation([HOME, CHAT, LIBRARY]).run()
