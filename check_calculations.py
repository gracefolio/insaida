"""계산 코드가 맞는지 확인한다. AI를 부르지 않으므로 무료이고 바로 끝난다.

실행: .venv\\Scripts\\python check_calculations.py
"""

import sys

from calculator import Calculator, to_won, won
from regulations import load_regulations

sys.stdout.reconfigure(encoding="utf-8")
calculator = Calculator(load_regulations())

# (설명, 질문에서 읽은 값, 답에 꼭 들어가야 하는 말). '?'는 되물어야 한다는 뜻
CASES = [
    ("대리 1박 2일", dict(type="travel", rank="대리", nights=1, days=2), "최대 14만 원"),
    ("과장 2박 3일", dict(type="travel", rank="과장", nights=2, days=3), "최대 31만 5천 원"),
    ("부장 3박 4일", dict(type="travel", rank="부장", nights=3, days=4), "최대 57만 원"),
    ("사원 당일", dict(type="travel", rank="사원", nights=0, days=1), "1만 원"),
    ("차장 당일", dict(type="travel", rank="차장", days=1), "1만 2,500원|12,500원"),
    ("차장 2박(일수 생략)", dict(type="travel", rank="차장", nights=2), "2박 3일"),
    ("직급 없음", dict(type="travel", nights=1, days=2), "?직급"),
    ("기간 없음", dict(type="travel", rank="대리"), "?기간"),
    ("숙박 없이 3일", dict(type="travel", rank="대리", days=3), "?기간"),
    ("근속 1년", dict(type="annual_leave", service_years=1), "15일"),
    ("근속 2년", dict(type="annual_leave", service_years=2), "15일"),
    ("근속 3년", dict(type="annual_leave", service_years=3), "16일"),
    ("근속 5년", dict(type="annual_leave", service_years=5), "17일"),
    ("근속 21년", dict(type="annual_leave", service_years=21), "25일"),
    ("근속 30년(최대)", dict(type="annual_leave", service_years=30), "25일"),
    ("근속 8개월", dict(type="annual_leave", service_months=8), "8일"),
    ("근속 18개월", dict(type="annual_leave", service_months=18), "15일"),
    ("근속 기간 없음", dict(type="annual_leave"), "?근속"),
    ("1월 입사", dict(type="welfare_points", hire_month=1), "100만 원"),
    ("7월 입사", dict(type="welfare_points", hire_month=7), "50만 원"),
    ("8월 입사(나누어떨어지지 않음)", dict(type="welfare_points", hire_month=8), "416,666원"),
    ("12월 입사", dict(type="welfare_points", hire_month=12), "83,333원"),
    ("입사 월 없음", dict(type="welfare_points"), "?입사한 달"),
]

failed = 0
for name, values, expected in CASES:
    result = calculator.run(values)
    if expected.startswith("?"):
        ok = expected[1:] in result.ask and not result.answer
    else:
        ok = not result.ask and any(f"**{e}**" in result.answer or e in result.answer for e in expected.split("|"))
    failed += not ok
    print("통과" if ok else "실패", "-", name, "→", result.ask or result.answer.replace("**", ""))

for text, amount in [("2만 5천 원", 25_000), ("10만 원", 100_000), ("5천 원", 5_000)]:
    ok = to_won(text) == amount and won(amount) == text
    failed += not ok
    print("통과" if ok else "실패", "-", text)

print(f"\n{len(CASES) + 3}개 중 {len(CASES) + 3 - failed}개 통과")
sys.exit(1 if failed else 0)
