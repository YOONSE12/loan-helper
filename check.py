"""결과가 문서에 적힌 값과 같은지 자동으로 점검한다.

실행 방법 (프로젝트 폴더에서):
    python check.py

모든 줄에 "통과"가 나오면 정상이다. 인터넷과 Ollama가 없어도 돌아간다 (AI는 부르지 않는다).
발표 전이나 코드를 고친 뒤에 돌려 보면 실수로 결과가 바뀌지 않았는지 알 수 있다.
"""

import os
import sqlite3
import sys

sys.path.insert(0, "src")   # src 폴더의 파일을 불러올 수 있게 한다

from sklearn.metrics import roc_auc_score

import ai_opinion
import monthly
from columns import DB_PATH, FEATURE_COLS, INFO_COLS, PROFIT_COLS, TARGET_COL
from explain import load_model, predict_proba, reason_table
from profit import best_cutoff, by_cutoff, curve, load_scored

failed = []


def check(name, actual, expected):
    """실제 값과 기대한 값을 비교해서 결과를 한 줄로 보여준다."""
    ok = actual == expected
    print(f"  {'통과' if ok else '실패'}  {name}: {actual}" + ("" if ok else f"  (기대한 값: {expected})"))
    if not ok:
        failed.append(name)


def one_number(conn, sql):
    return conn.execute(sql).fetchone()[0]


print("1. 데이터")
with sqlite3.connect(DB_PATH) as conn:
    check("정리된 대출 건수", one_number(conn, "SELECT COUNT(*) FROM loans"), 100_000)
    check("연체 확정 건수", one_number(conn, "SELECT SUM(is_default) FROM loans"), 14_000)
    check("상환 완료나 연체 확정이 아닌 대출 건수", one_number(
        conn, "SELECT COUNT(*) FROM loans WHERE loan_status NOT IN ('Fully Paid', 'Charged Off')"), 0)
    check("2012~2015년이 아닌 대출 건수", one_number(
        conn, "SELECT COUNT(*) FROM loans WHERE issue_year NOT BETWEEN 2012 AND 2015"), 0)
    check("학습용 건수 (2012~2014년)", one_number(conn, "SELECT COUNT(*) FROM train_loans"), 52_031)
    check("시험용 건수 (2015년)", one_number(conn, "SELECT COUNT(*) FROM test_loans"), 47_969)
    check("학습용과 시험용에 겹치는 대출",
          one_number(conn, "SELECT COUNT(*) FROM train_loans JOIN test_loans USING (id)"), 0)

print("2. 예측에 쓰는 열")
others = set(PROFIT_COLS) | set(INFO_COLS) | {TARGET_COL}
check("예측용 열 개수", len(FEATURE_COLS), 18)
check("예측용 열과 이익 계산용·참고용·정답 열이 겹치는 개수", len(set(FEATURE_COLS) & others), 0)
check("등급이나 이자율이 예측용 열에 있는가", bool({"grade", "int_rate"} & set(FEATURE_COLS)), False)

print("3. 모델")
bundle = load_model()
train = load_scored("train_loans", bundle)
test = load_scored("test_loans", bundle)
auc = roc_auc_score(test[TARGET_COL], test["default_prob"])
check("시험용 AUC", round(auc, 4), 0.6586)
check("저장해 둔 AUC가 방금 계산한 값과 같은가", round(bundle["metrics"]["시험용 AUC"], 4), round(auc, 4))
check("시험용 실제 연체율(%)", round(test[TARGET_COL].mean() * 100, 2), 14.79)
check("시험용 예측 연체율(%)", round(test["default_prob"].mean() * 100, 2), 13.43)
only_features = predict_proba(bundle, test[FEATURE_COLS])     # 예측용 18개 열만 넘긴다
check("예측용 18개 열만 넣어도 확률이 같은가", bool((only_features == test["default_prob"]).all()), True)

print("4. 이익 계산 (비용률 4%)")
recommended = best_cutoff(train)
check("추천 기준(%)", round(recommended * 100), 31)
at_rec = by_cutoff(test, recommended)
check("추천 기준의 승인 건수", at_rec["승인건수"], 47_508)
check("추천 기준의 총이익(달러)", round(at_rec["총이익"]), 14_283_780)
everyone = by_cutoff(test, 1.0)
check("전원 승인의 총이익(달러)", round(everyone["총이익"]), 14_128_556)
check("전원 승인의 연체율(%)", round(everyone["연체율"], 2), 14.79)
table = curve(test)
check("기준을 올리면 승인율이 줄지 않는가", bool(table["승인율"].is_monotonic_increasing), True)
check("승인과 거절 건수의 합이 항상 시험용 건수인가",
      bool(((table["승인건수"] + table["거절건수"]) == len(test)).all()), True)

print("5. 고객별 이유")
riskiest = test.sort_values("default_prob").iloc[[-1]]
reasons = reason_table(bundle, riskiest)
check("가장 위험한 고객의 연체 확률(%)", round(riskiest["default_prob"].iloc[0] * 100, 1), 49.0)
check("그 고객의 이유 개수", len(reasons), 3)

print("6. AI 의견의 안전장치 (AI를 부르지 않고 확인)")
facts = ai_opinion.build_facts(
    10, 4, table[table["기준"] == 10].iloc[0], everyone, 31, table[table["기준"] == 31].iloc[0],
    len(test), 300, {"연체 확률": riskiest["default_prob"].iloc[0], "승인": False, "이유": reasons},
)
check("맞는 숫자만 쓴 글은 통과",
      ai_opinion.find_unknown_numbers("승인율은 32.7%이고 총이익은 770만 달러입니다.", facts), [])
check("틀린 숫자를 쓴 글은 잡힘",
      ai_opinion.find_unknown_numbers("승인율은 35.2%입니다.", facts), [35.2])
check("반올림한 금액도 잡힘",
      ai_opinion.find_unknown_numbers("총이익은 약 800만 달러입니다.", facts), [800.0])
saved_url = os.environ.get("OLLAMA_URL")
os.environ["OLLAMA_URL"] = "http://127.0.0.1:1"         # 아무것도 없는 주소로 바꿔 AI를 못 쓰는 상황을 잠깐 만든다
opinion = ai_opinion.generate_opinion(facts)
if saved_url is None:
    del os.environ["OLLAMA_URL"]
else:
    os.environ["OLLAMA_URL"] = saved_url
check("Ollama에 연결이 안 되면 자동 요약이 나옴", opinion["출처"], "자동 요약")
check("자동 요약의 숫자도 모두 자료에 있는 숫자", ai_opinion.find_unknown_numbers(opinion["글"], facts), [])

print("7. 월별 흐름")
months = monthly.load_monthly()
check("월 수 (2012년 1월 ~ 2015년 12월)", len(months), 48)
check("월별 건수의 합", int(months["건수"].sum()), 100_000)
check("월별 연체 건수의 합", int(months["연체건수"].sum()), 14_000)
check("2015년 열두 달의 건수 합 (시험용과 같아야 함)",
      int(months[months["구분"] == "시험용"]["건수"].sum()), 47_969)
periods = monthly.split_summary(months).set_index("구분")["연체율"]
check("학습 기간의 연체율 (%)", float(periods["학습용"]), 13.27)
check("시험 기간의 연체율 (%)", float(periods["시험용"]), 14.79)

print()
if failed:
    print(f"실패한 항목이 {len(failed)}개 있어요: {', '.join(failed)}")
    sys.exit(1)
print("모두 통과했어요.")
