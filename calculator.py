"""calculator.py — 웹 계산기(app.py)가 쓰는 보조 함수

화면(Streamlit) 코드와 분리해 두어서, Streamlit 없이도 단위 테스트로 검증할 수 있다.
  - 화면에 보여 줄 한글 이름표
  - 사용자가 고른 값을 genetics.calc_risk 입력으로 바꾸기
  - 범위가 생긴 이유, 조부모 조합 표, 퍼넷 사각형 만들기
  - 결과 CSV 문자열 만들기
  - data/real, data/test의 가계도를 예시로 불러오기
"""

import csv
import io
import os

import genetics as g
import run_pipeline as rp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXAMPLE_FOLDERS = (
    ("실제 논문 가계도", os.path.join(BASE_DIR, "data", "real")),
    ("손계산 테스트 케이스", os.path.join(BASE_DIR, "data", "test")),
)

ROLE_LABELS = {
    "paternal_grandfather": "친할아버지",
    "paternal_grandmother": "친할머니",
    "maternal_grandfather": "외할아버지",
    "maternal_grandmother": "외할머니",
    "father": "아버지",
    "mother": "어머니",
}

PHENOTYPE_LABELS = {"unknown": "모름", "affected": "환자", "unaffected": "정상"}

NO_TEST = "검사 안 함"

# 생식세포(대립유전자 토큰)를 화면에 보여 줄 글자
_GAMETE_TEXT = {
    "AR": {"N": "A", "M": "a"},
    "AD": {"N": "d", "M": "D"},
    "XLR": {"XN": "X(A)", "XM": "X(a)", "Y": "Y"},
    "XLD": {"XN": "X(d)", "XM": "X(D)", "Y": "Y"},
    "YL": {"X": "X", "YN": "Y", "YM": "Y*"},
}


# ---------------------------------------------------------------------------
# 입력
# ---------------------------------------------------------------------------

def genotype_options(mode, role):
    """그 사람이 고를 수 있는 검사 결과 목록. 맨 앞은 '검사 안 함'."""
    sex = g.SEX_OF_ROLE[role]
    return [NO_TEST] + [g.format_genotype(mode, gt) for gt in g.all_genotypes(mode, sex)]


def build_people(choices):
    """화면에서 고른 값 {role: (phenotype, 검사 결과 글자)}를 calc_risk 입력으로 바꾼다.
    '검사 안 함'은 빈 문자열이 된다."""
    people = {}
    for role in g.ROLES:
        phenotype, genotype = choices.get(role, ("unknown", NO_TEST))
        people[role] = (phenotype, "" if genotype in (NO_TEST, None) else genotype)
    return people


# ---------------------------------------------------------------------------
# 결과 설명
# ---------------------------------------------------------------------------

def dist_text(mode, dist):
    """부모 유전자형 분포를 글자로. 예) {AA: 1/3, Aa: 2/3} -> 'AA 1/3, Aa 2/3'"""
    parts = []
    for gt in g.all_genotypes(mode, "M") + g.all_genotypes(mode, "F"):
        if gt in dist:
            p = dist[gt]
            p_text = "1" if p == 1 else f"{p.numerator}/{p.denominator}"
            parts.append(f"{g.format_genotype(mode, gt)} {p_text}")
    return ", ".join(dict.fromkeys(parts))


def uncertain_parents(result):
    """조부모 조합에 따라 분포가 달라지는 부모 역할 목록 (= 범위가 생긴 원인).
    조부모 정보만으로 그 부모의 유전자형 확률을 하나로 정할 수 없다는 뜻이다."""
    roles = []
    for key, role in (("father_dist", "father"), ("mother_dist", "mother")):
        first = result["scenarios"][0][key]
        if any(s[key] != first for s in result["scenarios"][1:]):
            roles.append(role)
    return roles


def range_reason(mode, result):
    """결과가 범위일 때 보여 줄 설명 문장. 범위가 아니면 빈 문자열."""
    if all(lo == hi for lo, hi in (result["son"], result["daughter"], result["any"])):
        return ""
    roles = uncertain_parents(result)
    names = ", ".join(ROLE_LABELS[r] for r in roles) or "조부모"
    return (f"{names}의 유전자형을 하나의 확률로 정할 수 없어서(검사 결과나 조부모 정보 부족) "
            f"가능한 경우 {result['n_scenarios']}가지 중 가장 낮은 값과 가장 높은 값을 범위로 보여 줍니다.")


def scenario_rows(mode, result, limit=30):
    """'계산 과정 보기'의 조부모 조합 표. 한 줄 = 조부모 유전자형 조합 하나."""
    rows = []
    for s in result["scenarios"][:limit]:
        row = {ROLE_LABELS[r]: g.format_genotype(mode, gt) for r, gt in s["grandparents"].items()}
        row["아버지 (추정)"] = dist_text(mode, s["father_dist"])
        row["어머니 (추정)"] = dist_text(mode, s["mother_dist"])
        row["아들 발병"] = g.prob_text(s["outcome"]["son"]["affected"])
        row["딸 발병"] = g.prob_text(s["outcome"]["daughter"]["affected"])
        rows.append(row)
    return rows


def parent_pairs(result, limit=4):
    """첫 번째 조부모 조합에서 (아버지 유전자형, 어머니 유전자형, 확률)을 확률이 큰 순서로."""
    s = result["scenarios"][0]
    pairs = [(f, m, fp * mp) for f, fp in s["father_dist"].items() for m, mp in s["mother_dist"].items()]
    pairs.sort(key=lambda x: -x[2])
    return pairs[:limit]


def punnett(mode, father_gt, mother_gt):
    """퍼넷 사각형. 반환: (아버지 생식세포 글자 목록, [(어머니 생식세포 글자, [칸 글자, ...]), ...])
    칸에는 자녀 유전자형과 환자/보인자 표시를 쓴다."""
    gt_names = _GAMETE_TEXT[mode]
    cols = [gt_names[t] for t in father_gt]
    rows = []
    for m in mother_gt:
        cells = []
        for f in father_gt:
            child = tuple(sorted((f, m)))
            text = g.format_genotype(mode, child)
            if g.is_affected(mode, child):
                text += " (환자)"
            elif g.is_carrier(mode, child):
                text += " (보인자)"
            cells.append(text)
        rows.append((gt_names[m], cells))
    return cols, rows


def short_range(rng):
    """결과 칸의 큰 숫자용 짧은 표기. 예) (0, 1/4) -> '0.00 ~ 0.25', (1/9, 1/9) -> '0.11'"""
    lo, hi = rng
    if lo == hi:
        return f"{float(lo):.2f}"
    return f"{float(lo):.2f} ~ {float(hi):.2f}"


def korean_message(message):
    """오류 메시지 속 영어 역할·표현형 이름을 한글로 바꾼다.
    (긴 이름부터 바꿔야 'paternal_grandfather' 안의 'father'가 먼저 바뀌지 않는다)"""
    for role in sorted(ROLE_LABELS, key=len, reverse=True):
        message = message.replace(role, ROLE_LABELS[role])
    for word in ("unaffected", "affected", "unknown"):      # unaffected를 affected보다 먼저
        message = message.replace(f"({word})", f"({PHENOTYPE_LABELS[word]})")
    return message


# ---------------------------------------------------------------------------
# 결과 CSV
# ---------------------------------------------------------------------------

def result_csv(mode, disease, people, case_id="web_input"):
    """웹 입력 하나를 요약 CSV(run_pipeline과 같은 열) 문자열로 만든다. 모순이면 ValueError."""
    row = rp.analyze_case({"inheritance": mode, "disease": disease, "people": people})
    row["case_id"] = case_id
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=rp.SUMMARY_COLUMNS)
    w.writeheader()
    w.writerow(row)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Orphanet 질환 목록 (data/diseases.csv)
# ---------------------------------------------------------------------------

DISEASE_NONE = "직접 선택 (아래에서 유전 형태 고르기)"

# 이 발병 시기가 있으면 '늦게 나타날 수 있음' 안내를 붙인다
LATE_ONSET = ("Adolescent", "Adult", "Elderly", "All ages")


def disease_label(row):
    """질환 검색 목록에 보일 글자. 예) 'Cystic fibrosis (AR)'"""
    return f"{row['name']} ({row['inheritance']})"


def disease_options(rows):
    """검색 목록: 맨 앞은 '직접 선택', 나머지는 질환 이름순."""
    return [DISEASE_NONE] + [disease_label(r) for r in rows]


def disease_note(row):
    """고른 질환의 출처·발병 시기 안내 문장."""
    onset = row.get("age_of_onset") or "정보 없음"
    note = (f"ORPHA:{row['orphacode']} · 유전 형태 {g.MODE_NAMES[row['inheritance']]} · 평균 발병 시기: {onset} "
            f"(출처: Orphanet, CC BY 4.0)")
    if any(word in onset for word in LATE_ONSET):
        note += " — 청소년기 이후에 나타날 수 있어, 아직 증상이 없는 가족도 실제로는 환자일 수 있습니다."
    return note


# ---------------------------------------------------------------------------
# 예시 불러오기
# ---------------------------------------------------------------------------

def example_cases():
    """[(표시 이름, 파일 경로)] — data/real과 data/test의 입력 파일."""
    items = []
    for group, folder in EXAMPLE_FOLDERS:
        if not os.path.isdir(folder):
            continue
        for path in rp.find_input_files(folder):
            name = os.path.splitext(os.path.basename(path))[0]
            items.append((f"[{group}] {name}", path))
    return items


def load_example(path):
    """예시 파일을 읽어 (형태, 질환, {role: (phenotype, 검사 결과 글자)})로 돌려준다."""
    case = rp.read_case(path)
    choices = {}
    for role in g.ROLES:
        phenotype, genotype = case["people"].get(role, ("unknown", ""))
        choices[role] = (phenotype, genotype or NO_TEST)
    return case["inheritance"], case["disease"], choices
