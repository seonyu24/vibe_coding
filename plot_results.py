"""plot_results.py - 요약 CSV(summary_*.csv)를 읽어 발병 확률 막대그래프(PNG)를 만든다.

실행:
    python plot_results.py                          # results/summary_real.csv, summary_test.csv 둘 다
    python plot_results.py <요약CSV> <저장할PNG>     # 파일 하나만

그림 읽는 법
    - 진한 막대   : risk_min (확정된 발병 확률, 또는 범위의 최솟값)
    - 빗금 막대   : risk_min ~ risk_max 사이의 불확실한 구간 (정보 부족으로 범위가 된 경우)
    - 점선        : 멘델 분리비 기준선 0.25, 0.5
※ 그림 글자는 영어로 썼다. 서버(MobaXterm 등)에는 한글 글꼴이 없는 경우가 많아 한글이 깨지기 때문이다.
"""

import csv
import os
import sys

import matplotlib

matplotlib.use("Agg")  # 화면 없이 파일로만 저장 (서버/SSH 환경에서도 동작)
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_JOBS = (
    (os.path.join(BASE_DIR, "results", "summary_real.csv"),
     os.path.join(BASE_DIR, "results", "risk_real.png"),
     "Paper cases (Shao 2020, Dasgupta 2025)"),
    (os.path.join(BASE_DIR, "results", "summary_test.csv"),
     os.path.join(BASE_DIR, "results", "risk_test.png"),
     "Synthetic test cases"),
)

REQUIRED_COLUMNS = ("case_id", "risk_min", "risk_max")
# v2 요약 CSV(run_pipeline.py v2)는 성별 미정 확률을 any_min/any_max 열에 쓴다
V2_COLUMNS = ("case_id", "any_min", "any_max")
DISCLAIMER = "Mendelian model only (no mutation / penetrance) - NOT for clinical diagnosis"


def read_summary(path: str) -> list:
    """요약 CSV를 읽어 확률 열을 float으로 바꿔 돌려준다.

    Args:
        path (str): run_pipeline.py가 만든 요약 CSV 경로

    Returns:
        list[dict[str, str | float]]:
            각 원소는 {"case_id": str, "risk_min": float, "risk_max": float, "note": str}

    Raises:
        FileNotFoundError: 파일이 없을 때
        ValueError: 필요한 열이 없거나, 숫자가 아니거나,
                    0.0~1.0 범위를 벗어나거나, risk_min > risk_max 일 때
    """
    results = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        columns = reader.fieldnames or []
        # v2 요약 CSV면 any_min/any_max(성별 미정 확률)를 읽는다
        if all(c in columns for c in V2_COLUMNS):
            low_col, high_col = "any_min", "any_max"
        else:
            for col in REQUIRED_COLUMNS:
                if col not in columns:
                    raise ValueError(f"{path}: '{col}' 열이 없습니다 (있는 열: {columns})")
            low_col, high_col = "risk_min", "risk_max"
        for line_no, row in enumerate(reader, start=2):
            try:
                low = float(row[low_col])
                high = float(row[high_col])
            except (TypeError, ValueError):
                raise ValueError(f"{path} {line_no}번째 줄: 확률이 숫자가 아닙니다 ({row[low_col]!r}, {row[high_col]!r})")
            if not (0.0 <= low <= high <= 1.0):
                raise ValueError(f"{path} {line_no}번째 줄: 0.0 <= risk_min <= risk_max <= 1.0 이어야 합니다 ({low}, {high})")
            results.append({
                "case_id": row["case_id"],
                "risk_min": low,
                "risk_max": high,
                "note": row.get("note") or "",
            })
    return results


def _label(low: float, high: float) -> str:
    """막대 옆에 쓸 숫자 문자열. 범위면 '0.0~0.5', 확정이면 '0.25'."""
    if abs(high - low) < 1e-9:
        return f"{low:g}"
    return f"{low:g}~{high:g}"


def plot_risk_bars(results: list, out_path: str, title: str = "Predicted disease risk of offspring") -> None:
    """케이스별 발병 확률을 가로 막대그래프로 그려 PNG로 저장한다.

    Args:
        results (list[dict]): read_summary가 돌려준 결과
        out_path (str): 저장할 PNG 경로 (폴더가 없으면 만든다)
        title (str): 그림 제목

    Returns:
        None

    Raises:
        ValueError: results가 비어 있을 때 (그릴 것이 없다)
    """
    if not results:
        raise ValueError("그릴 결과가 없습니다 (results가 비어 있음)")

    names = [r["case_id"] for r in results]
    lows = [r["risk_min"] for r in results]
    spans = [r["risk_max"] - r["risk_min"] for r in results]
    ypos = list(range(len(results)))

    fig, ax = plt.subplots(figsize=(9, 0.55 * len(results) + 2.2))

    ax.barh(ypos, lows, color="#2b6cb0", label="risk_min (definite part)")
    ax.barh(ypos, spans, left=lows, color="#bee3f8", edgecolor="#2b6cb0",
            hatch="//", label="uncertain range (min to max)")

    for y, r in zip(ypos, results):
        ax.text(r["risk_max"] + 0.015, y, _label(r["risk_min"], r["risk_max"]),
                va="center", fontsize=9)

    for ref in (0.25, 0.5):
        ax.axvline(ref, color="gray", linestyle="--", linewidth=0.8)

    ax.set_yticks(ypos)
    ax.set_yticklabels(names, fontsize=9)
    ax.invert_yaxis()                 # 첫 번째 케이스가 맨 위
    ax.set_xlim(0, 1.12)
    ax.set_xlabel("Probability of affected child (0.0 - 1.0)")
    ax.set_title(title)
    ax.legend(loc="lower right", fontsize=8)
    fig.text(0.5, 0.005, DISCLAIMER, ha="center", fontsize=8, color="firebrick")
    fig.tight_layout(rect=(0, 0.03, 1, 1))

    folder = os.path.dirname(out_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)                    # 메모리 정리 (여러 장을 그릴 때 필수)


OUTCOME_COLORS = {"affected": "#c53030", "carrier": "#ed8936", "unaffected": "#a0aec0"}
OUTCOME_NAMES = {"affected": "Affected", "carrier": "Carrier", "unaffected": "Unaffected"}


def _outcome_bars(result):
    """그래프에 그릴 막대 목록 [(이름, {"affected": p, "carrier": p, "unaffected": p})].

    범위가 아니면 아들·딸 2개. 범위면 발병 확률이 가장 낮은 조부모 조합과 가장 높은 조합을
    각각 그려 아들·딸 4개 막대가 된다.
    """
    scenarios = result["scenarios"]
    bars = []
    for key, name in (("son", "Son"), ("daughter", "Daughter")):
        lo, hi = result[key]
        if lo == hi:
            bars.append((name, scenarios[0]["outcome"][key]))
        else:
            low_s = min(scenarios, key=lambda s: s["outcome"][key]["affected"])
            high_s = max(scenarios, key=lambda s: s["outcome"][key]["affected"])
            bars.append((f"{name} (min)", low_s["outcome"][key]))
            bars.append((f"{name} (max)", high_s["outcome"][key]))
    return bars


def plot_child_outcome(result):
    """웹 계산기용: 아들·딸 각각의 환자/보인자/정상 확률을 가로 누적 막대로 그린다.

    Args:
        result (dict): genetics.calc_risk의 반환값

    Returns:
        matplotlib.figure.Figure
    """
    bars = _outcome_bars(result)
    fig, ax = plt.subplots(figsize=(7, 0.7 * len(bars) + 1.2))
    names = [b[0] for b in bars][::-1]          # 위에서부터 Son, Daughter 순서
    outcomes = [b[1] for b in bars][::-1]
    left = [0.0] * len(bars)
    for kind in ("affected", "carrier", "unaffected"):
        widths = [float(o[kind]) for o in outcomes]
        ax.barh(names, widths, left=left, color=OUTCOME_COLORS[kind], label=OUTCOME_NAMES[kind],
                edgecolor="white")
        for i, w in enumerate(widths):
            if w >= 0.08:
                ax.text(left[i] + w / 2, i, f"{w:.2f}", ha="center", va="center", fontsize=9, color="white")
        left = [l + w for l, w in zip(left, widths)]
    ax.set_xlim(0, 1)
    ax.set_xlabel("Probability")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.35 if len(bars) <= 2 else -0.18),
              ncol=3, fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def main(argv=None) -> None:
    """실행 진입점.

    인자 없음            : results/summary_real.csv, summary_test.csv 를 각각 그린다
    인자 2개(CSV, PNG)  : 그 요약 CSV 하나만 그린다
    """
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 0:
        jobs = DEFAULT_JOBS
    elif len(args) == 2:
        jobs = ((args[0], args[1], "Predicted disease risk of offspring"),)
    else:
        print("사용법: python plot_results.py [<요약CSV> <저장할PNG>]")
        return

    for csv_path, png_path, title in jobs:
        print(f"[입력] {csv_path}")
        try:
            results = read_summary(csv_path)
            plot_risk_bars(results, png_path, title)
        except (FileNotFoundError, ValueError) as e:
            print(f"  오류: {e}")
            print("  (먼저 python run_pipeline.py 를 실행했는지 확인하세요)")
            continue
        print(f"  그래프 {len(results)}건 -> {png_path}")


if __name__ == "__main__":
    main()
