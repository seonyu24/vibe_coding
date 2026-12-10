"""app.py — 멘델 유전병 발병 확률 웹 계산기 (Streamlit)

실행:  streamlit run app.py
       (vibe_coding 폴더에서 실행하면 브라우저가 자동으로 열린다)

계산은 genetics.py, 화면에 보여 줄 표와 문장은 calculator.py, 그래프는 plot_results.py가 맡고
이 파일은 그것들을 화면에 배치만 한다.
"""

import matplotlib.pyplot as plt
import streamlit as st

import calculator as calc
import genetics as g
import plot_results as pr
import prepare_diseases as pdz

DIRECT = "직접 입력"
EXAMPLES = dict(calc.example_cases())


@st.cache_data
def get_diseases():
    """Orphanet에서 정제한 멘델 유전 질환 목록 (data/diseases.csv). 없으면 빈 목록."""
    return pdz.load_diseases()


DISEASES = get_diseases()
DISEASE_BY_LABEL = {calc.disease_label(r): r for r in DISEASES}
PHENOTYPE_ORDER = ["unknown", "affected", "unaffected"]
DEFAULT_PHENOTYPE = {"father": "unaffected", "mother": "unaffected"}   # 나머지는 unknown


# ---------------------------------------------------------------------------
# 상태 준비
# ---------------------------------------------------------------------------

def init_state():
    """처음 열었을 때의 기본값."""
    st.session_state.setdefault("example", DIRECT)
    st.session_state.setdefault("mode", "AR")
    st.session_state.setdefault("disease", "")
    st.session_state.setdefault("disease_pick", calc.DISEASE_NONE)
    for role in g.ROLES:
        st.session_state.setdefault(f"{role}_ph", DEFAULT_PHENOTYPE.get(role, "unknown"))
        st.session_state.setdefault(f"{role}_gt", calc.NO_TEST)


def apply_example():
    """사이드바에서 예시를 고르면 입력 칸을 그 가계도로 채운다."""
    label = st.session_state["example"]
    if label == DIRECT:
        return
    mode, disease, choices = calc.load_example(EXAMPLES[label])
    st.session_state["disease_pick"] = calc.DISEASE_NONE
    st.session_state["mode"] = mode
    st.session_state["disease"] = disease
    for role, (phenotype, genotype) in choices.items():
        st.session_state[f"{role}_ph"] = phenotype
        st.session_state[f"{role}_gt"] = genotype


def apply_disease():
    """질환을 고르면 유전 형태와 질환 이름을 자동으로 채운다."""
    label = st.session_state["disease_pick"]
    if label == calc.DISEASE_NONE:
        return
    row = DISEASE_BY_LABEL[label]
    st.session_state["mode"] = row["inheritance"]
    st.session_state["disease"] = row["name"]


def person_input(role, mode):
    """한 사람의 표현형·검사 결과 입력 칸."""
    st.markdown(f"**{calc.ROLE_LABELS[role]}**")
    st.selectbox("표현형", PHENOTYPE_ORDER, key=f"{role}_ph",
                 format_func=lambda p: calc.PHENOTYPE_LABELS[p])
    options = calc.genotype_options(mode, role)
    if st.session_state.get(f"{role}_gt") not in options:      # 유전 형태를 바꾸면 검사 결과를 초기화
        st.session_state[f"{role}_gt"] = calc.NO_TEST
    st.selectbox("유전자 검사 결과", options, key=f"{role}_gt")


# ---------------------------------------------------------------------------
# 화면
# ---------------------------------------------------------------------------

st.set_page_config(page_title="멘델 유전병 발병 확률 계산기", layout="wide")
init_state()

st.title("멘델 유전병 발병 확률 계산기")
st.caption("최대 3세대(조부모·부모) 가계도로 태어날 자녀의 발병 확률을 계산합니다. "
           "유전 형태 5가지(상염색체 열성·우성, X-연관 열성·우성, Y-연관)를 지원합니다.")
st.warning("⚠️ 학습용 모형입니다. 멘델 유전 100%, 침투도 100%를 가정하고 돌연변이와 이미 태어난 자녀 정보는 "
           "반영하지 않습니다. **실제 진단이나 유전 상담의 근거로 사용할 수 없습니다.**")

with st.sidebar:
    st.header("예시 불러오기")
    st.selectbox("가계도 예시", [DIRECT] + list(EXAMPLES), key="example", on_change=apply_example)
    st.caption("논문 가계도(data/real)와 손계산 테스트 케이스(data/test)를 불러와 입력 칸을 채웁니다.")
    st.divider()
    st.markdown("**입력 방법**\n"
                "- 표현형: 환자 / 정상 / 모름\n"
                "- 유전자 검사 결과는 아는 경우에만 고릅니다\n"
                "- 조부모 정보가 없으면 '모름'으로 두면 됩니다")

# 1. 질환과 유전 형태
st.subheader("1. 질환과 유전 형태")
if DISEASES:
    st.selectbox(f"질환 검색 (Orphanet 멘델 유전 질환 {len(DISEASES):,}개, 글자를 입력하면 찾아 줍니다)",
                 calc.disease_options(DISEASES), key="disease_pick", on_change=apply_disease)
c1, c2 = st.columns(2)
with c1:
    st.selectbox("유전 형태", list(g.MODES), key="mode",
                 format_func=lambda m: f"{g.MODE_NAMES[m]} ({m})")
with c2:
    st.text_input("질환 이름 (선택)", key="disease")
mode = st.session_state["mode"]
picked = DISEASE_BY_LABEL.get(st.session_state["disease_pick"])
if picked:
    st.caption(calc.disease_note(picked))
    if picked["inheritance"] != mode:
        st.warning(f"고른 질환은 Orphanet에서 {g.MODE_NAMES[picked['inheritance']]}으로 분류되어 있는데, "
                   f"유전 형태를 {g.MODE_NAMES[mode]}으로 바꾸었습니다.")

# 2. 가계도
st.subheader("2. 가계도")
gp_cols = st.columns(4)
for col, role in zip(gp_cols, g.GRANDPARENT_ROLES):
    with col:
        person_input(role, mode)
st.markdown("---")
p_cols = st.columns(4)
for col, role in zip((p_cols[0], p_cols[2]), ("father", "mother")):
    with col:
        person_input(role, mode)

choices = {r: (st.session_state[f"{r}_ph"], st.session_state[f"{r}_gt"]) for r in g.ROLES}
people = calc.build_people(choices)

# 3. 결과
st.subheader("3. 결과")
try:
    result = g.calc_risk(mode, people)
except ValueError as e:
    st.error(f"계산할 수 없습니다: {calc.korean_message(str(e))}")
    st.stop()

for col, key, label in zip(st.columns(3), ("son", "daughter", "any"),
                            ("아들 발병 확률", "딸 발병 확률", "성별 미정 (1:1 가정)")):
    with col:
        st.metric(label, calc.short_range(result[key]))      # 큰 숫자는 짧게
        st.caption(g.range_text(result[key]))                # 정확한 값(분수)은 아래 작은 글씨로
if result["carrier"] is not None:
    st.write(f"보인자(환자는 아니지만 병원성 유전자를 가진 자녀)일 확률: **{g.range_text(result['carrier'])}**")

reason = calc.range_reason(mode, result)
if reason:
    st.info(reason)

st.markdown("**자녀 상태 분포** (아들·딸 각각, 붉은색 = 환자, 주황색 = 보인자, 회색 = 정상)")
fig = pr.plot_child_outcome(result)
st.pyplot(fig)
plt.close(fig)

# 4. 계산 과정
with st.expander("계산 과정 보기"):
    st.markdown(f"**① 가능한 조부모 유전자형 조합: {result['n_scenarios']}가지**  \n"
                "조부모마다 표현형·검사 결과와 맞는 유전자형을 모두 나열하고, 조합마다 아래를 계산합니다.")
    rows = calc.scenario_rows(mode, result)
    st.dataframe(rows)
    if result["n_scenarios"] > len(rows):
        st.caption(f"앞의 {len(rows)}가지만 표시했습니다.")

    st.markdown("**② 퍼넷 사각형** (첫 번째 조합에서 가능성이 큰 부모 유전자형 순서)")
    for f_gt, m_gt, p in calc.parent_pairs(result):
        cols, table_rows = calc.punnett(mode, f_gt, m_gt)
        st.markdown(f"아버지 **{g.format_genotype(mode, f_gt)}** × 어머니 **{g.format_genotype(mode, m_gt)}** "
                    f"(이 부모 조합일 확률 {g.prob_text(p)})")
        st.table([{"어머니 \\ 아버지": m_label, **dict(zip(cols, cells))} for m_label, cells in table_rows])

# 5. 내려받기
csv_text = calc.result_csv(mode, st.session_state["disease"], people)
st.download_button("결과 CSV 내려받기", data=csv_text.encode("utf-8-sig"),
                   file_name="mendel_risk_result.csv", mime="text/csv")

st.divider()
st.caption("계산 방법과 검증 결과: GitHub 저장소의 SPEC.md, README.md 참고. "
           "실제 가계도 예시 출처: data/real/SOURCES.md. "
           "질환 목록: Orphanet/Orphadata 'Natural history of rare diseases' (CC BY 4.0)")
