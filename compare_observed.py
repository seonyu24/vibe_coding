"""compare_observed.py — 실제 가계도의 '이미 태어난 자녀'와 계산값 비교 (실제 임상 데이터 검증)

논문 가계도에는 부모와 조부모뿐 아니라 실제로 태어난 자녀의 발병 여부도 그려져 있다.
그 자녀들의 상태는 계산에 쓰지 않고(입력에서 뺌) 따로 data/real/observed_children.csv에 적어 두었다.
이 스크립트는 '부모·조부모 정보만으로 계산한 확률'과 '실제 자녀 결과'를 비교한다.

비교 방법
  - 자녀 한 명마다 성별에 맞는 발병 확률 p를 붙인다 (아들이면 son, 딸이면 daughter)
  - 기대 환자 수 = 자녀들의 p를 모두 더한 값 (범위면 최소~최대)
  - 실제 환자 수가 '기대 범위 ± 표준편차 2배' 안에 있으면 일치로 본다
  - 확률이 하나로 정해진 경우(범위 아님)에는 z = (실제 - 기대) / 표준편차도 계산한다

제외하는 자녀
  - 발단자(proband): 그 가족이 논문에 실린 이유가 된 환자. 넣으면 환자 수가 실제보다 많아진다(확인 편향).
  - 상태를 모르는 자녀('?' 표시, 사망해 상태 미표시 등)

실행: python compare_observed.py
결과: results/observed_by_family.csv, results/observed_summary.csv, results/observed_vs_expected.png
"""

import csv
import math
import os
from fractions import Fraction

import genetics as g
import run_pipeline as rp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REAL_DIR = os.path.join(BASE_DIR, "data", "real")
OBS_PATH = os.path.join(REAL_DIR, "observed_children.csv")
OUT_FAMILY = os.path.join(BASE_DIR, "results", "observed_by_family.csv")
OUT_SUMMARY = os.path.join(BASE_DIR, "results", "observed_summary.csv")
OUT_PNG = os.path.join(BASE_DIR, "results", "observed_vs_expected.png")


def read_observed(path=OBS_PATH):
    """observed_children.csv를 {case_id: [자녀 dict, ...]}로 읽는다."""
    by_case = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            row = {k: (v or "").strip() for k, v in row.items()}
            if row["sex"] not in ("M", "F"):
                raise ValueError(f"{row['case_id']} {row['child_id']}: sex는 M 또는 F여야 합니다")
            if row["phenotype"] not in g.PHENOTYPES:
                raise ValueError(f"{row['case_id']} {row['child_id']}: phenotype 값이 올바르지 않습니다")
            by_case.setdefault(row["case_id"], []).append(row)
    return by_case


def usable(child):
    """비교에 쓸 수 있는 자녀인가: 발단자가 아니고 상태를 안다."""
    return child["is_proband"] != "yes" and child["phenotype"] in ("affected", "unaffected")


def compare_family(case, children):
    """한 가족의 기대 환자 수(범위)와 실제 환자 수를 비교한다.

    Returns:
        dict: n_children, observed, expected_min, expected_max, var_min, var_max,
              variance(범위가 아닐 때만), exact(bool), n_excluded
    """
    r = g.calc_risk(case["inheritance"], case["people"])
    kids = [c for c in children if usable(c)]
    exp_min = exp_max = Fraction(0)
    var_min = var_max = Fraction(0)
    for c in kids:
        lo, hi = r["son"] if c["sex"] == "M" else r["daughter"]
        exp_min += lo
        exp_max += hi
        var_min += lo * (1 - lo)      # 자녀 한 명 = 확률 p인 동전 하나 -> 분산 p(1-p)
        var_max += hi * (1 - hi)
    observed = sum(1 for c in kids if c["phenotype"] == "affected")
    exact = (exp_min == exp_max)
    return {
        "n_children": len(kids),
        "observed": observed,
        "expected_min": exp_min,
        "expected_max": exp_max,
        "variance": var_min if exact else None,
        "var_min": var_min,
        "var_max": var_max,
        "exact": exact,
        "n_excluded": len(children) - len(kids),
    }


def z_score(observed, expected, variance):
    if variance is None or variance == 0:
        return None
    return (observed - float(expected)) / math.sqrt(float(variance))


def consistent(observed, lo, hi, var_lo, var_hi):
    """실제 환자 수가 '기대 범위 ± 표준편차 2배' 안에 있는가.
    (자녀 수가 적으면 우연히 조금 많거나 적게 나오는 것은 자연스러우므로 무작위 오차를 허용한다)"""
    low = float(lo) - 2 * math.sqrt(float(var_lo))
    high = float(hi) + 2 * math.sqrt(float(var_hi))
    return low <= observed <= high


def run(real_dir=REAL_DIR, obs_path=OBS_PATH):
    """모든 가족을 비교해 (가족별 행, 유전 형태별 요약 행)을 돌려준다."""
    observed = read_observed(obs_path)
    family_rows = []
    totals = {}
    for case_id, children in sorted(observed.items()):
        case = rp.read_case(os.path.join(real_dir, case_id + ".csv"))
        res = compare_family(case, children)
        mode = case["inheritance"]
        z = z_score(res["observed"], res["expected_min"], res["variance"])
        family_rows.append({
            "case_id": case_id,
            "inheritance": mode,
            "disease": case["disease"],
            "n_children": res["n_children"],
            "n_excluded": res["n_excluded"],
            "observed_affected": res["observed"],
            "expected_min": round(float(res["expected_min"]), 3),
            "expected_max": round(float(res["expected_max"]), 3),
            "z": "" if z is None else round(z, 2),
        })
        t = totals.setdefault(mode, {"families": 0, "n": 0, "obs": 0, "lo": Fraction(0), "hi": Fraction(0),
                                     "var_lo": Fraction(0), "var_hi": Fraction(0),
                                     "exact_obs": 0, "exact_exp": Fraction(0), "exact_var": Fraction(0)})
        if res["n_children"] == 0:
            continue
        t["families"] += 1
        t["n"] += res["n_children"]
        t["obs"] += res["observed"]
        t["lo"] += res["expected_min"]
        t["hi"] += res["expected_max"]
        t["var_lo"] += res["var_min"]
        t["var_hi"] += res["var_max"]
        if res["exact"]:
            t["exact_obs"] += res["observed"]
            t["exact_exp"] += res["expected_min"]
            t["exact_var"] += res["variance"]

    summary_rows = []
    for mode in g.MODES:
        if mode not in totals:
            continue
        t = totals[mode]
        z = z_score(t["exact_obs"], t["exact_exp"], t["exact_var"])
        summary_rows.append({
            "inheritance": mode,
            "families": t["families"],
            "children": t["n"],
            "observed_affected": t["obs"],
            "expected_min": round(float(t["lo"]), 2),
            "expected_max": round(float(t["hi"]), 2),
            "observed_rate": round(t["obs"] / t["n"], 3),
            "expected_rate_min": round(float(t["lo"]) / t["n"], 3),
            "expected_rate_max": round(float(t["hi"]) / t["n"], 3),
            "consistent_2sd": "yes" if consistent(t["obs"], t["lo"], t["hi"], t["var_lo"], t["var_hi"]) else "no",
            "z_exact_families": "" if z is None else round(z, 2),
        })
    return family_rows, summary_rows


def write_csv(rows, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def plot(summary_rows, path):
    """유전 형태별 실제 환자 수(막대)와 기대 환자 수 범위(검은 선)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    modes = [r["inheritance"] for r in summary_rows]
    obs = [r["observed_affected"] for r in summary_rows]
    lo = [r["expected_min"] for r in summary_rows]
    hi = [r["expected_max"] for r in summary_rows]
    n = [r["children"] for r in summary_rows]
    x = range(len(modes))
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.bar(x, obs, width=0.55, color="#2b6cb0", alpha=0.8, label="Observed affected children")
    for i in x:
        ax.plot([i - 0.32, i + 0.32], [lo[i], lo[i]], color="black", linewidth=2)
        ax.plot([i - 0.32, i + 0.32], [hi[i], hi[i]], color="black", linewidth=2)
        ax.plot([i, i], [lo[i], hi[i]], color="black", linewidth=1.5)
        ax.text(i, max(obs[i], hi[i]) + 0.4, f"n={n[i]}", ha="center", fontsize=9)
    ax.plot([], [], color="black", linewidth=2, label="Expected (calculated) range")
    ax.set_xticks(list(x))
    ax.set_xticklabels(modes)
    ax.set_ylabel("Number of affected children")
    ax.set_title("Published pedigrees: observed vs expected (probands excluded)")
    ax.set_ylim(0, max(max(obs), max(hi)) + 2)
    ax.legend(fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    family_rows, summary_rows = run()
    write_csv(family_rows, OUT_FAMILY)
    write_csv(summary_rows, OUT_SUMMARY)
    plot(summary_rows, OUT_PNG)
    n_fam = sum(r["families"] for r in summary_rows)
    n_kids = sum(r["children"] for r in summary_rows)
    print(f"가족 {n_fam}개, 비교한 자녀 {n_kids}명 (발단자·상태 미상 제외)")
    for r in summary_rows:
        print(f"  {r['inheritance']:>3}: 자녀 {r['children']:>2}명 | 실제 환자 {r['observed_affected']:>2}명 | "
              f"기대 {r['expected_min']}~{r['expected_max']}명 | 기대 범위±2SD 안: {r['consistent_2sd']}")
    print("※ 논문에 실린 가족은 환자가 있어서 선택된 가족이므로(확인 편향) 발단자를 빼도 환자가 조금 많게 나올 수 있다.")
    print(f"-> {OUT_FAMILY}\n-> {OUT_SUMMARY}\n-> {OUT_PNG}")
    return family_rows, summary_rows


if __name__ == "__main__":
    main()
