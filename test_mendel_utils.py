import unittest
from mendel_utils import status_to_genotype, child_genotype_probs, parent_genotype_dist, calc_risk


class TestStatusToGenotype(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(status_to_genotype("normal"), "AA")

    def test_carrier(self):
        self.assertEqual(status_to_genotype("carrier"), "Aa")

    def test_affected(self):
        self.assertEqual(status_to_genotype("affected"), "aa")

    def test_unknown(self):
        self.assertIsNone(status_to_genotype("unknown"))

    def test_whitespace_and_case(self):
        self.assertEqual(status_to_genotype(" Carrier "), "Aa")

    def test_invalid_value(self):
        with self.assertRaises(ValueError):
            status_to_genotype("healthy")

    def test_empty_string(self):
        with self.assertRaises(ValueError):
            status_to_genotype("")

    def test_not_a_string(self):
        with self.assertRaises(ValueError):
            status_to_genotype(None)


class TestChildGenotypeProbs(unittest.TestCase):
    # (아버지, 어머니, 기대 {AA, Aa, aa}) - 멘델 분리 법칙 손계산
    CASES = [
        ("AA", "AA", {"AA": 1.0, "Aa": 0.0, "aa": 0.0}),
        ("AA", "Aa", {"AA": 0.5, "Aa": 0.5, "aa": 0.0}),
        ("AA", "aa", {"AA": 0.0, "Aa": 1.0, "aa": 0.0}),
        ("Aa", "Aa", {"AA": 0.25, "Aa": 0.5, "aa": 0.25}),
        ("Aa", "aa", {"AA": 0.0, "Aa": 0.5, "aa": 0.5}),
        ("aa", "aa", {"AA": 0.0, "Aa": 0.0, "aa": 1.0}),
    ]

    def test_mendel_table(self):
        for father, mother, expected in self.CASES:
            for f, m in ((father, mother), (mother, father)):  # 순서를 바꿔도 같아야 함
                result = child_genotype_probs(f, m)
                for gt in ("AA", "Aa", "aa"):
                    with self.subTest(father=f, mother=m, genotype=gt):
                        self.assertAlmostEqual(result[gt], expected[gt])

    def test_probabilities_sum_to_one(self):
        for f in ("AA", "Aa", "aa"):
            for m in ("AA", "Aa", "aa"):
                with self.subTest(father=f, mother=m):
                    self.assertAlmostEqual(sum(child_genotype_probs(f, m).values()), 1.0)

    def test_keys(self):
        self.assertEqual(set(child_genotype_probs("Aa", "Aa")), {"AA", "Aa", "aa"})

    def test_invalid_genotype(self):
        with self.assertRaises(ValueError):
            child_genotype_probs("Ab", "Aa")

    def test_none_genotype(self):
        # unknown(None)은 이 함수 전에 따로 처리해야 한다
        with self.assertRaises(ValueError):
            child_genotype_probs(None, "Aa")


class TestParentGenotypeDist(unittest.TestCase):
    def assertDist(self, dist, aa_big, aa_mid, aa_small):
        """dist == {"AA": aa_big, "Aa": aa_mid, "aa": aa_small} (오차 허용)"""
        self.assertAlmostEqual(dist["AA"], aa_big)
        self.assertAlmostEqual(dist["Aa"], aa_mid)
        self.assertAlmostEqual(dist["aa"], aa_small)

    def test_known_status_is_fixed(self):
        # 조부모가 무엇이든 부모 상태가 알려져 있으면 확정
        self.assertDist(parent_genotype_dist("normal", "unknown", "unknown"), 1, 0, 0)
        self.assertDist(parent_genotype_dist("carrier", "unknown", "unknown"), 0, 1, 0)
        self.assertDist(parent_genotype_dist("affected", "carrier", "carrier"), 0, 0, 1)

    def test_unknown_from_two_carrier_grandparents(self):
        # 핵심 2/3 추론: Aa x Aa -> 정상 표현형이면 AA 1/3, Aa 2/3
        dist = parent_genotype_dist("unknown", "carrier", "carrier")
        self.assertDist(dist, 1 / 3, 2 / 3, 0.0)

    def test_unknown_from_normal_grandparents(self):
        self.assertDist(parent_genotype_dist("unknown", "normal", "normal"), 1, 0, 0)

    def test_unknown_from_carrier_and_normal(self):
        # AA x Aa -> AA 0.5, Aa 0.5
        self.assertDist(parent_genotype_dist("unknown", "carrier", "normal"), 0.5, 0.5, 0)

    def test_unknown_from_carrier_and_affected(self):
        # Aa x aa -> AA 0, Aa 0.5, aa 0.5 -> aa 제외 -> Aa 1.0
        self.assertDist(parent_genotype_dist("unknown", "carrier", "affected"), 0, 1, 0)

    def test_unknown_from_normal_and_affected(self):
        # AA x aa -> 모두 Aa
        self.assertDist(parent_genotype_dist("unknown", "normal", "affected"), 0, 1, 0)

    def test_not_enough_information_returns_none(self):
        self.assertIsNone(parent_genotype_dist("unknown", "unknown", "unknown"))
        self.assertIsNone(parent_genotype_dist("unknown", "carrier", "unknown"))
        self.assertIsNone(parent_genotype_dist("unknown", "unknown", "carrier"))

    def test_probabilities_sum_to_one(self):
        grand = ("normal", "carrier", "affected")
        for gf in grand:
            for gm in grand:
                if gf == "affected" and gm == "affected":
                    continue  # 모순 케이스는 아래에서 따로 테스트
                with self.subTest(gf=gf, gm=gm):
                    dist = parent_genotype_dist("unknown", gf, gm)
                    self.assertAlmostEqual(sum(dist.values()), 1.0)

    def test_contradiction_raises(self):
        # 조부모가 모두 환자면 자녀도 환자 -> "정상 표현형 unknown"과 모순
        with self.assertRaises(ValueError):
            parent_genotype_dist("unknown", "affected", "affected")

    def test_invalid_status_raises(self):
        with self.assertRaises(ValueError):
            parent_genotype_dist("healthy", "carrier", "carrier")
        with self.assertRaises(ValueError):
            parent_genotype_dist("unknown", "carrier", "sick")


class TestCalcRisk(unittest.TestCase):
    AA = {"AA": 1.0, "Aa": 0.0, "aa": 0.0}
    Aa = {"AA": 0.0, "Aa": 1.0, "aa": 0.0}
    aa = {"AA": 0.0, "Aa": 0.0, "aa": 1.0}

    def assertRange(self, result, low, high):
        self.assertAlmostEqual(result[0], low)
        self.assertAlmostEqual(result[1], high)

    def test_fixed_parents_mendel_table(self):
        # 확정된 부모는 min == max, 손계산 값과 비교 (test01~06)
        self.assertRange(calc_risk(self.AA, self.AA), 0.0, 0.0)
        self.assertRange(calc_risk(self.AA, self.Aa), 0.0, 0.0)
        self.assertRange(calc_risk(self.AA, self.aa), 0.0, 0.0)
        self.assertRange(calc_risk(self.Aa, self.Aa), 0.25, 0.25)
        self.assertRange(calc_risk(self.Aa, self.aa), 0.5, 0.5)
        self.assertRange(calc_risk(self.aa, self.aa), 1.0, 1.0)

    def test_order_does_not_matter(self):
        self.assertRange(calc_risk(self.aa, self.Aa), 0.5, 0.5)

    def test_inferred_parents_one_ninth(self):
        # test07: 두 부모 모두 {AA:1/3, Aa:2/3} -> 2/3 x 2/3 x 1/4 = 1/9
        dist = {"AA": 1 / 3, "Aa": 2 / 3, "aa": 0.0}
        self.assertRange(calc_risk(dist, dist), 1 / 9, 1 / 9)

    def test_one_parent_unknown(self):
        # case02 형태: 아버지 affected, 어머니 None -> AA면 0.0, Aa면 0.5
        self.assertRange(calc_risk(self.aa, None), 0.0, 0.5)
        self.assertRange(calc_risk(None, self.aa), 0.0, 0.5)

    def test_both_parents_unknown(self):
        # test08: AAxAA 0.0 ~ AaxAa 0.25
        self.assertRange(calc_risk(None, None), 0.0, 0.25)

    def test_result_within_zero_one(self):
        for f in (self.AA, self.Aa, self.aa, None):
            for m in (self.AA, self.Aa, self.aa, None):
                low, high = calc_risk(f, m)
                self.assertTrue(0.0 <= low <= high <= 1.0)

    def test_invalid_distribution(self):
        with self.assertRaises(ValueError):
            calc_risk({"AA": 0.5, "Aa": 0.2, "aa": 0.0}, self.Aa)  # 합이 0.7
        with self.assertRaises(ValueError):
            calc_risk({"AA": 1.0}, self.Aa)  # 키 부족

    def test_pipeline_parent_dist_to_risk(self):
        # parent_genotype_dist -> calc_risk 연결 (test07 전체 흐름)
        f = parent_genotype_dist("unknown", "carrier", "carrier")
        m = parent_genotype_dist("unknown", "carrier", "carrier")
        self.assertRange(calc_risk(f, m), 1 / 9, 1 / 9)
        # case02 흐름: 아버지 affected, 어머니 unknown + 외조부모 unknown
        f = parent_genotype_dist("affected", "unknown", "unknown")
        m = parent_genotype_dist("unknown", "unknown", "unknown")
        self.assertRange(calc_risk(f, m), 0.0, 0.5)


if __name__ == "__main__":
    unittest.main()
