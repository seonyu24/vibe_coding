"""test_compare_observed.py — compare_observed.py와 실제 가계도 데이터(data/real) 테스트

실행: python -m unittest test_compare_observed -v
"""

import os
import tempfile
import unittest
from fractions import Fraction as F

import compare_observed as co
import run_pipeline as rp

REAL = co.REAL_DIR


def kid(sex, phenotype, proband="no"):
    return {"case_id": "x", "child_id": "c", "sex": sex, "phenotype": phenotype, "is_proband": proband, "note": ""}


class TestHelpers(unittest.TestCase):

    def test_usable_excludes_proband_and_unknown(self):
        self.assertTrue(co.usable(kid("M", "affected")))
        self.assertFalse(co.usable(kid("M", "affected", proband="yes")))
        self.assertFalse(co.usable(kid("F", "unknown")))

    def test_consistent(self):
        self.assertTrue(co.consistent(1, F(3, 2), F(3, 2), F(3, 4), F(3, 4)))     # 1.5 ± 2*0.87
        self.assertFalse(co.consistent(10, F(1), F(1), F(1, 2), F(1, 2)))
        self.assertTrue(co.consistent(4, F(3), F(5), F(1), F(1)))                 # 범위 안

    def test_read_observed_rejects_bad_values(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "o.csv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("case_id,child_id,sex,phenotype,is_proband,note\nx,c,boy,affected,no,\n")
            with self.assertRaises(ValueError):
                co.read_observed(p)


class TestCompareFamily(unittest.TestCase):

    def test_hemophilia_family(self):
        # Lv 2019: 정상 아버지 x 보인자 어머니 -> 아들 1/2, 딸 0
        case = rp.read_case(os.path.join(REAL, "XLR_lv2019_I.csv"))
        children = [kid("M", "affected"), kid("F", "unaffected"), kid("M", "unaffected"), kid("F", "unaffected")]
        res = co.compare_family(case, children)
        self.assertEqual(res["n_children"], 4)
        self.assertEqual(res["observed"], 1)
        self.assertEqual((res["expected_min"], res["expected_max"]), (1, 1))     # 아들 2명 x 1/2
        self.assertEqual(res["variance"], F(1, 2))

    def test_proband_not_counted(self):
        case = rp.read_case(os.path.join(REAL, "XLR_lv2019_II.csv"))
        res = co.compare_family(case, [kid("M", "affected", proband="yes"), kid("M", "unaffected")])
        self.assertEqual((res["n_children"], res["n_excluded"], res["observed"]), (1, 1, 0))


@unittest.skipUnless(os.path.isfile(co.OBS_PATH), "observed_children.csv가 없습니다")
class TestRealData(unittest.TestCase):

    def test_every_real_family_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = rp.run_folder(REAL, os.path.join(tmp, "s.csv"))
        self.assertEqual(report["skipped"], [])
        self.assertGreaterEqual(len(report["done"]), 30)

    def test_every_observed_case_has_input_file(self):
        for case_id in co.read_observed():
            self.assertTrue(os.path.isfile(os.path.join(REAL, case_id + ".csv")), case_id)

    def test_all_five_modes_present(self):
        _, summary = co.run()
        self.assertEqual({r["inheritance"] for r in summary}, {"AR", "AD", "XLR", "XLD", "YL"})

    def test_y_linked_matches_exactly(self):
        # Y-연관: 환자 아버지의 아들은 모두 환자, 딸은 모두 정상이어야 한다
        _, summary = co.run()
        yl = [r for r in summary if r["inheritance"] == "YL"][0]
        self.assertEqual(yl["observed_affected"], yl["expected_min"])

    def test_observed_consistent_with_expected(self):
        _, summary = co.run()
        for r in summary:
            self.assertEqual(r["consistent_2sd"], "yes", r["inheritance"])


if __name__ == "__main__":
    unittest.main()
