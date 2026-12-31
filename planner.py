"""입사일로 만드는 회사생활 일정표. AI를 쓰지 않고, 기간과 일수는 규정 조항에서 읽는다."""

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from calculator import Calculator, RuleFormatError, find

KST = timezone(timedelta(hours=9))  # 배포 서버의 시계는 한국 시간이 아니다


def now():
    return datetime.now(KST)


def add_months(day, months):
    """1월 31일의 한 달 뒤처럼 없는 날짜는 그달의 마지막 날로 한다."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def full_months(start, today):
    """꽉 채운 개월 수"""
    months = (today.year - start.year) * 12 + today.month - start.month
    return months - (add_months(start, months) > today)


def sentence(article, pattern):
    """조항에서 pattern이 들어 있는 문장 하나를 원문 그대로 가져온다."""
    for text in re.split(r"(?<=다\.)\s+", article.text):
        if re.search(pattern, text):
            return text
    raise RuleFormatError(pattern)


@dataclass(frozen=True)
class Event:
    start: date
    title: str
    details: tuple
    articles: tuple
    end: date | None = None       # 기간이 있는 일정의 마지막 날
    whole_month: bool = False     # 규정에 달만 적혀 있고 날짜는 없는 일정

    @property
    def last(self):
        return self.end or self.start


class Planner:
    def __init__(self, regulations):
        self.calculator = Calculator(regulations)
        self.articles = [a for r in regulations for a in r.articles]

    def rule(self, title):
        return self.calculator.article(title)

    def leave(self, months):
        """지금 근속 기간의 연차. 한 달이 안 됐으면 None"""
        if months < 1:
            return None
        return self.calculator.run({"type": "annual_leave", "service_months": months})

    def events(self, hired, today, months=12):
        """오늘부터 months개월 동안의 일정을 날짜순으로 돌려준다."""
        until = add_months(today, months)
        found = [*self._first_year(hired, today), *self._anniversaries(hired, until), *self._yearly(hired, today, until)]
        return sorted((e for e in found if e.last >= today and e.start <= until), key=lambda e: (e.start, e.title))

    def _first_year(self, hired, today):
        probation, remote = self.rule("채용과 수습"), self.rule("재택근무")
        length = int(find(r"수습 기간은 (\d+)개월", probation.text))
        find(rf"(입사 후 {length}개월간의 수습 기간에는 사용할 수 없다)", remote.text)
        yield Event(add_months(hired, length), "수습 기간이 끝나요", ("이날부터 재택근무를 신청할 수 있어요.",),
                    (probation, remote))
        leave = self.rule("연차")
        per_month = int(find(r"1개월 개근 시 (\d+)일", leave.text))
        if (served := max(full_months(hired, today), 0)) < 11:
            yield Event(add_months(hired, served + 1), f"연차 {per_month}일이 생겨요",
                        (f"한 달을 개근했을 때예요. 근속 1년이 되기 전까지 매달 {per_month}일씩 생겨요.",), (leave,))

    def _anniversaries(self, hired, until):
        long_service = self.rule("장기근속 휴가")
        rewards = {int(y): int(d) for y, d in re.findall(r"(\d+)년에 (\d+)일", long_service.text)}
        if not rewards:
            raise RuleFormatError(long_service.text)
        limit = int(find(r"발생일부터 (\d+)년 이내에 사용", long_service.text))
        pension = self.rule("퇴직급여")
        pension_year = int(find(r"(\d+)년 이상 근속한 직원", pension.text))

        year = 1
        while (day := add_months(hired, year * 12)) <= until:
            leave = self.calculator.run({"type": "annual_leave", "service_years": year})
            details, basis = [leave.answer.replace("**", "")], list(leave.articles)
            if year == pension_year:
                details.append(sentence(pension, "이상 근속한 직원"))
                basis.append(pension)
            for article in self.articles:  # '근속 3년 이상인 직원'처럼 이해부터 열리는 제도
                if re.search(rf"근속 {year}년 이상인", article.text):
                    details.append(sentence(article, rf"근속 {year}년 이상인"))
                    basis.append(article)
            if days := rewards.get(year):
                details.insert(0, f"장기근속 휴가 {days}일(유급)이 생겨요.")
                basis.insert(0, long_service)
                yield Event(add_months(day, limit * 12) - timedelta(days=1), "장기근속 휴가 사용 기한이에요",
                            (f"근속 {year}년에 받은 {days}일을 이날까지 쓰세요.",), (long_service,))
            yield Event(day, f"근속 {year}년이 돼요", tuple(details), tuple(basis))
            year += 1

    def _yearly(self, hired, today, until):
        summer, points = self.rule("여름휴가"), self.rule("복지포인트")
        loan, promotion = self.rule("주택자금 대출"), self.rule("승진")
        first, last = (int(find(p, summer.text)) for p in (r"매년 (\d+)월부터", r"부터 (\d+)월 사이"))
        days = int(find(r"유급 (\d+)일", summer.text))
        end_month, end_day = int(find(r"(\d+)월 \d+일에 소멸", points.text)), int(find(r"\d+월 (\d+)일에 소멸", points.text))
        loan_years = int(find(r"근속 (\d+)년 이상인", loan.text))
        loan_months = re.findall(r"(\d+)월", find(r"심사는 매년 (.+?)에 한다", loan.text))
        promotion_month = int(find(r"심사는 매년 (\d+)월", promotion.text))

        for year in range(today.year, until.year + 1):
            summer_end = date(year, last, monthrange(year, last)[1])
            if summer_end >= hired:
                yield Event(max(date(year, first, 1), hired), f"여름휴가 {days}일을 쓸 수 있어요",
                            ("연차와 별도이고 나누어 쓸 수 있어요. 다음 해로 이월되지 않아요.",), (summer,), end=summer_end)
            if (expires := date(year, end_month, end_day)) >= hired:
                details = ["남은 포인트는 이월되지 않으니 이날까지 쓰세요."]
                if year == hired.year:
                    details.append(self.calculator.run({"type": "welfare_points", "hire_month": hired.month})
                                   .answer.replace("**", ""))
                yield Event(expires, "복지포인트가 소멸돼요", tuple(details), (points,))
            if (month := date(year, promotion_month, 1)) >= hired:
                yield Event(month, "승진 심사가 있어요", ("직급별 최소 근무 연수와 평가 조건을 확인하세요.",), (promotion,),
                            end=date(year, promotion_month, monthrange(year, promotion_month)[1]), whole_month=True)
            for number in map(int, loan_months):
                month = date(year, number, 1)
                if month >= add_months(hired, loan_years * 12):
                    yield Event(month, "주택자금 대출 심사가 있어요", (sentence(loan, "무주택"),), (loan,),
                                end=date(year, number, monthrange(year, number)[1]), whole_month=True)


def _fold(line):
    """캘린더 파일은 한 줄이 75바이트를 넘으면 나눠 써야 한다."""
    parts, size = [""], 0
    for char in line:
        width = len(char.encode())
        if size + width > 73:
            parts.append("")
            size = 0
        parts[-1] += char
        size += width
    return "\r\n ".join(parts)


def to_calendar(events, stamp):
    """휴대폰이나 구글 캘린더에 넣을 수 있는 .ics 파일"""
    def safe(text):
        return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//insaida//planner//KO", "CALSCALE:GREGORIAN"]
    for index, e in enumerate(events):
        basis = ", ".join(a.label for a in e.articles)
        lines += ["BEGIN:VEVENT", f"UID:{e.start:%Y%m%d}-{index}-{stamp:%Y%m%d%H%M%S}@insaida",
                  f"DTSTAMP:{stamp.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}",
                  f"DTSTART;VALUE=DATE:{e.start:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{e.last + timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{safe('[인사이다] ' + e.title)}",
                  f"DESCRIPTION:{safe(chr(10).join([*e.details, '근거: ' + basis, '시연용 가상 규정이에요.']))}",
                  "TRANSP:TRANSPARENT", "END:VEVENT"]
    return "\r\n".join(map(_fold, [*lines, "END:VCALENDAR"])) + "\r\n"
