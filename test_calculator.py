"""test_calculator.py — 웹 계산기 보조 함수(calculator.py)와 결과 그래프 테스트

실행: python -m unittest test_calculator -v
"""

import csv
import io
import unittest
from fractions import Fraction as F

import calculator as calc
import genetics as g
import plot_results as pr

U = ("unknown", "")


def family(**roles):
    people = {r: U for r in g.ROLES}
    people.update(roles)
    return people


class TestInputs(unittest.TestCase):

    def test_genotype_options_follow_mode_and_sex(self):
        self.assertEqual(calc.genotype_options("AR", "father"), [calc.NO_TEST, "AA", "Aa", "aa"])
        self.assertEqual(calc.genotype_options("XLR", "father"), [calc.NO_TEST, "XAY", "XaY"])
        self.assertEqual(calc.genotype_options("YL", "mother"), [calc.NO_TEST, "XX"])

    def test_build_people_turns_no_test_into_blank(self):
        people = calc.build_people({"father": ("affected", calc.NO_TEST), "mother": ("unaffected", "Aa")})
        self.assertEqual(people["father"], ("affected", ""))
        self.assertEqual(people["mother"], ("unaffected", "Aa"))
        self.assertEqual(people["paternal_grandfather"], ("unknown", ""))   # 고르지 않은 사람은 모름
        self.assertEqual(set(people), set(g.ROLES))


class TestExplanations(unittest.TestCase):

    def test_dist_text(self):
        self.assertEqual(calc.dist_text("AR", {("N", "N"): F(1, 3), ("M", "N"): F(2, 3)}), "AA 1/3, Aa 2/3")
        self.assertEqual(calc.dist_text("XLR", {("XN", "Y"): F(1)}), "XAY 1")

    def test_range_reason_names_uncertain_parent(self):
        r = g.calc_risk("AR", family(father=("affected", ""), mother=("unaffected", "")))
        self.assertEqual(calc.uncertain_parents(r), ["mother"])
        self.assertIn("어머니", calc.range_reason("AR", r))

    def test_no_reason_when_exact(self):
        r = g.calc_risk("AR", family(father=("unaffected", "Aa"), mother=("unaffected", "Aa")))
        self.assertEqual(calc.range_reason("AR", r), "")

    def test_scenario_rows(self):
        gp = {role: ("unaffected", "Aa") for role in g.GRANDPARENT_ROLES}
        r = g.calc_risk("AR", family(**gp, father=("unaffected", ""), mother=("unaffected", "")))
        rows = calc.scenario_rows("AR", r)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["아버지 (추정)"], "AA 1/3, Aa 2/3")
        self.assertEqual(rows[0]["아들 발병"], "0.1111 (1/9)")

    def test_punnett_x_linked(self):
        cols, rows = calc.punnett("XLR", ("XN", "Y"), ("XM", "XN"))
        self.assertEqual(cols, ["X(A)", "Y"])
        self.assertEqual(rows[0], ("X(a)", ["XAXa (보인자)", "XaY (환자)"]))

    def test_parent_pairs_sorted_by_probability(self):
        gp = {role: ("unaffected", "Aa") for role in g.GRANDPARENT_ROLES}
        r = g.calc_risk("AR", family(**gp, father=("unaffected", ""), mother=("unaffected", "")))
        probs = [p for _, _, p in calc.parent_pairs(r)]
        self.assertEqual(probs, sorted(probs, reverse=True))
        self.assertEqual(probs[0], F(4, 9))       # Aa x Aa = 2/3 x 2/3

    def test_short_range(self):
        self.assertEqual(calc.short_range((F(0), F(1, 4))), "0.00 ~ 0.25")
        self.assertEqual(calc.short_range((F(1, 9), F(1, 9))), "0.11")

    def test_korean_message(self):
        msg = "paternal_grandfather: 표현형(unaffected) / father: 표현형(affected)"
        self.assertEqual(calc.korean_message(msg), "친할아버지: 표현형(정상) / 아버지: 표현형(환자)")


class TestCsvAndExamples(unittest.TestCase):

    def test_result_csv(self):
        text = calc.result_csv("XLR", "hemophilia", family(father=("unaffected", ""), mother=("unaffected", "XAXa")))
        row = list(csv.DictReader(io.StringIO(text)))[0]
        self.assertEqual((row["case_id"], row["son_min"], row["daughter_min"]), ("web_input", "0.5", "0.0"))

    def test_result_csv_contradiction_raises(self):
        with self.assertRaises(ValueError):
            calc.result_csv("YL", "", family(mother=("affected", "")))

    def test_every_example_loads(self):
        examples = calc.example_cases()
        self.assertGreaterEqual(len(examples), 50)
        for label, path in examples:
            mode, disease, choices = calc.load_example(path)
            self.assertIn(mode, g.MODES, label)
            for role, (phenotype, genotype) in choices.items():
                self.assertIn(genotype, calc.genotype_options(mode, role), (label, role))


class TestDiseaseHelpers(unittest.TestCase):

    ROW = {"orphacode": "399", "name": "Huntington disease", "inheritance": "AD",
           "disorder_group": "Disorder", "age_of_onset": "Adolescent; Adult; Childhood; Elderly"}

    def test_label_and_options(self):
        self.assertEqual(calc.disease_label(self.ROW), "Huntington disease (AD)")
        self.assertEqual(calc.disease_options([self.ROW]), [calc.DISEASE_NONE, "Huntington disease (AD)"])

    def test_note_mentions_source_and_late_onset(self):
        note = calc.disease_note(self.ROW)
        self.assertIn("ORPHA:399", note)
        self.assertIn("Orphanet", note)
        self.assertIn("청소년기 이후", note)

    def test_no_late_onset_note_for_childhood(self):
        row = dict(self.ROW, age_of_onset="Infancy")
        self.assertNotIn("청소년기 이후", calc.disease_note(row))

    def test_real_labels_are_unique(self):
        import prepare_diseases as pdz
        rows = pdz.load_diseases()
        labels = [calc.disease_label(r) for r in rows]
        self.assertEqual(len(labels), len(set(labels)))


class TestChildOutcomePlot(unittest.TestCase):

    def test_exact_result_has_two_bars(self):
        r = g.calc_risk("XLR", family(father=("unaffected", ""), mother=("unaffected", "XAXa")))
        bars = pr._outcome_bars(r)
        self.assertEqual([b[0] for b in bars], ["Son", "Daughter"])
        self.assertEqual(bars[0][1]["affected"], F(1, 2))
        self.assertEqual(bars[1][1]["carrier"], F(1, 2))

    def test_range_result_has_min_and_max_bars(self):
        r = g.calc_risk("AR", family(father=("affected", ""), mother=("unaffected", "")))
        names = [b[0] for b in pr._outcome_bars(r)]
        self.assertEqual(names, ["Son (min)", "Son (max)", "Daughter (min)", "Daughter (max)"])

    def test_figure_is_created(self):
        r = g.calc_risk("YL", family(father=("affected", ""), mother=("unaffected", "")))
        fig = pr.plot_child_outcome(r)
        self.assertEqual(len(fig.axes), 1)
        pr.plt.close(fig)


if __name__ == "__main__":
    unittest.main()
