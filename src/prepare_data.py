"""2단계 데이터 정리.

원본 CSV에서 필요한 대출만 골라 10만 건을 뽑고, 값을 다듬어 SQLite에 저장한다.

실행 방법 (프로젝트 폴더에서):
    python src/prepare_data.py

원본 파일은 읽기만 하고 절대 고치지 않는다.
"""

import os
import sqlite3

import pandas as pd

from columns import ALL_COLS, DB_PATH, FEATURE_COLS, RAW_CSV, TABLE_NAME, TARGET_COL

# ── 정한 기준 (2단계 계획에서 확인받은 값) ──
YEARS = [2012, 2013, 2014, 2015]        # 결과가 99.9% 이상 확정된 실행 연도
TERM = "36 months"                      # 36개월 대출만 사용
FINISHED = ["Fully Paid", "Charged Off"]  # 상환 완료, 연체 확정
SAMPLE_SIZE = 100_000                   # 뽑을 건수
SEED = 42                               # 무작위 기준값. 고정하면 매번 같은 대출이 뽑힌다

# 원본 151개 열 중 실제로 읽을 열
RAW_COLS = [
    "id", "issue_d", "loan_status", "term", "grade",
    "loan_amnt", "annual_inc", "dti", "fico_range_low", "fico_range_high",
    "emp_length", "home_ownership", "verification_status", "purpose",
    "earliest_cr_line", "delinq_2yrs", "inq_last_6mths", "open_acc", "pub_rec",
    "revol_bal", "revol_util", "total_acc", "mort_acc", "pub_rec_bankruptcies",
    "int_rate", "installment", "funded_amnt", "total_pymnt", "recoveries",
    "collection_recovery_fee",
]


def load_and_filter():
    """원본을 20만 줄씩 나눠 읽으면서 조건에 맞는 대출만 남긴다.

    1.6GB 파일을 한꺼번에 읽으면 메모리를 많이 쓰므로 나눠 읽는다.
    """
    kept = []
    chunks = pd.read_csv(
        RAW_CSV,
        usecols=RAW_COLS,
        dtype={"id": str},
        chunksize=200_000,
        low_memory=False,
    )
    for chunk in chunks:
        # 실행일이 빈 줄(파일 끝의 요약 줄)은 버린다
        chunk = chunk[chunk["issue_d"].notna()]
        year = chunk["issue_d"].str[-4:].astype(int)   # "Dec-2015" → 2015
        ok = (
            year.isin(YEARS)
            & (chunk["term"].str.strip() == TERM)
            & chunk["loan_status"].isin(FINISHED)
        )
        kept.append(chunk[ok])
    return pd.concat(kept, ignore_index=True)


def clean(df):
    """글자로 된 값을 숫자로 바꾸고, 필요한 열을 새로 만든다."""
    out = df.copy()

    # 날짜 글자("Dec-2015")를 날짜 값으로 바꾼다
    issue = pd.to_datetime(out["issue_d"], format="%b-%Y")
    first_credit = pd.to_datetime(out["earliest_cr_line"], format="%b-%Y")

    out["issue_month"] = issue.dt.strftime("%Y-%m")
    out["issue_year"] = issue.dt.year

    # 정답: 연체 확정이면 1, 상환 완료면 0
    out[TARGET_COL] = (out["loan_status"] == "Charged Off").astype(int)

    # 신용 점수: 원본은 범위(최저~최고)로 되어 있어서 가운데 값을 쓴다
    out["fico_score"] = (out["fico_range_low"] + out["fico_range_high"]) / 2

    # 근속 연수: "< 1 year" → 0, "3 years" → 3, "10+ years" → 10, 빈칸은 그대로 빈칸
    emp = out["emp_length"].str.replace("< 1 year", "0 years")
    out["emp_length_years"] = emp.str.extract(r"(\d+)")[0].astype(float)

    # 신용 거래 기간: 첫 신용 거래일부터 대출 실행일까지 몇 년인지
    out["credit_history_years"] = ((issue - first_credit).dt.days / 365.25).round(1)

    return out[ALL_COLS]


def main():
    print("1) 원본을 읽으며 걸러내는 중... (1분쯤 걸려요)")
    filtered = load_and_filter()
    print(f"   조건에 맞는 대출: {len(filtered):,}건")

    print(f"2) {SAMPLE_SIZE:,}건을 무작위로 뽑는 중...")
    sample = filtered.sample(n=SAMPLE_SIZE, random_state=SEED)
    sample = sample.sort_values("id").reset_index(drop=True)

    print("3) 값을 다듬는 중...")
    loans = clean(sample)

    print(f"4) {DB_PATH}에 저장하는 중...")
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        # 이미 표가 있으면 지우고 새로 만든다 (다시 실행해도 같은 결과)
        loans.to_sql(TABLE_NAME, conn, if_exists="replace", index=False)

    # ── 결과 요약 ──
    all_rate = (filtered["loan_status"] == "Charged Off").mean() * 100
    sample_rate = loans[TARGET_COL].mean() * 100
    print()
    print("끝났어요.")
    print(f"   저장한 대출: {len(loans):,}건, 열 {len(loans.columns)}개")
    print(f"   연체율: 걸러낸 전체 {all_rate:.2f}% / 뽑은 10만 건 {sample_rate:.2f}%")
    print("   연도별 건수:")
    for year, n in loans["issue_year"].value_counts().sort_index().items():
        print(f"     {year}년 {n:,}건")
    blanks = loans[FEATURE_COLS].isna().mean() * 100
    blanks = blanks[blanks > 0].sort_values(ascending=False)
    print("   빈칸이 있는 예측용 열:")
    for col, pct in blanks.items():
        print(f"     {col} {pct:.2f}%")


if __name__ == "__main__":
    main()
