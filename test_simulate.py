"""test_simulate.py — simulate.py(몬테카를로 시뮬레이션) 단위 테스트

실행: python -m unittest test_simulate -v
"""

import random
import unittest

import genetics as g
import simulate as s

U = ("unknown", "")


def family(**roles):
    people = {r: U for r in g.ROLES}
    people.update(roles)
    return people


def gp(mode, pgf, pgm, mgf, mgm):
    texts = dict(zip(g.GRANDPARENT_ROLES, (pgf, pgm, mgf, mgm)))
    return {r: g.parse_genotype(mode, g.SEX_OF_ROLE[r], t) for r, t in texts.items()}


class TestRandomChild(unittest.TestCase):

    def test_same_seed_same_result(self):
        a = [s.random_child("AR", ("M", "N"), ("M", "N"), random.Random(7)) for _ in range(1)]
        b = [s.random_child("AR", ("M", "N"), ("M", "N"), random.Random(7)) for _ in range(1)]
        self.assertEqual(a, b)

    def test_x_linked_sex_comes_from_father(self):
        rng = random.Random(1)
        for _ in range(200):
            sex, child = s.random_child("XLR", ("XM", "Y"), ("XN", "XN"), rng)
            if sex == "M":
                self.assertEqual(child, ("XN", "Y"))       # 아들은 아버지의 X를 받지 않는다
            else:
                self.assertEqual(child, ("XM", "XN"))      # 딸은 아버지의 X를 반드시 받는다

    def test_random_parent_impossible_returns_none(self):
        rng = random.Random(1)
        cands = g.candidates("AR", "M", "affected")       # aa
        self.assertIsNone(s.random_parent("AR", "M", cands, ("N", "N"), ("N", "N"), rng))


class TestCompare(unittest.TestCase):

    def test_exact_when_expected_is_zero_or_one(self):
        self.assertEqual(s.compare(0, 0, 100)[2], True)
        self.assertEqual(s.compare(0, 1, 100)[2], False)
        self.assertEqual(s.compare(1, 100, 100)[2], True)

    def test_z_score(self):
        observed, z, ok = s.compare(0.25, 260, 1000)     # se = sqrt(0.25*0.75/1000) = 0.0137
        self.assertAlmostEqual(observed, 0.26)
        self.assertAlmostEqual(z, 0.01 / (0.1875 / 1000) ** 0.5, places=6)
        self.assertTrue(ok)
        self.assertFalse(s.compare(0.25, 400, 1000)[2])

    def test_no_children(self):
        self.assertEqual(s.compare(0.5, 0, 0), (None, None, False))


class TestSimulateScenario(unittest.TestCase):

    def test_carrier_x_carrier_near_quarter(self):
        people = family(father=("unaffected", "Aa"), mother=("unaffected", "Aa"))
        c = s.simulate_scenario("AR", gp("AR", "Aa", "Aa", "Aa", "Aa"), people, 4000, seed=3)
        n = c["n_sons"] + c["n_daughters"]
        rate = (c["son_affected"] + c["daughter_affected"]) / n
        self.assertTrue(s.compare(0.25, c["son_affected"] + c["daughter_affected"], n)[2], rate)

    def test_conditioning_two_thirds(self):
        # 조부모 Aa x Aa, 부모 정상 -> 자녀 발병 1/9 (정상이 아닌 부모는 버려야 나오는 값)
        people = family(father=("unaffected", ""), mother=("unaffected", ""))
        c = s.simulate_scenario("AR", gp("AR", "Aa", "Aa", "Aa", "Aa"), people, 6000, seed=5)
        n = c["n_sons"] + c["n_daughters"]
        self.assertTrue(s.compare(1 / 9, c["son_affected"] + c["daughter_affected"], n)[2])

    def test_y_linked_all_sons_affected(self):
        people = family(father=("affected", ""), mother=("unaffected", ""))
        c = s.simulate_scenario("YL", gp("YL", "XY*", "XX", "XY", "XX"), people, 500, seed=1)
        self.assertEqual(c["son_affected"], c["n_sons"])
        self.assertEqual(c["daughter_affected"], 0)

    def test_reproducible(self):
        people = family(father=("unaffected", ""), mother=("unaffected", "XAXa"))
        args = ("XLR", gp("XLR", "XAY", "XAXA", "XAY", "XAXa"), people, 300)
        self.assertEqual(s.simulate_scenario(*args, seed=9), s.simulate_scenario(*args, seed=9))


class TestRunSimulations(unittest.TestCase):

    def test_all_pass_for_hand_cases(self):
        cases = [
            ("ad05", {"inheritance": "AD", "people": family(
                paternal_grandfather=("affected", ""), paternal_grandmother=("affected", ""),
                father=("affected", ""), mother=("unaffected", ""))}),
            ("xlr04", {"inheritance": "XLR", "people": family(
                maternal_grandfather=("unaffected", ""), maternal_grandmother=("unaffected", "XAXa"),
                father=("unaffected", ""), mother=("unaffected", ""))}),
        ]
        rows = s.run_simulations(cases, 2000, seed=11)
        self.assertTrue(rows)
        self.assertTrue(all(r["pass"] == "yes" for r in rows))
        self.assertEqual(set(r["sex"] for r in rows), {"son", "daughter"})


if __name__ == "__main__":
    unittest.main()
