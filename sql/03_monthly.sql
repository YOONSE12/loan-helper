-- 11단계: 월별 흐름 (시계열)
-- 대출이 실행된 달마다 건수와 연체율을 센다. 전체 10만 건(2012년 1월 ~ 2015년 12월)을 본다.
-- 여기의 연체율은 "그 달에 실행된 대출 중 결국 갚지 못한 대출의 비율"이다.
-- (그 달에 연체가 생긴 비율이 아니다.)
--
-- 실행 방법: python src/run_sql.py sql/03_monthly.sql
-- 화면의 "⑥ 월별 흐름"도 이 파일을 실행해서 그린다 (src/monthly.py).

-- ### 월별 대출 건수와 연체율
SELECT issue_month                       AS 실행월,
       COUNT(*)                          AS 건수,
       SUM(is_default)                   AS 연체건수,
       ROUND(AVG(is_default) * 100, 2)   AS 연체율
FROM loans
GROUP BY issue_month
ORDER BY issue_month;
