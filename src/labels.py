"""화면에 보여줄 한국어 표현을 모아 둔 파일.

데이터의 영어 값(예: "small_business")을 쉬운 한국어로 바꾸고,
숫자에 단위를 붙인다.
"""

import pandas as pd

PURPOSE_LABELS = {
    "debt_consolidation": "빚 통합",
    "credit_card": "카드빚 상환",
    "home_improvement": "집 수리",
    "other": "기타",
    "major_purchase": "큰 물건 구매",
    "medical": "의료비",
    "small_business": "소규모 사업",
    "car": "자동차",
    "moving": "이사",
    "vacation": "휴가",
    "house": "주택 구입",
    "wedding": "결혼",
    "renewable_energy": "재생 에너지",
}

HOME_LABELS = {
    "MORTGAGE": "담보대출 있는 자가",
    "RENT": "전월세",
    "OWN": "자가",
    "OTHER": "기타",
    "ANY": "기타",
    "NONE": "기타",
}

VERIFY_LABELS = {
    "Not Verified": "확인 안 함",
    "Source Verified": "소득 출처만 확인",
    "Verified": "소득 확인",
}

# 열마다 값을 어떻게 보여줄지 정한다
_MONEY = {"loan_amnt", "annual_inc", "revol_bal"}
_PERCENT = {"dti", "revol_util"}
_YEARS = {"emp_length_years", "credit_history_years"}
_COUNT_UNIT = {
    "delinq_2yrs": "회", "inq_last_6mths": "회", "pub_rec": "건",
    "pub_rec_bankruptcies": "회", "open_acc": "개", "total_acc": "개", "mort_acc": "개",
}


def format_value(col, value):
    """열 이름과 값을 받아 화면에 보여줄 글자로 바꾼다. 예: ("fico_score", 662) → "662점" """
    if pd.isna(value):
        return "빈칸"
    if col == "purpose":
        return PURPOSE_LABELS.get(value, value)
    if col == "home_ownership":
        return HOME_LABELS.get(value, value)
    if col == "verification_status":
        return VERIFY_LABELS.get(value, value)
    if col in _MONEY:
        return f"{value:,.0f}달러"
    if col in _PERCENT:
        return f"{value:.1f}%"
    if col == "fico_score":
        return f"{value:.0f}점"
    if col == "emp_length_years":
        return "10년 이상" if value >= 10 else ("1년 미만" if value < 1 else f"{value:.0f}년")
    if col in _YEARS:
        return f"{value:.1f}년"
    if col in _COUNT_UNIT:
        return f"{value:.0f}{_COUNT_UNIT[col]}"
    return str(value)


def format_money(amount):
    """금액을 읽기 쉽게 바꾼다. 1만 달러 이상이면 '만 달러' 단위로 보여준다."""
    if abs(amount) >= 10_000:
        return f"{amount / 10_000:,.0f}만 달러"
    return f"{amount:,.0f}달러"
