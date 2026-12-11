"""app.py — 멘델 유전병 발병 확률 웹 계산기 (Streamlit)

실행:  python -m streamlit run app.py
       (vibe_coding 폴더에서 실행하면 브라우저가 자동으로 열린다)

계산은 genetics.py, 화면에 보여 줄 표와 문장은 calculator.py, 가계도 기호·분포 표는 pedigree_view.py,
내려받는 결과 그림(PNG)은 result_image.py가 맡고 이 파일은 그것들을 화면에 배치만 한다.
"""

import streamlit as st

import calculator as calc
import genetics as g
import pedigree_view as pv
import prepare_diseases as pdz
import result_image as ri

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


def dark_theme():
    """지금 화면이 어두운 테마인지 (확인할 수 없으면 밝은 테마로 본다)."""
    try:
        return st.context.theme.type == "dark"
    except Exception:
        return False


INK = pv.INK_DARK if dark_theme() else pv.INK_LIGHT     # 가계도 선·기호 색


def person_card(role, mode):
    """가계도의 한 사람 카드: 왼쪽 가계도 기호, 오른쪽 이름과 입력 칸 2개(표현형, 유전자 검사 결과)."""
    options = calc.genotype_options(mode, role)
    if st.session_state.get(f"{role}_gt") not in options:      # 유전 형태를 바꾸면 검사 결과를 초기화
        st.session_state[f"{role}_gt"] = calc.NO_TEST
    genotype = st.session_state[f"{role}_gt"]
    with st.container(border=True):
        left, right = st.columns([0.32, 1], vertical_alignment="center", gap="small")
        with left:
            st.html(pv.symbol_img(mode, g.SEX_OF_ROLE[role], st.session_state[f"{role}_ph"],
                                  "" if genotype == calc.NO_TEST else genotype, INK))
        with right:
            st.markdown(f"**{calc.ROLE_LABELS[role]}**")
            st.selectbox("표현형", PHENOTYPE_ORDER, key=f"{role}_ph", label_visibility="collapsed",
                         format_func=lambda p: calc.PHENOTYPE_LABELS[p])
            st.selectbox("유전자 검사 결과", options, key=f"{role}_gt", label_visibility="collapsed")


def child_card(result):
    """맨 아래 '자녀'(앞으로 태어날 아이) 카드: 마름모 기호와 아들·딸 발병 확률."""
    with st.container(border=True):
        left, right = st.columns([0.32, 1], vertical_alignment="center", gap="small")
        with left:
            st.html(pv.child_img(INK))
        with right:
            st.markdown("**자녀**")
            if result is None:
                st.markdown(":red[**계산할 수 없음**] (멘델 모순)")
            else:
                st.markdown(f":red[**아들 {calc.percent_range(result['son'])}**]  \n"
                            f":red[**딸 {calc.percent_range(result['daughter'])}**]")


def pedigree_form(mode, result):
    """가계도 모양으로 배치한 입력 화면.

        친가 [친할아버지][친할머니]   외가 [외할아버지][외할머니]
                   └──┬──┘                    └──┬──┘
                   [아버지]                    [어머니]
                        └─────────┬─────────┘
                                [자녀]
    """
    side = st.columns(2)
    side[0].markdown("<div style='text-align:center;opacity:.75'>친가</div>", unsafe_allow_html=True)
    side[1].markdown("<div style='text-align:center;opacity:.75'>외가</div>", unsafe_allow_html=True)
    for col, role in zip(st.columns(4), g.GRANDPARENT_ROLES):          # 1세대: 조부모 4명
        with col:
            person_card(role, mode)
    st.html(pv.connector_img([(12.5, 37.5, 25), (62.5, 87.5, 75)], INK))   # 조부모 → 아버지, 어머니
    cols = st.columns([1, 2, 2, 2, 1])                                  # 2세대: 가운데가 25%, 75% 위치
    with cols[1]:
        person_card("father", mode)
    with cols[3]:
        person_card("mother", mode)
    st.html(pv.connector_img([(25, 75, 50)], INK))                     # 부모 → 자녀
    with st.columns([3, 2, 3])[1]:                                      # 3세대: 자녀 (가운데)
        child_card(result)
    st.caption("□ 남성 · ○ 여성 · ◇ 자녀 · 칠한 기호 = 환자 · 가운데 점 = 보인자(검사로 확인) · ? = 상태 모름")


# ---------------------------------------------------------------------------
# 화면
# ---------------------------------------------------------------------------

st.set_page_config(page_title="멘델 유전병 발병 확률 계산기", layout="wide")
init_state()
# 표 오른쪽 위의 기본 검색 도구는 대소문자를 구분하지 못해 숨기고, 대신 '유전자형으로 찾기' 칸을 쓴다
st.html("<style>[data-testid='stElementToolbar']{display:none}</style>")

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
                "- 가계도의 각 사람 카드에서 위 칸은 표현형(환자 / 정상 / 모름), "
                "아래 칸은 유전자 검사 결과입니다\n"
                "- 유전자 검사 결과는 아는 경우에만 고릅니다\n"
                "- 조부모 정보가 없으면 '모름'으로 두면 됩니다\n"
                "- 고른 내용에 따라 가계도 기호와 자녀 확률이 바로 바뀝니다\n"
                "- 가계도의 '자녀'는 앞으로 태어날 아이입니다. 이미 태어난 자녀 정보는 계산에 반영하지 않습니다")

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

# 2. 가계도 (입력 칸이 붙은 가계도. 자녀 카드에 결과를 보여 주려고 먼저 계산한다)
st.subheader("2. 가계도")
for role in g.ROLES:                                  # 유전 형태가 바뀌어 검사 결과가 맞지 않으면 초기화
    if st.session_state.get(f"{role}_gt") not in calc.genotype_options(mode, role):
        st.session_state[f"{role}_gt"] = calc.NO_TEST
choices = {r: (st.session_state[f"{r}_ph"], st.session_state[f"{r}_gt"]) for r in g.ROLES}
people = calc.build_people(choices)
try:
    result, error = g.calc_risk(mode, people), None
except ValueError as e:
    result, error = None, e
pedigree_form(mode, result)

# 3. 결과
st.subheader("3. 결과")
if error is not None:
    st.error(f"계산할 수 없습니다: {calc.korean_message(str(error))}")
    st.stop()

for col, (key, label) in zip(st.columns(2), (("son", "아들 발병 확률"), ("daughter", "딸 발병 확률"))):
    with col:
        st.metric(label, calc.percent_range(result[key]))    # 큰 숫자는 백분율
        st.caption(g.range_text(result[key]))                # 정확한 값(소수·분수)은 아래 작은 글씨로

reason = calc.range_reason(mode, result)
if reason:
    st.info(reason)

st.markdown("**자녀 상태별 확률**")
st.html(pv.outcome_table_html(result))
notes = calc.table_notes(result)               # 보인자 칸이 있으면 보인자 설명, 범위면 범위 설명
if notes:
    st.caption("  \n".join(notes))

# 4. 계산 과정
with st.expander("계산 과정 보기"):
    st.markdown(f"**① 가능한 조부모 유전자형 조합: {result['n_scenarios']}가지**  \n"
                "조부모마다 표현형·검사 결과와 맞는 유전자형을 모두 나열하고, 조합마다 아래를 계산합니다.")
    query = st.text_input("유전자형으로 찾기 (대소문자 구분: DD와 Dd는 다름)", key="scenario_query",
                          placeholder="예: DD, Aa, XAXa")
    all_rows = calc.scenario_rows(mode, result, limit=None)
    rows = calc.filter_rows(all_rows, query)
    if query.strip():
        st.caption(f"'{query.strip()}'이(가) 들어 있는 조합: {len(rows)}가지 / 전체 {len(all_rows)}가지")
    st.dataframe(rows[:30])
    if len(rows) > 30:
        st.caption("앞의 30가지만 표시했습니다.")

    st.markdown("**② 퍼넷 사각형** (첫 번째 조합에서 가능성이 큰 부모 유전자형 순서)")
    for f_gt, m_gt, p in calc.parent_pairs(result):
        cols, table_rows = calc.punnett(mode, f_gt, m_gt)
        st.markdown(f"아버지 **{g.format_genotype(mode, f_gt)}** × 어머니 **{g.format_genotype(mode, m_gt)}** "
                    f"(이 부모 조합일 확률 {g.prob_text(p)})")
        st.table([{"어머니 \\ 아버지": m_label, **dict(zip(cols, cells))} for m_label, cells in table_rows])

# 5. 내려받기
csv_text = calc.result_csv(mode, st.session_state["disease"], people)
png_bytes = ri.result_png(mode, st.session_state["disease"], people, result)
d1, d2, _ = st.columns([1, 1, 3])
d1.download_button("결과 CSV 내려받기", data=csv_text.encode("utf-8-sig"),
                   file_name="mendel_risk_result.csv", mime="text/csv")
d2.download_button("결과 그림(PNG) 내려받기", data=png_bytes,
                   file_name="mendel_risk_result.png", mime="image/png")

st.divider()
st.caption("계산 방법과 검증 결과: GitHub 저장소의 SPEC.md, README.md 참고. "
           "실제 가계도 예시 출처: data/real/SOURCES.md. "
           "질환 목록: Orphanet/Orphadata 'Natural history of rare diseases' (CC BY 4.0)")
