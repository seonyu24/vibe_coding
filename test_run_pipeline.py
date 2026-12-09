"""test_run_pipeline.py — run_pipeline.py (v2) 단위 테스트

실행: python -m unittest test_run_pipeline -v
"""

import csv
import os
import tempfile
import unittest

from run_pipeline import (
    NOTE_DISCLAIMER,
    NOTE_RANGE,
    SUMMARY_COLUMNS,
    analyze_case,
    find_input_files,
    main,
    read_case,
    run_folder,
    validate_case,
    write_summary,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_TEST = os.path.join(BASE_DIR, "data", "test")
DATA_REAL = os.path.join(BASE_DIR, "data", "real")

ROLES = ("paternal_grandfather", "paternal_grandmother", "maternal_grandfather",
         "maternal_grandmother", "father", "mother")
HEADER = "inheritance,disease,role,phenotype,genotype,evidence,source\n"
U = ("unknown", "")


def make_case(mode="AR", disease="", **roles):
    """read_case가 돌려주는 모양의 입력을 만든다. 적지 않은 역할은 unknown."""
    people = {r: U for r in ROLES}
    people.update(roles)
    return {"inheritance": mode, "disease": disease, "people": people}


def write(folder, name, text, encoding="utf-8"):
    path = os.path.join(folder, name)
    with open(path, "w", encoding=encoding, newline="") as f:
        f.write(text)
    return path


def write_case_file(folder, name, case):
    """make_case 결과를 입력 CSV 파일로 저장한다."""
    path = os.path.join(folder, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["inheritance", "disease", "role", "phenotype", "genotype", "evidence", "source"])
        for role, (phenotype, genotype) in case["people"].items():
            w.writerow([case["inheritance"], case["disease"], role, phenotype, genotype,
                        "synthetic", "unit test"])
    return path


def read_summary_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def read_expected():
    with open(os.path.join(DATA_TEST, "expected_results.csv"), newline="", encoding="utf-8-sig") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


# ---------------------------------------------------------------------------

class TestFindInputFiles(unittest.TestCase):
    def test_finds_csv_sorted_and_skips_others(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "b.csv", HEADER)
            write(d, "a.csv", HEADER)
            write(d, "notes.txt", "x")
            names = [os.path.basename(p) for p in find_input_files(d)]
            self.assertEqual(names, ["a.csv", "b.csv"])

    def test_skips_expected_results(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "t01.csv", HEADER)
            write(d, "expected_results.csv", "case_id\n")
            names = [os.path.basename(p) for p in find_input_files(d)]
            self.assertEqual(names, ["t01.csv"])

    def test_empty_folder(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(find_input_files(d), [])

    def test_missing_folder(self):
        with self.assertRaises(FileNotFoundError):
            find_input_files("no_such_folder_12345")


class TestReadCase(unittest.TestCase):
    def test_reads_all_fields(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", HEADER
                      + "AR,cystic fibrosis,father,affected,,tested,x\n"
                      + "AR,cystic fibrosis,mother,unaffected,Aa,tested,x\n")
            case = read_case(p)
            self.assertEqual(case["inheritance"], "AR")
            self.assertEqual(case["disease"], "cystic fibrosis")
            self.assertEqual(case["people"], {"father": ("affected", ""), "mother": ("unaffected", "Aa")})

    def test_normalizes_case_and_spaces_but_keeps_genotype_case(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "inheritance,role,phenotype,genotype\r\n xlr , mother , Unaffected , XAXa \r\n")
            case = read_case(p)
            self.assertEqual(case["inheritance"], "XLR")
            self.assertEqual(case["people"]["mother"], ("unaffected", "XAXa"))

    def test_bom_is_removed(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "inheritance,role,phenotype\nAD,father,affected\n", encoding="utf-8-sig")
            self.assertEqual(read_case(p)["inheritance"], "AD")

    def test_quoted_commas_in_source_column(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", HEADER + 'AR,,father,unaffected,Aa,synthetic,"a, b, c"\n')
            self.assertEqual(read_case(p)["people"]["father"], ("unaffected", "Aa"))

    def test_genotype_column_is_optional(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "inheritance,role,phenotype\nYL,father,affected\n")
            self.assertEqual(read_case(p)["people"]["father"], ("affected", ""))

    def test_blank_line_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "inheritance,role,phenotype\nAR,father,unaffected\n,,\n")
            self.assertEqual(list(read_case(p)["people"]), ["father"])

    def test_missing_column(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "role,status\nfather,normal\n")     # v1 형식
            with self.assertRaises(ValueError):
                read_case(p)

    def test_duplicate_role(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "inheritance,role,phenotype\nAR,father,unaffected\nAR,father,affected\n")
            with self.assertRaises(ValueError):
                read_case(p)

    def test_inheritance_must_be_same_in_all_rows(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "inheritance,role,phenotype\nAR,father,unaffected\nAD,mother,unaffected\n")
            with self.assertRaises(ValueError):
                read_case(p)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            read_case("no_such_file_12345.csv")

    def test_does_not_validate_values(self):
        # 값 검사는 validate_case의 일이다.
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "inheritance,role,phenotype\nAR,father,healthy\n")
            self.assertEqual(read_case(p)["people"]["father"], ("healthy", ""))


class TestValidateCase(unittest.TestCase):
    def test_valid_cases_for_every_mode(self):
        for mode in ("AR", "AD", "XLR", "XLD", "YL"):
            self.assertEqual(validate_case(make_case(mode, father=("unaffected", ""))), [], mode)

    def test_bad_inheritance(self):
        errors = validate_case(make_case("XYZ"))
        self.assertEqual(len(errors), 1)
        self.assertIn("inheritance", errors[0])

    def test_missing_role(self):
        c = make_case()
        del c["people"]["mother"]
        errors = validate_case(c)
        self.assertEqual(len(errors), 1)
        self.assertIn("mother", errors[0])

    def test_extra_role(self):
        c = make_case()
        c["people"]["uncle"] = U
        errors = validate_case(c)
        self.assertEqual(len(errors), 1)
        self.assertIn("uncle", errors[0])

    def test_bad_phenotype(self):
        errors = validate_case(make_case(father=("carrier", "")))   # v1의 status 값
        self.assertEqual(len(errors), 1)
        self.assertIn("father", errors[0])

    def test_genotype_must_match_mode(self):
        errors = validate_case(make_case("AR", father=("unaffected", "Dd")))
        self.assertEqual(len(errors), 1)

    def test_genotype_must_match_sex(self):
        errors = validate_case(make_case("XLR", mother=("affected", "XaY")))
        self.assertEqual(len(errors), 1)
        self.assertIn("mother", errors[0])

    def test_multiple_errors_are_all_reported(self):
        errors = validate_case(make_case(father=("healthy", ""), mother=("sick", "")))
        self.assertEqual(len(errors), 2)

    def test_mendel_contradiction_is_not_a_format_error(self):
        # 형식은 맞으므로 validate_case는 통과하고, analyze_case에서 걸린다
        c = make_case("YL", paternal_grandfather=("unaffected", ""), father=("affected", ""))
        self.assertEqual(validate_case(c), [])


class TestAnalyzeCase(unittest.TestCase):
    def test_carrier_x_carrier(self):
        r = analyze_case(make_case(father=("unaffected", "Aa"), mother=("unaffected", "Aa")))
        self.assertEqual((r["any_min"], r["any_max"]), (0.25, 0.25))
        self.assertEqual((r["carrier_min"], r["carrier_max"]), (0.5, 0.5))
        self.assertEqual(r["note"], NOTE_DISCLAIMER)

    def test_range_adds_note(self):
        r = analyze_case(make_case(father=("affected", ""), mother=("unaffected", "")))
        self.assertEqual((r["any_min"], r["any_max"]), (0.0, 0.5))
        self.assertTrue(r["note"].startswith(NOTE_RANGE))
        self.assertIn(NOTE_DISCLAIMER, r["note"])

    def test_x_linked_son_and_daughter_differ(self):
        r = analyze_case(make_case("XLR", father=("unaffected", ""), mother=("unaffected", "XAXa")))
        self.assertEqual((r["son_min"], r["daughter_min"], r["any_min"]), (0.5, 0.0, 0.25))

    def test_carrier_blank_for_dominant(self):
        r = analyze_case(make_case("AD", father=("affected", "Dd"), mother=("unaffected", "")))
        self.assertEqual((r["carrier_min"], r["carrier_max"]), ("", ""))

    def test_result_keys(self):
        r = analyze_case(make_case(father=("unaffected", ""), mother=("unaffected", "")))
        self.assertEqual(set(r), set(SUMMARY_COLUMNS) - {"case_id"})

    def test_format_error_raises(self):
        with self.assertRaises(ValueError):
            analyze_case(make_case(father=("healthy", "")))

    def test_mendel_contradiction_raises(self):
        with self.assertRaises(ValueError):
            analyze_case(make_case("YL", paternal_grandfather=("unaffected", ""), father=("affected", "")))


class TestWriteSummary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "out.csv")

    def tearDown(self):
        self.tmp.cleanup()

    def sample(self, case_id="a", note="메모"):
        row = {c: 0.25 for c in SUMMARY_COLUMNS}
        row.update(case_id=case_id, inheritance="AR", disease="", n_scenarios=1, note=note)
        return row

    def test_header_and_rows(self):
        write_summary([self.sample("a"), self.sample("b")], self.path)
        rows = read_summary_rows(self.path)
        self.assertEqual([r["case_id"] for r in rows], ["a", "b"])

    def test_column_order(self):
        write_summary([self.sample()], self.path)
        with open(self.path, encoding="utf-8-sig") as f:
            self.assertEqual(f.readline().strip(), ",".join(SUMMARY_COLUMNS))

    def test_korean_note_round_trip(self):
        write_summary([self.sample(note="실제 진단 근거로 사용 불가, 범위로 계산")], self.path)
        self.assertEqual(read_summary_rows(self.path)[0]["note"], "실제 진단 근거로 사용 불가, 범위로 계산")

    def test_creates_missing_folder(self):
        deep = os.path.join(self.tmp.name, "results", "sub", "out.csv")
        write_summary([self.sample()], deep)
        self.assertTrue(os.path.isfile(deep))

    def test_empty_results_writes_header_only(self):
        write_summary([], self.path)
        self.assertEqual(read_summary_rows(self.path), [])

    def test_missing_or_extra_key_raises_and_writes_nothing(self):
        bad = self.sample()
        del bad["note"]
        with self.assertRaises(ValueError):
            write_summary([bad], self.path)
        bad = self.sample()
        bad["oops"] = 1
        with self.assertRaises(ValueError):
            write_summary([bad], self.path)
        self.assertFalse(os.path.exists(self.path))


class TestRunFolderAndMain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.inp = os.path.join(self.tmp.name, "in")
        os.makedirs(self.inp)
        self.out = os.path.join(self.tmp.name, "res", "summary.csv")

    def tearDown(self):
        self.tmp.cleanup()

    def test_case_id_comes_from_file_name(self):
        write_case_file(self.inp, "family_a.csv",
                        make_case(father=("unaffected", "Aa"), mother=("unaffected", "Aa")))
        report = run_folder(self.inp, self.out)
        self.assertEqual(report["done"], ["family_a"])
        self.assertEqual(read_summary_rows(self.out)[0]["case_id"], "family_a")

    def test_invalid_and_contradiction_files_are_skipped_not_fatal(self):
        write_case_file(self.inp, "good.csv", make_case(father=("unaffected", "Aa"), mother=("unaffected", "Aa")))
        write_case_file(self.inp, "bad.csv", make_case(father=("healthy", "")))
        write_case_file(self.inp, "contra.csv", make_case("YL", mother=("affected", "")))
        report = run_folder(self.inp, self.out)
        self.assertEqual(report["done"], ["good"])
        self.assertEqual(sorted(name for name, _ in report["skipped"]), ["bad.csv", "contra.csv"])
        self.assertEqual(len(read_summary_rows(self.out)), 1)

    def test_unreadable_file_is_skipped(self):
        write(self.inp, "old_v1.csv", "role,status\nfather,normal\n")
        report = run_folder(self.inp, self.out)
        self.assertEqual(report["done"], [])
        self.assertEqual(report["skipped"][0][0], "old_v1.csv")

    def test_missing_folder_raises(self):
        with self.assertRaises(FileNotFoundError):
            run_folder(os.path.join(self.tmp.name, "nope"), self.out)

    def test_main_with_two_args(self):
        write_case_file(self.inp, "x.csv", make_case("YL", father=("affected", ""), mother=("unaffected", "")))
        main([self.inp, self.out])
        row = read_summary_rows(self.out)[0]
        self.assertEqual((float(row["son_min"]), float(row["daughter_min"])), (1.0, 0.0))

    def test_main_with_wrong_arg_count_writes_nothing(self):
        main(["only_one_argument"])
        self.assertFalse(os.path.exists(self.out))

    def test_main_missing_folder_does_not_crash(self):
        main([os.path.join(self.tmp.name, "nope"), self.out])
        self.assertFalse(os.path.exists(self.out))


@unittest.skipUnless(os.path.isdir(DATA_TEST), "data/test 폴더가 없습니다")
class TestWithDataFiles(unittest.TestCase):
    """실제 data/test, data/real 파일을 돌려 손계산 정답표와 비교한다."""

    def test_every_test_file_has_an_expected_row(self):
        expected = read_expected()
        ids = [os.path.splitext(os.path.basename(p))[0] for p in find_input_files(DATA_TEST)]
        self.assertEqual(sorted(ids), sorted(expected))

    def test_summary_matches_expected_table(self):
        expected = read_expected()
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "summary.csv")
            report = run_folder(DATA_TEST, out)
            got = {r["case_id"]: r for r in read_summary_rows(out)}
        skipped = {os.path.splitext(name)[0] for name, _ in report["skipped"]}
        for cid, exp in expected.items():
            with self.subTest(case_id=cid):
                if exp["expect_error"] == "yes":
                    self.assertIn(cid, skipped)
                    continue
                self.assertIn(cid, got)
                for key in ("son_min", "son_max", "daughter_min", "daughter_max", "any_min", "any_max"):
                    self.assertAlmostEqual(float(got[cid][key]), float(exp["expected_" + key]), places=4, msg=key)
                self.assertEqual(got[cid]["inheritance"], exp["inheritance"])
                self.assertIn("진단", got[cid]["note"])

    def test_all_five_modes_are_covered(self):
        modes = {r["inheritance"] for r in read_expected().values()}
        self.assertEqual(modes, {"AR", "AD", "XLR", "XLD", "YL"})

    @unittest.skipUnless(os.path.isdir(DATA_REAL), "data/real 폴더가 없습니다")
    def test_paper_cases(self):
        expected = {
            "case01_shao2020_gen1": (0.25, 0.25),
            "case02_shao2020_gen2": (0.0, 0.5),
            "case03_dasgupta2025": (0.25, 0.25),
        }
        for case_id, (low, high) in expected.items():
            with self.subTest(case_id=case_id):
                case = read_case(os.path.join(DATA_REAL, case_id + ".csv"))
                self.assertEqual(validate_case(case), [])
                result = analyze_case(case)
                self.assertEqual((result["any_min"], result["any_max"]), (low, high))


if __name__ == "__main__":
    unittest.main()
