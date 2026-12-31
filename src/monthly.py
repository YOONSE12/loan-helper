"""월별 흐름(시계열): 대출이 실행된 달마다의 건수와 연체율.

실행 방법 (프로젝트 폴더에서):
    python src/monthly.py

계산은 sql/03_monthly.sql이 한다. 이 파일은 그 결과에 "학습용/시험용" 구분을 붙이기만 한다.
앞으로를 예측하지 않는다. 이미 있는 기록을 달마다 세어서 보여줄 뿐이다.
"""

import pandas as pd

from run_sql import run_file

SQL_PATH = "sql/03_monthly.sql"
TEST_START = "2015-01"     # 이 달부터 시험용이다 (CLAUDE.md의 데이터 기준과 같다)


def load_monthly():
    """월별 표를 돌려준다. 열: 실행월, 건수, 연체건수, 연체율, 구분, 날짜."""
    _, table = run_file(SQL_PATH)[0]
    table["구분"] = table["실행월"].map(lambda month: "시험용" if month >= TEST_START else "학습용")
    table["날짜"] = pd.to_datetime(table["실행월"] + "-01")   # 그래프의 가로축에 쓴다
    return table


def split_summary(table):
    """학습용과 시험용 기간의 시작, 끝, 건수, 평균 연체율을 표로 돌려준다."""
    rows = []
    for name, part in table.groupby("구분", sort=False):
        rows.append({
            "구분": name,
            "시작": part["날짜"].min(),
            "끝": part["날짜"].max(),
            "건수": int(part["건수"].sum()),
            # 달마다의 연체율을 그냥 평균하지 않고, 건수를 모두 더해서 다시 나눈다
            "연체율": round(part["연체건수"].sum() / part["건수"].sum() * 100, 2),
        })
    return pd.DataFrame(rows)


def main():
    table = load_monthly()
    print(table[["실행월", "구분", "건수", "연체건수", "연체율"]].to_string(index=False))
    print()
    print(split_summary(table)[["구분", "건수", "연체율"]].to_string(index=False))


if __name__ == "__main__":
    main()
