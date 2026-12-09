import os
import tempfile
import unittest

import csv

from run_pipeline import (
    NOTE_DISCLAIMER,
    NOTE_RANGE,
    analyze_case,
    find_input_files,
    read_case,
    run_folder,
    main,
    write_summary,
    SUMMARY_COLUMNS,
    validate_case,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_TEST = os.path.join(BASE_DIR, "data", "test")
DATA_REAL = os.path.join(BASE_DIR, "data", "real")


def make_case(father="normal", mother="normal", pgf="unknown", pgm="unknown",
              mgf="unknown", mgm="unknown"):
    return {
        "paternal_grandfather": pgf,
        "paternal_grandmother": pgm,
        "maternal_grandfather": mgf,
        "maternal_grandmother": mgm,
        "father": father,
        "mother": mother,
    }

HEADER = "role,status,evidence,source\n"


def write(folder, name, text):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return path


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
            write(d, "test01.csv", HEADER)
            write(d, "expected_results.csv", "case_id\n")
            names = [os.path.basename(p) for p in find_input_files(d)]
            self.assertEqual(names, ["test01.csv"])

    def test_empty_folder(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(find_input_files(d), [])

    def test_missing_folder(self):
        with self.assertRaises(FileNotFoundError):
            find_input_files("no_such_folder_12345")

    def test_returns_full_paths(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a.csv", HEADER)
            self.assertEqual(find_input_files(d), [os.path.join(d, "a.csv")])


class TestReadCase(unittest.TestCase):
    def test_reads_role_status(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", HEADER + "father,carrier,tested,x\nmother,affected,tested,x\n")
            self.assertEqual(read_case(p), {"father": "carrier", "mother": "affected"})

    def test_strips_spaces_and_crlf(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "role,status\r\n father , carrier \r\n")
            self.assertEqual(read_case(p), {"father": "carrier"})

    def test_bom_is_removed(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.csv")
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                f.write("role,status\nfather,normal\n")
            self.assertEqual(read_case(p), {"father": "normal"})

    def test_quoted_commas_in_source_column(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", HEADER + 'father,carrier,synthetic,"a, b, c"\n')
            self.assertEqual(read_case(p), {"father": "carrier"})

    def test_blank_line_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "role,status\nfather,normal\n,\n")
            self.assertEqual(read_case(p), {"father": "normal"})

    def test_missing_column(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "who,state\nfather,normal\n")
            with self.assertRaises(ValueError):
                read_case(p)

    def test_duplicate_role(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "role,status\nfather,normal\nfather,carrier\n")
            with self.assertRaises(ValueError):
                read_case(p)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            read_case("no_such_file_12345.csv")

    def test_does_not_validate_status(self):
        # 값 검사는 validate_case의 일이다. 여기서는 그대로 돌려준다.
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "c.csv", "role,status\nfather,healthy\n")
            self.assertEqual(read_case(p), {"father": "healthy"})


class TestValidateCase(unittest.TestCase):
    def test_valid_case(self):
        self.assertEqual(validate_case(make_case("carrier", "carrier")), [])

    def test_valid_with_unknown_and_grandparents(self):
        c = make_case("unknown", "unknown", "carrier", "carrier", "carrier", "carrier")
        self.assertEqual(validate_case(c), [])

    def test_missing_role(self):
        c = make_case()
        del c["mother"]
        errors = validate_case(c)
        self.assertEqual(len(errors), 1)
        self.assertIn("mother", errors[0])

    def test_extra_role(self):
        c = make_case()
        c["uncle"] = "normal"
        errors = validate_case(c)
        self.assertEqual(len(errors), 1)
        self.assertIn("uncle", errors[0])

    def test_bad_status_value(self):
        errors = validate_case(make_case(father="healthy"))
        self.assertEqual(len(errors), 1)
        self.assertIn("father", errors[0])

    def test_empty_status(self):
        self.assertEqual(len(validate_case(make_case(mother=""))), 1)

    def test_multiple_errors_are_all_reported(self):
        errors = validate_case(make_case(father="healthy", mother="sick"))
        self.assertEqual(len(errors), 2)

    def test_contradiction_grandparents_normal_parent_carrier(self):
        # AA x AA 의 자녀는 Aa가 될 수 없다
        c = make_case(father="carrier", pgf="normal", pgm="normal")
        errors = validate_case(c)
        self.assertEqual(len(errors), 1)
        self.assertIn("father", errors[0])

    def test_contradiction_grandparents_affected_parent_normal(self):
        # aa x aa 의 자녀는 모두 aa
        c = make_case(mother="normal", mgf="affected", mgm="affected")
        self.assertEqual(len(validate_case(c)), 1)

    def test_contradiction_unknown_parent_with_affected_grandparents(self):
        c = make_case(father="unknown", pgf="affected", pgm="affected")
        errors = validate_case(c)
        self.assertEqual(len(errors), 1)

    def test_no_contradiction_when_grandparent_unknown(self):
        c = make_case(father="carrier", pgf="normal", pgm="unknown")
        self.assertEqual(validate_case(c), [])

    def test_no_contradiction_possible_child(self):
        # Aa x Aa 의 자녀는 aa도 가능
        c = make_case(father="affected", pgf="carrier", pgm="carrier")
        self.assertEqual(validate_case(c), [])


class TestAnalyzeCase(unittest.TestCase):
    def test_carrier_carrier(self):
        r = analyze_case(make_case("carrier", "carrier"))
        self.assertEqual((r["risk_min"], r["risk_max"]), (0.25, 0.25))
        self.assertEqual(r["note"], NOTE_DISCLAIMER)

    def test_range_adds_note(self):
        r = analyze_case(make_case("affected", "unknown"))
        self.assertEqual((r["risk_min"], r["risk_max"]), (0.0, 0.5))
        self.assertTrue(r["note"].startswith(NOTE_RANGE))
        self.assertIn(NOTE_DISCLAIMER, r["note"])

    def test_inferred_from_grandparents(self):
        c = make_case("unknown", "unknown", "carrier", "carrier", "carrier", "carrier")
        r = analyze_case(c)
        self.assertEqual((r["risk_min"], r["risk_max"]), (0.1111, 0.1111))

    def test_result_keys(self):
        r = analyze_case(make_case())
        self.assertEqual(set(r), {"risk_min", "risk_max", "note"})

    def test_invalid_case_raises(self):
        with self.assertRaises(ValueError):
            analyze_case(make_case(father="healthy"))

    def test_status_is_case_insensitive_like_mendel_utils(self):
        # status_to_genotype이 공백, 대소문자를 허용하므로 검증도 통과한다
        r = analyze_case(make_case(" Carrier ", "CARRIER"))
        self.assertEqual(r["risk_max"], 0.25)


@unittest.skipUnless(os.path.isdir(DATA_TEST), "data/test 폴더가 없습니다")
class TestWithRealFiles(unittest.TestCase):
    """실제 CSV 파일을 읽어 정답표(expected_results.csv)와 비교한다."""

    def test_test_files_match_expected_table(self):
        with open(os.path.join(DATA_TEST, "expected_results.csv"), newline="", encoding="utf-8-sig") as f:
            expected = {r["case_id"]: r for r in csv.DictReader(f)}
        files = find_input_files(DATA_TEST)
        self.assertEqual(len(files), len(expected))
        for path in files:
            case_id = os.path.splitext(os.path.basename(path))[0]
            with self.subTest(case_id=case_id):
                case = read_case(path)
                self.assertEqual(validate_case(case), [])
                result = analyze_case(case)
                self.assertAlmostEqual(result["risk_min"], float(expected[case_id]["expected_risk_min"]), places=4)
                self.assertAlmostEqual(result["risk_max"], float(expected[case_id]["expected_risk_max"]), places=4)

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
                self.assertEqual((result["risk_min"], result["risk_max"]), (low, high))


def write_case_file(folder, name, case):
    """테스트용 입력 CSV 한 개를 만든다."""
    path = os.path.join(folder, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["role", "status", "evidence", "source"])
        for role, status in case.items():
            w.writerow([role, status, "synthetic", "unit test"])
    return path


def read_summary_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class TestWriteSummary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "out.csv")

    def tearDown(self):
        self.tmp.cleanup()

    def sample(self, case_id="a", lo=0.25, hi=0.25, note="메모"):
        return {"case_id": case_id, "risk_min": lo, "risk_max": hi, "note": note}

    def test_header_and_rows(self):
        write_summary([self.sample("a"), self.sample("b", 0.0, 0.5)], self.path)
        rows = read_summary_rows(self.path)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["case_id"], "b")
        self.assertEqual(float(rows[1]["risk_max"]), 0.5)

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
        with open(self.path, encoding="utf-8-sig") as f:
            self.assertEqual(f.read().strip(), ",".join(SUMMARY_COLUMNS))

    def test_overwrites_existing_file(self):
        write_summary([self.sample("old")], self.path)
        write_summary([self.sample("new")], self.path)
        rows = read_summary_rows(self.path)
        self.assertEqual([r["case_id"] for r in rows], ["new"])

    def test_missing_key_raises(self):
        bad = self.sample()
        del bad["note"]
        with self.assertRaises(ValueError):
            write_summary([bad], self.path)

    def test_extra_key_raises(self):
        bad = self.sample()
        bad["oops"] = 1
        with self.assertRaises(ValueError):
            write_summary([bad], self.path)

    def test_no_file_written_when_invalid(self):
        with self.assertRaises(ValueError):
            write_summary([{"case_id": "x"}], self.path)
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
        write_case_file(self.inp, "family_a.csv", make_case("carrier", "carrier"))
        report = run_folder(self.inp, self.out)
        self.assertEqual(report["done"], ["family_a"])
        self.assertEqual(read_summary_rows(self.out)[0]["case_id"], "family_a")

    def test_multiple_files_in_sorted_order(self):
        write_case_file(self.inp, "b.csv", make_case("carrier", "affected"))
        write_case_file(self.inp, "a.csv", make_case("carrier", "carrier"))
        run_folder(self.inp, self.out)
        rows = read_summary_rows(self.out)
        self.assertEqual([r["case_id"] for r in rows], ["a", "b"])
        self.assertEqual(float(rows[1]["risk_min"]), 0.5)

    def test_invalid_file_is_skipped_not_fatal(self):
        write_case_file(self.inp, "good.csv", make_case("carrier", "carrier"))
        write_case_file(self.inp, "bad.csv", make_case(father="healthy"))
        report = run_folder(self.inp, self.out)
        self.assertEqual(report["done"], ["good"])
        self.assertEqual(report["skipped"][0][0], "bad.csv")
        self.assertIn("father", report["skipped"][0][1])
        self.assertEqual(len(read_summary_rows(self.out)), 1)

    def test_unreadable_file_is_skipped(self):
        # role 열이 없는 CSV -> read_case가 ValueError
        with open(os.path.join(self.inp, "broken.csv"), "w", encoding="utf-8") as f:
            f.write("name,status\nfather,normal\n")
        report = run_folder(self.inp, self.out)
        self.assertEqual(report["done"], [])
        self.assertEqual(report["skipped"][0][0], "broken.csv")

    def test_empty_folder_makes_header_only_summary(self):
        run_folder(self.inp, self.out)
        self.assertEqual(read_summary_rows(self.out), [])

    def test_missing_folder_raises(self):
        with self.assertRaises(FileNotFoundError):
            run_folder(os.path.join(self.tmp.name, "nope"), self.out)

    def test_main_with_two_args(self):
        write_case_file(self.inp, "x.csv", make_case("affected", "affected"))
        main([self.inp, self.out])
        row = read_summary_rows(self.out)[0]
        self.assertEqual((float(row["risk_min"]), float(row["risk_max"])), (1.0, 1.0))

    def test_main_with_wrong_arg_count_writes_nothing(self):
        main(["only_one_argument"])
        self.assertFalse(os.path.exists(self.out))

    def test_main_missing_folder_does_not_crash(self):
        main([os.path.join(self.tmp.name, "nope"), self.out])
        self.assertFalse(os.path.exists(self.out))


@unittest.skipUnless(os.path.isdir(DATA_TEST), "data/test 폴더가 없습니다")
class TestSummaryMatchesExpected(unittest.TestCase):
    """실제 data/test 를 돌려 만든 요약 CSV가 정답표와 같은지 확인한다."""

    def test_summary_vs_expected_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "summary.csv")
            report = run_folder(DATA_TEST, out)
            self.assertEqual(report["skipped"], [])
            got = {r["case_id"]: r for r in read_summary_rows(out)}
        with open(os.path.join(DATA_TEST, "expected_results.csv"), newline="", encoding="utf-8-sig") as f:
            expected = {r["case_id"]: r for r in csv.DictReader(f)}
        self.assertEqual(set(got), set(expected))
        for cid, exp in expected.items():
            with self.subTest(case_id=cid):
                self.assertAlmostEqual(float(got[cid]["risk_min"]), float(exp["expected_risk_min"]), places=4)
                self.assertAlmostEqual(float(got[cid]["risk_max"]), float(exp["expected_risk_max"]), places=4)
                self.assertIn("진단", got[cid]["note"])


if __name__ == "__main__":
    unittest.main()
