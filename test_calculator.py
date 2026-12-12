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

    def test_range_example(self):
        r = g.calc_risk("AR", family(father=("affected", ""), mother=("unaffected", "")))
        self.assertEqual(calc.range_example("AR", r), "어머니가 AA이면 0%, 어머니가 Aa(보인자)이면 50%")
        self.assertIn("예를 들어 어머니가 AA이면 0%", calc.range_reason("AR", r))
        self.assertIn("조부모 조합에 따라 가능한 값은", calc.range_reason("AR", r))
        exact = g.calc_risk("XLR", family(father=("unaffected", ""), mother=("unaffected", "XAXa")))
        self.assertEqual(calc.range_example("XLR", exact), "")

    def test_possible_values_include_middle_values(self):
        """범위의 양 끝뿐 아니라 그 사이 값도 가능하다 (case02: 0%, 25%, 33.3%, 50%)."""
        ex = dict(calc.example_cases())
        key = [k for k in ex if "case02" in k][0]
        mode, _, choices = calc.load_example(ex[key])
        r = g.calc_risk(mode, calc.build_people(choices))
        self.assertEqual(calc.possible_values(r), "0%, 25%, 33.3%, 50%")
        self.assertIn("가능한 값은 0%, 25%, 33.3%, 50%입니다", calc.range_reason(mode, r))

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

    def test_outcome_rows_exact(self):
        result = g.calc_risk("XLR", family(father=("unaffected", ""), mother=("unaffected", "XAXa")))
        rows = calc.outcome_rows(result)
        self.assertEqual(sorted({r["자녀"] for r in rows}), ["딸", "아들"])
        son = {r["상태"]: r for r in rows if r["자녀"] == "아들"}
        self.assertAlmostEqual(son["환자"]["확률"], 0.5)
        self.assertEqual(son["환자"]["표시"], "50%")
        self.assertAlmostEqual(son["정상"]["시작"], 0.5)
        self.assertAlmostEqual(son["정상"]["끝"], 1.0)

    def test_outcome_rows_range_has_low_and_high(self):
        result = g.calc_risk("AR", family(father=("affected", ""), mother=("unaffected", "")))
        names = {r["자녀"] for r in calc.outcome_rows(result)}
        self.assertEqual(names, {"아들 · 가장 낮은 경우", "아들 · 가장 높은 경우",
                                 "딸 · 가장 낮은 경우", "딸 · 가장 높은 경우"})

    def test_outcome_rows_each_bar_sums_to_one(self):
        result = g.calc_risk("AD", family(father=("affected", ""), mother=("unaffected", "")))
        totals = {}
        for r in calc.outcome_rows(result):
            totals[r["자녀"]] = totals.get(r["자녀"], 0) + r["확률"]
        for total in totals.values():
            self.assertAlmostEqual(total, 1.0)

    def test_outcome_table_matches_calc_risk(self):
        for mode, fam in (("AR", family(father=("affected", ""), mother=("unaffected", ""))),
                          ("XLR", family(father=("unaffected", ""), mother=("unaffected", "XAXa"))),
                          ("AD", family(father=("affected", ""), mother=("unaffected", "")))):
            with self.subTest(mode=mode):
                result = g.calc_risk(mode, fam)
                table = {row["자녀"]: row for row in calc.outcome_table(result, include_any=True)}
                self.assertEqual(table["아들"]["affected"], result["son"])
                self.assertEqual(table["딸"]["affected"], result["daughter"])
                self.assertEqual(table["성별 미정"]["affected"], result["any"])
                if result["carrier"] is not None:
                    self.assertEqual(table["성별 미정"]["carrier"], result["carrier"])

    def test_outcome_table_xlr_values(self):
        result = g.calc_risk("XLR", family(father=("unaffected", ""), mother=("unaffected", "XAXa")))
        table = {row["자녀"]: row for row in calc.outcome_table(result)}
        self.assertEqual(table["아들"]["affected"], (F(1, 2), F(1, 2)))
        self.assertEqual(table["아들"]["carrier"], (F(0), F(0)))           # 아들은 보인자가 될 수 없음
        self.assertEqual(table["딸"]["carrier"], (F(1, 2), F(1, 2)))
        self.assertTrue(calc.has_carrier(calc.outcome_table(result)))

    def test_outcome_table_son_daughter_only(self):
        xlr = g.calc_risk("XLR", family(father=("unaffected", ""), mother=("unaffected", "XAXa")))
        self.assertEqual([r["자녀"] for r in calc.outcome_table(xlr)], ["아들", "딸"])
        with_any = calc.outcome_table(xlr, include_any=True)
        self.assertEqual(with_any[2]["자녀"], "성별 미정")
        self.assertEqual(with_any[2]["affected"], (F(1, 4), F(1, 4)))      # (1/2 + 0) / 2

    def test_table_notes(self):
        ar_range = g.calc_risk("AR", family(father=("affected", ""), mother=("unaffected", "")))
        self.assertEqual(calc.table_notes(ar_range), [calc.CARRIER_NOTE, calc.RANGE_NOTE])
        xlr_exact = g.calc_risk("XLR", family(father=("unaffected", ""), mother=("unaffected", "XAXa")))
        self.assertEqual(calc.table_notes(xlr_exact), [calc.CARRIER_NOTE])
        ad_range = g.calc_risk("AD", family(father=("affected", ""), mother=("unaffected", "")))
        self.assertEqual(calc.table_notes(ad_range), [calc.RANGE_NOTE])          # 우성: 보인자 없음

    def test_has_carrier_false_for_dominant(self):
        result = g.calc_risk("AD", family(father=("affected", ""), mother=("unaffected", "")))
        self.assertFalse(calc.has_carrier(calc.outcome_table(result)))

    def test_filter_rows_case_sensitive(self):
        rows = [{"아버지 (추정)": "Dd 1", "어머니 (추정)": "dd 1/2, Dd 1/2"},
                {"아버지 (추정)": "DD 1/3, Dd 2/3", "어머니 (추정)": "dd 1"}]
        self.assertEqual(calc.filter_rows(rows, "DD"), [rows[1]])      # Dd, dd는 찾지 않음
        self.assertEqual(calc.filter_rows(rows, "Dd"), rows)
        self.assertEqual(calc.filter_rows(rows, "dd 1"), rows)
        self.assertEqual(calc.filter_rows(rows, "XAXa"), [])
        self.assertEqual(calc.filter_rows(rows, "  "), rows)            # 빈 검색어 = 전체

    def test_percent(self):
        self.assertEqual(calc.percent(F(1, 4)), "25%")
        self.assertEqual(calc.percent(F(1, 9)), "11.1%")
        self.assertEqual(calc.percent(F(2, 3)), "66.7%")
        self.assertEqual(calc.percent(F(0)), "0%")
        self.assertEqual(calc.percent(F(1)), "100%")
        self.assertEqual(calc.percent(F(1, 16)), "6.3%")          # 6.25 → 반올림 6.3
        self.assertEqual(calc.percent(0.5), "50%")                # 소수(float)도 받음

    def test_fraction_text(self):
        self.assertEqual(calc.fraction_text((F(1, 9), F(1, 9))), "1/9")
        self.assertEqual(calc.fraction_text((F(0), F(1, 2))), "0 ~ 1/2")
        self.assertEqual(calc.fraction_text((F(1), F(1))), "1")

    def test_percent_range(self):
        self.assertEqual(calc.percent_range((F(0), F(1, 4))), "0% ~ 25%")
        self.assertEqual(calc.percent_range((F(1, 9), F(1, 9))), "11.1%")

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
