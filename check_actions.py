"""일정표와 신청 초안이 맞는지 확인한다. AI를 부르지 않으므로 무료이고 바로 끝난다.

실행: .venv\\Scripts\\python check_actions.py
"""

import sys
from datetime import date, datetime, time

import applications as a
from planner import KST, Planner, add_months, full_months, to_calendar
from regulations import load_regulations
from workdays import Workdays

sys.stdout.reconfigure(encoding="utf-8")
regulations = load_regulations()
planner, forms = Planner(regulations), a.Applications(regulations)
results = []


def check(name, ok):
    results.append(bool(ok))
    print("통과" if ok else "실패", "-", name)


def plan(hired, today):
    return {(e.start.isoformat(), e.title): " ".join(e.details) for e in planner.events(hired, today)}


# 날짜 계산
check("1월 31일의 한 달 뒤는 2월 말일", add_months(date(2027, 1, 31), 1) == date(2027, 2, 28))
check("윤년 2월 29일 입사의 1년 뒤", add_months(date(2024, 2, 29), 12) == date(2025, 2, 28))
check("하루 모자라면 개월 수에 넣지 않음", full_months(date(2026, 3, 15), date(2026, 4, 14)) == 0)
check("같은 날이면 한 달", full_months(date(2026, 3, 15), date(2026, 4, 15)) == 1)

# 신입: 2026-11-02 입사, 오늘 2026-12-31
new = plan(date(2026, 11, 2), date(2026, 12, 31))
check("수습 종료 2027-02-02", ("2027-02-02", "수습 기간이 끝나요") in new)
check("다음 월 연차 2027-01-02", ("2027-01-02", "연차 1일이 생겨요") in new)
check("11월 입사 복지포인트 166,666원", "166,666원" in new[("2026-12-31", "복지포인트가 소멸돼요")])
check("근속 1년에 연차 15일과 퇴직급여", all(t in new[("2027-11-02", "근속 1년이 돼요")] for t in ("15일", "퇴직급여")))
check("신입에게 대출 심사를 보여주지 않음", not any("대출" in t for _, t in new))
# 3년: 2024-03-10 입사
three = plan(date(2024, 3, 10), date(2026, 12, 31))
check("근속 3년에 16일, 학자금, 대출, 자기계발 휴직",
      all(t in three[("2027-03-10", "근속 3년이 돼요")] for t in ("16일", "학자금", "5천만 원", "자기계발 휴직")))
check("3년이 되기 전인 3월 심사는 빼고 9월 심사만", [d for d, t in three if "대출" in t] == ["2027-09-01"])
check("여름휴가 7월 1일부터", ("2027-07-01", "여름휴가 5일을 쓸 수 있어요") in three)
check("승진 심사 1월", ("2027-01-01", "승진 심사가 있어요") in three)
check("3년 차에게 수습과 월 연차는 없음", not any("수습" in t or "연차 1일" in t for _, t in three))
# 5년: 2022-02-01 입사, 이미 5년이 지난 사람
check("근속 5년에 장기근속 휴가 3일과 연차 17일",
      all(t in plan(date(2022, 2, 1), date(2026, 12, 31))[("2027-02-01", "근속 5년이 돼요")] for t in ("3일", "17일")))
check("받은 장기근속 휴가의 사용 기한",
      ("2027-05-31", "장기근속 휴가 사용 기한이에요") in plan(date(2021, 6, 1), date(2026, 12, 31)))
check("8월에 보면 진행 중인 여름휴가가 나옴",
      ("2026-07-01", "여름휴가 5일을 쓸 수 있어요") in plan(date(2024, 3, 10), date(2026, 8, 5)))
check("오늘 입사해도 오류가 없음", plan(date(2026, 12, 31), date(2026, 12, 31)))

calendar = to_calendar(planner.events(date(2024, 3, 10), date(2026, 12, 31)), datetime(2026, 12, 31, 12, tzinfo=KST))
check("캘린더 파일: 줄 길이와 짝", all(len(line.encode()) <= 75 for line in calendar.split("\r\n"))
      and calendar.count("BEGIN:VEVENT") == calendar.count("END:VEVENT") == len(three))
check("캘린더 파일: 종료일은 다음 날", "DTEND;VALUE=DATE:20271001" in calendar)

# 신청 초안. 기준 시각은 2027-01-04(월) 17:00
NOW = datetime(2027, 1, 4, 17, tzinfo=KST)
LATE = NOW.replace(hour=19)


def write(kind, now=NOW, **values):
    return forms.write(kind, values, now)


remote = dict(start=date(2027, 1, 5), memo="")
check("재택: 전날 17시는 가능", not write(a.REMOTE, **remote).problems)
check("재택: 전날 19시는 기한 지남", "18시가 지났어요" in write(a.REMOTE, LATE, **remote).problems[0])
check("재택: 수습 기간이면 알림", "수습" in write(a.REMOTE, **remote, hired=date(2026, 11, 2)).problems[0])
check("재택: 수습이 끝난 날은 가능", not write(a.REMOTE, start=date(2027, 2, 2), memo="", hired=date(2026, 11, 2)).problems)
trip = dict(start=date(2027, 1, 11), end=date(2027, 1, 12), place="부산", memo="")
check("출장: 대리 1박 2일 14만 원", "최대 14만 원" in write(a.TRIP, rank="대리", **trip).text)
check("출장: 사원 당일 1만 원", "1만 원, 교통비" in write(a.TRIP, rank="사원", **trip | {"end": trip["start"]}).text)
check("출장: 직급이 없으면 금액을 지어내지 않음", "만 원" not in write(a.TRIP, rank=None, **trip).text)
check("출장: 날짜 순서가 틀리면 초안을 쓰지 않음", not write(a.TRIP, rank="대리", **trip | {"end": date(2027, 1, 10)}).text)
check("여름휴가: 평일 5일 가능", not write(a.SUMMER, start=date(2027, 7, 5), end=date(2027, 7, 11)).problems)
check("여름휴가: 6일은 넘침", "5일까지" in write(a.SUMMER, start=date(2027, 7, 5), end=date(2027, 7, 12)).problems[0])
check("여름휴가: 10월은 안 됨", "9월 사이" in write(a.SUMMER, start=date(2027, 9, 30), end=date(2027, 10, 1)).problems[0])
check("시차출퇴근: 9시 30분 출근이면 18시 30분 퇴근", "09:30 ~ 18:30" in write(a.SHIFT, month=date(2027, 2, 1), time=time(9, 30)).text)
check("시차출퇴근: 출근 시각 5개", [f"{t:%H:%M}" for t in forms.shift_times()] == ["08:00", "08:30", "09:00", "09:30", "10:00"])
check("육아휴직: 30일 전 당일은 가능", not write(a.PARENTAL, start=date(2027, 2, 3), end=date(2028, 2, 2)).problems)
check("육아휴직: 29일 전은 기한 지남", "지났어요" in write(a.PARENTAL, start=date(2027, 2, 2), end=date(2028, 2, 1)).problems[0])
check("육아휴직: 2년은 가능, 하루 더는 안 됨", not write(a.PARENTAL, start=date(2027, 3, 1), end=date(2029, 2, 28)).problems
      and write(a.PARENTAL, start=date(2027, 3, 1), end=date(2029, 3, 1)).problems)
check("경조사 네 가지", forms.family_events() == {"본인 결혼": (5, 300_000), "자녀 결혼": (1, 100_000),
      "본인 또는 배우자의 부모 사망": (5, 300_000), "본인의 조부모 사망": (3, 100_000)})
check("연차: 금요일부터 월요일은 2일", "연차 2일" in write(a.LEAVE, unit="하루", start=date(2027, 1, 8), end=date(2027, 1, 11)).text)
check("반차: 4시간", "오전 반차(4시간)" in write(a.LEAVE, unit="오전 반차", start=date(2027, 1, 8)).text)
# 공휴일. 제23조(휴일)
off = Workdays(planner.calculator)
check("2027년 평일 휴일이 월력요항과 같음", [f"{d:%m%d}" for d, _ in off.holidays_between(date(2027, 1, 1), date(2027, 12, 31))] ==
      ["0101", "0208", "0209", "0301", "0503", "0505", "0513", "0719", "0816", "0914", "0915", "0916", "1004", "1011", "1015", "1227"])
check("창립기념일은 쉬는 날", off.off(date(2027, 10, 15)) == "회사 창립기념일")
check("12월 31일 다음으로 일하는 날은 1월 4일", off.after(date(2026, 12, 31), 1) == date(2027, 1, 4))
check("연차: 추석이 낀 주는 2일", "연차 2일" in write(a.LEAVE, unit="하루", start=date(2027, 9, 13), end=date(2027, 9, 17)).text)
check("연차: 뺀 공휴일 이름을 알려줌", "추석" in write(a.LEAVE, unit="하루", start=date(2027, 9, 13), end=date(2027, 9, 17)).notes[0])
check("여름휴가: 광복절 대체공휴일이 끼면 6일을 골라도 5일",
      not write(a.SUMMER, start=date(2027, 8, 13), end=date(2027, 8, 20)).problems)
check("재택: 공휴일이면 알림", "삼일절" in write(a.REMOTE, start=date(2027, 3, 1), memo="").problems[0])
check("출장: 정산 기한은 설 연휴를 빼고 셈",
      "2027년 2월 16일" in write(a.TRIP, rank="대리", start=date(2027, 2, 4), end=date(2027, 2, 5), place="", memo="").notes[0])

check("지난 날짜는 알림", "지난 날짜" in write(a.LEAVE, unit="하루", start=date(2027, 1, 1), end=date(2027, 1, 1)).problems[0])
check("상담 버튼과 이어진 조항이 모두 실제로 있음", set(a.BY_ARTICLE) <= {x.title for r in regulations for x in r.articles})

print(f"\n{len(results)}개 중 {sum(results)}개 통과")
sys.exit(0 if all(results) else 1)
