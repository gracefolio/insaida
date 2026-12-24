"""출장비, 연차, 복지포인트 계산. AI가 아니라 이 코드가 계산한다.

금액과 일수는 여기에 적지 않고 규정 조항에서 읽는다. 규정이 바뀌면 계산도 따라 바뀐다.
계산에 필요한 값이 없으면 되물을 질문을 돌려준다.
"""

import re
from dataclasses import dataclass, field

MONEY = r"((?:\d+만)?(?:\s?\d+천)? 원)"


class RuleFormatError(ValueError):
    """규정 문장이 바뀌어 계산에 쓸 숫자를 읽지 못했다."""


@dataclass
class Result:
    answer: str = ""
    steps: list = field(default_factory=list)     # 계산식
    articles: list = field(default_factory=list)  # 근거 조항
    ask: str = ""                                 # 값이 부족할 때 되물을 질문


def find(pattern, text):
    if not (match := re.search(pattern, text)):
        raise RuleFormatError(pattern)
    return match[1]


def to_won(text):
    """'2만 5천 원' -> 25000"""
    man, cheon = re.search(r"(\d+)만", text), re.search(r"(\d+)천", text)
    return (int(man[1]) * 10_000 if man else 0) + (int(cheon[1]) * 1_000 if cheon else 0)


def won(amount):
    """315000 -> '31만 5천 원', 416666 -> '416,666원'"""
    if amount % 1_000:
        return f"{amount:,}원"
    man, cheon = divmod(amount // 1_000, 10)
    parts = ([f"{man:,}만"] if man else []) + ([f"{cheon}천"] if cheon else [])
    return " ".join(parts or ["0"]) + " 원"


def by_rank(sentence):
    """'사원·대리 10만 원, 부장 15만 원' -> {'사원': 100000, '대리': 100000, '부장': 150000}"""
    pairs = re.findall(rf"([가-힣·]+) {MONEY}", sentence)
    table = {rank: to_won(money) for ranks, money in pairs for rank in ranks.split("·")}
    if not table:
        raise RuleFormatError(sentence)
    return table


class Calculator:
    def __init__(self, regulations):
        self.articles = {a.title: a for r in regulations for a in r.articles}

    def article(self, title):
        if title not in self.articles:
            raise RuleFormatError(title)
        return self.articles[title]

    def run(self, values):
        """values: AI가 질문에서 읽은 값. 질문에 없던 값은 None이다."""
        return {"travel": self.travel, "annual_leave": self.annual_leave,
                "welfare_points": self.welfare_points}[values["type"]](values)

    def travel(self, v):
        rule, transport = self.article("국내 출장비"), self.article("출장 교통비와 정산")
        hotel = by_rank(find(r"1박당 숙박비 한도는 (.+?)이다", rule.text))
        daily = by_rank(find(r"1일당 일비는 (.+?)이다", rule.text))
        same_day_rate = int(find(r"당일 출장은 일비의 (\d+)%", rule.text))

        rank, nights, days = v.get("rank"), v.get("nights"), v.get("days")
        if nights is None and days == 1:
            nights = 0
        if days is None and nights is not None:
            days = nights + 1
        wrong_period = nights is None or nights < 0 or days < max(nights, 1) or (nights == 0 and days > 1)

        missing = []
        if rank not in hotel or rank not in daily:
            missing.append(f"직급({', '.join(hotel)})")
        if wrong_period:
            missing.append("출장 기간(예: 당일, 1박 2일)")
        if missing:
            return Result(ask=f"출장비를 계산하려면 {'과 '.join(missing)}이 필요해요. 알려주시겠어요?")

        basis = [rule, transport]
        if nights == 0:
            total = daily[rank] * same_day_rate // 100
            return Result(f"{rank}의 당일 출장 일비는 **{won(total)}**이에요. 교통비는 실비로 따로 지급돼요.",
                          [f"일비 {won(daily[rank])} × {same_day_rate}% = {won(total)}"], basis)
        hotel_sum, daily_sum = hotel[rank] * nights, daily[rank] * days
        total = hotel_sum + daily_sum
        return Result(
            f"{rank}의 {nights}박 {days}일 출장비는 **최대 {won(total)}**이에요. 교통비는 실비로 따로 지급돼요.",
            [f"숙박비 한도 {won(hotel[rank])} × {nights}박 = {won(hotel_sum)}",
             f"일비 {won(daily[rank])} × {days}일 = {won(daily_sum)}",
             f"합계 {won(hotel_sum)} + {won(daily_sum)} = {won(total)}"], basis)

    def annual_leave(self, v):
        rule = self.article("연차")
        base = int(find(r"근속 1년 이상은 (\d+)일", rule.text))
        limit = int(find(r"최대 (\d+)일", rule.text))
        find(rf"({base} \+ \(근속연수 - 1\) ÷ 2의 몫)", rule.text)  # 계산식이 그대로인지 확인

        years, months = v.get("service_years"), v.get("service_months")
        if years is None and months is not None:
            years, months = divmod(months, 12)
        if years is None or not 0 <= years <= 60 or (years == 0 and not months):
            return Result(ask="연차를 계산하려면 근속 기간이 필요해요. "
                              "입사한 지 몇 년 되셨나요? 1년이 안 됐다면 몇 개월인지 알려주세요.")
        if years == 0:
            per_month = int(find(r"1개월 개근 시 (\d+)일", rule.text))
            return Result(f"근속 {months}개월이면 연차는 **최대 {months * per_month}일**이에요. "
                          "매달 개근했을 때를 기준으로 해요.",
                          [f"개근한 달 {months}개월 × {per_month}일 = {months * per_month}일"], [rule])
        days = base + (years - 1) // 2
        steps = [f"{base} + ({years} - 1) ÷ 2의 몫 = {days}일"]
        if days > limit:
            steps.append(f"최대 {limit}일까지만 인정")
        return Result(f"근속 {years}년이면 연차는 **{min(days, limit)}일**이에요. "
                      "전년도 출근율이 80% 이상일 때를 기준으로 해요.", steps, [rule])

    def welfare_points(self, v):
        rule = self.article("복지포인트")
        yearly = to_won(find(rf"매년 {MONEY}을 지급", rule.text))
        find(r"(입사 월을 포함해 남은 개월 수만큼 월할)", rule.text)

        month = v.get("hire_month")
        if month is None or not 1 <= month <= 12:
            return Result(ask="복지포인트를 계산하려면 입사한 달이 필요해요. 올해 몇 월에 입사하셨나요?")
        left = 13 - month
        amount, rest = divmod(yearly * left, 12)
        note = " 1원 미만은 버린 금액이며, 끝자리 처리 기준은 규정에 없어요." if rest else ""
        return Result(f"올해 {month}월에 입사했다면 복지포인트는 **{won(amount)}**이에요.{note}",
                      [f"{won(yearly)} × {left}개월 ÷ 12개월 = {won(amount)}"], [rule])
