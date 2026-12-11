import unittest

import calculator as calc
import genetics as g
import result_image as ri


def people(**changes):
    choices = {role: ("unknown", calc.NO_TEST) for role in g.ROLES}
    choices.update(changes)
    return calc.build_people(choices)


class TestResultImage(unittest.TestCase):

    def check_png(self, mode, ppl):
        result = g.calc_risk(mode, ppl)
        data = ri.result_png(mode, "test disease", ppl, result, dpi=50)
        self.assertTrue(data.startswith(b"\x89PNG"))
        self.assertGreater(len(data), 5000)

    def test_exact_result(self):          # 막대 2개 (아들, 딸)
        self.check_png("XLR", people(father=("unaffected", calc.NO_TEST), mother=("unaffected", "XAXa")))

    def test_range_result(self):          # 범위 → 막대 4개 (최소·최대)
        self.check_png("AR", people(father=("affected", calc.NO_TEST), mother=("unaffected", calc.NO_TEST)))

    def test_all_modes(self):
        for mode in g.MODES:
            with self.subTest(mode=mode):
                self.check_png(mode, people(father=("unaffected", calc.NO_TEST), mother=("unaffected", calc.NO_TEST)))

    def test_figure_has_pedigree_and_table(self):
        ppl = people(father=("affected", calc.NO_TEST), mother=("unaffected", calc.NO_TEST))
        result = g.calc_risk("AR", ppl)
        fig = ri.make_result_figure("AR", "", ppl, result)
        self.assertEqual(len(fig.axes), 2)                    # 가계도, 분포 표
        pedigree = [t.get_text() for t in fig.axes[0].texts]
        self.assertIn("아버지", pedigree)
        self.assertIn("자녀", pedigree)
        table = [t.get_text() for t in fig.axes[1].texts]
        for name in ("아들", "딸", "환자", "보인자", "정상"):
            self.assertIn(name, table)
        self.assertNotIn("성별 미정", table)
        notes = [t.get_text() for t in fig.texts]
        self.assertIn(calc.CARRIER_NOTE, notes)
        self.assertIn(calc.RANGE_NOTE, notes)
        self.assertTrue(any("이미 태어난 자녀 정보는 계산에 반영하지 않습니다" in n for n in notes))
        self.assertIn(calc.percent_range(result["son"]), table)

    def test_table_hides_carrier_for_dominant(self):
        ppl = people(father=("affected", calc.NO_TEST), mother=("unaffected", calc.NO_TEST))
        fig = ri.make_result_figure("AD", "", ppl, g.calc_risk("AD", ppl))
        table = [t.get_text() for t in fig.axes[1].texts]
        self.assertIn("환자", table)
        self.assertNotIn("보인자", table)
    def test_table_headers_centered_over_values(self):
        """표 머리글(색 네모 + 글자) 묶음의 가운데가 아래 숫자 칸의 가운데와 같다."""
        ppl = people(father=("affected", calc.NO_TEST), mother=("unaffected", calc.NO_TEST))
        result = g.calc_risk("AR", ppl)
        fig = ri.make_result_figure("AR", "", ppl, result)
        ax = fig.axes[1]
        renderer = fig.canvas.get_renderer()
        to_axes = ax.transAxes.inverted()
        texts = {t.get_text(): t for t in ax.texts}
        boxes = [p for p in ax.patches]
        for name, box in zip(("환자", "보인자", "정상"), boxes):
            label = texts[name].get_window_extent(renderer).transformed(to_axes)
            group_center = (box.get_x() + label.x1) / 2
            value = [t for t in ax.texts if t.get_text() == calc.percent_range(
                calc.outcome_table(result)[0][{"환자": "affected", "보인자": "carrier", "정상": "unaffected"}[name]])]
            value_x = value[0].get_position()[0]
            self.assertAlmostEqual(group_center, value_x, delta=0.005)


if __name__ == "__main__":
    unittest.main()
