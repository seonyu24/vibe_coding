"""pedigree_view.py — 웹 계산기 화면에 넣을 그림·표 조각(HTML 글자)을 만든다.

Streamlit 없이 동작하는 순수 함수만 둔다 (테스트하기 쉽게).
    - 가계도 기호 그림:   symbol_img, child_img   (□ 남성, ○ 여성, ◇ 자녀)
    - 세대 사이 연결선:   connector_img
    - 자녀 상태별 확률 표: outcome_table_html

Streamlit의 st.html은 <svg> 태그를 지우기 때문에, SVG는 <img src="data:image/svg+xml;base64,...">로 감싼다.
선과 글자 색(ink)은 화면 테마(밝게/어둡게)에 맞춰 app.py가 넘겨준다.
"""

import base64

import calculator as calc
import genetics as g

AFFECTED_COLOR = "#c53030"
OUTCOME_COLORS = {"affected": "#c53030", "carrier": "#ed8936", "unaffected": "#a0aec0"}
INK_LIGHT = "#222222"        # 밝은 테마의 선·글자 색
INK_DARK = "#e8e8e8"         # 어두운 테마의 선·글자 색


def _img(svg_body, view_w, view_h, style, ink, stretch=False):
    """SVG 내용을 <img> 태그 글자로 바꾼다. stretch=True면 가로세로 비율을 무시하고 칸에 맞춰 늘린다."""
    ratio = ' preserveAspectRatio="none"' if stretch else ""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_w} {view_h}"{ratio}>'
           f'{svg_body}</svg>').replace("currentColor", ink)
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img src="data:image/svg+xml;base64,{data}" style="{style}" alt="">'


def symbol_img(mode, sex, phenotype, genotype_text, ink=INK_LIGHT, size=52):
    """한 사람의 가계도 기호.

    남성 □, 여성 ○ / 환자는 빨갛게 칠함 / 검사로 보인자임이 확인되면 가운데 점 / 상태를 모르면 ?

    Args:
        mode: 유전 형태 ("AR" 등)
        sex: "M" 또는 "F"
        phenotype: "affected" / "unaffected" / "unknown"
        genotype_text: 유전자 검사 결과 글자 (예: "Aa"), 검사 안 했으면 ""
    """
    fill = AFFECTED_COLOR if phenotype == "affected" else "none"
    if sex == "M":
        shape = f'<rect x="4" y="4" width="42" height="42" fill="{fill}" stroke="currentColor" stroke-width="3"/>'
    else:
        shape = f'<circle cx="25" cy="25" r="21" fill="{fill}" stroke="currentColor" stroke-width="3"/>'
    mark = ""
    if phenotype == "unknown":
        mark = ('<text x="25" y="33" text-anchor="middle" font-size="24" font-weight="bold" '
                'font-family="sans-serif" fill="currentColor">?</text>')
    elif genotype_text and g.is_carrier(mode, g.parse_genotype(mode, sex, genotype_text)):
        mark = '<circle cx="25" cy="25" r="6" fill="currentColor"/>'
    return _img(shape + mark, 50, 50, f"width:{size}px;height:{size}px", ink)


def child_img(ink=INK_LIGHT, size=52):
    """자녀(앞으로 태어날 아이) 기호: 성별 미정 마름모(점선) + ?"""
    body = ('<polygon points="25,3 47,25 25,47 3,25" fill="none" stroke="currentColor" stroke-width="3" '
            'stroke-dasharray="6 4"/><text x="25" y="33" text-anchor="middle" font-size="24" '
            'font-weight="bold" font-family="sans-serif" fill="currentColor">?</text>')
    return _img(body, 50, 50, f"width:{size}px;height:{size}px", ink)


def connector_img(links, ink=INK_LIGHT, height=38):
    """세대 사이 연결선 (칸 너비에 맞춰 늘어남).

    Args:
        links: [(왼쪽 x%, 오른쪽 x%, 아래로 내려갈 x%)] — 두 사람에게서 내려온 선이 만나 한 사람으로 내려간다.
    """
    body = []
    for a, b, d in links:
        for x1, y1, x2, y2 in ((a, 0, a, 50), (b, 0, b, 50), (a, 50, b, 50), (d, 50, d, 100)):
            body.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="currentColor" '
                        f'stroke-width="2.5" vector-effect="non-scaling-stroke"/>')
    return _img("".join(body), 100, 100, f"width:100%;height:{height}px;display:block", ink, stretch=True)


def outcome_table_html(result):
    """자녀 상태별 확률 표. 칸 = 아들 / 딸, 줄 = 환자(발병 확률, 크게) / 보인자 / 정상.

    환자 줄은 큰 빨간 백분율과 그 아래 정확한 값(분수)을 보여 준다.
    보인자가 나올 수 없는 결과(우성, Y-연관 등)는 보인자 줄을 뺀다.
    """
    table = calc.outcome_table(result)
    kinds = [k for k in calc.OUTCOME_ORDER if k != "carrier" or calc.has_carrier(table)]
    line = "border-bottom:1px solid rgba(128,128,128,.3)"

    def label(kind, size):
        square = (f'<span style="display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:8px;'
                  f'background:{OUTCOME_COLORS[kind]}"></span>')
        name = calc.OUTCOME_LABELS[kind] + (" (발병 확률)" if kind == "affected" else "")
        return f'<td style="padding:10px 14px;font-size:{size}px;font-weight:700;{line}">{square}{name}</td>'

    head = "".join(f'<th style="text-align:center;padding:8px 14px;font-size:18px;{line}">{row["자녀"]}</th>'
                   for row in table)
    body = ""
    for kind in kinds:
        if kind == "affected":
            cells = "".join(
                f'<td style="text-align:center;padding:12px 14px;{line}">'
                f'<div style="font-size:34px;font-weight:700;line-height:1.2;color:{AFFECTED_COLOR}">'
                f'{calc.percent_range(row[kind])}</div>'
                f'<div style="font-size:13px;opacity:.65">{calc.fraction_text(row[kind])}</div></td>' for row in table)
            body += f"<tr>{label(kind, 19)}{cells}</tr>"
        else:
            cells = "".join(f'<td style="text-align:center;padding:10px 14px;font-size:17px;{line}">'
                            f'{calc.percent_range(row[kind])}</td>' for row in table)
            body += f"<tr>{label(kind, 16)}{cells}</tr>"
    return (f'<table style="border-collapse:collapse;width:100%;max-width:760px;table-layout:fixed">'
            f'<colgroup><col style="width:36%"><col style="width:32%"><col style="width:32%"></colgroup>'
            f'<tr><th style="{line}"></th>{head}</tr>{body}</table>')
