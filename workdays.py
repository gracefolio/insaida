"""회사가 쉬는 날. 제23조(휴일)를 기준으로 하고, 공휴일 날짜는 holidays 패키지에서 가져온다.

나중에 새로 정해지는 임시공휴일은 패키지를 새 버전으로 바꿔야 반영된다.
"""

from datetime import date, timedelta
from functools import cache

import holidays

from calculator import find

NAMES = {"신정연휴": "신정", "기독탄신일": "성탄절", "대체 휴일": "대체공휴일"}


@cache
def public_holidays(year):
    found = {}
    for day, name in holidays.KR(years=year, language="ko").items():
        for old, new in NAMES.items():
            name = name.replace(old, new)
        found[day] = name.replace("; ", ", ")
    return found


class Workdays:
    def __init__(self, calculator):
        self.rule = calculator.article("휴일")
        find(r"(일요일, 노동절, 관공서 공휴일과 대체공휴일은 유급휴일)", self.rule.text)
        find(r"(토요일은 무급휴무일)", self.rule.text)
        self.founding = tuple(int(find(p, self.rule.text)) for p in (r"창립기념일인 (\d+)월", r"창립기념일인 \d+월 (\d+)일"))

    def holiday(self, day):
        """공휴일이나 창립기념일의 이름. 아니면 None"""
        name = public_holidays(day.year).get(day)
        if (day.month, day.day) == self.founding:
            return ", ".join(filter(None, [name, "회사 창립기념일"]))
        return name

    def off(self, day):
        """쉬는 이유. 일하는 날이면 None"""
        return self.holiday(day) or {5: "토요일", 6: "일요일"}.get(day.weekday())

    def count(self, start, end):
        return sum(not self.off(start + timedelta(days=i)) for i in range((end - start).days + 1))

    def after(self, day, days):
        """day 다음 날부터 세어 days번째 일하는 날"""
        while days:
            day += timedelta(days=1)
            days -= not self.off(day)
        return day

    def holidays_between(self, start, end):
        """주말과 겹치지 않는 공휴일과 창립기념일"""
        days = (start + timedelta(days=i) for i in range((end - start).days + 1))
        return [(d, name) for d in days if d.weekday() < 5 and (name := self.holiday(d))]

    def names(self, start, end):
        return ", ".join(f"{d.month}월 {d.day}일 {name}" for d, name in self.holidays_between(start, end))
