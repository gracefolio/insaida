"""홈 화면의 HR 소식. 사람이 공식 자료를 확인한 뒤 여기에 직접 추가한다."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class News:
    effective: date
    title: str
    summary: str
    note: str      # 오해하기 쉬운 점
    url: str       # 고용노동부 또는 국가법령정보센터
    checked: date  # 사람이 내용을 확인한 날짜

    def badge(self, today):
        """시행 전이면 '시행 예정', 시행한 지 30일 이내면 '새 소식'"""
        days = (today - self.effective).days
        if days < 0:
            return "시행 예정"
        return "새 소식" if days <= 30 else ""


CHECKED = date(2026, 12, 23)

NEWS = [
    News(date(2026, 12, 10), "4시간 근무, 휴게 없이 퇴근",
         "하루 4시간만 일하는 날에는 휴게시간 30분을 쓰지 않고 퇴근할 수 있어요.",
         "본인이 명시적으로 요청해야 하고, 실제 근무가 4시간을 넘으면 적용되지 않아요.",
         "https://www.moel.go.kr/news/enews/report/enewsView.do?news_seq=20378", CHECKED),
    News(date(2026, 11, 27), "난임치료휴가 유급 4일",
         "난임치료휴가의 유급 기간이 2일에서 4일로 늘었어요.",
         "전체 일수는 연 6일로 그대로예요.",
         "https://www.moel.go.kr/news/enews/report/enewsView.do?news_seq=19813", CHECKED),
    News(date(2027, 1, 1), "2027년 최저임금 10,700원",
         "시간급 최저임금이 10,700원으로 바뀌어요.",
         "금액은 고시에 첨부된 파일에서 확인할 수 있어요.",
         "https://www.moel.go.kr/info/lawinfo/instruction/view.do?bbs_seq=20260800150", CHECKED),
    News(date(2027, 6, 10), "연차를 나눠 쓸 권리",
         "정해진 범위에서 연차를 나누어 청구하면 회사가 부여해야 해요.",
         "반일 단위, 연 5일이라는 세부 기준은 입법예고안이라 바뀔 수 있어요.",
         "https://www.law.go.kr/LSW/lsRvsDocInfoR.do?lsiSeq=286771", CHECKED),
]
