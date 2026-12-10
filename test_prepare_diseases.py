"""test_prepare_diseases.py — Orphanet 질환 목록 정제 테스트

작은 가짜 XML로 규칙을 확인하고, 실제 정제 결과(data/diseases.csv)가 있으면 그 내용도 확인한다.
실행: python -m unittest test_prepare_diseases -v
"""

import os
import tempfile
import unittest

import prepare_diseases as pdz

SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<JDBOR><DisorderList count="6">
  <Disorder id="1"><OrphaCode>586</OrphaCode><Name lang="en">Cystic fibrosis</Name>
    <DisorderGroup id="1"><Name lang="en">Disorder</Name></DisorderGroup>
    <AverageAgeOfOnsetList count="1"><AverageAgeOfOnset id="1"><Name lang="en">All ages</Name></AverageAgeOfOnset></AverageAgeOfOnsetList>
    <TypeOfInheritanceList count="1"><TypeOfInheritance id="1"><Name lang="en">Autosomal recessive</Name></TypeOfInheritance></TypeOfInheritanceList>
  </Disorder>
  <Disorder id="2"><OrphaCode>98879</OrphaCode><Name lang="en">Hemophilia B</Name>
    <DisorderGroup id="1"><Name lang="en">Disorder</Name></DisorderGroup>
    <AverageAgeOfOnsetList count="0"></AverageAgeOfOnsetList>
    <TypeOfInheritanceList count="1"><TypeOfInheritance id="2"><Name lang="en">X-linked recessive</Name></TypeOfInheritance></TypeOfInheritanceList>
  </Disorder>
  <Disorder id="3"><OrphaCode>1</OrphaCode><Name lang="en">Two modes disease</Name>
    <DisorderGroup id="1"><Name lang="en">Disorder</Name></DisorderGroup>
    <TypeOfInheritanceList count="2"><TypeOfInheritance id="1"><Name lang="en">Autosomal recessive</Name></TypeOfInheritance>
    <TypeOfInheritance id="3"><Name lang="en">Autosomal dominant</Name></TypeOfInheritance></TypeOfInheritanceList>
  </Disorder>
  <Disorder id="4"><OrphaCode>2</OrphaCode><Name lang="en">Mito disease</Name>
    <DisorderGroup id="1"><Name lang="en">Disorder</Name></DisorderGroup>
    <TypeOfInheritanceList count="1"><TypeOfInheritance id="4"><Name lang="en">Mitochondrial inheritance</Name></TypeOfInheritance></TypeOfInheritanceList>
  </Disorder>
  <Disorder id="5"><OrphaCode>3</OrphaCode><Name lang="en">A group</Name>
    <DisorderGroup id="2"><Name lang="en">Group of disorders</Name></DisorderGroup>
    <TypeOfInheritanceList count="1"><TypeOfInheritance id="1"><Name lang="en">Autosomal recessive</Name></TypeOfInheritance></TypeOfInheritanceList>
  </Disorder>
  <Disorder id="6"><OrphaCode>4</OrphaCode><Name lang="en">No info</Name>
    <DisorderGroup id="1"><Name lang="en">Disorder</Name></DisorderGroup>
    <TypeOfInheritanceList count="0"></TypeOfInheritanceList>
  </Disorder>
</DisorderList></JDBOR>
"""


class TestWithSample(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "sample.xml")
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(SAMPLE_XML)
        self.disorders = pdz.parse_disorders(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse(self):
        self.assertEqual(len(self.disorders), 6)
        cf = self.disorders[0]
        self.assertEqual((cf["orphacode"], cf["name"]), ("586", "Cystic fibrosis"))
        self.assertEqual(cf["inheritance_types"], ["Autosomal recessive"])
        self.assertEqual(cf["age_of_onset"], ["All ages"])

    def test_classify_rules(self):
        results = [pdz.classify(d) for d in self.disorders]
        self.assertEqual(results[0], ("AR", "포함"))
        self.assertEqual(results[1], ("XLR", "포함"))
        self.assertEqual(results[2], (None, "유전 형태가 2개 이상"))
        self.assertEqual(results[3], (None, "멘델 유전 아님: Mitochondrial inheritance"))
        self.assertEqual(results[4], (None, "질환 묶음(개별 질환 아님)"))
        self.assertEqual(results[5], (None, "유전 형태 정보 없음"))

    def test_build_counts_add_up(self):
        kept, summary = pdz.build(self.disorders)
        self.assertEqual([r["name"] for r in kept], ["Cystic fibrosis", "Hemophilia B"])
        counts = {r["category"]: r["count"] for r in summary}
        self.assertEqual(counts["전체 질환"], 6)
        self.assertEqual(counts["포함 (멘델 유전 5가지)"], 2)
        excluded = sum(c for k, c in counts.items() if k.startswith("제외"))
        self.assertEqual(excluded + 2, 6)


@unittest.skipUnless(os.path.isfile(pdz.OUT_PATH), "data/diseases.csv가 없습니다")
class TestRealOutput(unittest.TestCase):

    def setUp(self):
        self.rows = pdz.load_diseases()
        self.by_name = {r["name"]: r for r in self.rows}

    def test_only_mendelian_modes(self):
        self.assertTrue(self.rows)
        self.assertEqual({r["inheritance"] for r in self.rows} - {"AR", "AD", "XLR", "XLD", "YL"}, set())

    def test_paper_diseases_have_expected_modes(self):
        expected = {"Cystic fibrosis": "AR", "Marfan syndrome": "AD", "Hemophilia B": "XLR",
                    "X-linked hypophosphatemia": "XLD", "Y-linked non-syndromic genetic deafness": "YL"}
        for name, mode in expected.items():
            self.assertEqual(self.by_name[name]["inheritance"], mode, name)

    def test_orphacodes_unique(self):
        codes = [r["orphacode"] for r in self.rows]
        self.assertEqual(len(codes), len(set(codes)))


if __name__ == "__main__":
    unittest.main()
