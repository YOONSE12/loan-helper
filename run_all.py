"""원본 데이터에서 시작해 모든 결과를 처음부터 다시 만든다.

실행 방법 (프로젝트 폴더에서):
    python run_all.py

하는 일 (새 계산은 없고, 각 단계의 코드를 순서대로 부르기만 한다):
    1. 데이터 정리       → db/loans.db
    2. 학습용·시험용 나누기 → DB 안의 train_loans, test_loans
    3. 모델 학습         → models/model.joblib, DB 안의 test_predictions
    4. 이익 계산 결과 보기

data 폴더에 원본 파일(accepted_2007_to_2018Q4.csv)이 있어야 한다. 2분쯤 걸린다.
끝난 뒤 `python check.py`로 결과가 맞는지 확인할 수 있다.
"""

import sys

sys.path.insert(0, "src")   # src 폴더의 파일을 불러올 수 있게 한다

import prepare_data
import profit
import run_sql
import train_model


def step(title):
    print(f"\n{'=' * 60}\n{title}\n{'=' * 60}")


def main():
    step("1/4 데이터 정리")
    prepare_data.main()

    step("2/4 학습용과 시험용 나누기")
    for title, table in run_sql.run_file("sql/01_split.sql"):
        print(f"■ {title}")
        if table is not None:
            print(table.to_string(index=False))

    step("3/4 모델 학습")
    train_model.main()

    step("4/4 이익 계산")
    profit.main()

    print("\n모두 끝났어요. 결과가 맞는지 보려면: python check.py")


if __name__ == "__main__":
    main()
