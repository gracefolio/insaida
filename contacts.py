"""주제별 담당자. 이름과 연락처는 모두 실습용 가상 정보이다."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Contact:
    duty: str
    name: str
    extension: str
    email: str


CONTACTS = {
    "leave": Contact("근태, 연차, 여름휴가", "이하늘 매니저", "1001", "leave@example.com"),
    "promotion": Contact("승진, 평가", "박도윤 매니저", "1002", "promotion@example.com"),
    "pay": Contact("급여, 출장비", "최서진 매니저", "1003", "pay@example.com"),
    "benefit": Contact("복지포인트, 경조사, 학자금, 사내 대출", "정유나 매니저", "1004", "benefit@example.com"),
    "family": Contact("출산, 육아, 가족돌봄", "김가온 매니저", "1005", "family@example.com"),
    "general": Contact("증명서, 그 밖의 문의", "한지호 매니저", "1006", "hr@example.com"),
    "grievance": Contact("괴롭힘, 성희롱 등 고충 상담", "윤서아 매니저", "1007", "care@example.com"),
}


def draft(contact, question=""):
    """담당자에게 보낼 문의 초안. 고충 상담은 질문 내용을 넣지 않는다."""
    if contact is CONTACTS["grievance"]:
        return f"안녕하세요, {contact.name}님.\n고충 상담을 요청드립니다. 가능한 상담 시간을 알려주시면 감사하겠습니다."
    return (f"안녕하세요, {contact.name}님.\n인사 규정만으로 확인하기 어려워 문의드립니다.\n\n"
            f"문의 내용: {question}\n\n확인 부탁드립니다. 감사합니다.")
