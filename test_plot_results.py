import os
import tempfile
import unittest

from plot_results import main, plot_risk_bars, read_summary

HEADER = "case_id,risk_min,risk_max,note\n"


def write_text(folder, name, text):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        f.write(text)
    return path


def sample_results():
    return [
        {"case_id": "a", "risk_min": 0.25, "risk_max": 0.25, "note": ""},
        {"case_id": "b", "risk_min": 0.0, "risk_max": 0.5, "note": "range"},
    ]


class TestReadSummary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_and_converts_to_float(self):
        p = write_text(self.tmp.name, "s.csv", HEADER + 'a,0.25,0.25,"메모, 쉼표"\nb,0.0,0.5,x\n')
        rows = read_summary(p)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["risk_min"], 0.25)
        self.assertIsInstance(rows[1]["risk_max"], float)
        self.assertEqual(rows[0]["note"], "메모, 쉼표")

    def test_header_only_returns_empty_list(self):
        p = write_text(self.tmp.name, "s.csv", HEADER)
        self.assertEqual(read_summary(p), [])

    def test_missing_column_raises(self):
        p = write_text(self.tmp.name, "s.csv", "case_id,risk_min\na,0.1\n")
        with self.assertRaises(ValueError):
            read_summary(p)

    def test_not_a_number_raises(self):
        p = write_text(self.tmp.name, "s.csv", HEADER + "a,abc,0.5,x\n")
        with self.assertRaises(ValueError):
            read_summary(p)

    def test_out_of_range_raises(self):
        p = write_text(self.tmp.name, "s.csv", HEADER + "a,0.5,1.5,x\n")
        with self.assertRaises(ValueError):
            read_summary(p)

    def test_percent_style_value_raises(self):
        # 백분율(25)로 잘못 저장된 경우를 잡는다
        p = write_text(self.tmp.name, "s.csv", HEADER + "a,25,25,x\n")
        with self.assertRaises(ValueError):
            read_summary(p)

    def test_min_greater_than_max_raises(self):
        p = write_text(self.tmp.name, "s.csv", HEADER + "a,0.6,0.2,x\n")
        with self.assertRaises(ValueError):
            read_summary(p)

    def test_reads_v2_summary_columns(self):
        header = "case_id,inheritance,disease,son_min,son_max,daughter_min,daughter_max,any_min,any_max,carrier_min,carrier_max,n_scenarios,note\n"
        p = write_text(self.tmp.name, "s.csv", header + "x,XLR,,0.5,0.5,0.0,0.0,0.25,0.25,0.25,0.25,1,memo\n")
        rows = read_summary(p)
        self.assertEqual((rows[0]["risk_min"], rows[0]["risk_max"]), (0.25, 0.25))

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            read_summary(os.path.join(self.tmp.name, "nope.csv"))


class TestPlotRiskBars(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_creates_png(self):
        out = os.path.join(self.tmp.name, "fig.png")
        plot_risk_bars(sample_results(), out)
        self.assertTrue(os.path.isfile(out))
        with open(out, "rb") as f:
            self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")   # PNG 파일 시그니처

    def test_creates_missing_folder(self):
        out = os.path.join(self.tmp.name, "a", "b", "fig.png")
        plot_risk_bars(sample_results(), out)
        self.assertTrue(os.path.isfile(out))

    def test_empty_results_raises_and_writes_nothing(self):
        out = os.path.join(self.tmp.name, "fig.png")
        with self.assertRaises(ValueError):
            plot_risk_bars([], out)
        self.assertFalse(os.path.exists(out))


class TestMain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_main_with_two_args(self):
        p = write_text(self.tmp.name, "s.csv", HEADER + "a,0.25,0.25,x\n")
        out = os.path.join(self.tmp.name, "fig.png")
        main([p, out])
        self.assertTrue(os.path.isfile(out))

    def test_main_missing_csv_does_not_crash(self):
        out = os.path.join(self.tmp.name, "fig.png")
        main([os.path.join(self.tmp.name, "nope.csv"), out])
        self.assertFalse(os.path.exists(out))

    def test_main_wrong_arg_count(self):
        main(["only_one"])


if __name__ == "__main__":
    unittest.main()


V2_HEADER = ("case_id,inheritance,disease,son_min,son_max,daughter_min,daughter_max,"
             "any_min,any_max,carrier_min,carrier_max,n_scenarios,note\n")


class TestSummaryByMode(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_summary_v2(self):
        from plot_results import read_summary_v2
        p = write_text(self.tmp.name, "s.csv", V2_HEADER + "YL_x,YL,,1.0,1.0,0.0,0.0,0.5,0.5,,,1,memo\n")
        rows = read_summary_v2(p)
        self.assertEqual((rows[0]["son_min"], rows[0]["daughter_max"]), (1.0, 0.0))

    def test_read_summary_v2_rejects_v1_file(self):
        from plot_results import read_summary_v2
        p = write_text(self.tmp.name, "s.csv", "case_id,risk_min,risk_max,note\na,0.25,0.25,x\n")
        with self.assertRaises(ValueError):
            read_summary_v2(p)

    def test_short_case_name(self):
        from plot_results import short_case_name
        self.assertEqual(short_case_name("AD_wang2018_p1_I", "AD"), "wang2018_p1_I")
        self.assertEqual(short_case_name("case01_shao2020_gen1", "AR"), "case01_shao2020_gen1")

    def test_plot_summary_by_mode_creates_png(self):
        from plot_results import plot_summary_by_mode
        rows = [{"case_id": "a", "inheritance": "AR", "son_min": 0.25, "son_max": 0.25,
                 "daughter_min": 0.25, "daughter_max": 0.25},
                {"case_id": "b", "inheritance": "XLR", "son_min": 0.0, "son_max": 0.5,
                 "daughter_min": 0.0, "daughter_max": 0.0}]
        out = os.path.join(self.tmp.name, "out", "g.png")
        plot_summary_by_mode(rows, out, "t")
        self.assertTrue(os.path.getsize(out) > 0)

    def test_main_uses_v2_layout_for_v2_csv(self):
        p = write_text(self.tmp.name, "s.csv", V2_HEADER + "x,XLR,,0.5,0.5,0.0,0.0,0.25,0.25,0.25,0.25,1,m\n")
        out = os.path.join(self.tmp.name, "g.png")
        main([p, out])
        self.assertTrue(os.path.isfile(out))
