"""test_genetics.py — genetics.py 단위 테스트

기대값은 SPEC.md 7절 손계산 정답표와 v1 가상 케이스(test01~08)에서 가져왔다.
실행: python -m unittest test_genetics -v
"""

import unittest
from fractions import Fraction as F

import genetics as g

U = ("unknown", "")


def family(**roles):
    """6명 입력을 만든다. 적지 않은 역할은 unknown(정보 없음)."""
    people = {r: U for r in g.ROLES}
    people.update(roles)
    return people


def un(gt=""):
    return ("unaffected", gt)


def af(gt=""):
    return ("affected", gt)


# ---------------------------------------------------------------------------
# 1. 유전자형·표현형 함수
# ---------------------------------------------------------------------------

class TestGenotypes(unittest.TestCase):

    def test_genotype_counts(self):
        expected = {("AR", "M"): 3, ("AR", "F"): 3, ("AD", "M"): 3, ("AD", "F"): 3,
                    ("XLR", "M"): 2, ("XLR", "F"): 3, ("XLD", "M"): 2, ("XLD", "F"): 3,
                    ("YL", "M"): 2, ("YL", "F"): 1}
        for (mode, sex), n in expected.items():
            self.assertEqual(len(g.all_genotypes(mode, sex)), n, (mode, sex))

    def test_invalid_mode_and_sex(self):
        with self.assertRaises(ValueError):
            g.all_genotypes("XYZ", "M")
        with self.assertRaises(ValueError):
            g.all_genotypes("AR", "male")

    def test_format_and_parse_round_trip(self):
        for mode in g.MODES:
            for sex in ("M", "F"):
                for gt in g.all_genotypes(mode, sex):
                    text = g.format_genotype(mode, gt)
                    self.assertEqual(g.parse_genotype(mode, sex, text), gt)

    def test_parse_examples(self):
        self.assertEqual(g.parse_genotype("AR", "F", "Aa"), ("M", "N"))
        self.assertEqual(g.parse_genotype("AD", "M", "DD"), ("M", "M"))
        self.assertEqual(g.parse_genotype("XLR", "M", " XaY "), ("XM", "Y"))
        self.assertEqual(g.parse_genotype("YL", "M", "XY*"), ("X", "YM"))

    def test_parse_rejects_wrong_sex_or_text(self):
        with self.assertRaises(ValueError):
            g.parse_genotype("XLR", "F", "XaY")      # 여성에게 남성 유전자형
        with self.assertRaises(ValueError):
            g.parse_genotype("XLR", "M", "XAXa")     # 남성에게 여성 유전자형
        with self.assertRaises(ValueError):
            g.parse_genotype("AR", "M", "Dd")        # 다른 형태의 표기

    def test_is_affected_rules(self):
        cases = [
            ("AR", ("N", "N"), False), ("AR", ("M", "N"), False), ("AR", ("M", "M"), True),
            ("AD", ("N", "N"), False), ("AD", ("M", "N"), True), ("AD", ("M", "M"), True),
            ("XLR", ("XM", "XN"), False), ("XLR", ("XM", "XM"), True),
            ("XLR", ("XN", "Y"), False), ("XLR", ("XM", "Y"), True),
            ("XLD", ("XM", "XN"), True), ("XLD", ("XN", "XN"), False),
            ("XLD", ("XM", "Y"), True), ("XLD", ("XN", "Y"), False),
            ("YL", ("X", "YM"), True), ("YL", ("X", "YN"), False), ("YL", ("X", "X"), False),
        ]
        for mode, gt, want in cases:
            self.assertEqual(g.is_affected(mode, gt), want, (mode, gt))

    def test_is_carrier_only_in_recessive(self):
        self.assertTrue(g.is_carrier("AR", ("M", "N")))
        self.assertTrue(g.is_carrier("XLR", ("XM", "XN")))
        self.assertFalse(g.is_carrier("XLR", ("XM", "Y")))   # 남성은 환자이지 보인자가 아님
        self.assertFalse(g.is_carrier("AD", ("M", "N")))     # 우성은 보인자 없음
        self.assertFalse(g.is_carrier("AR", ("M", "M")))

    def test_candidates_by_phenotype(self):
        # AR: 정상인은 AA 또는 Aa
        self.assertEqual(g.candidates("AR", "M", "unaffected"), [("N", "N"), ("M", "N")])
        # AD: 정상인은 dd로 확정, 환자는 Dd 또는 DD
        self.assertEqual(g.candidates("AD", "M", "unaffected"), [("N", "N")])
        self.assertEqual(g.candidates("AD", "M", "affected"), [("M", "N"), ("M", "M")])
        # XLR 남성: 표현형만으로 확정
        self.assertEqual(g.candidates("XLR", "M", "affected"), [("XM", "Y")])
        # unknown이면 전부
        self.assertEqual(len(g.candidates("XLR", "F", "unknown")), 3)

    def test_candidates_with_test_result(self):
        self.assertEqual(g.candidates("AR", "F", "unaffected", "Aa"), [("M", "N")])
        self.assertEqual(g.candidates("AD", "M", "affected", "DD"), [("M", "M")])

    def test_candidates_contradiction_returns_empty(self):
        self.assertEqual(g.candidates("YL", "F", "affected"), [])          # 여성은 Y가 없음
        self.assertEqual(g.candidates("AD", "M", "unaffected", "Dd"), [])  # 침투도 100%
        self.assertEqual(g.candidates("AR", "M", "affected", "Aa"), [])

    def test_candidates_invalid_phenotype(self):
        with self.assertRaises(ValueError):
            g.candidates("AR", "M", "carrier")


# ---------------------------------------------------------------------------
# 2. 분리 법칙과 교배
# ---------------------------------------------------------------------------

class TestCross(unittest.TestCase):

    def test_gametes(self):
        self.assertEqual(g.gametes(("M", "N")), {"M": F(1, 2), "N": F(1, 2)})
        self.assertEqual(g.gametes(("N", "N")), {"N": F(1)})
        self.assertEqual(g.gametes(("XM", "Y")), {"XM": F(1, 2), "Y": F(1, 2)})

    def test_cross_sums_to_one_for_every_pair(self):
        for mode in g.MODES:
            for f_gt in g.all_genotypes(mode, "M"):
                for m_gt in g.all_genotypes(mode, "F"):
                    total = sum(g.cross(mode, f_gt, m_gt).values())
                    self.assertEqual(total, 1, (mode, f_gt, m_gt))

    def test_sex_ratio_is_half(self):
        for mode in g.MODES:
            f_gt = g.all_genotypes(mode, "M")[0]
            m_gt = g.all_genotypes(mode, "F")[0]
            children = g.cross(mode, f_gt, m_gt)
            sons = sum(p for (s, _), p in children.items() if s == "M")
            self.assertEqual(sons, F(1, 2), mode)

    def test_punnett_aa_x_aa(self):
        children = g.cross("AR", ("M", "N"), ("M", "N"))
        by_gt = {}
        for (_, gt), p in children.items():
            by_gt[gt] = by_gt.get(gt, 0) + p
        self.assertEqual(by_gt, {("N", "N"): F(1, 4), ("M", "N"): F(1, 2), ("M", "M"): F(1, 4)})

    def test_x_linked_father_gives_x_to_daughters_only(self):
        children = g.cross("XLR", ("XM", "Y"), ("XN", "XN"))
        self.assertEqual(children, {("F", ("XM", "XN")): F(1, 2), ("M", ("XN", "Y")): F(1, 2)})

    def test_y_linked_father_gives_y_to_sons(self):
        children = g.cross("YL", ("X", "YM"), ("X", "X"))
        self.assertEqual(children, {("M", ("X", "YM")): F(1, 2), ("F", ("X", "X")): F(1, 2)})

    def test_parent_distribution_two_thirds(self):
        cands = g.candidates("AR", "M", "unaffected")
        dist = g.parent_distribution("AR", "M", cands, ("M", "N"), ("M", "N"))
        self.assertEqual(dist, {("N", "N"): F(1, 3), ("M", "N"): F(2, 3)})

    def test_parent_distribution_impossible_is_none(self):
        cands = g.candidates("AR", "M", "affected")       # aa
        self.assertIsNone(g.parent_distribution("AR", "M", cands, ("N", "N"), ("N", "N")))

    def test_child_outcome_sums_to_one(self):
        out = g.child_outcome("XLR", {("XN", "Y"): F(1)}, {("XM", "XN"): F(1)})
        for sex in ("son", "daughter"):
            self.assertEqual(sum(out[sex].values()), 1)
        self.assertEqual(out["son"]["affected"], F(1, 2))
        self.assertEqual(out["daughter"]["carrier"], F(1, 2))


# ---------------------------------------------------------------------------
# 3. 손계산 정답표 (SPEC.md 7절)
# ---------------------------------------------------------------------------

class TestHandCalculated(unittest.TestCase):

    def check(self, mode, people, son, daughter, any_child=None):
        r = g.calc_risk(mode, people)
        as_range = lambda v: v if isinstance(v, tuple) else (v, v)
        self.assertEqual(r["son"], as_range(son), "son")
        self.assertEqual(r["daughter"], as_range(daughter), "daughter")
        if any_child is not None:
            self.assertEqual(r["any"], as_range(any_child), "any")
        return r

    # --- 상염색체 열성 ---
    def test_AR04_carrier_x_carrier(self):
        self.check("AR", family(father=un("Aa"), mother=un("Aa")), F(1, 4), F(1, 4), F(1, 4))

    def test_AR07_infer_from_grandparents(self):
        all_carriers = {r: un("Aa") for r in g.GRANDPARENT_ROLES}
        r = self.check("AR", family(**all_carriers, father=un(), mother=un()), F(1, 9), F(1, 9), F(1, 9))
        self.assertEqual(r["n_scenarios"], 1)

    def test_AR08_no_information_gives_range(self):
        self.check("AR", family(father=un(), mother=un()), (0, F(1, 4)), (0, F(1, 4)), (0, F(1, 4)))

    def test_AR_case02_shao(self):
        people = family(paternal_grandfather=un("Aa"), paternal_grandmother=un("Aa"),
                        father=af(), mother=un())
        self.check("AR", people, (0, F(1, 2)), (0, F(1, 2)), (0, F(1, 2)))

    # --- 상염색체 우성 ---
    def test_AD01(self):
        self.check("AD", family(father=af("Dd"), mother=un()), F(1, 2), F(1, 2), F(1, 2))

    def test_AD02_both_affected(self):
        self.check("AD", family(father=af("Dd"), mother=af("Dd")), F(3, 4), F(3, 4), F(3, 4))

    def test_AD03_father_inferred_heterozygous(self):
        people = family(paternal_grandfather=af(), paternal_grandmother=un(),
                        father=af(), mother=un())
        self.check("AD", people, F(1, 2), F(1, 2), F(1, 2))

    def test_AD05_both_grandparents_affected(self):
        people = family(paternal_grandfather=af(), paternal_grandmother=af(),
                        father=af(), mother=un())
        self.check("AD", people, (F(2, 3), 1), (F(2, 3), 1), (F(2, 3), 1))

    # --- X-연관 열성 ---
    def test_XLR01_carrier_mother(self):
        r = self.check("XLR", family(father=un(), mother=un("XAXa")), F(1, 2), 0, F(1, 4))
        self.assertEqual(r["carrier"], (F(1, 4), F(1, 4)))     # 딸의 1/2이 보인자

    def test_XLR02_affected_father(self):
        r = self.check("XLR", family(father=af(), mother=un("XAXA")), 0, 0, 0)
        self.assertEqual(r["scenarios"][0]["outcome"]["daughter"]["carrier"], 1)

    def test_XLR03_obligate_carrier_mother(self):
        people = family(maternal_grandfather=af(), father=un(), mother=un())
        self.check("XLR", people, F(1, 2), 0, F(1, 4))

    def test_XLR04_carrier_grandmother(self):
        people = family(maternal_grandfather=un(), maternal_grandmother=un("XAXa"),
                        father=un(), mother=un())
        self.check("XLR", people, F(1, 4), 0, F(1, 8))

    def test_XLR05_affected_father_carrier_mother(self):
        self.check("XLR", family(father=af(), mother=un("XAXa")), F(1, 2), F(1, 2), F(1, 2))

    # --- X-연관 우성 ---
    def test_XLD01_affected_father(self):
        self.check("XLD", family(father=af(), mother=un()), 0, 1, F(1, 2))

    def test_XLD02_affected_mother(self):
        self.check("XLD", family(father=un(), mother=af("XDXd")), F(1, 2), F(1, 2), F(1, 2))

    def test_XLD03_contradiction(self):
        with self.assertRaises(ValueError):
            g.calc_risk("XLD", family(paternal_grandmother=un(), father=af(), mother=un()))

    # --- Y-연관 ---
    def test_YL01_affected_father(self):
        r = self.check("YL", family(father=af(), mother=un()), 1, 0, F(1, 2))
        self.assertIsNone(r["carrier"])

    def test_YL02_unaffected_father(self):
        self.check("YL", family(father=un(), mother=un()), 0, 0, 0)

    def test_YL03_contradiction(self):
        with self.assertRaises(ValueError):
            g.calc_risk("YL", family(paternal_grandfather=un(), father=af(), mother=un()))

    def test_YL04_affected_woman_is_contradiction(self):
        with self.assertRaises(ValueError):
            g.calc_risk("YL", family(father=un(), mother=af()))


# ---------------------------------------------------------------------------
# 4. v1 가상 케이스(test01~08)가 새 엔진에서도 같은 값을 내는지
# ---------------------------------------------------------------------------

class TestV1Compatibility(unittest.TestCase):
    """v1 status -> v2 입력: normal=AA, carrier=Aa, affected=aa, 부모 unknown=정상·미검사"""

    V1 = {
        "normal": un("AA"), "carrier": un("Aa"), "affected": af(), "unknown": un(),
    }

    def run_v1(self, father, mother, grand=None):
        people = family(father=self.V1[father], mother=self.V1[mother])
        if grand:
            for role in g.GRANDPARENT_ROLES:
                people[role] = self.V1[grand]
        return g.calc_risk("AR", people)["any"]

    def test_v1_cases(self):
        cases = [
            ("normal", "normal", None, (0, 0)),
            ("normal", "carrier", None, (0, 0)),
            ("normal", "affected", None, (0, 0)),
            ("carrier", "carrier", None, (F(1, 4), F(1, 4))),
            ("carrier", "affected", None, (F(1, 2), F(1, 2))),
            ("affected", "affected", None, (1, 1)),
            ("unknown", "unknown", "carrier", (F(1, 9), F(1, 9))),
            ("unknown", "unknown", None, (0, F(1, 4))),
        ]
        for father, mother, grand, want in cases:
            with self.subTest(father=father, mother=mother, grand=grand):
                self.assertEqual(self.run_v1(father, mother, grand), want)


# ---------------------------------------------------------------------------
# 5. calc_risk 입력 검사와 출력 형식
# ---------------------------------------------------------------------------

class TestCalcRiskInterface(unittest.TestCase):

    def test_missing_role(self):
        people = family()
        del people["mother"]
        with self.assertRaises(ValueError):
            g.calc_risk("AR", people)

    def test_person_level_contradiction_message_names_role(self):
        with self.assertRaises(ValueError) as ctx:
            g.calc_risk("AD", family(father=un("Dd"), mother=un()))
        self.assertIn("father", str(ctx.exception))

    def test_ranges_are_valid_probabilities(self):
        for mode in g.MODES:
            r = g.calc_risk(mode, family(father=un(), mother=un()))
            for key in ("son", "daughter", "any"):
                lo, hi = r[key]
                self.assertTrue(0 <= lo <= hi <= 1, (mode, key))

    def test_carrier_only_for_recessive(self):
        for mode in g.MODES:
            r = g.calc_risk(mode, family(father=un(), mother=un()))
            if mode in g.RECESSIVE_MODES:
                self.assertIsNotNone(r["carrier"], mode)
            else:
                self.assertIsNone(r["carrier"], mode)

    def test_text_helpers(self):
        self.assertEqual(g.prob_text(F(1, 9)), "0.1111 (1/9)")
        self.assertEqual(g.prob_text(F(1)), "1.0")
        self.assertEqual(g.range_text((F(0), F(1, 2))), "0.0 ~ 0.5000 (1/2)")
        self.assertEqual(g.range_text((F(1, 4), F(1, 4))), "0.2500 (1/4)")


if __name__ == "__main__":
    unittest.main()
