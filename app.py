"""AI 대출 심사 도우미 화면.

실행 방법 (프로젝트 폴더에서):
    streamlit run app.py

이 파일은 화면만 그린다. 계산은 src 폴더의 함수를 그대로 불러 쓴다.
  - 연체 확률과 이유: src/explain.py (4단계)
  - 승인율, 연체율, 이익: src/profit.py (5단계)
  - AI 심사 의견: src/ai_opinion.py (7단계)
"""


import sys

sys.path.insert(0, "src")   # src 폴더의 파일을 불러올 수 있게 한다

import altair as alt
import pandas as pd
import streamlit as st

from ai_opinion import build_facts, facts_to_text, generate_opinion
from columns import COST_RATE_DEFAULT, TARGET_COL
from explain import load_model, reason_table
from labels import format_money, format_value
from monthly import load_monthly, split_summary
from profit import best_cutoff, by_cutoff, curve, load_scored

# 그래프 색 (밝은 배경 기준으로 구분 검사를 통과한 값)
TEAL = "#008573"        # 주 색(청록): 위쪽 띠, 기준별 변화 그래프의 선. .streamlit/config.toml의 primaryColor와 같다
BLUE = "#257de0"        # "연체 확률을 내림"
RED = "#ec4647"         # "연체 확률을 올림"
INK = "#191919"         # 글자
INK_SOFT = "#666666"    # 축, 보조 글자, 기준선
GRID = "#e7e7e7"        # 눈금선
AXIS = "#c2c2c2"        # 축선

NEAR_RANGE = 0.02       # "기준 근처 고객"의 범위: 기준에서 ±2%포인트
LIST_SIZE = 200         # 고객 목록에 보여줄 최대 인원
MIN_APPROVED = 300      # 승인 건수가 이보다 적으면 연체율과 이익률이 크게 흔들려 믿기 어렵다

st.set_page_config(page_title="AI 대출 심사 도우미", layout="wide")


# ───────────────────────── 데이터 불러오기 ─────────────────────────
# @st.cache_... 는 한 번 계산한 결과를 기억해 두는 표시다.
# 막대를 움직일 때마다 처음부터 다시 계산하지 않아서 화면이 빨라진다.

@st.cache_resource
def get_bundle():
    """저장된 모델을 불러온다."""
    return load_model()


@st.cache_data
def get_data():
    """학습용과 시험용 대출에 연체 확률을 붙여 불러온다."""
    bundle = get_bundle()
    return load_scored("train_loans", bundle), load_scored("test_loans", bundle)


@st.cache_data
def get_curve(cost_rate):
    """시험용에서 기준값 1~50%마다의 결과 표."""
    _, test = get_data()
    return curve(test, cost_rate)


@st.cache_data
def get_all_approved(cost_rate):
    """시험용 고객을 전원 승인했을 때의 결과 (비교 기준)."""
    _, test = get_data()
    return by_cutoff(test, 1.0, cost_rate)


@st.cache_data
def get_recommended(cost_rate):
    """추천 기준(%). 답을 미리 보지 않도록 학습용에서 고른다."""
    train, _ = get_data()
    return int(round(best_cutoff(train, cost_rate) * 100))


@st.cache_data
def get_monthly():
    """월별 대출 건수와 연체율 (학습용과 시험용 전체 기간). 승인 기준과는 상관없다."""
    table = load_monthly()
    return table, split_summary(table)


# ───────────────────────── 그래프 ─────────────────────────

def style(chart, height):
    """모든 그래프에 같은 모양(글꼴, 눈금선, 축 색)을 입힌다."""
    return (
        chart.properties(height=height)
        .configure(font="system-ui, -apple-system, 'Segoe UI', sans-serif", background="#ffffff")
        .configure_view(stroke=None)
        .configure_axis(
            gridColor=GRID, domainColor=AXIS, tickColor=AXIS,
            labelColor=INK_SOFT, titleColor=INK_SOFT,
            labelFontSize=12, titleFontSize=12, titleFontWeight="normal",
        )
        .configure_legend(labelColor=INK_SOFT, titleColor=INK_SOFT, labelFontSize=12)
    )


def cutoff_chart(table, column, y_title, cutoff, recommended, height=260):
    """기준값에 따라 값이 어떻게 변하는지 보여주는 선 그래프.

    현재 기준과 추천 기준의 위치를 세로 점선으로 표시한다.
    """
    x = alt.X("기준:Q", title="승인 기준 (연체 확률이 이 값 이하면 승인, %)",
              scale=alt.Scale(domain=[0, 50]))
    # 위쪽에 여백을 20% 둬서 이름표가 선과 겹치지 않게 한다
    top = table[column].max() * 1.2
    bottom = min(0, table[column].min())
    y = alt.Y(f"{column}:Q", title=y_title, scale=alt.Scale(domain=[bottom, top], nice=False))
    tips = [
        alt.Tooltip("기준:Q", title="승인 기준 (%)"),
        alt.Tooltip(f"{column}:Q", title=y_title, format=",.2f"),
    ]
    base = alt.Chart(table)
    line = base.mark_line(color=TEAL, strokeWidth=2).encode(x=x, y=y)

    # 마우스를 올린 위치와 가장 가까운 점을 보여준다
    hover = alt.selection_point(fields=["기준"], nearest=True, on="pointerover", empty=False)
    hover_dot = (
        base.mark_point(size=110, filled=True, color=TEAL, stroke="white", strokeWidth=2)
        .encode(x=x, y=y, opacity=alt.condition(hover, alt.value(1), alt.value(0)), tooltip=tips)
        .add_params(hover)
    )

    # 현재 기준 위치의 점
    now = table[table["기준"] == cutoff]
    now_dot = (
        alt.Chart(now)
        .mark_point(size=130, filled=True, color=TEAL, stroke="white", strokeWidth=2, opacity=1)
        .encode(x=x, y=y, tooltip=tips)
    )

    # 세로 점선과 이름표. 이름표가 그래프 밖으로 나가지 않도록 오른쪽 끝에서는 왼쪽에 붙인다.
    marks = [{"기준": cutoff, "이름": f"현재 {cutoff}%", "줄": 0}]
    if recommended == cutoff:
        marks[0]["이름"] = f"현재 = 추천 {cutoff}%"
    else:
        marks.append({"기준": recommended, "이름": f"추천 {recommended}%", "줄": 1})
    layers = [line]
    for mark in marks:
        data = pd.DataFrame([mark])
        on_right = mark["기준"] > 36
        layers.append(
            alt.Chart(data).mark_rule(color=INK_SOFT, strokeWidth=1.5, strokeDash=[6, 4]).encode(x="기준:Q")
        )
        layers.append(
            alt.Chart(data)
            .mark_text(color=INK_SOFT, fontSize=12, baseline="top",
                       align="right" if on_right else "left",
                       dx=-6 if on_right else 6, dy=4 + 16 * mark["줄"])
            .encode(x="기준:Q", y=alt.value(0), text="이름:N")
        )
    layers += [hover_dot, now_dot]
    return style(alt.layer(*layers), height)


def month_axis(title):
    """월별 그래프 두 개가 같이 쓰는 가로축. 한 달이 한 칸이고, 해가 바뀌는 곳에만 연도를 적는다."""
    return alt.X("yearmonth(날짜):T", title=title, bandPosition=0.5,
                 axis=alt.Axis(format="%Y년", tickCount="year", grid=False))


def monthly_rate_chart(table, summary, height=280):
    """월별 연체율 선 그래프. 학습용과 시험용의 경계, 두 기간의 평균을 함께 보여준다."""
    x = month_axis(None)
    y = alt.Y("연체율:Q", title="연체율 (%)", scale=alt.Scale(domain=[0, 20], nice=False),
              axis=alt.Axis(minExtent=50))
    tips = [
        alt.Tooltip("실행월:N", title="대출이 실행된 달"),
        alt.Tooltip("구분:N", title="구분"),
        alt.Tooltip("연체율:Q", title="연체율 (%)", format=".2f"),
        alt.Tooltip("건수:Q", title="대출 건수", format=","),
    ]
    base = alt.Chart(table)
    line = base.mark_line(color=TEAL, strokeWidth=2).encode(x=x, y=y)
    hover = alt.selection_point(fields=["실행월"], nearest=True, on="pointerover", empty=False)
    hover_dot = (
        base.mark_point(size=110, filled=True, color=TEAL, stroke="white", strokeWidth=2)
        .encode(x=x, y=y, opacity=alt.condition(hover, alt.value(1), alt.value(0)), tooltip=tips)
        .add_params(hover)
    )

    # 두 기간의 평균 연체율: 가로 점선
    means = summary.assign(끝=summary["끝"] + pd.offsets.MonthBegin(1))
    mean_lines = (
        alt.Chart(means).mark_rule(color=INK_SOFT, strokeWidth=1.5, strokeDash=[6, 4])
        .encode(x=alt.X("시작:T"), x2="끝:T", y="연체율:Q")
    )

    # 학습용과 시험용의 경계: 세로선과 이름표
    border = means[means["구분"] == "시험용"]["시작"].iloc[0]
    labels = pd.DataFrame([
        {"날짜": border, "구분": row["구분"],
         "이름": "학습용 (2012~2014년)" if row["구분"] == "학습용" else "시험용 (2015년)",
         "평균": f"평균 {row['연체율']:.2f}%"}
        for _, row in summary.iterrows()
    ])
    layers = [
        mean_lines,
        alt.Chart(labels.head(1)).mark_rule(color=AXIS, strokeWidth=1.5).encode(x="날짜:T"),
        line,
    ]
    for name, align, dx in [("학습용", "right", -8), ("시험용", "left", 8)]:
        part = labels[labels["구분"] == name]
        for column, dy, weight in [("이름", 4, "bold"), ("평균", 21, "normal")]:
            layers.append(
                alt.Chart(part)
                .mark_text(color=INK_SOFT, fontSize=12, fontWeight=weight, baseline="top",
                           align=align, dx=dx, dy=dy)
                .encode(x="날짜:T", y=alt.value(0), text=f"{column}:N")
            )
    layers.append(hover_dot)
    return style(alt.layer(*layers), height)


def monthly_count_chart(table, height=180):
    """월별 대출 건수 막대 그래프."""
    tips = [
        alt.Tooltip("실행월:N", title="대출이 실행된 달"),
        alt.Tooltip("구분:N", title="구분"),
        alt.Tooltip("건수:Q", title="대출 건수", format=","),
    ]
    bars = (
        alt.Chart(table)
        .mark_bar(color=TEAL, cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        .encode(
            x=alt.X("yearmonth(날짜):T", title="대출이 실행된 달",
                    axis=alt.Axis(format="%Y년", tickCount="year", grid=False)),
            y=alt.Y("건수:Q", title="대출 건수", axis=alt.Axis(minExtent=50, format=",d")),
            tooltip=tips,
        )
    )
    border = table[table["구분"] == "시험용"].head(1)
    rule = alt.Chart(border).mark_rule(color=AXIS, strokeWidth=1.5).encode(x="날짜:T")
    return style(alt.layer(bars, rule), height)



def reason_chart(reasons):
    """고객의 연체 확률을 올린 이유와 내린 이유를 막대로 보여준다.

    오른쪽으로 뻗으면 확률을 올린 것이고, 왼쪽으로 뻗으면 내린 것이다.
    """
    data = reasons.copy()
    data["이름"] = data["항목"] + ": " + data["값"]
    data["설명"] = "연체 확률을 " + data["방향"] + " (영향 " + data["크기"] + ")"
    limit = max(data["영향"].abs().max() * 1.15, 0.2)

    bars = (
        alt.Chart(data)
        .mark_bar(height=18, cornerRadiusEnd=4)
        .encode(
            x=alt.X("영향:Q",
                    scale=alt.Scale(domain=[-limit, limit]),
                    axis=alt.Axis(labels=False, ticks=False, grid=False, title=None)),
            y=alt.Y("이름:N", sort=None, title=None,
                    axis=alt.Axis(labelLimit=280, labelColor=INK, labelFontSize=13, ticks=False, domain=False)),
            color=alt.Color("방향:N", title=None,
                            scale=alt.Scale(domain=["올림", "내림"], range=[RED, BLUE]),
                            legend=alt.Legend(orient="top", labelExpr="'연체 확률을 ' + datum.label")),
            tooltip=[alt.Tooltip("이름:N", title="항목"), alt.Tooltip("설명:N", title="영향")],
        )
    )
    zero = alt.Chart(pd.DataFrame({"영향": [0]})).mark_rule(color=AXIS, strokeWidth=1).encode(x="영향:Q")
    return style(alt.layer(bars, zero), height=44 + 34 * len(data))


# ───────────────────────── 화면 시작 ─────────────────────────

bundle = get_bundle()
train, test = get_data()

# 처음 열었을 때의 승인 기준은 추천 기준으로 둔다
if "cutoff" not in st.session_state:
    st.session_state["cutoff"] = get_recommended(COST_RATE_DEFAULT)


def use_recommended():
    """버튼을 누르면 승인 기준 막대를 추천 기준으로 옮긴다."""
    st.session_state["cutoff"] = get_recommended(st.session_state["cost"] / 100)


# ── 왼쪽 막대 ──
with st.sidebar:
    st.header("승인 기준")
    cutoff = st.slider(
        "연체 확률이 이 값 이하면 승인 (%)", min_value=1, max_value=50, key="cutoff",
        help="값을 낮추면 심사가 엄격해져서 더 많은 고객을 거절합니다.",
    )
    st.header("가정")
    cost_pct = st.slider(
        "비용률: 빌려준 금액의 몇 % (3년 합계)", min_value=0, max_value=10,
        value=int(COST_RATE_DEFAULT * 100), key="cost",
        help="돈을 구해 오는 비용과 심사·관리 비용입니다. 데이터에 없는 정보라서 임시로 정한 값입니다.",
    )
    cost_rate = cost_pct / 100
    recommended = get_recommended(cost_rate)
    st.write(f"이 비용률에서의 추천 기준: **{recommended}%**")
    st.button("추천 기준으로 맞추기", on_click=use_recommended, width="stretch")
    st.caption("추천 기준은 2012~2014년 대출(학습용)에서 총이익이 가장 컸던 값입니다.")

table = get_curve(cost_rate)
result = table[table["기준"] == cutoff].iloc[0]
everyone = get_all_approved(cost_rate)

# ── 위쪽 띠와 카드 모양 ──
# 색과 글자 크기는 .streamlit/config.toml에서 정한다. 여기서는 설정 파일로 할 수 없는
# 두 가지(청록색 띠, 흰 둥근 카드)만 꾸민다. key로 이름 붙인 칸만 골라서 꾸민다.
st.html(
    f"""
<style>
.st-key-topbar {{
    background: {TEAL}; border-radius: 1.5rem; padding: 1.6rem 2rem 1.4rem; gap: 0.9rem;
}}
.st-key-topbar h1 {{ color: #ffffff; font-size: 1.9rem; line-height: 1.3; padding: 0; }}
.st-key-topbar p {{ margin: 0.5rem 0 0; line-height: 2; }}
.st-key-topbar a {{
    color: #ffffff; font-weight: 700; text-decoration: none; margin-right: 1.6rem;
    display: inline-block; white-space: nowrap;   /* 메뉴 이름이 단어 중간에서 줄바꿈되지 않게 한다 */
}}
.st-key-topbar a:hover, .st-key-topbar a:focus {{ text-decoration: underline; }}
[class*="st-key-card_"] {{
    background: #ffffff; border: none; border-radius: 1.5rem;
    box-shadow: 0 4px 16px rgba(0, 60, 50, 0.08); padding: 1.6rem 1.8rem;
}}
</style>
"""
)
with st.container(key="topbar"):
    st.title("AI 대출 심사 도우미", anchor=False)
    st.markdown(
        "[① 결과](#result) [② 기준별 변화](#curve) [③ 고객 살펴보기](#customer) "
        "[④ AI 심사 의견](#opinion) [⑤ 가정과 한계](#limits) [⑥ 월별 흐름](#monthly)"
    )
st.caption(
    f"36개월 대출만 다룹니다. 아래 숫자는 모두 2015년에 실행된 대출 {len(test):,}건(시험용)에 "
    "이 승인 기준을 적용했을 때의 실제 결과입니다."
)

# ── ① 이 기준의 결과 ──
with st.container(border=True, key="card_result"):
    st.subheader(f"① 연체 확률 {cutoff}% 이하만 승인하면", anchor="result")
    # 창이 좁으면 긴 숫자(예: 1,428만 달러)가 "1,428…"처럼 잘린다.
    # 그래서 총이익 칸을 넓게 잡는다. 숫자 글자 크기는 .streamlit/config.toml에서 조금 줄였다.
    # 숫자마다 테두리를 두르면 안쪽 여백만큼 더 좁아져서 다시 잘리므로 테두리는 두르지 않는다.
    col1, col2, col3, col4 = st.columns([1, 1, 1.7, 1])
    col1.metric(
        "승인율", f"{result['승인율']:.1f}%",
        help="전체 고객 중 승인한 비율",
    )
    col2.metric(
        "연체율", f"{result['연체율']:.2f}%",
        delta=f"{result['연체율'] - everyone['연체율']:+.2f}%p", delta_color="inverse",
        help="승인한 고객 중 실제로 연체한 비율. 낮을수록 좋습니다.",
    )
    col3.metric(
        "총이익", format_money(result["총이익"]),
        delta=("+" if result["총이익"] >= everyone["총이익"] else "") + format_money(result["총이익"] - everyone["총이익"]),
        help="승인한 대출의 손익을 모두 더한 값",
    )
    col4.metric(
        "이익률", f"{result['이익률']:.2f}%",
        delta=f"{result['이익률'] - everyone['이익률']:+.2f}%p",
        help="총이익 ÷ 승인한 대출에 빌려준 돈",
    )
    st.caption(
        f"승인 {int(result['승인건수']):,}건, 거절 {int(result['거절건수']):,}건. "
        f"숫자 아래의 화살표는 전원 승인했을 때(연체율 {everyone['연체율']:.2f}%, "
        f"총이익 {format_money(everyone['총이익'])}, 이익률 {everyone['이익률']:.2f}%)와 비교한 차이입니다."
    )

    if result["승인건수"] < MIN_APPROVED:
        st.warning(
            f"승인한 고객이 {int(result['승인건수']):,}명뿐입니다. 인원이 적어서 연체율과 이익률은 믿기 어렵습니다.",
            icon="⚠️",
        )

# ── ② 기준에 따른 변화 ──
with st.container(border=True, key="card_curve"):
    st.subheader("② 기준에 따라 어떻게 달라지나", anchor="curve")
    chart_table = table.assign(총이익_만달러=table["총이익"] / 10_000)
    st.markdown("**총이익**")
    st.altair_chart(
        cutoff_chart(chart_table, "총이익_만달러", "총이익 (만 달러)", cutoff, recommended),
        width="stretch", theme=None,
    )
    left, right = st.columns(2)
    with left:
        st.markdown("**승인율**")
        st.altair_chart(
            cutoff_chart(chart_table, "승인율", "승인율 (%)", cutoff, recommended, height=220),
            width="stretch", theme=None,
        )
    with right:
        st.markdown("**승인한 고객의 연체율**")
        st.altair_chart(
            cutoff_chart(chart_table[chart_table["승인건수"] >= MIN_APPROVED],
                         "연체율", "연체율 (%)", cutoff, recommended, height=220),
            width="stretch", theme=None,
        )
        st.caption(f"승인 건수가 {MIN_APPROVED}건 미만인 기준은 연체율이 크게 흔들려서 그래프에서 뺐습니다.")
    with st.expander("그래프의 숫자를 표로 보기"):
        shown = table.copy()
        shown[["승인율", "연체율", "이익률"]] = shown[["승인율", "연체율", "이익률"]].round(2)
        shown[["총이익", "건당이익"]] = shown[["총이익", "건당이익"]].round(0)
        st.dataframe(shown, hide_index=True, width="stretch")

# ── ③ 고객 살펴보기 ──
with st.container(border=True, key="card_customer"):
    st.subheader("③ 고객 살펴보기", anchor="customer")

    threshold = cutoff / 100
    approved_mask = test["default_prob"] <= threshold
    groups = {
        "거절된 고객": test[~approved_mask].sort_values("default_prob", ascending=False),
        "기준 근처 고객": test[(test["default_prob"] - threshold).abs() <= NEAR_RANGE]
            .assign(거리=lambda d: (d["default_prob"] - threshold).abs()).sort_values("거리"),
        "승인된 고객": test[approved_mask].sort_values("id"),
    }


    def reset_customer():
        """고객 묶음을 바꾸면 그 묶음의 첫 고객을 고르도록 표시해 둔다."""
        st.session_state["reset_customer"] = True


    def pick_random():
        """현재 묶음에서 무작위로 한 명을 고른다."""
        people = groups[st.session_state["group"]]
        if len(people):
            st.session_state["customer"] = people.sample(1)["id"].iloc[0]


    pick_col, button_col = st.columns([3, 1], vertical_alignment="bottom")
    with pick_col:
        group_name = st.radio(
            "어떤 고객을 볼까요?", list(groups), horizontal=True, key="group", on_change=reset_customer,
            help=f"기준 근처 고객은 연체 확률이 승인 기준에서 ±{NEAR_RANGE*100:.0f}%포인트 안에 있는 고객입니다.",
        )
    people = groups[group_name]
    with button_col:
        st.button("무작위로 한 명 뽑기", on_click=pick_random, width="stretch", disabled=len(people) == 0)

    if len(people) == 0:
        message = "이 기준에서는 이 묶음에 해당하는 고객이 없습니다. 승인 기준을 바꾸거나 다른 묶음을 골라 보세요."
        if st.session_state.get("customer") is not None:
            message += " 아래에는 방금 보던 고객을 그대로 보여줍니다."
        st.info(message)

    picked = None   # AI 의견에 넘길 고객 정보. 고른 고객이 없으면 None으로 둔다.
    if len(people) > 0 or st.session_state.get("customer") is not None:
        # 목록에는 묶음의 앞쪽 일부만 보여준다 (전부 보여주면 느리다).
        options = list(people["id"].head(LIST_SIZE))
        current = st.session_state.get("customer")
        if st.session_state.pop("reset_customer", False) or current is None:
            current = options[0] if options else current
        # 기준을 바꿔도 보던 고객이 그대로 남도록, 고른 고객은 항상 목록에 넣는다.
        if current is not None and current not in options:
            options = [current] + options
        st.session_state["customer"] = current

        prob_by_id = test.set_index("id")["default_prob"]
        if len(people) > 0:
            pick_label = f"고객 고르기 ({group_name} {len(people):,}명 중 {min(len(people), LIST_SIZE)}명 표시)"
        else:
            pick_label = "고객 고르기 (방금 보던 고객)"
        customer_id = st.selectbox(
            pick_label, options, key="customer",
            format_func=lambda i: f"대출 번호 {i} · 연체 확률 {prob_by_id[i]*100:.1f}%",
        )
        customer = test[test["id"] == customer_id]
        row = customer.iloc[0]
        prob = row["default_prob"]
        is_approved = prob <= threshold

        info_col, reason_col = st.columns([2, 3], gap="large")
        with info_col:
            st.metric("모델이 계산한 연체 확률", f"{prob*100:.1f}%")
            if is_approved:
                st.success(f"**승인** · 연체 확률이 기준 {cutoff}% 이하입니다.", icon="✅")
            else:
                st.error(f"**거절** · 연체 확률이 기준 {cutoff}%를 넘습니다.", icon="⛔")
            actual = "연체 확정" if row[TARGET_COL] == 1 else "상환 완료"
            st.write(f"실제 결과: **{actual}** (모델은 이 정보를 보지 않고 계산했습니다)")
            facts = pd.DataFrame({
                "항목": ["대출 금액", "연소득", "신용 점수", "소득 대비 부채 비율", "대출 목적", "주택 소유 형태", "근속 연수"],
                "값": [format_value(c, row[c]) for c in
                      ["loan_amnt", "annual_inc", "fico_score", "dti", "purpose", "home_ownership", "emp_length_years"]],
            })
            st.dataframe(facts, hide_index=True, width="stretch")

        with reason_col:
            st.markdown("**평균 고객과 비교해 연체 확률을 올리거나 내린 주요 이유**")
            reasons = reason_table(bundle, customer)
            if len(reasons) == 0:
                st.write("평균 고객과 뚜렷하게 다른 점이 없습니다.")
            else:
                st.altair_chart(reason_chart(reasons), width="stretch", theme=None)
                for _, r in reasons.iterrows():
                    st.write(f"- {r['항목']} **{r['값']}**: 연체 확률을 {r['방향']} (영향 {r['크기']})")
            st.caption(
                "이유는 모델의 가중치로 계산한 것입니다. 오른쪽으로 뻗은 막대는 연체 확률을 올린 이유, "
                "왼쪽으로 뻗은 막대는 내린 이유이고, 막대가 길수록 영향이 큽니다. 영향이 작은 항목은 보여주지 않습니다."
            )
        picked = {"연체 확률": prob, "승인": is_approved, "이유": reasons}

# ── ④ AI 심사 의견 ──
with st.container(border=True, key="card_opinion"):
    st.subheader("④ AI 심사 의견", anchor="opinion")
    st.caption(
        "위의 숫자와 이유를 이 컴퓨터에서 돌아가는 AI(Ollama)가 쉬운 문장으로 풀어 씁니다. "
        "AI는 숫자를 계산하지 않고, 승인 여부도 정하지 않습니다."
    )

    # AI에게 넘길 자료: 화면에 보이는 숫자와 고객의 이유를 그대로 담는다.
    facts = build_facts(
        cutoff, cost_pct, result, everyone, recommended,
        table[table["기준"] == recommended].iloc[0], len(test), MIN_APPROVED, picked,
    )
    facts_key = facts_to_text(facts)
    saved = st.session_state.setdefault("opinions", {})   # 이미 만든 AI 의견을 기억해 둔다

    if st.button("AI 심사 의견 만들기", type="primary"):
        if facts_key in saved:
            opinion = saved[facts_key]          # 같은 조건이면 다시 묻지 않는다
        else:
            with st.spinner("AI가 의견을 쓰는 중입니다. 이 컴퓨터에서 돌아가서 시간이 조금 걸립니다..."):
                opinion = generate_opinion(facts)
            if opinion["출처"] == "ai":
                saved[facts_key] = opinion      # 자동 요약은 기억하지 않는다 (다음에 다시 AI에게 묻도록)
        st.session_state["last_opinion"] = (facts_key, opinion)

    last = st.session_state.get("last_opinion")
    if last and last[0] == facts_key:
        opinion = last[1]
    elif facts_key in saved:
        opinion = saved[facts_key]
    else:
        opinion = None

    if opinion is None:
        if last:
            st.info("승인 기준, 비용률 또는 고객이 바뀌었습니다. 버튼을 누르면 지금 조건에 맞는 의견을 새로 만듭니다.")
    elif opinion["출처"] == "ai":
        with st.container(border=True):
            st.markdown(opinion["글"])
        st.caption(
            f"Ollama({opinion['모델']})가 쓴 글입니다. 숫자는 모델과 프로그램이 계산했고, "
            "글에 나온 숫자가 모두 아래 자료에 있는 숫자인지 검사를 통과했습니다."
        )
    else:
        st.warning("지금은 AI를 쓸 수 없어서, 프로그램이 정해진 문장 틀에 숫자를 넣어 만든 자동 요약을 보여줍니다.", icon="⚠️")
        with st.container(border=True):
            st.markdown(opinion["글"])
        st.caption(f"AI를 쓰지 못한 이유: {opinion['메모']}")

    with st.expander("AI에게 준 자료 보기"):
        st.caption("AI는 아래 자료만 받습니다. 고객의 실제 상환 결과와 원본 데이터는 넘기지 않습니다.")
        st.json(facts)

# ── ⑤ 가정과 한계 ──
with st.container(border=True, key="card_limits"):
    st.subheader("⑤ 계산에 쓴 가정과 한계", anchor="limits")
    assume_col, limit_col = st.columns(2, gap="large")
    with assume_col:
        st.markdown(
            f"""
**이익 계산의 가정**

1. 대출 1건의 손익 = 실제로 갚은 총액 − 빌려준 금액 − 회수 수수료 − 비용
2. 비용은 빌려준 금액의 **{cost_pct}%** 입니다 (3년 합계). 자금 조달과 운영 비용이며, 데이터에 없는 정보라서 **임시로 정한 값**입니다. 왼쪽에서 바꿀 수 있습니다.
3. 거절한 고객의 손익은 0으로 봅니다.
4. 돈의 시간 가치는 반영하지 않습니다. 3년간 오간 돈을 단순히 더합니다.
5. 이자율은 Lending Club이 실제로 매긴 값 그대로이며, 승인 기준을 바꿔도 달라지지 않는다고 봅니다.
"""
        )
    with limit_col:
        metrics = bundle["metrics"]     # 모델을 학습할 때 저장해 둔 성능 숫자
        gap = metrics["시험용 실제 연체율"] - metrics["시험용 예측 연체율"]
        st.markdown(
            f"""
**이 도구의 한계**

- Lending Club이 **이미 승인한 고객만** 볼 수 있습니다. 거절된 신청자의 결과는 데이터에 없습니다.
- **36개월 대출, 2015년 한 해**의 결과입니다. 시기에 따라 수익성이 크게 다릅니다.
- 모델의 구분 능력은 높지 않습니다 (AUC {metrics["시험용 AUC"]:.4f}, 0.5는 동전 던지기, 1.0은 완벽). 고객을 대체로 위험한 순서로 줄 세울 수는 있지만 개별 고객의 연체 여부를 정확히 맞히지는 못합니다.
- 모델은 2015년의 연체율을 실제보다 {gap:.2f}%포인트 낮게 봤습니다.
- 연체 확률은 모델(로지스틱 회귀)이 계산합니다. AI는 결과를 설명만 합니다.
"""
        )

with st.container(border=True, key="card_monthly"):
    st.subheader("⑥ 더 살펴보기: 월별 흐름", anchor="monthly")
    monthly, monthly_summary = get_monthly()
    train_mean, test_mean = monthly_summary["연체율"]
    st.markdown(
        "대출이 **실행된 달**마다 연체율을 따로 계산한 것입니다. 왼쪽의 승인 기준과는 상관없이 "
        f"전체 {int(monthly['건수'].sum()):,}건을 그대로 셉니다."
    )
    st.markdown("**월별 연체율**")
    st.altair_chart(monthly_rate_chart(monthly, monthly_summary), width="stretch", theme=None)
    st.markdown("**월별 대출 건수**")
    st.altair_chart(monthly_count_chart(monthly), width="stretch", theme=None)
    st.markdown(
        f"""
- 모델이 배운 기간(2012~2014년)의 연체율은 평균 **{train_mean:.2f}%**, 시험한 2015년은 평균 **{test_mean:.2f}%** 입니다. 2015년에는 열두 달 모두 학습 기간의 평균보다 높았습니다. 모델이 2015년의 연체율을 실제보다 낮게 본 것(⑤의 한계)과 같은 방향입니다.
- 2012년은 한 달에 340~910건뿐이라서 연체율이 달마다 크게 흔들립니다. 이 흔들림을 추세로 읽으면 안 됩니다.
- 여기의 연체율은 "그 달에 실행된 대출 중 결국 갚지 못한 비율"입니다. 그 달에 연체가 생긴 비율이 아닙니다.
- 왜 2015년에 높아졌는지는 이 데이터만으로는 알 수 없습니다. 앞으로의 연체율을 예측한 것도 아닙니다.
"""
    )
    with st.expander("그래프의 숫자를 표로 보기"):
        st.dataframe(
            monthly[["실행월", "구분", "건수", "연체건수", "연체율"]],
            hide_index=True, width="stretch",
        )
