"""4단계 예측 모델: 학습, 시험용 성능 확인, 저장.

실행 방법 (프로젝트 폴더에서):
    python src/train_model.py

학습은 학습용(2012~2014년)으로만 하고, 성능은 시험용(2015년)으로만 잰다.
"""

import os
import sqlite3

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from columns import DB_PATH, FEATURE_COLS, FEATURE_LABELS, MODEL_PATH, PRED_TABLE, TARGET_COL
from explain import predict_proba
from features import Preparer, source_feature


def load_data():
    """DB에서 학습용과 시험용을 읽는다."""
    with sqlite3.connect(DB_PATH) as conn:
        train = pd.read_sql("SELECT * FROM train_loans", conn)
        test = pd.read_sql("SELECT * FROM test_loans", conn)
    return train, test


def train_model(train):
    """학습용으로 준비 기준을 정하고 로지스틱 회귀를 학습한다."""
    preparer = Preparer().fit(train)
    X_train = preparer.transform(train)

    # 기본 설정 그대로 쓴다. 연체 건수가 적다고 가중치를 주는 보정은 하지 않는다.
    # 보정하면 확률이 실제보다 부풀려져서 이익 계산이 틀어지기 때문이다.
    model = LogisticRegression(max_iter=1000)
    model.fit(X_train, train[TARGET_COL])

    return {
        "preparer": preparer,
        "model": model,
        "average": X_train.mean(),   # 평균 고객의 값. 고객별 이유 계산의 기준이 된다
    }


def decile_table(y, proba):
    """예측 확률 순으로 10등분해서 구간별 예측 연체율과 실제 연체율을 비교한다."""
    df = pd.DataFrame({"실제": y.values, "예측": proba})
    df["구간"] = pd.qcut(df["예측"].rank(method="first"), 10, labels=range(1, 11))
    table = df.groupby("구간", observed=True).agg(
        건수=("실제", "size"),
        예측연체율=("예측", "mean"),
        실제연체율=("실제", "mean"),
    )
    table[["예측연체율", "실제연체율"]] = (table[["예측연체율", "실제연체율"]] * 100).round(2)
    return table.reset_index()


def weight_table(bundle):
    """모델 열마다의 가중치를 큰 순서대로 보여주는 표."""
    cols = bundle["average"].index
    table = pd.DataFrame({"모델 열": cols, "가중치": bundle["model"].coef_[0].round(3)})
    table["원래 열"] = [FEATURE_LABELS[source_feature(c)] for c in cols]
    order = table["가중치"].abs().sort_values(ascending=False).index
    return table.loc[order, ["원래 열", "모델 열", "가중치"]].reset_index(drop=True)


def main():
    train, test = load_data()
    print(f"학습용 {len(train):,}건, 시험용 {len(test):,}건")

    bundle = train_model(train)
    p_train = predict_proba(bundle, train)
    p_test = predict_proba(bundle, test)
    y_train, y_test = train[TARGET_COL], test[TARGET_COL]

    # ── 성능 (시험용) ──
    print("\n■ AUC (0.5는 동전 던지기, 1.0은 완벽)")
    print(f"  우리 모델, 시험용: {roc_auc_score(y_test, p_test):.4f}")
    print(f"  우리 모델, 학습용: {roc_auc_score(y_train, p_train):.4f}  (참고)")
    # 비교 1: 신용 점수 하나만 본 경우 (점수가 낮을수록 위험하다고 봄)
    print(f"  신용 점수만, 시험용: {roc_auc_score(y_test, -test['fico_score']):.4f}")
    # 비교 2: Lending Club 등급만 본 경우 (A=1 ... G=7). 비교에만 쓰고 모델에는 넣지 않는다.
    grade_num = test["grade"].map({g: i for i, g in enumerate("ABCDEFG", start=1)})
    print(f"  Lending Club 등급만, 시험용: {roc_auc_score(y_test, grade_num):.4f}  (참고)")

    print("\n■ 평균 연체율 (%)")
    print(f"  학습용: 예측 {p_train.mean()*100:.2f} / 실제 {y_train.mean()*100:.2f}")
    print(f"  시험용: 예측 {p_test.mean()*100:.2f} / 실제 {y_test.mean()*100:.2f}")

    print("\n■ 시험용을 예측 확률 순으로 10등분 (1이 가장 안전, 10이 가장 위험)")
    print(decile_table(y_test, p_test).to_string(index=False))

    print("\n■ 가중치 (양수면 연체 확률을 올리고, 음수면 내린다)")
    print(weight_table(bundle).to_string(index=False))

    # 화면에서 보여줄 성능 숫자를 모델 묶음에 함께 넣어 둔다.
    # 화면에 숫자를 글자로 직접 적어 두면, 모델을 다시 학습했을 때 서로 어긋날 수 있기 때문이다.
    bundle["metrics"] = {
        "시험용 AUC": float(roc_auc_score(y_test, p_test)),
        "시험용 예측 연체율": float(p_test.mean() * 100),
        "시험용 실제 연체율": float(y_test.mean() * 100),
    }

    # ── 저장 ──
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    joblib.dump(bundle, MODEL_PATH)
    preds = pd.DataFrame({"id": test["id"], "default_prob": p_test})
    with sqlite3.connect(DB_PATH) as conn:
        preds.to_sql(PRED_TABLE, conn, if_exists="replace", index=False)
    print(f"\n저장: {MODEL_PATH}, DB의 {PRED_TABLE} 표 ({len(preds):,}건)")
    print(f"모델이 쓴 원래 열 {len(FEATURE_COLS)}개, 모델 열 {len(bundle['average'])}개")


if __name__ == "__main__":
    main()
