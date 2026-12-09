"""verify_all.py — 입력 조합 전수 검사 (대량 데이터 ①)

유전 형태마다 6명(조부모 4명 + 부모 2명)의 입력을 '가능한 모든 조합'으로 만들고,
genetics.calc_risk의 결과를 **따로 짠 단순 계산(reference_risk)** 과 하나하나 비교한다.

한 사람의 입력 선택지
  - 표현형만 아는 경우 3가지: affected / unaffected / unknown (검사 결과 없음)
  - 검사 결과까지 아는 경우: 그 성별의 유전자형마다 1가지 (표현형은 유전자형에 맞게)
  예) 상염색체 열성: 3 + 3 = 6가지 -> 6명이면 6^6 = 46,656가지 입력

독립 계산(reference_risk)은 genetics.py의 함수를 쓰지 않는다.
  - 유전자형을 "Aa", "XaY" 같은 글자 그대로 다루고,
  - 환자·보인자 여부를 형태별 표(AFFECTED, CARRIER)로 직접 적어 두고,
  - 생식세포 조합을 글자 이어 붙이기로 계산한다.
두 방법이 모든 입력에서 같은 답(같은 범위, 같은 모순 판정)을 내면 계산 엔진을 믿을 수 있다.

실행:
    python verify_all.py                # 5가지 형태 모두 (몇 분 걸림)
    python verify_all.py YL XLD         # 일부 형태만
결과: results/verify_all.csv
"""

import csv
import os
import sys
import time
from fractions import Fraction
from itertools import product

import genetics as g

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_PATH = os.path.join(BASE_DIR, "results", "verify_all.csv")

# ---------------------------------------------------------------------------
# 독립 계산 (genetics.py를 쓰지 않는다)
# ---------------------------------------------------------------------------

# 형태·성별별 유전자형 (글자 그대로)
REF_GENOTYPES = {
    "AR": {"M": ["AA", "Aa", "aa"], "F": ["AA", "Aa", "aa"]},
    "AD": {"M": ["dd", "Dd", "DD"], "F": ["dd", "Dd", "DD"]},
    "XLR": {"M": ["XAY", "XaY"], "F": ["XAXA", "XAXa", "XaXa"]},
    "XLD": {"M": ["XdY", "XDY"], "F": ["XdXd", "XDXd", "XDXD"]},
    "YL": {"M": ["XY", "XY*"], "F": ["XX"]},
}

# 환자인 유전자형 (침투도 100%)
AFFECTED = {
    "AR": {"aa"},
    "AD": {"Dd", "DD"},
    "XLR": {"XaXa", "XaY"},
    "XLD": {"XDXd", "XDXD", "XDY"},
    "YL": {"XY*"},
}

# 보인자인 유전자형 (열성만)
CARRIER = {"AR": {"Aa"}, "XLR": {"XAXa"}}


def ref_alleles(mode, text):
    """유전자형 글자를 대립유전자 두 개로 나눈다. 예) 'XAXa' -> ['XA', 'Xa'], 'XY*' -> ['X', 'Y*']"""
    if mode in ("AR", "AD"):
        return [text[0], text[1]]
    if mode in ("XLR", "XLD"):
        if text.endswith("Y"):
            return [text[:2], "Y"]
        return [text[:2], text[2:]]
    return ["X", text[1:]]          # YL: 'XX' -> ['X','X'], 'XY*' -> ['X','Y*']


def ref_child(mode, from_father, from_mother):
    """아버지·어머니의 대립유전자 하나씩으로 자녀의 (성별, 유전자형 글자)를 만든다.
    상염색체는 성별이 따로 정해지므로 성별 자리에 None을 돌려준다."""
    if mode in ("AR", "AD"):
        return None, "".join(sorted([from_father, from_mother]))
    if from_father.startswith("Y"):                       # 아들
        return "M", from_mother + from_father
    return "F", "".join(sorted([from_father, from_mother]))   # 딸


def ref_offspring(mode, father_text, mother_text):
    """[(성별, 유전자형, 확률)] — 대립유전자 2 x 2 = 4가지를 각각 1/4로 나열한다."""
    out = []
    for a in ref_alleles(mode, father_text):
        for b in ref_alleles(mode, mother_text):
            sex, child = ref_child(mode, a, b)
            if sex is None:
                out.append(("M", child, Fraction(1, 8)))
                out.append(("F", child, Fraction(1, 8)))
            else:
                out.append((sex, child, Fraction(1, 4)))
    return out


def ref_candidates(mode, sex, phenotype, genotype_text):
    result = []
    for t in REF_GENOTYPES[mode][sex]:
        if phenotype == "affected" and t not in AFFECTED[mode]:
            continue
        if phenotype == "unaffected" and t in AFFECTED[mode]:
            continue
        if genotype_text and t != genotype_text:
            continue
        result.append(t)
    return result


def ref_parent(mode, sex, cands, gf, gm):
    weights = {}
    for child_sex, child, p in ref_offspring(mode, gf, gm):
        if child_sex == sex and child in cands:
            weights[child] = weights.get(child, 0) + p
    total = sum(weights.values())
    if total == 0:
        return None
    return {k: v / total for k, v in weights.items()}


def reference_risk(mode, people):
    """독립 계산. 반환: {"son", "daughter", "any", "carrier"} 각 (최소, 최대), 모순이면 None."""
    cands = {r: ref_candidates(mode, g.SEX_OF_ROLE[r], *people[r]) for r in g.ROLES}
    values = []
    for pgf, pgm, mgf, mgm in product(*(cands[r] for r in g.ROLES[:4])):
        fd = ref_parent(mode, "M", cands["father"], pgf, pgm)
        md = ref_parent(mode, "F", cands["mother"], mgf, mgm)
        if fd is None or md is None:
            continue
        tot = {"M": 0, "F": 0}
        aff = {"M": 0, "F": 0}
        car = {"M": 0, "F": 0}
        for f, fp in fd.items():
            for m, mp in md.items():
                for sex, child, p in ref_offspring(mode, f, m):
                    w = fp * mp * p
                    tot[sex] += w
                    if child in AFFECTED[mode]:
                        aff[sex] += w
                    if child in CARRIER.get(mode, set()):
                        car[sex] += w
        son, dau = aff["M"] / tot["M"], aff["F"] / tot["F"]
        carrier = (car["M"] / tot["M"] + car["F"] / tot["F"]) / 2
        values.append((son, dau, (son + dau) / 2, carrier))
    if not values:
        return None
    keys = ("son", "daughter", "any", "carrier")
    result = {k: (min(v[i] for v in values), max(v[i] for v in values)) for i, k in enumerate(keys)}
    if mode not in CARRIER:
        result["carrier"] = None
    return result


# ---------------------------------------------------------------------------
# 입력 만들기와 비교
# ---------------------------------------------------------------------------

def person_options(mode, sex):
    """한 사람이 가질 수 있는 입력 (phenotype, genotype_text) 목록."""
    options = [("affected", ""), ("unaffected", ""), ("unknown", "")]
    for t in REF_GENOTYPES[mode][sex]:
        phenotype = "affected" if t in AFFECTED[mode] else "unaffected"
        options.append((phenotype, t))
    return options


def all_inputs(mode):
    """형태 하나의 모든 입력 조합을 하나씩 만들어 준다 (제너레이터)."""
    per_role = [person_options(mode, g.SEX_OF_ROLE[r]) for r in g.ROLES]
    for combo in product(*per_role):
        yield dict(zip(g.ROLES, combo))


def engine_risk(mode, people):
    """genetics.calc_risk 결과를 reference_risk와 같은 모양으로. 모순이면 None."""
    try:
        r = g.calc_risk(mode, people)
    except ValueError:
        return None
    return {"son": r["son"], "daughter": r["daughter"], "any": r["any"], "carrier": r["carrier"]}


def verify_mode(mode):
    """형태 하나를 전수 검사하고 집계를 돌려준다.

    반환: {"inheritance", "n_inputs", "n_computed", "n_contradiction", "n_match", "n_mismatch",
           "first_mismatch", "seconds"}
    """
    start = time.time()
    n = computed = contradiction = match = 0
    first_mismatch = ""
    for people in all_inputs(mode):
        n += 1
        mine = engine_risk(mode, people)
        ref = reference_risk(mode, people)
        if ref is None:
            contradiction += 1
        else:
            computed += 1
        if mine == ref:
            match += 1
        elif not first_mismatch:
            first_mismatch = repr(people)
    return {
        "inheritance": mode,
        "n_inputs": n,
        "n_computed": computed,
        "n_contradiction": contradiction,
        "n_match": match,
        "n_mismatch": n - match,
        "first_mismatch": first_mismatch,
        "seconds": round(time.time() - start, 1),
    }


COLUMNS = ("inheritance", "n_inputs", "n_computed", "n_contradiction",
           "n_match", "n_mismatch", "first_mismatch", "seconds")


def write_report(rows, path):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    modes = [m.upper() for m in args] or list(g.MODES)
    for m in modes:
        if m not in g.MODES:
            print(f"알 수 없는 유전 형태: {m} (가능한 값: {', '.join(g.MODES)})")
            return None
    rows = []
    for mode in modes:
        print(f"[{mode}] 검사 중...", flush=True)
        row = verify_mode(mode)
        rows.append(row)
        print(f"  입력 {row['n_inputs']:,}가지 | 계산 {row['n_computed']:,} | 모순 {row['n_contradiction']:,}"
              f" | 일치 {row['n_match']:,} | 불일치 {row['n_mismatch']} | {row['seconds']}초")
    total = sum(r["n_inputs"] for r in rows)
    mismatches = sum(r["n_mismatch"] for r in rows)
    print(f"합계: 입력 {total:,}가지 중 불일치 {mismatches}건")
    write_report(rows, OUT_PATH)
    print(f"-> {OUT_PATH}")
    return rows


if __name__ == "__main__":
    main()
