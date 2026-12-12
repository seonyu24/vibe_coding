import base64
import re
import unittest

import calculator as calc
import genetics as g
import pedigree_view as pv


def svg_of(img_tag):
    """<img src="data:image/svg+xml;base64,..."> 에서 SVG 글자를 꺼낸다."""
    data = re.search(r"base64,([^\"]+)", img_tag).group(1)
    return base64.b64decode(data).decode("utf-8")


def family(**changes):
    choices = {role: ("unknown", calc.NO_TEST) for role in g.ROLES}
    choices.update(changes)
    return calc.build_people(choices)


class TestSymbols(unittest.TestCase):

    def test_male_is_square_female_is_circle(self):
        self.assertIn("<rect", svg_of(pv.symbol_img("AR", "M", "unaffected", "")))
        self.assertIn("<circle", svg_of(pv.symbol_img("AR", "F", "unaffected", "")))

    def test_affected_is_filled(self):
        self.assertIn(f'fill="{pv.AFFECTED_COLOR}"', svg_of(pv.symbol_img("AD", "M", "affected", "")))
        self.assertNotIn(f'fill="{pv.AFFECTED_COLOR}"', svg_of(pv.symbol_img("AD", "M", "unaffected", "")))

    def test_unknown_has_question_mark(self):
        self.assertIn(">?</text>", svg_of(pv.symbol_img("AR", "F", "unknown", "")))

    def test_tested_carrier_has_center_dot(self):
        dot = 'r="6"'
        self.assertIn(dot, svg_of(pv.symbol_img("AR", "M", "unaffected", "Aa")))
        self.assertNotIn(dot, svg_of(pv.symbol_img("AR", "M", "unaffected", "AA")))
        self.assertNotIn(dot, svg_of(pv.symbol_img("AR", "M", "unaffected", "")))       # 검사 안 함
        self.assertIn(dot, svg_of(pv.symbol_img("XLR", "F", "unaffected", "XAXa")))

    def test_ink_color_applied(self):
        svg = svg_of(pv.symbol_img("AR", "M", "unaffected", "", ink=pv.INK_DARK))
        self.assertIn(pv.INK_DARK, svg)
        self.assertNotIn("currentColor", svg)

    def test_child_is_dashed_diamond(self):
        svg = svg_of(pv.child_img())
        self.assertIn("<polygon", svg)
        self.assertIn("stroke-dasharray", svg)

    def test_connector_lines(self):
        svg = svg_of(pv.connector_img([(25, 75, 50)]))
        self.assertEqual(svg.count("<line"), 4)          # 왼쪽·오른쪽 내림선, 가로선, 자녀로 내려가는 선
        self.assertIn('preserveAspectRatio="none"', svg)


class TestOutcomeTable(unittest.TestCase):

    def test_recessive_shows_carrier_column(self):
        result = g.calc_risk("AR", family(father=("affected", ""), mother=("unaffected", "")))
        html = pv.outcome_table_html(result)
        for word in ("아들", "딸", "환자 (발병 확률)", "보인자", "정상"):
            self.assertIn(word, html)
        self.assertNotIn("성별 미정", html)
        self.assertIn(calc.percent_range(result["son"]), html)
        self.assertIn(calc.fraction_text(result["son"]), html)              # 정확한 값(분수)
        self.assertLess(html.index("환자"), html.index("보인자"))            # 환자 줄이 맨 위

    def test_x_linked_has_no_any_row(self):
        result = g.calc_risk("XLR", family(father=("unaffected", ""), mother=("unaffected", "XAXa")))
        html = pv.outcome_table_html(result)
        self.assertNotIn("성별 미정", html)
        self.assertIn("50%", html)

    def test_dominant_hides_carrier_column(self):
        result = g.calc_risk("AD", family(father=("affected", ""), mother=("unaffected", "")))
        html = pv.outcome_table_html(result)
        self.assertIn("환자", html)
        self.assertNotIn("보인자", html)


if __name__ == "__main__":
    unittest.main()
