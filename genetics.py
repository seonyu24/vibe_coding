"""genetics.py — 멘델 유전 계산 엔진 (v2)

최대 3세대(조부모·부모) 가계도와 유전 형태로 자녀의 발병 확률을 계산한다.
가정: 멘델 유전 100%, 침투도 100%, 돌연변이 없음. 실제 진단 근거로 사용할 수 없다.

유전자형은 '대립유전자 토큰 2개의 정렬된 튜플'로 표현한다 (SPEC.md 2절).
  상염색체(AR, AD) : "N"(정상), "M"(병원성)          예) Aa  -> ("M", "N")
  X-연관(XLR, XLD) : "XN", "XM", "Y"                  예) XaY -> ("XM", "Y")
  Y-연관(YL)       : "X", "YN", "YM"                  예) XY* -> ("X", "YM")
이렇게 하면 생식세포 조합 함수 하나(cross)로 다섯 가지 형태를 모두 계산할 수 있다.

확률은 fractions.Fraction(분수)으로 계산해 1/3, 2/3 같은 값이 정확하게 유지된다.
"""

from fractions import Fraction
from itertools import product

# ---------------------------------------------------------------------------
# 기본 정보
# ---------------------------------------------------------------------------

MODES = ("AR", "AD", "XLR", "XLD", "YL")

MODE_NAMES = {
    "AR": "상염색체 열성",
    "AD": "상염색체 우성",
    "XLR": "X-연관 열성",
    "XLD": "X-연관 우성",
    "YL": "Y-연관",
}

RECESSIVE_MODES = ("AR", "XLR")   # 보인자가 존재하는 형태

ROLES = (
    "paternal_grandfather", "paternal_grandmother",
    "maternal_grandfather", "maternal_grandmother",
    "father", "mother",
)

GRANDPARENT_ROLES = ROLES[:4]

SEX_OF_ROLE = {
    "paternal_grandfather": "M", "paternal_grandmother": "F",
    "maternal_grandfather": "M", "maternal_grandmother": "F",
    "father": "M", "mother": "F",
}

PHENOTYPES = ("affected", "unaffected", "unknown")

# (형태, 성별) -> 가능한 모든 유전자형
_GENOTYPES = {
    ("AR", "M"): [("N", "N"), ("M", "N"), ("M", "M")],
    ("AR", "F"): [("N", "N"), ("M", "N"), ("M", "M")],
    ("AD", "M"): [("N", "N"), ("M", "N"), ("M", "M")],
    ("AD", "F"): [("N", "N"), ("M", "N"), ("M", "M")],
    ("XLR", "M"): [("XN", "Y"), ("XM", "Y")],
    ("XLR", "F"): [("XN", "XN"), ("XM", "XN"), ("XM", "XM")],
    ("XLD", "M"): [("XN", "Y"), ("XM", "Y")],
    ("XLD", "F"): [("XN", "XN"), ("XM", "XN"), ("XM", "XM")],
    ("YL", "M"): [("X", "YN"), ("X", "YM")],
    ("YL", "F"): [("X", "X")],
}

# 형태별 표기: 내부 유전자형 <-> 사람이 읽는 글자
_TEXT = {
    "AR": {("N", "N"): "AA", ("M", "N"): "Aa", ("M", "M"): "aa"},
    "AD": {("N", "N"): "dd", ("M", "N"): "Dd", ("M", "M"): "DD"},
    "XLR": {("XN", "XN"): "XAXA", ("XM", "XN"): "XAXa", ("XM", "XM"): "XaXa",
            ("XN", "Y"): "XAY", ("XM", "Y"): "XaY"},
    "XLD": {("XN", "XN"): "XdXd", ("XM", "XN"): "XDXd", ("XM", "XM"): "XDXD",
            ("XN", "Y"): "XdY", ("XM", "Y"): "XDY"},
    "YL": {("X", "X"): "XX", ("X", "YN"): "XY", ("X", "YM"): "XY*"},
}


def _check_mode(mode):
    if mode not in MODES:
        raise ValueError(f"알 수 없는 유전 형태: {mode!r} (가능한 값: {', '.join(MODES)})")


def _check_sex(sex):
    if sex not in ("M", "F"):
        raise ValueError(f"성별은 'M' 또는 'F'여야 합니다: {sex!r}")


# ---------------------------------------------------------------------------
# 유전자형과 표현형
# ---------------------------------------------------------------------------

def all_genotypes(mode, sex):
    """(형태, 성별)에서 가능한 모든 유전자형 목록을 반환한다.

    예) all_genotypes("XLR", "M") -> [("XN", "Y"), ("XM", "Y")]
    """
    _check_mode(mode)
    _check_sex(sex)
    return list(_GENOTYPES[(mode, sex)])


def is_affected(mode, gt):
    """침투도 100% 가정에서 그 유전자형이 환자인지 판정한다.

    - 병원성 변이를 실을 수 있는 염색체의 토큰만 본다
      (X-연관에서는 Y를, Y-연관에서는 X를 뺀다).
    - 열성(AR, XLR): 그 토큰이 모두 병원성이면 환자
    - 우성(AD, XLD)과 Y-연관: 하나라도 병원성이면 환자
    """
    _check_mode(mode)
    relevant = [t for t in gt if t not in ("X", "Y")]
    if not relevant:            # Y-연관의 여성 (XX)
        return False
    mutant = [t.endswith("M") for t in relevant]
    if mode in RECESSIVE_MODES:
        return all(mutant)
    return any(mutant)


def is_carrier(mode, gt):
    """보인자(환자가 아니지만 병원성 대립유전자를 가진 사람)인지 판정한다. 열성 형태에서만 True가 될 수 있다."""
    _check_mode(mode)
    if mode not in RECESSIVE_MODES:
        return False
    has_mutant = any(t.endswith("M") for t in gt)
    return has_mutant and not is_affected(mode, gt)


def format_genotype(mode, gt):
    """내부 유전자형을 표기 글자로 바꾼다. 예) ("AR", ("M", "N")) -> "Aa" """
    _check_mode(mode)
    try:
        return _TEXT[mode][tuple(gt)]
    except KeyError:
        raise ValueError(f"{mode}에 없는 유전자형입니다: {gt!r}") from None


def parse_genotype(mode, sex, text):
    """표기 글자를 내부 유전자형으로 바꾼다. 성별에 맞지 않거나 잘못된 표기면 ValueError.

    예) parse_genotype("XLR", "M", "XaY") -> ("XM", "Y")
    """
    _check_mode(mode)
    _check_sex(sex)
    text = text.strip()
    for gt in _GENOTYPES[(mode, sex)]:
        if _TEXT[mode][gt] == text:
            return gt
    allowed = ", ".join(_TEXT[mode][gt] for gt in _GENOTYPES[(mode, sex)])
    who = "남성" if sex == "M" else "여성"
    raise ValueError(f"{mode} {who}의 유전자형 표기가 아닙니다: {text!r} (가능한 값: {allowed})")


def candidates(mode, sex, phenotype, genotype_text=""):
    """[계산 1단계] 표현형과 검사 결과에 맞는 유전자형 후보만 남긴다.

    - phenotype: "affected", "unaffected", "unknown"
    - genotype_text: 검사 결과 표기(없으면 빈 문자열)
    빈 리스트를 반환하면 그 사람의 입력 자체가 모순이라는 뜻이다
    (예: Y-연관에서 여성 환자, 우성에서 'unaffected'인데 검사 결과가 Dd).
    """
    _check_mode(mode)
    _check_sex(sex)
    if phenotype not in PHENOTYPES:
        raise ValueError(f"표현형은 {', '.join(PHENOTYPES)} 중 하나여야 합니다: {phenotype!r}")

    result = all_genotypes(mode, sex)
    if phenotype != "unknown":
        want_affected = (phenotype == "affected")
        result = [gt for gt in result if is_affected(mode, gt) == want_affected]
    if genotype_text and genotype_text.strip():
        tested = parse_genotype(mode, sex, genotype_text)
        result = [gt for gt in result if gt == tested]
    return result


# ---------------------------------------------------------------------------
# 분리 법칙과 교배
# ---------------------------------------------------------------------------

def gametes(gt):
    """분리 법칙: 대립유전자 두 개가 생식세포로 각각 1/2씩 나뉘어 들어간다."""
    result = {}
    for token in gt:
        result[token] = result.get(token, Fraction(0)) + Fraction(1, 2)
    return result


def _is_y_token(token):
    return token.startswith("Y")


def cross(mode, father_gt, mother_gt):
    """아버지와 어머니를 교배해 자녀의 (성별, 유전자형)별 확률을 반환한다. 확률의 합은 1.

    - 상염색체 형태: 성별은 유전자형과 상관없이 아들 1/2, 딸 1/2
    - 성염색체 형태: 아버지가 Y 계열 토큰을 주면 아들, X 계열을 주면 딸
    """
    _check_mode(mode)
    result = {}
    for f_token, f_p in gametes(father_gt).items():
        for m_token, m_p in gametes(mother_gt).items():
            child = tuple(sorted((f_token, m_token)))
            p = f_p * m_p
            if mode in ("AR", "AD"):
                pairs = [("M", p / 2), ("F", p / 2)]
            else:
                pairs = [("M" if _is_y_token(f_token) else "F", p)]
            for sex, sp in pairs:
                key = (sex, child)
                result[key] = result.get(key, Fraction(0)) + sp
    return result


def parent_distribution(mode, sex, cands, gf_gt, gm_gt):
    """[계산 3단계] 조부모 유전자형이 정해졌을 때 부모 유전자형의 조건부 확률 분포.

    조부모를 교배해 부모 성별의 자녀만 남기고, 부모의 후보(cands)에 없는 유전자형은 지운 뒤
    합이 1이 되도록 다시 나눈다. 가능한 유전자형이 없으면 None (그 조부모 조합은 불가능).

    예) AR, 조부모 Aa x Aa, 부모가 정상 -> {AA: 1/3, Aa: 2/3}
    """
    children = cross(mode, gf_gt, gm_gt)
    kept = {}
    for (child_sex, gt), p in children.items():
        if child_sex == sex and gt in cands:
            kept[gt] = kept.get(gt, Fraction(0)) + p
    total = sum(kept.values())
    if total == 0:
        return None
    return {gt: p / total for gt, p in kept.items()}


def child_outcome(mode, father_dist, mother_dist):
    """[계산 4단계] 부모 분포로 아들·딸 각각의 환자/보인자/정상 확률을 구한다.

    반환: {"son": {"affected": p, "carrier": p, "unaffected": p}, "daughter": {...}}
    (각 성별 안에서의 확률이므로 세 값의 합이 1. 'unaffected'는 보인자가 아닌 정상)
    """
    totals = {"M": Fraction(0), "F": Fraction(0)}
    counts = {s: {"affected": Fraction(0), "carrier": Fraction(0), "unaffected": Fraction(0)}
              for s in ("M", "F")}
    for f_gt, f_p in father_dist.items():
        for m_gt, m_p in mother_dist.items():
            for (sex, gt), p in cross(mode, f_gt, m_gt).items():
                w = f_p * m_p * p
                totals[sex] += w
                if is_affected(mode, gt):
                    counts[sex]["affected"] += w
                elif is_carrier(mode, gt):
                    counts[sex]["carrier"] += w
                else:
                    counts[sex]["unaffected"] += w
    result = {}
    for sex, name in (("M", "son"), ("F", "daughter")):
        result[name] = {k: v / totals[sex] for k, v in counts[sex].items()}
    return result


# ---------------------------------------------------------------------------
# 전체 계산
# ---------------------------------------------------------------------------

def _min_max(values):
    return (min(values), max(values))


def calc_risk(mode, people):
    """[계산 5~6단계] 가계도 전체로 자녀 발병 확률의 범위를 계산한다.

    - mode: "AR", "AD", "XLR", "XLD", "YL"
    - people: {role: (phenotype, genotype_text)} — 6개 역할 모두 필요

    조부모 4명은 '정해져 있지만 모르는 값'으로 보고 가능한 조합을 모두 나열한다.
    조합마다 부모 분포(조건부 확률)와 자녀 확률을 계산하고, 그 최솟값과 최댓값을 범위로 낸다.

    반환 dict
      son, daughter, any : 발병 확률 (최소, 최대). any = (아들 + 딸) / 2
      carrier            : 성별 미정 자녀가 보인자일 확률 (최소, 최대). 우성·Y-연관은 None
      n_scenarios        : 가능한 조부모 조합 수
      scenarios          : 조합별 계산 과정 (웹 화면의 '계산 과정 보기'용)

    입력이 멘델 법칙과 모순되면 ValueError.
    """
    _check_mode(mode)
    missing = [r for r in ROLES if r not in people]
    if missing:
        raise ValueError(f"역할 정보가 없습니다: {', '.join(missing)}")

    # 1단계: 사람마다 후보 유전자형
    cands = {}
    for role in ROLES:
        phenotype, genotype_text = people[role]
        c = candidates(mode, SEX_OF_ROLE[role], phenotype, genotype_text)
        if not c:
            raise ValueError(f"{role}: 표현형({phenotype})과 유전자형({genotype_text or '미검사'})이 "
                             f"{MODE_NAMES[mode]} 규칙에 맞지 않습니다.")
        cands[role] = c

    # 2~4단계: 조부모 조합마다 계산
    scenarios = []
    for pgf, pgm, mgf, mgm in product(*(cands[r] for r in GRANDPARENT_ROLES)):
        father_dist = parent_distribution(mode, "M", cands["father"], pgf, pgm)
        mother_dist = parent_distribution(mode, "F", cands["mother"], mgf, mgm)
        if father_dist is None or mother_dist is None:
            continue    # 이 조부모 조합에서는 부모가 입력처럼 태어날 수 없음
        outcome = child_outcome(mode, father_dist, mother_dist)
        scenarios.append({
            "grandparents": dict(zip(GRANDPARENT_ROLES, (pgf, pgm, mgf, mgm))),
            "father_dist": father_dist,
            "mother_dist": mother_dist,
            "outcome": outcome,
        })

    # 6단계: 모순 검사
    if not scenarios:
        raise ValueError("멘델 법칙과 모순됩니다: 조부모의 어떤 유전자형 조합으로도 "
                         "부모의 상태가 나올 수 없습니다.")

    # 5단계: 범위
    son = [s["outcome"]["son"]["affected"] for s in scenarios]
    daughter = [s["outcome"]["daughter"]["affected"] for s in scenarios]
    any_child = [(a + b) / 2 for a, b in zip(son, daughter)]
    result = {
        "mode": mode,
        "son": _min_max(son),
        "daughter": _min_max(daughter),
        "any": _min_max(any_child),
        "carrier": None,
        "n_scenarios": len(scenarios),
        "scenarios": scenarios,
    }
    if mode in RECESSIVE_MODES:
        carrier = [(s["outcome"]["son"]["carrier"] + s["outcome"]["daughter"]["carrier"]) / 2
                   for s in scenarios]
        result["carrier"] = _min_max(carrier)
    return result


def prob_text(p):
    """확률을 '소수 (분수)' 문자열로. 예) Fraction(1, 9) -> '0.1111 (1/9)' """
    p = Fraction(p)
    if p.denominator == 1:
        return f"{float(p):.1f}"
    return f"{float(p):.4f} ({p.numerator}/{p.denominator})"


def range_text(rng):
    """(최소, 최대) 범위를 문자열로. 두 값이 같으면 한 값만 쓴다."""
    lo, hi = rng
    if lo == hi:
        return prob_text(lo)
    return f"{prob_text(lo)} ~ {prob_text(hi)}"
