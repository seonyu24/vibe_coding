"""simulate.py — 몬테카를로 시뮬레이션 검증 (대량 데이터 ②)

계산(genetics.calc_risk)과 전혀 다른 방법, 즉 '실제로 아이를 무작위로 태어나게 해 보는' 방법으로
발병 비율을 구해 계산값과 비교한다.

한 가족 만들기 (simulate_family)
  1) 조부모 유전자형은 정해 둔다 (calc_risk가 나열한 조부모 조합 하나)
  2) 조부모 두 명에게서 대립유전자를 하나씩 무작위로 뽑아 아버지를 만든다 (분리 법칙)
     - 성염색체 형태에서 딸이 나오면 아버지가 될 수 없으므로 버린다
     - 아버지가 입력한 표현형·검사 결과와 맞지 않으면 버린다 (= 조건부 확률을 표본으로 구현)
  3) 어머니도 같은 방법으로 만든다
  4) 부모에게서 다시 대립유전자를 하나씩 뽑아 자녀를 만든다
수많은 가족을 만든 뒤 '아들 중 환자 비율', '딸 중 환자 비율'을 세면 계산값과 같아야 한다.

판정: |관측 비율 - 계산값| <= 4 x 표준오차 이면 통과
       (계산값이 0 또는 1이면 무작위 오차가 없으므로 관측값이 정확히 같아야 통과)

실행:
    python simulate.py              # data/real + data/test 의 모든 조부모 조합, 조합마다 가족 10,000개
    python simulate.py 2000         # 조합마다 가족 수를 바꿔서
결과: results/simulation.csv, results/simulation.png
"""

import csv
import math
import os
import random
import sys

import genetics as g
import run_pipeline as rp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_CSV = os.path.join(BASE_DIR, "results", "simulation.csv")
OUT_PNG = os.path.join(BASE_DIR, "results", "simulation.png")
INPUT_FOLDERS = (os.path.join(BASE_DIR, "data", "real"), os.path.join(BASE_DIR, "data", "test"))

Z_LIMIT = 4.0          # 통과 기준: 표준오차의 4배 이내
MAX_TRIES_PER_FAMILY = 1000


def random_child(mode, father_gt, mother_gt, rng):
    """부모에게서 대립유전자를 하나씩 무작위로 뽑아 자녀의 (성별, 유전자형)을 만든다."""
    a = rng.choice(father_gt)
    b = rng.choice(mother_gt)
    child = tuple(sorted((a, b)))
    if mode in ("AR", "AD"):
        sex = rng.choice(("M", "F"))          # 상염색체 형태: 성별은 따로 1/2
    else:
        sex = "M" if a.startswith("Y") else "F"   # 아버지가 Y를 주면 아들
    return sex, child


def random_parent(mode, sex, cands, gf_gt, gm_gt, rng):
    """조부모에게서 부모 한 명을 만든다. 성별이나 입력 조건이 맞지 않으면 다시 뽑는다.
    MAX_TRIES_PER_FAMILY번 안에 못 만들면 None (그 조부모 조합에서는 거의/전혀 불가능)."""
    for _ in range(MAX_TRIES_PER_FAMILY):
        child_sex, gt = random_child(mode, gf_gt, gm_gt, rng)
        if child_sex == sex and gt in cands:
            return gt
    return None


def simulate_family(mode, gp_genotypes, cands, rng):
    """가족 하나를 만들어 자녀의 (성별, 유전자형)을 돌려준다. 만들 수 없으면 None.

    Args:
        mode (str): 유전 형태
        gp_genotypes (dict): 조부모 4명의 유전자형 {role: tuple}
        cands (dict): 부모의 후보 유전자형 {"father": [...], "mother": [...]} (genetics.candidates 결과)
        rng (random.Random): 난수 생성기 (seed를 고정하면 결과가 매번 같다)
    """
    father = random_parent(mode, "M", cands["father"],
                           gp_genotypes["paternal_grandfather"], gp_genotypes["paternal_grandmother"], rng)
    mother = random_parent(mode, "F", cands["mother"],
                           gp_genotypes["maternal_grandfather"], gp_genotypes["maternal_grandmother"], rng)
    if father is None or mother is None:
        return None
    return random_child(mode, father, mother, rng)


def simulate_scenario(mode, gp_genotypes, people, n, seed):
    """조부모 조합 하나로 가족 n개를 만들어 아들·딸의 발병 비율을 센다.

    Returns:
        dict: {"n_families", "n_sons", "son_affected", "n_daughters", "daughter_affected"}
    """
    rng = random.Random(seed)
    cands = {role: g.candidates(mode, g.SEX_OF_ROLE[role], *people[role]) for role in ("father", "mother")}
    counts = {"n_families": 0, "n_sons": 0, "son_affected": 0, "n_daughters": 0, "daughter_affected": 0}
    for _ in range(n):
        child = simulate_family(mode, gp_genotypes, cands, rng)
        if child is None:
            continue
        sex, gt = child
        counts["n_families"] += 1
        key = "son" if sex == "M" else "daughter"
        counts["n_sons" if sex == "M" else "n_daughters"] += 1
        if g.is_affected(mode, gt):
            counts[key + "_affected"] += 1
    return counts


def compare(expected, affected, total):
    """관측 비율과 계산값을 비교해 (관측 비율, z값, 통과 여부)를 돌려준다."""
    if total == 0:
        return None, None, False
    observed = affected / total
    p = float(expected)
    if p in (0.0, 1.0):
        return observed, 0.0, observed == p
    se = math.sqrt(p * (1 - p) / total)
    z = (observed - p) / se
    return observed, z, abs(z) <= Z_LIMIT


def gp_text(mode, gp):
    return " ".join(g.format_genotype(mode, gp[r]) for r in g.GRANDPARENT_ROLES)


def run_simulations(cases, n, seed):
    """여러 가족 입력의 모든 조부모 조합을 시뮬레이션해 계산값과 비교한다.

    Args:
        cases (list[tuple[str, dict]]): [(case_id, read_case 결과), ...]
        n (int): 조부모 조합 하나당 만들 가족 수
        seed (int): 난수 시작값

    Returns:
        list[dict]: 비교 결과 (조합 하나 x 성별 하나 = 한 줄)
    """
    rows = []
    k = 0
    for case_id, case in cases:
        mode, people = case["inheritance"], case["people"]
        result = g.calc_risk(mode, people)
        for i, scenario in enumerate(result["scenarios"], start=1):
            k += 1
            counts = simulate_scenario(mode, scenario["grandparents"], people, n, seed + k)
            for sex, key in (("son", "son"), ("daughter", "daughter")):
                expected = scenario["outcome"][key]["affected"]
                total = counts["n_sons" if sex == "son" else "n_daughters"]
                observed, z, ok = compare(expected, counts[sex + "_affected"], total)
                rows.append({
                    "case_id": case_id,
                    "inheritance": mode,
                    "scenario": i,
                    "grandparents": gp_text(mode, scenario["grandparents"]),
                    "sex": sex,
                    "expected": round(float(expected), 4),
                    "observed": "" if observed is None else round(observed, 4),
                    "n_children": total,
                    "z": "" if z is None else round(z, 2),
                    "pass": "yes" if ok else "no",
                })
    return rows


COLUMNS = ("case_id", "inheritance", "scenario", "grandparents", "sex",
           "expected", "observed", "n_children", "z", "pass")


def load_cases(folders=INPUT_FOLDERS):
    """입력 폴더의 가족 파일을 읽는다. 모순으로 계산할 수 없는 파일은 뺀다."""
    cases = []
    for folder in folders:
        for path in rp.find_input_files(folder):
            case_id = os.path.splitext(os.path.basename(path))[0]
            case = rp.read_case(path)
            try:
                rp.analyze_case(case)
            except ValueError:
                continue
            cases.append((case_id, case))
    return cases


def write_rows(rows, path):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def plot_rows(rows, path):
    """계산값(x) vs 관측 비율(y) 산점도. 점이 대각선 위에 있으면 계산이 맞다."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pts = [(r["expected"], r["observed"], r["inheritance"]) for r in rows if r["observed"] != ""]
    colors = {"AR": "#2b6cb0", "AD": "#c05621", "XLR": "#2f855a", "XLD": "#6b46c1", "YL": "#b83280"}
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot([0, 1], [0, 1], color="gray", linestyle="--", linewidth=1, label="observed = expected")
    for mode in g.MODES:
        xs = [p[0] for p in pts if p[2] == mode]
        ys = [p[1] for p in pts if p[2] == mode]
        if xs:
            ax.scatter(xs, ys, s=14, alpha=0.7, color=colors[mode], label=f"{mode} ({len(xs)})")
    n_children = sum(r["n_children"] for r in rows)
    ax.set_xlim(-0.03, 1.03)
    ax.set_ylim(-0.03, 1.03)
    ax.set_xlabel("Expected (calculated) probability")
    ax.set_ylabel("Observed proportion in simulation")
    ax.set_title(f"Monte Carlo check: {n_children:,} simulated children")
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    n = int(args[0]) if args else 10000
    cases = load_cases()
    print(f"가족 입력 {len(cases)}개, 조부모 조합마다 가족 {n:,}개 시뮬레이션...", flush=True)
    rows = run_simulations(cases, n, seed=2026)
    write_rows(rows, OUT_CSV)
    plot_rows(rows, OUT_PNG)
    n_scen = len(rows) // 2
    n_children = sum(r["n_children"] for r in rows)
    n_fail = sum(1 for r in rows if r["pass"] != "yes")
    print(f"조부모 조합 {n_scen:,}개 | 자녀 {n_children:,}명 | 비교 {len(rows):,}건 | 불통과 {n_fail}건")
    print(f"-> {OUT_CSV}\n-> {OUT_PNG}")
    return rows


if __name__ == "__main__":
    main()
