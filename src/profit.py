"""5단계 이익 계산.

"연체 확률이 기준값 이하인 고객만 승인한다"고 할 때
승인율, 연체율, 이익이 얼마인지 계산한다.

실행 방법 (프로젝트 폴더에서):
    python src/profit.py

가정:
  1. 비용 = 빌려준 금액 × 비용률 (자금 조달과 운영 비용, 3년 합계)
  2. 거절한 고객의 손익은 0이다.
  3. 돈의 시간 가치는 반영하지 않는다 (3년간의 돈을 단순히 더한다).
  4. 이자율은 Lending Club이 실제로 매긴 값 그대로다.

손익은 예측이 아니라 고객이 실제로 갚은 기록으로 계산한다.
"""

import sqlite3

import pandas as pd

from columns import COST_RATE_DEFAULT, CUTOFFS, DB_PATH, TARGET_COL
from explain import load_model, predict_proba


def load_scored(view, bundle=None):
    """DB에서 대출을 읽고 모델이 계산한 연체 확률(default_prob)을 붙인다.

    view는 "train_loans"(학습용) 또는 "test_loans"(시험용)이다.
    """
    bundle = bundle or load_model()
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql(f"SELECT * FROM {view}", conn)
    df["default_prob"] = predict_proba(bundle, df)
    return df


def loan_profit(df, cost_rate=COST_RATE_DEFAULT):
    """대출 1건마다의 손익(달러)을 계산한다.

    손익 = 실제로 갚은 총액 - 빌려준 금액 - 회수 수수료 - 비용
    """
    cost = df["funded_amnt"] * cost_rate
    return df["total_pymnt"] - df["funded_amnt"] - df["collection_recovery_fee"] - cost


def summarize(df, approved, cost_rate=COST_RATE_DEFAULT):
    """승인한 고객(approved가 True인 줄)의 결과를 요약한다."""
    ok = df[approved]
    n = len(ok)
    profit = loan_profit(ok, cost_rate).sum()
    lent = ok["funded_amnt"].sum()
    return {
        "승인건수": n,
        "거절건수": len(df) - n,
        "승인율": n / len(df) * 100,
        "연체율": ok[TARGET_COL].mean() * 100 if n else 0.0,
        "총이익": profit,
        "건당이익": profit / n if n else 0.0,
        "이익률": profit / lent * 100 if n else 0.0,   # 빌려준 돈 대비 이익
    }


def by_cutoff(df, cutoff, cost_rate=COST_RATE_DEFAULT):
    """연체 확률이 cutoff 이하인 고객만 승인했을 때의 결과."""
    return summarize(df, df["default_prob"] <= cutoff, cost_rate)


def by_fico(df, n_approve, cost_rate=COST_RATE_DEFAULT):
    """비교용: 신용 점수가 높은 순서로 n_approve명만 승인했을 때의 결과."""
    rank = df["fico_score"].rank(method="first", ascending=False)
    return summarize(df, rank <= n_approve, cost_rate)


def curve(df, cost_rate=COST_RATE_DEFAULT, cutoffs=CUTOFFS):
    """기준값을 바꿔 가며 결과를 계산한 표."""
    rows = [{"기준": c * 100, **by_cutoff(df, c, cost_rate)} for c in cutoffs]
    return pd.DataFrame(rows)


def best_cutoff(train, cost_rate=COST_RATE_DEFAULT, cutoffs=CUTOFFS):
    """추천 기준: 학습용에서 총이익이 가장 큰 기준값.

    시험용에서 고르면 답을 보고 고른 셈이 되므로 반드시 학습용으로 고른다.
    """
    table = curve(train, cost_rate, cutoffs)
    return table.loc[table["총이익"].idxmax(), "기준"] / 100


def show(table):
    """표를 보기 좋게 반올림해서 출력한다."""
    out = table.copy()
    for col in ["승인율", "연체율", "이익률"]:
        out[col] = out[col].round(2)
    for col in ["총이익", "건당이익"]:
        out[col] = out[col].round(0).astype(int)
    print(out.to_string(index=False))


def main():
    bundle = load_model()
    train = load_scored("train_loans", bundle)
    test = load_scored("test_loans", bundle)
    cost = COST_RATE_DEFAULT

    recommended = best_cutoff(train, cost)
    print(f"비용률 {cost*100:.0f}% 기준, 학습용에서 고른 추천 기준: 연체 확률 {recommended*100:.0f}% 이하 승인")

    print("\n■ 시험용: 기준별 결과 (기준은 연체 확률 %, 금액은 달러)")
    table = curve(test, cost)
    show(table[table["기준"].isin([5, 10, 15, 20, 25, 30, 35, 40, 50])])

    print("\n■ 시험용: 세 가지 방법 비교")
    ours = by_cutoff(test, recommended, cost)
    rows = [
        {"방법": "전원 승인", **by_cutoff(test, 1.0, cost)},
        {"방법": f"우리 모델 ({recommended*100:.0f}% 이하)", **ours},
        {"방법": "신용 점수만 (같은 수 승인)", **by_fico(test, ours["승인건수"], cost)},
    ]
    show(pd.DataFrame(rows))

    print("\n■ 비용률을 바꾸면 추천 기준이 어떻게 달라지나 (추천은 학습용, 결과는 시험용)")
    rows = []
    for rate in [0.0, 0.02, 0.04, 0.06, 0.08, 0.10]:
        cut = best_cutoff(train, rate)
        res = by_cutoff(test, cut, rate)
        every = by_cutoff(test, 1.0, rate)
        rows.append({
            "비용률": rate * 100, "추천기준": cut * 100, "승인율": res["승인율"],
            "연체율": res["연체율"], "총이익": res["총이익"], "건당이익": res["건당이익"],
            "이익률": res["이익률"], "전원승인_총이익": round(every["총이익"]),
        })
    show(pd.DataFrame(rows))

    print("\n■ 참고: 시험용에서 총이익이 가장 큰 기준 (답을 보고 고른 값이라 추천에는 쓰지 않는다)")
    show(table.loc[[table["총이익"].idxmax()]])


if __name__ == "__main__":
    main()
