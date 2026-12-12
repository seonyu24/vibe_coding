"""result_image.py — 웹 계산기의 '결과 그림(PNG) 내려받기'용 그림 한 장을 만든다.

그림 구성 (위에서 아래로)
    제목, 질환·유전 형태
    3세대 가계도 (□ 남성, ○ 여성, ◇ 자녀 / 칠한 기호 = 환자, 가운데 점 = 보인자, ? = 상태 모름)
    자녀 상태별 확률 표 (아들·딸 × 환자 / 보인자 / 정상) + 보인자·범위 설명
    진단 불가 문구

계산은 하지 않는다. genetics.calc_risk의 결과를 받아 그리기만 한다.
한글 글꼴은 Windows(맑은 고딕) → Mac(AppleGothic) → 리눅스(Noto Sans CJK, 나눔고딕) 순서로 있는 것을 쓴다.
"""

import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, patches

import calculator as calc
import genetics as g
import plot_results as pr

_FONT_CANDIDATES = ["Malgun Gothic", "AppleGothic", "Noto Sans CJK KR", "NanumGothic"]
_installed = {f.name for f in font_manager.fontManager.ttflist}
KOREAN_FONT = next((f for f in _FONT_CANDIDATES if f in _installed), None)

AFFECTED_COLOR = "#c53030"
INK = "#222222"

# 가계도 좌표 (가로 600 x 세로 330, 위쪽이 0)
POS = {
    "paternal_grandfather": (80, 45), "paternal_grandmother": (200, 45),
    "maternal_grandfather": (400, 45), "maternal_grandmother": (520, 45),
    "father": (140, 160), "mother": (460, 160),
}
CHILD = (300, 265)
HALF = 20                      # 기호 크기의 절반


def _draw_person(ax, mode, role, phenotype, genotype_text):
    x, y = POS[role]
    sex = g.SEX_OF_ROLE[role]
    face = AFFECTED_COLOR if phenotype == "affected" else "white"
    if sex == "M":
        shape = patches.Rectangle((x - HALF, y - HALF), 2 * HALF, 2 * HALF, facecolor=face, edgecolor=INK, lw=2)
    else:
        shape = patches.Circle((x, y), HALF, facecolor=face, edgecolor=INK, lw=2)
    ax.add_patch(shape)
    if phenotype == "unknown":
        ax.text(x, y, "?", ha="center", va="center", fontsize=15, fontweight="bold", color=INK)
    elif genotype_text and g.is_carrier(mode, g.parse_genotype(mode, sex, genotype_text)):
        ax.add_patch(patches.Circle((x, y), 5, facecolor=INK, edgecolor=INK))
    status = calc.PHENOTYPE_LABELS[phenotype] + (f" · {genotype_text}" if genotype_text else "")
    ax.text(x, y + HALF + 14, calc.ROLE_LABELS[role], ha="center", va="center", fontsize=11,
            fontweight="bold", color=INK)
    ax.text(x, y + HALF + 31, status, ha="center", va="center", fontsize=9.5, color="#555555")


def draw_pedigree(ax, mode, people, result, show_result=True):
    """ax에 3세대 가계도를 그린다. people: calc.build_people의 반환값 {role: (phenotype, 검사 결과 글자)}
    show_result=False면 자녀 기호 옆에 발병 확률을 적지 않는다 (아래 표에 같은 값이 있으므로)."""
    ax.set_xlim(0, 600)
    ax.set_ylim(330, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    line = dict(color=INK, lw=2, zorder=0)
    for left, right, child in (("paternal_grandfather", "paternal_grandmother", "father"),
                               ("maternal_grandfather", "maternal_grandmother", "mother")):
        (x1, y1), (x2, _), (cx, cy) = POS[left], POS[right], POS[child]
        mid = (x1 + x2) / 2
        ax.plot([x1, x2], [y1, y1], **line)                 # 결혼선
        ax.plot([mid, mid], [y1, cy - HALF - 18], **line)   # 내림선
        ax.plot([mid, cx], [cy - HALF - 18, cy - HALF - 18], **line)
        ax.plot([cx, cx], [cy - HALF - 18, cy - HALF], **line)
    (fx, fy), (mx, _) = POS["father"], POS["mother"]
    ccx, ccy = CHILD
    ax.plot([fx, mx], [fy, fy], **line)
    ax.plot([ccx, ccx], [fy, ccy - HALF - 4], **line)
    for role in g.ROLES:
        _draw_person(ax, mode, role, *people[role])

    d = HALF + 4                                             # 자녀(앞으로 태어날 아이): 성별 미정 마름모
    ax.add_patch(patches.Polygon([(ccx, ccy - d), (ccx + d, ccy), (ccx, ccy + d), (ccx - d, ccy)],
                                 closed=True, facecolor="white", edgecolor=INK, lw=2, linestyle="--"))
    ax.text(ccx, ccy, "?", ha="center", va="center", fontsize=15, fontweight="bold", color=INK)
    if not show_result:
        ax.text(ccx + d + 12, ccy, "자녀", ha="left", va="center", fontsize=11, fontweight="bold", color=INK)
    else:
        ax.text(ccx + d + 12, ccy - 14, "자녀", ha="left", va="center", fontsize=11, fontweight="bold",
                color=INK)
        ax.text(ccx + d + 12, ccy + 4, f"아들 {calc.percent_range(result['son'])}", ha="left", va="center",
                fontsize=11, fontweight="bold", color=AFFECTED_COLOR)
        ax.text(ccx + d + 12, ccy + 21, f"딸 {calc.percent_range(result['daughter'])}", ha="left", va="center",
                fontsize=11, fontweight="bold", color=AFFECTED_COLOR)
    ax.text(300, 322, "□ 남성  ○ 여성  ◇ 자녀 · 칠한 기호 = 환자 · 가운데 점 = 보인자(검사) · ? = 상태 모름",
            ha="center", va="center", fontsize=8.5, color="#666666")


def draw_outcome_table(ax, result):
    """ax에 자녀 상태별 확률 표를 그린다 (웹 화면의 표와 같은 모양).

    칸 = 아들 / 딸, 줄 = 환자(발병 확률, 크게) / 보인자 / 정상. 보인자가 없는 결과는 보인자 줄을 뺀다.
    """
    table = calc.outcome_table(result)
    kinds = [k for k in calc.OUTCOME_ORDER if k != "carrier" or calc.has_carrier(table)]
    ax.axis("off")
    col_x = [0.53, 0.82]                                 # 아들, 딸 칸의 가운데 (축 너비 기준)
    weights = [0.8] + [1.7 if k == "affected" else 1.0 for k in kinds]   # 머리글, 각 줄의 높이 비율
    total = sum(weights)
    edges = [1.0]
    for w in weights:
        edges.append(edges[-1] - w / total)
    centers = [(a + b) / 2 for a, b in zip(edges, edges[1:])]
    for x, row in zip(col_x, table):                     # 머리글: 아들, 딸
        ax.text(x, centers[0], row["자녀"], ha="center", va="center", fontsize=12, fontweight="bold",
                color="#444444", transform=ax.transAxes)
    for y in edges[1:]:                                  # 줄 사이 구분선
        ax.plot([0.02, 0.98], [y, y], color="#dddddd", lw=1, transform=ax.transAxes)
    box_w, box_h = 0.022, 0.06
    big_h = 1.7 / total                                  # 환자 줄 높이 (축 높이 기준), 글자 간격은 이에 비례
    for kind, y in zip(kinds, centers[1:]):
        big = kind == "affected"
        ax.add_patch(patches.Rectangle((0.04, y - box_h / 2), box_w, box_h, transform=ax.transAxes,
                                       facecolor=pr.OUTCOME_COLORS[kind], edgecolor="none"))
        name = calc.OUTCOME_LABELS[kind] + (" (발병 확률)" if big else "")
        ax.text(0.04 + box_w + 0.015, y, name, ha="left", va="center", fontsize=12.5 if big else 11.5,
                fontweight="bold", color=INK, transform=ax.transAxes)
        for x, row in zip(col_x, table):
            if big:
                ax.text(x, y + 0.09 * big_h, calc.percent_range(row[kind]), ha="center", va="center", fontsize=19,
                        fontweight="bold", color=AFFECTED_COLOR, transform=ax.transAxes)
                ax.text(x, y - 0.24 * big_h, calc.fraction_text(row[kind]), ha="center", va="center", fontsize=9,
                        color="#777777", transform=ax.transAxes)
            else:
                ax.text(x, y, calc.percent_range(row[kind]), ha="center", va="center", fontsize=12,
                        color=INK, transform=ax.transAxes)


def make_result_figure(mode, disease, people, result, child_result=False):
    """결과 그림 한 장 (matplotlib Figure)."""
    with plt.rc_context({"font.family": KOREAN_FONT or "sans-serif", "axes.unicode_minus": False}):
        fig = plt.figure(figsize=(8, 8.6), facecolor="white")
        fig.text(0.5, 0.965, "멘델 유전병 발병 확률 계산 결과", ha="center", fontsize=17, fontweight="bold")
        disease_text = f"질환: {disease} · " if disease else ""
        fig.text(0.5, 0.937, f"{disease_text}유전 형태: {g.MODE_NAMES[mode]} ({mode})", ha="center",
                 fontsize=11, color="#444444")

        draw_pedigree(fig.add_axes([0.03, 0.50, 0.94, 0.42]), mode, people, result, show_result=child_result)

        table = calc.outcome_table(result)
        n_kinds = 3 if calc.has_carrier(table) else 2
        height = 0.055 * (0.8 + 1.7 + (n_kinds - 1))      # 머리글 + 환자(큰 줄) + 나머지 줄
        top = 0.475
        draw_outcome_table(fig.add_axes([0.1, top - height, 0.8, height]), result)
        y = top - height - 0.03
        notes = calc.table_notes(result)                 # 보인자·범위 설명
        example = calc.range_example(mode, result)       # 범위면 실제 예시도
        if example:
            notes.append(f"예) {example} · 가능한 값: {calc.possible_values(result)}")
        for note in notes:
            fig.text(0.5, y, note, ha="center", fontsize=9, color="#666666")
            y -= 0.025
        fig.text(0.5, y - 0.01, "※ 학습용 모형입니다. 멘델 유전 100%, 침투도 100%를 가정하며 "
                                "실제 진단이나 유전 상담의 근거로 사용할 수 없습니다.",
                 ha="center", fontsize=8.5, color=AFFECTED_COLOR)
        fig.text(0.5, y - 0.035, "자녀는 앞으로 태어날 아이이며, 이미 태어난 자녀 정보는 계산에 반영하지 않습니다.",
                 ha="center", fontsize=8.5, color=AFFECTED_COLOR)
    return fig


def result_png(mode, disease, people, result, dpi=150, child_result=False):
    """결과 그림을 PNG 바이트로 (내려받기 버튼용)."""
    fig = make_result_figure(mode, disease, people, result, child_result=child_result)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, facecolor="white", bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return buf.getvalue()
