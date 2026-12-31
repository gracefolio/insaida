"""신청 문구 초안. AI를 쓰지 않는다. 기한과 한도는 규정 조항에서 읽고, 어긋나면 알려준다.

초안만 만들고 실제로 신청하거나 보내지 않는다.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from calculator import MONEY, Calculator, RuleFormatError, find, to_won, won
from contacts import CONTACTS
from planner import KST, add_months
from workdays import Workdays

LEAVE, REMOTE, TRIP, SUMMER, SHIFT, PARENTAL, FAMILY_EVENT = KINDS = (
    "연차·반차", "재택근무", "국내 출장", "여름휴가", "시차출퇴근", "육아휴직", "경조사")

# 상담에서 이 조항을 근거로 답하면 신청 초안 버튼을 보여준다
BY_ARTICLE = {"연차": LEAVE, "반차와 휴게": LEAVE, "재택근무": REMOTE, "국내 출장비": TRIP, "출장 교통비와 정산": TRIP,
              "여름휴가": SUMMER, "시차출퇴근": SHIFT, "육아휴직": PARENTAL, "경조사": FAMILY_EVENT}
OWNERS = {LEAVE: "leave", REMOTE: "leave", TRIP: "pay", SUMMER: "leave", SHIFT: "leave", PARENTAL: "family",
          FAMILY_EVENT: "benefit"}


def day_text(day):
    return f"{day.year}년 {day.month}월 {day.day}일({'월화수목금토일'[day.weekday()]})"


def period_text(start, end):
    return day_text(start) if start == end else f"{day_text(start)} ~ {day_text(end)}"


@dataclass
class Draft:
    text: str = ""
    articles: list = field(default_factory=list)
    problems: list = field(default_factory=list)  # 규정과 어긋나는 점
    notes: list = field(default_factory=list)     # 함께 알아둘 점
    steps: list = field(default_factory=list)     # 계산식


class Applications:
    def __init__(self, regulations):
        self.calculator = Calculator(regulations)
        self.workdays = Workdays(self.calculator)

    def rule(self, title):
        return self.calculator.article(title)

    def _day_off(self, day):
        reason = self.workdays.off(day)
        return [f"쉬는 날이에요({reason})."] if reason else []

    def _counted(self, start, end):
        """일수를 센 기준. 빠진 공휴일이 있으면 이름을 알려준다."""
        names = self.workdays.names(start, end)
        return [f"{names}은 휴일이라 일수에서 뺐어요." if names else "주말과 공휴일은 빼고 세었어요."] if end > start else []

    def ranks(self):
        table = find(r"1박당 숙박비 한도는 (.+?)이다", self.rule("국내 출장비").text)
        return [rank for ranks, _ in re.findall(rf"([가-힣·]+) {MONEY}", table) for rank in ranks.split("·")]

    def family_events(self):
        """{'본인 결혼': (휴가 일수, 경조금)}"""
        rows = re.findall(rf"(?:^|[,.] )([가-힣 ]+?)은 (?:휴가 )?(\d+)일과 (?:경조금 )?{MONEY}", self.rule("경조사").text)
        if not rows:
            raise RuleFormatError("경조사")
        return {name: (int(days), to_won(money)) for name, days, money in rows}

    def summer_months(self):
        text = self.rule("여름휴가").text
        return int(find(r"매년 (\d+)월부터", text)), int(find(r"부터 (\d+)월 사이", text))

    def write(self, kind, values, now):
        if values.get("end") and values["end"] < values["start"]:
            return Draft(problems=["끝나는 날이 시작하는 날보다 빨라요."])
        draft = {LEAVE: self._leave, REMOTE: self._remote, TRIP: self._trip, SUMMER: self._summer, SHIFT: self._shift,
                 PARENTAL: self._parental, FAMILY_EVENT: self._family_event}[kind](values, now)
        first = values.get("start")
        if first and first < now.date() and kind != FAMILY_EVENT:
            draft.problems.insert(0, "이미 지난 날짜예요.")
        return draft

    @staticmethod
    def _message(to, title, lines, request="확인 후 승인 부탁드립니다."):
        body = "\n".join(f"- {name}: {value}" for name, value in lines)
        return (f"제목: {title}\n\n{to}, 안녕하세요. [이름]입니다.\n아래와 같이 신청합니다.\n\n{body}\n\n"
                f"{request} 감사합니다.")

    def _leave(self, v, now):
        leave, half = self.rule("연차"), self.rule("반차와 휴게")
        hours = int(find(r"연차는 (\d+)시간 단위의 반차", half.text))
        if v["unit"] == "하루":
            days = self.workdays.count(v["start"], v["end"])
            when, amount, articles = period_text(v["start"], v["end"]), f"연차 {days}일", [leave, self.workdays.rule]
            problems = [] if days else ["고른 날짜가 모두 쉬는 날이에요."]
            notes = self._counted(v["start"], v["end"])
        else:
            when, amount, articles = day_text(v["start"]), f"{v['unit']}({hours}시간)", [half, leave]
            problems = self._day_off(v["start"])
            notes = ["휴게 없이 퇴근하려면 근태 시스템에서 '휴게 미사용'을 직접 신청하세요."]
        notes.append("신청 기한은 규정에 없어요. 남은 연차는 담당자에게 확인하세요.")
        return Draft(self._message("팀장님", f"{amount.split('(')[0]} 신청", [("날짜", when), ("종류", amount)]),
                     articles, problems, notes)

    def _remote(self, v, now):
        rule = self.rule("재택근무")
        weekly = int(find(r"주 (\d+)회까지", rule.text))
        hour = int(find(r"전날 (\d+)시까지 팀장 승인", rule.text))
        trial = int(find(r"입사 후 (\d+)개월간의 수습 기간", rule.text))
        deadline = datetime.combine(v["start"] - timedelta(days=1), time(hour), KST)
        problems = self._day_off(v["start"])
        if now > deadline and v["start"] >= now.date():
            problems.append(f"승인 기한인 {day_text(deadline.date())} {hour}시가 지났어요.")
        if v.get("hired") and v["start"] < (usable := add_months(v["hired"], trial)):
            problems.append(f"수습 기간에는 재택근무를 쓸 수 없어요. {day_text(usable)}부터 가능해요.")
        return Draft(self._message("팀장님", "재택근무 신청", [("날짜", day_text(v["start"])), ("사유", v["memo"] or "[사유]")]),
                     [rule], problems, [f"{day_text(deadline.date())} {hour}시까지 팀장 승인을 받으세요.",
                                        f"재택근무는 주 {weekly}회까지 가능해요."])

    def _trip(self, v, now):
        nights = (v["end"] - v["start"]).days
        result = self.calculator.run({"type": "travel", "rank": v["rank"], "nights": nights, "days": nights + 1})
        length = f"{nights}박 {nights + 1}일" if nights else "당일"
        cost = ""
        if result.answer:
            cost = find(r"\*\*(.+?)\*\*", result.answer) + ", 교통비 별도(실비)"
        lines = [("출장지", v["place"] or "[출장지]"), ("기간", f"{period_text(v['start'], v['end'])}, {length}"),
                 ("목적", v["memo"] or "[출장 목적]"), ("예상 출장비", cost or "[직급을 고르면 계산돼요]")]
        settle = self.rule("출장 교통비와 정산")
        find(r"(KTX는 일반실만 인정)", settle.text)
        limit = int(find(r"복귀 후 (\d+)영업일 이내", settle.text))
        notes = [f"영수증은 {day_text(self.workdays.after(v['end'], limit))}까지 제출하세요. 복귀 후 {limit}영업일 이내예요.",
                 "KTX는 일반실만 인정돼요."]
        if names := self.workdays.names(v["start"], v["end"]):
            notes.insert(0, f"출장 기간에 휴일이 있어요: {names}")
        return Draft(self._message("팀장님", "국내 출장 신청", lines), [self.rule("국내 출장비"), settle, self.workdays.rule],
                     [], notes, result.steps)

    def _summer(self, v, now):
        rule, (first, last) = self.rule("여름휴가"), self.summer_months()
        limit, days = int(find(r"유급 (\d+)일", rule.text)), self.workdays.count(v["start"], v["end"])
        problems = []
        if v["start"].year != v["end"].year or not (first <= v["start"].month and v["end"].month <= last):
            problems.append(f"여름휴가는 {first}월부터 {last}월 사이에 쓸 수 있어요.")
        if days > limit:
            problems.append(f"일하는 날 {days}일을 골랐어요. 여름휴가는 {limit}일까지예요.")
        if not days:
            problems.append("고른 날짜가 모두 쉬는 날이에요.")
        return Draft(self._message("팀장님", "여름휴가 신청", [("기간", period_text(v["start"], v["end"])), ("일수", f"{days}일")]),
                     [rule, self.workdays.rule], problems, [*self._counted(v["start"], v["end"]),
                                        "연차와 별도이고 나누어 쓸 수 있어요.", "신청 기한은 규정에 없어요."])

    def _shift(self, v, now):
        rule = self.rule("시차출퇴근")
        find(r"(매월 말까지 다음 달 출근 시각을 신청)", rule.text)
        hours = int(find(r"1일 근무시간 (\d+)시간", rule.text))
        month = v["month"]
        ends = (datetime.combine(month, v["time"]) + timedelta(hours=hours + 1)).time()  # 휴게시간 1시간 포함
        deadline = month - timedelta(days=1)
        problems = [f"신청 기한인 {day_text(deadline)}이 지났어요."] if now.date() > deadline else []
        return Draft(self._message("팀장님", f"{month.month}월 시차출퇴근 신청",
                                   [("적용 기간", f"{month.year}년 {month.month}월"),
                                    ("근무시간", f"{v['time']:%H:%M} ~ {ends:%H:%M} (휴게 1시간 포함)")]),
                     [rule, self.rule("근무시간")], problems, [f"{day_text(deadline)}까지 신청하세요."])

    def shift_times(self):
        """고를 수 있는 출근 시각"""
        text = self.rule("시차출퇴근").text
        first, last, step = (int(find(p, text)) for p in (r"(\d+)시~", r"~(\d+)시", r"(\d+)분 단위"))
        return [time(m // 60, m % 60) for m in range(first * 60, last * 60 + 1, step)]

    def _parental(self, v, now):
        rule = self.rule("육아휴직")
        years, before = int(find(r"최대 (\d+)년", rule.text)), int(find(r"시작 예정일 (\d+)일 전까지", rule.text))
        deadline = v["start"] - timedelta(days=before)
        problems = []
        if now.date() > deadline and v["start"] >= now.date():
            problems.append(f"신청 기한인 {day_text(deadline)}이 지났어요.")
        if v["end"] >= add_months(v["start"], years * 12):
            problems.append(f"육아휴직은 자녀 1명당 최대 {years}년까지예요.")
        contact = CONTACTS["family"]
        return Draft(self._message(f"{contact.name}님", "육아휴직 신청",
                                   [("기간", period_text(v["start"], v["end"])), ("복직 예정일", day_text(v["end"] + timedelta(days=1)))],
                                   "필요한 서류와 다음 절차를 알려주시면 준비하겠습니다."),
                     [rule], problems, [f"{day_text(deadline)}까지 신청하세요.", "급여와 대상 자녀의 기준은 법령에 따라요.",
                                        "팀장과 업무 인계 일정도 함께 상의하세요."])

    def _family_event(self, v, now):
        days, money = self.family_events()[v["event"]]
        contact = CONTACTS["benefit"]
        return Draft(self._message(f"{contact.name}님", "경조사 휴가와 경조금 신청",
                                   [("사유", v["event"]), ("휴가", f"{day_text(v['start'])}부터 {days}일"), ("경조금", won(money))],
                                   "필요한 서류가 있으면 알려주시기 바랍니다."),
                     [self.rule("경조사")], [], ["휴가 일수에 주말이 들어가는지는 규정에 없어요. 담당자에게 확인하세요.",
                                              "팀장에게도 휴가 일정을 알려주세요."])
