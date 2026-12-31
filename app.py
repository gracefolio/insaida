"""인사이다 웹 화면. 실행: start_web.bat 더블클릭

질문이 먼저 나오는 홈, 답 옆에 규정 원문이 바로 보이는 상담 화면. 답변은 A안 데모(app_a.py)와 같다.
"""

import json
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

import applications
import records
from chatbot import ANSWERED, ASK, NOT_FOUND
from contacts import CONTACTS, draft
from calculator import Calculator
from news import NEWS
from planner import Planner, add_months, full_months, now, to_calendar
from workdays import Workdays
from regulations import load_regulations
from service import QUICK_QUESTIONS, ask, plain, rate

ASSETS = Path(__file__).resolve().parent / "assets"
TOKI = str(ASSETS / "toki.svg")
FAQ_FILE = Path(__file__).resolve().parent / "faq.json"  # make_faq.py가 만든다

STYLE = """<style>
.stMainBlockContainer {max-width: 1160px; padding-top: 5rem; padding-bottom: 2rem}
[data-testid="stBottomBlockContainer"] {max-width: 1160px; padding-bottom: 1.5rem}

/* 홈: 탄산 블루 질문 영역. 흰 글씨가 잘 읽히도록 버튼 색보다 짙게 */
.st-key-hero {background: #1C5CB0; border-radius: 20px; padding: 2rem 2.25rem 1.75rem}
h1, h2, h3, p, li {word-break: keep-all !important; overflow-wrap: anywhere}
.st-key-hero h1, .st-key-hero p {color: #fff}
.st-key-hero [data-testid="stChatInput"] p {color: inherit}
.st-key-hero .stButton button {background: transparent; border-color: rgba(255,255,255,.55)}
.st-key-hero .stButton button:hover {background: rgba(255,255,255,.14); border-color: #fff}
.st-key-hero .stButton button:focus-visible {outline: 3px solid #FFD84A; outline-offset: 2px}
[class*="st-key-news_"], [class*="st-key-faq_"], [class*="st-key-event_"] {border-top: 1px solid #D3DEEC; padding-top: .9rem}

/* 상담: 질문은 오른쪽 말풍선, 답은 결론을 크게 */
[class*="st-key-question_"] {background: #E1EEFC; border-radius: 18px 18px 4px 18px; padding: .7rem 1.1rem;
  width: fit-content; max-width: 85%; margin-left: auto}
[data-testid="stChatMessage"] > img {width: 3.5rem; height: 3.5rem; object-fit: contain}
[class*="st-key-conclusion_"] p {font-size: 1.12rem; font-weight: 600; line-height: 1.6}
[class*="st-key-steps_"] {background: #F3F8FE; border-radius: 12px; padding: .9rem 1.1rem}

/* 상담: 대화를 내려도 원문은 제자리에 */
.st-key-basis {background: #F3F8FE; border-radius: 16px; padding: 1.25rem 1.4rem}
@media (min-width: 641px) {
  [data-testid="stColumn"]:has(.st-key-basis) {position: sticky; top: 4.5rem; align-self: flex-start}
  .st-key-basis {max-height: calc(100vh - 12rem); overflow-y: auto; flex-wrap: nowrap}
}

/* 휴대폰: 여백을 줄이고, 원문은 근거 버튼을 눌렀을 때만 보여준다. 답이 화면 밖으로 밀리지 않게 한다 */
@media (max-width: 640px) {
  .stMainBlockContainer {padding-top: 4.5rem}
  .st-key-hero {padding: 1.25rem 1.25rem 1.4rem; border-radius: 16px}
  .st-key-basis:not(:has(.st-key-picked)) {display: none}
}
</style>"""


# ── 홈 ───────────────────────────────────────────────────────────────

def go_chat(question):
    st.session_state["to_ask"] = question
    st.switch_page(CHAT)


def show_news(index, news):
    with st.container(key=f"news_{index}", gap="small"):
        badge = news.badge(date.today())
        color = "yellow" if badge == "새 소식" else "blue"
        st.markdown(f"**{news.title}**" + (f" :{color}-badge[{badge}]" if badge else "") + f"  \n{news.summary}")
        st.caption(f"{news.note}  \n{news.effective:%Y.%m.%d} 시행 · {news.checked:%Y.%m.%d} 확인 · "
                   f"[공식 사이트 보기]({news.url})")


def show_home():
    with st.container(key="hero"):
        with st.container(horizontal=True, vertical_alignment="center"):
            with st.container():
                st.title("어떤 규정이 궁금하세요?")
                st.write("톡이가 규정에서 찾아 답하고, 근거가 된 원문도 함께 보여드려요.")
            st.image(TOKI, width=88)
        if question := st.container().chat_input("예: 재택근무는 일주일에 몇 번 돼요?", max_chars=500):
            go_chat(question)
        with st.container(horizontal=True):
            for question in QUICK_QUESTIONS.values():
                if st.button(question):
                    go_chat(question)

    st.subheader("바로 할 수 있어요")
    for column, page, text in zip(st.columns(2, gap="large"), (PLAN, APPLY),
                                  ("입사일을 넣으면 앞으로 1년 동안 챙길 날짜를 알려드려요.",
                                   "날짜만 고르면 규정에 맞는지 확인하고 신청 문구를 써드려요.")):
        with column, st.container(key=f"go_{page.url_path}", border=True, gap="small"):
            st.write(text)
            if st.button(page.title, icon=page.icon, key=f"open_{page.url_path}"):
                st.switch_page(page)

    st.subheader("노동법 업데이트")
    for start in range(0, len(NEWS), 2):
        for offset, column in enumerate(st.columns(2, gap="large")):
            if start + offset < len(NEWS):
                with column:
                    show_news(start + offset, NEWS[start + offset])
    st.caption("법이 바뀐 소식이에요. 우리 회사의 기준은 상담이나 규정 자료실에서 확인하세요.")


# ── 상담 ─────────────────────────────────────────────────────────────

def show_contact(contact, text):
    with st.container(border=True):
        st.markdown(f"**{contact.name}**  \n{contact.duty}")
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


def pick_basis(index, number):
    st.session_state["basis"] = (index, number)
    st.session_state["picked"] = st.session_state.get("picked", 0) + 1
    st.session_state["show_picked"] = True


def toki(mood):
    return str(ASSETS / f"toki_{mood}.svg") if mood else TOKI


def show_message(index, message):
    if message["role"] == "user":
        with st.container(key=f"question_{index}"):
            st.markdown(plain(message["text"]))
        return
    # '도움이 됐어요'를 누르면 기뻐한다
    with st.chat_message("assistant", avatar=toki("happy" if message.get("rating") == "good" else message.get("mood"))):
        with st.container(key=f"conclusion_{index}"):
            st.markdown(plain(message["text"]))
        if message.get("guide"):
            st.markdown(message["guide"])
        if message.get("more"):
            with st.expander("더 보기"):
                st.markdown(message["more"])
        if message.get("details"):
            st.markdown("\n".join(f"- {plain(detail)}" for detail in message["details"]))
        if message.get("steps"):
            with st.container(key=f"steps_{index}"):
                st.markdown("**계산식**\n" + "\n".join(f"- {step}" for step in message["steps"]))
        if message.get("articles"):
            with st.container(horizontal=True):
                for a in message["articles"]:
                    st.button(f"근거 {a.label}", key=f"basis_{index}_{a.number}", icon=":material/description:",
                              on_click=pick_basis, args=(index, a.number))
        if message.get("forms"):
            with st.container(horizontal=True):
                for kind in message["forms"][:3]:
                    if st.button(f"{kind} 신청 초안 쓰기", key=f"form_{index}_{kind}", icon=":material/edit_note:",
                                 type="tertiary"):
                        open_form(kind, message.get("trip"))
        if message.get("contact"):
            show_contact(message["contact"], message["draft"])
        if message.get("record"):
            show_rating(index, message)


def open_form(kind, trip=None):
    """신청 초안 화면으로 간다. 출장비를 물었다면 직급과 기간을 미리 채운다."""
    st.session_state["form_kind"] = kind
    if kind == applications.TRIP and trip:
        start = next_workday()
        nights = trip["nights"] if trip["nights"] is not None else (trip["days"] or 1) - 1
        st.session_state.update(trip_rank=trip["rank"], trip_start=start, trip_end=start + timedelta(days=nights))
    st.switch_page(APPLY)


def show_basis(messages):
    """오른쪽 칸: 고른 근거 조항, 고르지 않았으면 마지막 답의 첫 근거 조항"""
    last = len(messages) - 1
    index, number = st.session_state.get("basis", (last, None))
    articles = messages[index].get("articles", []) if messages else []
    with st.container(key="basis"):
        st.caption("규정 원문")
        if articles:
            article = next((a for a in articles if a.number == number), articles[0])
            with st.container(key="picked" if number else "suggested"):
                st.subheader(article.label)
                st.markdown(plain(article.text))
            if st.button(f"{article.regulation} 전체 보기", type="tertiary", icon=":material/arrow_forward:"):
                st.session_state["regulation"] = article.regulation
                st.switch_page(LIBRARY)
        else:
            if not messages:
                st.write("질문하면 답의 근거가 된 조항이 여기에 나와요.")
            elif messages[index].get("contact"):
                st.write("규정에 없는 내용은 추측하지 않고 담당자를 안내해요.")
            else:
                st.write("이 답에는 연결된 조항이 없어요.")
    # 휴대폰에서는 원문이 대화 아래에 있으므로 근거 버튼을 누르면 그곳으로 내려간다
    if st.session_state.pop("show_picked", False):
        st.html(f"<script>/* {st.session_state['picked']} */ document.querySelector('.st-key-basis')"
                "?.scrollIntoView({behavior: 'smooth', block: 'center'})</script>", unsafe_allow_javascript=True)


def show_chat():
    messages = st.session_state.setdefault("messages", [])
    typed = st.chat_input("규정에 대해 물어보세요", max_chars=500)
    question = st.session_state.pop("to_ask", None) or typed

    left, right = st.columns([1.25, 1], gap="large")
    with left:
        st.title("상담")
        st.caption("시연용 가상 데이터 · 질문은 답변을 위해 Google Gemini로 전송돼요. "
                   "질문은 서비스 개선을 위해 이름 없이 기록하니 개인정보는 적지 마세요.")
        for i, message in enumerate(messages):
            show_message(i, message)
        if question:
            st.session_state.pop("basis", None)  # 새 답의 근거를 보여준다
            messages.append({"role": "user", "text": question})
            show_message(len(messages) - 1, messages[-1])
            waiting = st.empty()
            with waiting.chat_message("assistant", avatar=toki("thinking")), st.spinner("규정을 찾고 있어요"):
                messages.append({"role": "assistant", **ask(question)})
            waiting.empty()
            show_message(len(messages) - 1, messages[-1])
            # 휴대폰에서는 답이 가려지지 않게 키보드를 내린다
            st.html(f"<script>/* {len(messages)} */ if (innerWidth <= 640) document.activeElement?.blur()</script>",
                    unsafe_allow_javascript=True)
    with right:
        show_basis(messages)


# ── 인사 캘린더 ────────────────────────────────────────────────────────

def show_rules(articles, key):
    """근거 조항을 누르면 원문을 보여준다."""
    with st.container(horizontal=True):
        for article in articles:
            with st.popover(f"근거 {article.label}", icon=":material/description:", type="tertiary", key=f"{key}_{article.number}"):
                st.markdown(f"**{article.label}**  \n{plain(article.text)}")


def event_date(event):
    if event.whole_month:
        return f"{event.start.month}월 중"
    first = f"{event.start.month}월 {event.start.day}일"
    return f"{first} ~ {event.end.month}월 {event.end.day}일" if event.end else first


def show_plan():
    st.title("인사 캘린더")
    st.caption("입사일은 저장하지 않고 AI에도 보내지 않아요. 시연용 가상 규정으로 계산한 날짜예요.")
    today = now().date()
    with st.container(width=280):
        hired = st.date_input("입사일", value=None, min_value=date(1970, 1, 1), max_value=today, format="YYYY.MM.DD",
                              key="hired", persist_state="session")
    if not hired:
        st.write("입사일을 고르면 연차, 휴가, 복지포인트 날짜를 한 번에 정리해 드려요.")
        return

    planner = Planner(load_regulations())
    served, events = full_months(hired, today), planner.events(hired, today)
    years, months = divmod(served, 12)
    st.subheader("근속 " + (" ".join([f"{years}년"] * bool(years) + [f"{months}개월"] * bool(months)) or "1개월 미만"))
    if leave := planner.leave(served):
        st.markdown(leave.answer)
        st.caption("입사일을 기준으로 계산했어요. 연차를 회계연도 기준으로 주는지는 규정에 없어요. "
                   "이미 쓴 연차는 알 수 없으니 담당자에게 확인하세요. "
                   "쉬는 날은 제23조(휴일)를 따르고, 새로 정해지는 임시공휴일은 빠질 수 있어요.")
    st.download_button("캘린더 파일로 저장", to_calendar(events, now()), file_name="인사이다_일정.ics", mime="text/calendar",
                       icon=":material/calendar_add_on:", on_click="ignore",
                       help="휴대폰이나 구글 캘린더에서 열면 일정이 추가돼요.")

    # 이미 시작한 일정은 이번 달에 보여준다
    workdays, until, months = Workdays(planner.calculator), add_months(today, 12), {}
    for event in events:
        months.setdefault(max(event.start, today).replace(day=1), ([], []))[0].append(event)
    for day, name in workdays.holidays_between(today, until):
        months.setdefault(day.replace(day=1), ([], []))[1].append(f"{day.day}일({'월화수목금'[day.weekday()]}) {name}")
    show_rules([workdays.rule], "holiday")
    number = 0
    for month, (group, days_off) in sorted(months.items()):
        st.subheader(f"{month.year}년 {month.month}월")
        if days_off:
            st.caption("평일에 쉬는 날: " + ", ".join(days_off))
        for event in group:
            with st.container(key=f"event_{number}", gap="small"):
                when, what = st.columns([1, 3.4], gap="medium")
                when.markdown(f"**{plain(event_date(event))}**")
                with what:
                    st.markdown(f"**{event.title}**")
                    st.markdown("\n".join(f"- {plain(d)}" for d in event.details) if len(event.details) > 1
                                else plain(event.details[0]))
                    show_rules(event.articles, f"why_{number}")
            number += 1


# ── 신청 초안 ────────────────────────────────────────────────────────

def next_workday():
    """오늘 다음으로 일하는 날. 주말과 공휴일은 건너뛴다."""
    return Workdays(Calculator(load_regulations())).after(now().date(), 1)


def pick_day(label, key, default, **options):
    st.session_state.setdefault(key, default)
    # 날짜를 지우면 기본 날짜로 초안을 쓴다
    return st.date_input(label, format="YYYY.MM.DD", key=key, persist_state="session", **options) or default


def pick_period(prefix, start, end):
    first, last = st.columns(2)
    with first:
        begin = pick_day("시작하는 날", f"{prefix}_start", start)
    with last:
        return {"start": begin, "end": pick_day("끝나는 날", f"{prefix}_end", end)}


def form_values(kind, forms):
    """종류마다 필요한 값만 묻는다."""
    today = now().date()
    soon = next_workday()
    if kind == applications.LEAVE:
        unit = st.segmented_control("종류", ["하루", "오전 반차", "오후 반차"], default="하루", required=True, key="leave_unit",
                                    persist_state="session", format_func=lambda u: "하루 이상" if u == "하루" else u)
        if unit == "하루":
            return {"unit": unit, **pick_period("leave", soon, soon)}
        return {"unit": unit, "start": pick_day("날짜", "leave_start", soon)}
    if kind == applications.REMOTE:
        return {"start": pick_day("날짜", "remote_start", soon), "hired": st.session_state.get("hired"),
                "memo": st.text_input("사유", placeholder="예: 보고서 집중 작성", max_chars=100, key="remote_memo")}
    if kind == applications.TRIP:
        rank = st.segmented_control("직급", forms.ranks(), key="trip_rank", persist_state="session")
        period = pick_period("trip", soon, soon + timedelta(days=1))
        return {"rank": rank, **period, "place": st.text_input("출장지", placeholder="예: 부산", max_chars=50, key="trip_place"),
                "memo": st.text_input("목적", placeholder="예: 거래처 회의", max_chars=100, key="trip_memo")}
    if kind == applications.SUMMER:
        first, last = forms.summer_months()
        start = soon if first <= soon.month <= last else date(soon.year + (soon.month > last), first, 1)
        return pick_period("summer", start, start)
    if kind == applications.SHIFT:
        months = [add_months(today.replace(day=1), n) for n in (1, 2, 3)]
        return {"month": st.segmented_control("적용할 달", months, default=months[0], required=True, key="shift_month",
                                              format_func=lambda m: f"{m.year}년 {m.month}월"),
                "time": st.segmented_control("출근 시각", forms.shift_times(), default=forms.shift_times()[0], required=True,
                                             key="shift_time", format_func=lambda t: f"{t:%H:%M}")}
    if kind == applications.PARENTAL:
        start = today + timedelta(days=45)
        return pick_period("parental", start, add_months(start, 12) - timedelta(days=1))
    return {"event": st.selectbox("사유", list(forms.family_events()), key="family_event", persist_state="session"),
            "start": pick_day("휴가를 시작하는 날", "family_start", soon)}


def show_apply():
    st.title("신청 초안")
    st.caption("문구만 써드려요. 실제로 신청하거나 보내지 않고, 입력한 내용은 저장하거나 AI에 보내지 않아요.")
    forms = applications.Applications(load_regulations())
    left, right = st.columns([1, 1.15], gap="large")
    with left:
        kind = st.selectbox("무엇을 신청하세요?", applications.KINDS, key="form_kind", persist_state="session")
        draft = forms.write(kind, form_values(kind, forms), now())
    with right:
        if draft.problems:
            st.warning("\n".join(f"- {plain(p)}" for p in draft.problems), title="규정과 맞는지 확인하세요",
                       icon=":material/warning:")
        if draft.text:
            st.caption("오른쪽 위 버튼으로 복사한 뒤 [ ] 부분을 채워 주세요.")
            st.code(draft.text, language=None, wrap_lines=True)
        if draft.steps:
            st.markdown("**계산식**\n" + "\n".join(f"- {step}" for step in draft.steps))
        if draft.notes:
            st.markdown("**함께 확인하세요**\n" + "\n".join(f"- {plain(n)}" for n in draft.notes))
        show_rules(draft.articles, "apply")
        contact = CONTACTS[applications.OWNERS[kind]]
        st.caption(f"궁금한 점은 {contact.name}(내선 {contact.extension})에게 문의하세요. 담당자는 가상 정보예요.")


# ── 자주 묻는 질문 ───────────────────────────────────────────────────

def show_faq_item(index, item):
    with st.container(key=f"faq_{index}", gap="small"):
        st.markdown(f"**{plain(item['question'])}** :blue-badge[{item['count']}번]")
        if item["status"] == NOT_FOUND:
            contact = CONTACTS[item["topic"]]
            st.caption(f"담당: {contact.name} ({contact.duty})")
        elif item["status"] == ASK:
            st.caption("톡이가 필요한 값을 물어본 뒤 계산해 드려요.")
        else:
            st.caption("근거: " + ", ".join(item["articles"]))
        with st.container(horizontal=True):
            if st.button("톡이에게 물어보기", key=f"ask_{index}", type="tertiary", icon=":material/chat:"):
                go_chat(item["question"])
            if item["similar"]:
                with st.popover("비슷한 질문 보기", type="tertiary"):
                    st.markdown("\n".join(f"- {plain(q)}" for q in item["similar"]))


def show_faq():
    faq = json.loads(FAQ_FILE.read_text(encoding="utf-8"))
    st.title("자주 묻는 질문")
    st.caption(f"시연용 가상 질문 {sum(f['count'] for f in faq)}개를 AI가 뜻이 비슷한 것끼리 묶었어요. "
               "직원이 실제로 한 질문은 여기에 공개하지 않아요.")
    answered, missing = st.columns(2, gap="large")
    with answered:
        st.subheader("많이 물어본 질문")
        st.write("규정에 답이 있는 질문이에요.")
        for i, item in enumerate(faq):
            if item["status"] in (ANSWERED, ASK) and item["count"] > 1:
                show_faq_item(i, item)
    with missing:
        st.subheader("규정에 없는 질문")
        st.write("규정에 기준이 없는 질문이에요. 인사팀이 규정을 보완할 때 참고할 수 있어요.")
        for i, item in enumerate(faq):
            if item["status"] == NOT_FOUND:
                show_faq_item(i, item)


# ── 규정 자료실 ──────────────────────────────────────────────────────

def show_library():
    regulations = {r.title: r for r in load_regulations()}
    st.title("규정 자료실")
    st.caption(f"에이컴퍼니의 규정 {len(regulations)}개, 조항 {sum(len(r.articles) for r in regulations.values())}개의 "
               "원문 · 시연용 가상 데이터")

    menu, document = st.columns([1, 2.8], gap="large")
    with menu:
        selected = regulations[st.radio("규정 고르기", list(regulations), key="regulation")]
    with document:
        st.header(selected.title)
        st.caption(f"버전 {selected.version} · 시행일 {selected.effective_date} · 담당자 {selected.manager}")
        st.download_button("원문 파일 내려받기", selected.source.encode("utf-8"),
                           file_name=selected.filename, mime="text/markdown", icon=":material/download:")
        for article in selected.articles:
            st.subheader(article.label, divider="gray")
            st.markdown(plain(article.text))


HOME = st.Page(show_home, title="홈", icon=":material/home:", default=True)
CHAT = st.Page(show_chat, title="상담", icon=":material/chat:", url_path="chat")
PLAN = st.Page(show_plan, title="인사 캘린더", icon=":material/calendar_month:", url_path="plan")
APPLY = st.Page(show_apply, title="신청 초안", icon=":material/edit_note:", url_path="apply")
FAQ = st.Page(show_faq, title="자주 묻는 질문", icon=":material/help:", url_path="faq")
LIBRARY = st.Page(show_library, title="규정 자료실", icon=":material/folder_open:", url_path="library")

st.set_page_config(page_title="인사이다", page_icon=TOKI, layout="wide")
st.html(STYLE)
st.logo(str(ASSETS / "logo.svg"), size="large")
st.navigation([HOME, CHAT, PLAN, APPLY, FAQ, LIBRARY], position="top").run()
