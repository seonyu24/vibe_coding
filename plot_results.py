"""plot_results.py - 요약 CSV(summary_*.csv)를 읽어 발병 확률 막대그래프(PNG)를 만든다.

실행:
    python plot_results.py                          # results/summary_real.csv, summary_test.csv 둘 다
    python plot_results.py <요약CSV> <저장할PNG>     # 파일 하나만

그림 읽는 법 (v2 요약 CSV)
    - 유전 형태별로 칸을 나누고, 케이스마다 아들(파랑)·딸(분홍) 막대를 나란히 그린다
    - 빗금        : 정보 부족으로 범위가 된 부분
그림 읽는 법 (v1 요약 CSV)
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
     "Published pedigree families (6 papers)"),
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


MODE_ORDER = ("AR", "AD", "XLR", "XLD", "YL")
MODE_TITLES = {"AR": "Autosomal recessive (AR)", "AD": "Autosomal dominant (AD)",
               "XLR": "X-linked recessive (XLR)", "XLD": "X-linked dominant (XLD)", "YL": "Y-linked (YL)"}
SEX_COLORS = {"son": "#2b6cb0", "daughter": "#d53f8c"}


def read_summary_v2(path: str) -> list:
    """v2 요약 CSV를 읽어 아들·딸 확률까지 돌려준다.

    Returns:
        list[dict]: case_id, inheritance, son_min, son_max, daughter_min, daughter_max (float)

    Raises:
        ValueError: v2 열이 없거나 확률이 0~1 범위를 벗어날 때
    """
    keys = ("son_min", "son_max", "daughter_min", "daughter_max")
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in ("case_id", "inheritance") + keys if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: v2 요약 CSV가 아닙니다 (없는 열: {missing})")
        for line_no, row in enumerate(reader, start=2):
            item = {"case_id": row["case_id"], "inheritance": row["inheritance"]}
            for k in keys:
                item[k] = float(row[k])
            for sex in ("son", "daughter"):
                if not (0.0 <= item[f"{sex}_min"] <= item[f"{sex}_max"] <= 1.0):
                    raise ValueError(f"{path} {line_no}번째 줄: {sex} 확률 범위가 올바르지 않습니다")
            rows.append(item)
    return rows


def short_case_name(case_id: str, mode: str) -> str:
    """칸 제목에 유전 형태가 있으므로 이름 앞의 'AD_' 같은 접두어를 뗀다."""
    prefix = mode + "_"
    return case_id[len(prefix):] if case_id.startswith(prefix) else case_id


def plot_summary_by_mode(rows: list, out_path: str, title: str) -> None:
    """케이스별 아들·딸 발병 확률을 유전 형태별 칸으로 나누어 그린다.

    - 칸 하나 = 유전 형태 하나 (해당 케이스가 있는 형태만)
    - 케이스마다 아들(파랑)·딸(분홍) 막대 2개, 범위인 부분은 빗금
    """
    if not rows:
        raise ValueError("그릴 결과가 없습니다")
    groups = [(m, [r for r in rows if r["inheritance"] == m]) for m in MODE_ORDER]
    groups = [(m, rs) for m, rs in groups if rs]
    heights = [len(rs) + 1 for _, rs in groups]
    fig, axes = plt.subplots(len(groups), 1, figsize=(9, 0.42 * sum(heights) + 1.6), sharex=True,
                             gridspec_kw={"height_ratios": heights})
    if len(groups) == 1:
        axes = [axes]
    for ax, (mode, rs) in zip(axes, groups):
        ypos = list(range(len(rs)))
        for offset, sex in ((-0.2, "son"), (0.2, "daughter")):
            y = [p + offset for p in ypos]
            lows = [r[f"{sex}_min"] for r in rs]
            spans = [r[f"{sex}_max"] - r[f"{sex}_min"] for r in rs]
            ax.barh(y, lows, height=0.38, color=SEX_COLORS[sex], label=sex.capitalize())
            ax.barh(y, spans, left=lows, height=0.38, color="white", edgecolor=SEX_COLORS[sex], hatch="///")
            for yy, r in zip(y, rs):
                ax.text(r[f"{sex}_max"] + 0.01, yy, _label(r[f"{sex}_min"], r[f"{sex}_max"]),
                        va="center", fontsize=7)
        for ref in (0.25, 0.5):
            ax.axvline(ref, color="gray", linestyle="--", linewidth=0.7)
        ax.set_yticks(ypos)
        ax.set_yticklabels([short_case_name(r["case_id"], mode) for r in rs], fontsize=8)
        ax.invert_yaxis()
        ax.set_title(MODE_TITLES[mode], fontsize=10, loc="left")
        ax.set_xlim(0, 1.12)
    axes[0].legend(handles=[plt.Rectangle((0, 0), 1, 1, color=SEX_COLORS["son"]),
                            plt.Rectangle((0, 0), 1, 1, color=SEX_COLORS["daughter"]),
                            plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor="gray", hatch="///")],
                   labels=["Son", "Daughter", "Uncertain range"], fontsize=8, loc="lower right")
    axes[-1].set_xlabel("Probability of affected child (0.0 - 1.0)")
    fig.suptitle(title, fontsize=12)
    fig.text(0.5, 0.005, DISCLAIMER, ha="center", fontsize=8, color="firebrick")
    fig.tight_layout(rect=(0, 0.02, 1, 0.98))
    folder = os.path.dirname(out_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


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
            try:
                results = read_summary_v2(csv_path)              # v2: 유전 형태별 칸, 아들·딸 막대
                plot_summary_by_mode(results, png_path, title)
            except ValueError:
                results = read_summary(csv_path)                 # v1 형식 요약 CSV
                plot_risk_bars(results, png_path, title)
        except (FileNotFoundError, ValueError) as e:
            print(f"  오류: {e}")
            print("  (먼저 python run_pipeline.py 를 실행했는지 확인하세요)")
            continue
        print(f"  그래프 {len(results)}건 -> {png_path}")


if __name__ == "__main__":
    main()
