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
        self.assertEqual(len(fig.axes), 2)                    # 가계도, 상태별 확률 표
        pedigree = [t.get_text() for t in fig.axes[0].texts]
        self.assertIn("아버지", pedigree)
        self.assertIn("자녀", pedigree)
        table = [t.get_text() for t in fig.axes[1].texts]
        for name in ("아들", "딸", "환자 (발병 확률)", "보인자", "정상"):
            self.assertIn(name, table)
        self.assertNotIn("성별 미정", table)
        self.assertIn(calc.percent_range(result["son"]), table)
        self.assertIn(calc.fraction_text(result["son"]), table)          # 정확한 값(분수)
        notes = [t.get_text() for t in fig.texts]
        self.assertIn(calc.CARRIER_NOTE, notes)
        self.assertIn(calc.RANGE_NOTE, notes)
        self.assertTrue(any(n.startswith("예) 어머니가 AA이면 0%, 어머니가 Aa(보인자)이면 50%") for n in notes))
        self.assertFalse(any(t.startswith("아들 ") for t in pedigree))       # 가계도에는 퍼센트를 적지 않음
        self.assertTrue(any("이미 태어난 자녀 정보는 계산에 반영하지 않습니다" in n for n in notes))

    def test_table_hides_carrier_for_dominant(self):
        ppl = people(father=("affected", calc.NO_TEST), mother=("unaffected", calc.NO_TEST))
        fig = ri.make_result_figure("AD", "", ppl, g.calc_risk("AD", ppl))
        table = [t.get_text() for t in fig.axes[1].texts]
        self.assertIn("환자 (발병 확률)", table)
        self.assertNotIn("보인자", table)

    def test_son_daughter_columns_line_up(self):
        """머리글(아들, 딸)과 그 아래 값들이 같은 가로 위치(칸 가운데)에 있다."""
        ppl = people(father=("unaffected", calc.NO_TEST), mother=("unaffected", "XAXa"))
        result = g.calc_risk("XLR", ppl)
        fig = ri.make_result_figure("XLR", "", ppl, result)
        texts = fig.axes[1].texts
        x_of = {t.get_text(): t.get_position()[0] for t in texts}
        son_x, daughter_x = x_of["아들"], x_of["딸"]
        values = [t for t in texts if t.get_text().endswith("%")]
        for t in values:
            self.assertIn(round(t.get_position()[0], 6), {round(son_x, 6), round(daughter_x, 6)})

if __name__ == "__main__":
    unittest.main()
