"""test_verify_all.py — verify_all.py(독립 계산과 전수 검사) 단위 테스트

실행: python -m unittest test_verify_all -v
"""

import unittest
from fractions import Fraction as F

import genetics as g
import verify_all as v

U = ("unknown", "")


def family(**roles):
    people = {r: U for r in g.ROLES}
    people.update(roles)
    return people


class TestReferenceHelpers(unittest.TestCase):

    def test_ref_alleles(self):
        self.assertEqual(v.ref_alleles("AR", "Aa"), ["A", "a"])
        self.assertEqual(v.ref_alleles("XLR", "XAXa"), ["XA", "Xa"])
        self.assertEqual(v.ref_alleles("XLD", "XDY"), ["XD", "Y"])
        self.assertEqual(v.ref_alleles("YL", "XY*"), ["X", "Y*"])
        self.assertEqual(v.ref_alleles("YL", "XX"), ["X", "X"])

    def test_ref_child_names(self):
        self.assertEqual(v.ref_child("AR", "a", "A"), (None, "Aa"))
        self.assertEqual(v.ref_child("AD", "d", "D"), (None, "Dd"))
        self.assertEqual(v.ref_child("XLR", "Y", "Xa"), ("M", "XaY"))
        self.assertEqual(v.ref_child("XLR", "Xa", "XA"), ("F", "XAXa"))
        self.assertEqual(v.ref_child("YL", "Y*", "X"), ("M", "XY*"))

    def test_ref_offspring_sums_to_one(self):
        for mode, sexes in v.REF_GENOTYPES.items():
            for f in sexes["M"]:
                for m in sexes["F"]:
                    total = sum(p for _, _, p in v.ref_offspring(mode, f, m))
                    self.assertEqual(total, 1, (mode, f, m))

    def test_ref_genotypes_match_engine_notation(self):
        # 두 구현이 같은 표기를 쓰는지 (입력을 그대로 넘기기 위해)
        for mode in g.MODES:
            for sex in ("M", "F"):
                engine = [g.format_genotype(mode, gt) for gt in g.all_genotypes(mode, sex)]
                self.assertEqual(sorted(engine), sorted(v.REF_GENOTYPES[mode][sex]), (mode, sex))


class TestReferenceRisk(unittest.TestCase):
    """독립 계산도 손계산 정답과 맞아야 한다."""

    def test_AR07_one_ninth(self):
        people = family(**{r: ("unaffected", "Aa") for r in g.GRANDPARENT_ROLES},
                        father=("unaffected", ""), mother=("unaffected", ""))
        r = v.reference_risk("AR", people)
        self.assertEqual(r["any"], (F(1, 9), F(1, 9)))

    def test_XLR03_obligate_carrier(self):
        people = family(maternal_grandfather=("affected", ""), father=("unaffected", ""), mother=("unaffected", ""))
        r = v.reference_risk("XLR", people)
        self.assertEqual((r["son"], r["daughter"]), ((F(1, 2), F(1, 2)), (0, 0)))

    def test_AD05_range(self):
        people = family(paternal_grandfather=("affected", ""), paternal_grandmother=("affected", ""),
                        father=("affected", ""), mother=("unaffected", ""))
        self.assertEqual(v.reference_risk("AD", people)["any"], (F(2, 3), 1))

    def test_contradictions_are_none(self):
        self.assertIsNone(v.reference_risk("YL", family(father=("unaffected", ""), mother=("affected", ""))))
        self.assertIsNone(v.reference_risk("XLD", family(paternal_grandmother=("unaffected", ""),
                                                         father=("affected", ""), mother=("unaffected", ""))))


class TestEnumeration(unittest.TestCase):

    def test_person_option_counts(self):
        self.assertEqual(len(v.person_options("AR", "M")), 6)    # 표현형 3 + 유전자형 3
        self.assertEqual(len(v.person_options("XLR", "M")), 5)   # 3 + 2
        self.assertEqual(len(v.person_options("YL", "F")), 4)    # 3 + 1

    def test_input_counts(self):
        self.assertEqual(sum(1 for _ in v.all_inputs("YL")), 5 ** 3 * 4 ** 3)    # 8,000

    def test_verify_mode_yl_has_no_mismatch(self):
        row = v.verify_mode("YL")
        self.assertEqual(row["n_inputs"], 8000)
        self.assertEqual(row["n_mismatch"], 0)
        self.assertEqual(row["n_computed"] + row["n_contradiction"], row["n_inputs"])

    def test_verify_detects_a_broken_engine(self):
        # 계산 엔진에 일부러 버그를 넣으면 전수 검사가 잡아내야 한다
        original = g.is_affected
        try:
            # 버그: Y-연관에서 아무도 환자로 판정하지 않음
            g.is_affected = lambda mode, gt: False if mode == "YL" else original(mode, gt)
            self.assertGreater(v.verify_mode("YL")["n_mismatch"], 0)
        finally:
            g.is_affected = original


if __name__ == "__main__":
    unittest.main()
