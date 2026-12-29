"""열(컬럼) 목록을 한곳에 모아 둔 파일.

왜 따로 두는가:
  "대출 후에야 알 수 있는 정보는 예측에 쓰지 않는다"는 규칙을 지키려면
  어떤 열이 예측용이고 어떤 열이 아닌지 한곳에서 관리해야 한다.
  4단계 모델은 반드시 FEATURE_COLS에 있는 열만 사용한다.
"""

# 원본 파일과 정리된 DB의 위치
RAW_CSV = "data/accepted_2007_to_2018Q4.csv"
DB_PATH = "db/loans.db"
TABLE_NAME = "loans"

# ── 1. 예측에 쓰는 열: 대출을 신청하는 시점에 이미 알고 있는 정보 ──
FEATURE_COLS = [
    "loan_amnt",             # 신청한 대출 금액 (달러)
    "annual_inc",            # 연소득 (달러)
    "dti",                   # 소득 대비 부채 비율 (%)
    "fico_score",            # 신용 점수 (원본의 최저·최고 값의 평균)
    "emp_length_years",      # 근속 연수 (0~10, 10은 10년 이상)
    "home_ownership",        # 주택 소유 형태 (자가, 전월세, 담보대출 등)
    "verification_status",   # 소득 확인 여부
    "purpose",               # 대출 목적
    "credit_history_years",  # 신용 거래 기간 (년)
    "delinq_2yrs",           # 최근 2년간 연체 횟수
    "inq_last_6mths",        # 최근 6개월간 신용 조회 횟수
    "open_acc",              # 현재 열려 있는 신용 계좌 수
    "pub_rec",               # 공공 기록상 불량 기록 수
    "revol_bal",             # 카드 등 회전 신용 잔액 (달러)
    "revol_util",            # 회전 신용 한도 사용률 (%)
    "total_acc",             # 지금까지 가진 신용 계좌 총수
    "mort_acc",              # 주택담보대출 계좌 수
    "pub_rec_bankruptcies",  # 공공 기록상 파산 횟수
]

# ── 2. 정답 열: 모델이 맞혀야 하는 값 ──
TARGET_COL = "is_default"    # 연체 확정이면 1, 상환 완료면 0

# ── 3. 이익 계산에만 쓰는 열: 예측에는 절대 쓰지 않는다 ──
PROFIT_COLS = [
    "int_rate",                 # 이자율 (%). Lending Club이 심사 후 정한 값
    "installment",              # 월 납입액 (달러). 이자율로 계산되는 값
    "funded_amnt",              # 실제로 빌려준 금액 (달러)
    "total_pymnt",              # 고객이 실제로 갚은 총액 (대출 후 정보)
    "recoveries",               # 연체 확정 후 회수한 금액 (대출 후 정보)
    "collection_recovery_fee",  # 회수에 든 수수료 (대출 후 정보)
]

# ── 4. 참고용 열: 대출을 구분하거나 SQL 분석에서 묶어 볼 때만 쓴다 ──
INFO_COLS = [
    "id",           # 대출 번호
    "issue_month",  # 대출 실행 연월 (예: 2015-12)
    "issue_year",   # 대출 실행 연도
    "loan_status",  # 원본의 대출 상태 글자 그대로
    "grade",        # Lending Club이 매긴 등급 (A~G). 예측에는 쓰지 않는다
]

# DB에 저장하는 열 순서
ALL_COLS = INFO_COLS + [TARGET_COL] + FEATURE_COLS + PROFIT_COLS

# ── 5. 모델 관련 설정 (4단계) ──
MODEL_PATH = "models/model.joblib"
PRED_TABLE = "test_predictions"   # 시험용 고객의 연체 확률을 저장하는 표

# 예측용 열 중 글자로 된 열. 나머지는 모두 숫자 열이다.
CATEGORY_COLS = ["home_ownership", "verification_status", "purpose"]
NUMBER_COLS = [c for c in FEATURE_COLS if c not in CATEGORY_COLS]

# 화면과 설명에 쓰는 한국어 이름
FEATURE_LABELS = {
    "loan_amnt": "대출 금액",
    "annual_inc": "연소득",
    "dti": "소득 대비 부채 비율",
    "fico_score": "신용 점수",
    "emp_length_years": "근속 연수",
    "home_ownership": "주택 소유 형태",
    "verification_status": "소득 확인 여부",
    "purpose": "대출 목적",
    "credit_history_years": "신용 거래 기간",
    "delinq_2yrs": "최근 2년 연체 횟수",
    "inq_last_6mths": "최근 6개월 신용 조회 횟수",
    "open_acc": "열려 있는 신용 계좌 수",
    "pub_rec": "공공 기록상 불량 기록 수",
    "revol_bal": "회전 신용 잔액",
    "revol_util": "회전 신용 한도 사용률",
    "total_acc": "신용 계좌 총수",
    "mort_acc": "주택담보대출 계좌 수",
    "pub_rec_bankruptcies": "파산 횟수",
}

# ── 6. 이익 계산의 가정 (5단계) ──
# 자금 조달과 운영에 드는 비용: 빌려준 금액의 몇 %인지 (3년 합계).
# 근거가 있는 숫자가 아니라 임시로 잡은 값이다. 화면에서 0~10% 사이로 바꿀 수 있다.
COST_RATE_DEFAULT = 0.04
# 승인 기준으로 살펴볼 값: 연체 확률 1%, 2%, ..., 50%
CUTOFFS = [i / 100 for i in range(1, 51)]
