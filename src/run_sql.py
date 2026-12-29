"""SQL 파일을 실행하고 결과 표를 화면에 보여준다.

실행 방법 (프로젝트 폴더에서):
    python src/run_sql.py sql/01_split.sql
    python src/run_sql.py sql/02_analysis.sql

SQL 파일 안에서 "-- ###"으로 시작하는 줄이 질문 하나의 제목이다.
"""

import sqlite3
import sys

import pandas as pd

from columns import DB_PATH

MARK = "-- ###"


def read_blocks(path):
    """SQL 파일을 (제목, SQL) 묶음의 목록으로 나눈다."""
    text = open(path, encoding="utf-8").read()
    blocks = []
    for part in text.split(MARK)[1:]:      # 첫 조각은 파일 맨 위 설명이라 건너뛴다
        title, _, sql = part.partition("\n")
        blocks.append((title.strip(), sql.strip()))
    return blocks


def is_query(sql):
    """결과 표가 나오는 조회문(SELECT, WITH)인지 확인한다."""
    code = [line for line in sql.splitlines() if not line.strip().startswith("--")]
    first = " ".join(code).strip().upper()
    return first.startswith("SELECT") or first.startswith("WITH")


def run_file(path):
    """파일의 질문을 차례로 실행하고 (제목, 결과 표) 목록을 돌려준다."""
    results = []
    with sqlite3.connect(DB_PATH) as conn:
        for title, sql in read_blocks(path):
            if is_query(sql):
                results.append((title, pd.read_sql(sql, conn)))
            else:
                conn.executescript(sql)    # 뷰 만들기처럼 결과 표가 없는 문장
                results.append((title, None))
    return results


def main():
    if len(sys.argv) != 2:
        print("사용법: python src/run_sql.py sql/02_analysis.sql")
        sys.exit(1)
    for title, table in run_file(sys.argv[1]):
        print(f"\n■ {title}")
        if table is None:
            print("  (실행 완료)")
        else:
            print(table.to_string(index=False))


if __name__ == "__main__":
    main()
