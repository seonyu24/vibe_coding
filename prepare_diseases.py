"""prepare_diseases.py — Orphanet 질환 목록 정제 (실제 공개 데이터)

입력: data/raw/en_product9_ages.xml
      Orphadata "Natural history of rare diseases" (질환별 유전 형태·발병 연령)
      https://sciences.orphadata.com/natural-history/ 에서 내려받는다. CC BY 4.0
출력: data/diseases.csv           웹 계산기의 질환 검색에 쓰는 목록
      results/diseases_summary.csv 단계별로 몇 개가 남고 왜 빠졌는지 집계

정제 규칙
  1) '질환 묶음(Group of disorders)'은 개별 질환이 아니므로 뺀다
  2) 유전 형태가 하나도 적혀 있지 않으면 뺀다
  3) 유전 형태가 2개 이상이면 뺀다 (어느 규칙으로 계산할지 정할 수 없음)
  4) 하나뿐인 유전 형태가 멘델 유전 5가지가 아니면 뺀다
     (다인자, 미토콘드리아, 반우성, 해당 없음, 알 수 없음 등)
  남은 질환 = 계산기가 다룰 수 있는 '멘델 유전 질환'

실행: python prepare_diseases.py
"""

import csv
import os
import sys
import xml.etree.ElementTree as ET
from collections import Counter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_PATH = os.path.join(BASE_DIR, "data", "raw", "en_product9_ages.xml")
OUT_PATH = os.path.join(BASE_DIR, "data", "diseases.csv")
SUMMARY_PATH = os.path.join(BASE_DIR, "results", "diseases_summary.csv")

# Orphanet 표기 -> 이 프로그램의 유전 형태 코드
MENDELIAN = {
    "Autosomal recessive": "AR",
    "Autosomal dominant": "AD",
    "X-linked recessive": "XLR",
    "X-linked dominant": "XLD",
    "Y-linked": "YL",
}

OUT_COLUMNS = ("orphacode", "name", "inheritance", "disorder_group", "age_of_onset")


def parse_disorders(path):
    """Orphanet XML을 읽어 질환 목록으로 만든다.

    Returns:
        list[dict]: orphacode, name, disorder_group, inheritance_types(list), age_of_onset(list)
    """
    root = ET.parse(path).getroot()
    disorders = []
    for d in root.iter("Disorder"):
        disorders.append({
            "orphacode": (d.findtext("OrphaCode") or "").strip(),
            "name": (d.findtext("Name") or "").strip(),
            "disorder_group": (d.findtext("./DisorderGroup/Name") or "").strip(),
            "inheritance_types": [(t.findtext("Name") or "").strip()
                                  for t in d.findall("./TypeOfInheritanceList/TypeOfInheritance")],
            "age_of_onset": [(a.findtext("Name") or "").strip()
                             for a in d.findall("./AverageAgeOfOnsetList/AverageAgeOfOnset")],
        })
    return disorders


def classify(disorder):
    """질환 하나를 판정한다.

    Returns:
        (str | None, str): (유전 형태 코드, 판정 사유). 계산기에서 쓸 수 없으면 코드가 None.
    """
    if disorder["disorder_group"] == "Group of disorders":
        return None, "질환 묶음(개별 질환 아님)"
    types = disorder["inheritance_types"]
    if not types:
        return None, "유전 형태 정보 없음"
    if len(types) > 1:
        return None, "유전 형태가 2개 이상"
    only = types[0]
    if only in MENDELIAN:
        return MENDELIAN[only], "포함"
    return None, f"멘델 유전 아님: {only}"


def build(disorders):
    """정제한 질환 목록과 집계를 만든다.

    Returns:
        (list[dict], list[dict]): (diseases.csv 행들, 요약 행들)
    """
    kept = []
    reasons = Counter()
    by_mode = Counter()
    for d in disorders:
        mode, reason = classify(d)
        reasons[reason] += 1
        if mode is None:
            continue
        by_mode[mode] += 1
        kept.append({
            "orphacode": d["orphacode"],
            "name": d["name"],
            "inheritance": mode,
            "disorder_group": d["disorder_group"],
            "age_of_onset": "; ".join(d["age_of_onset"]),
        })
    kept.sort(key=lambda r: r["name"].lower())

    summary = [{"category": "전체 질환", "count": len(disorders)}]
    for reason, count in sorted(reasons.items(), key=lambda x: -x[1]):
        if reason != "포함":
            summary.append({"category": f"제외: {reason}", "count": count})
    summary.append({"category": "포함 (멘델 유전 5가지)", "count": len(kept)})
    for mode in ("AR", "AD", "XLR", "XLD", "YL"):
        summary.append({"category": f"포함: {mode}", "count": by_mode.get(mode, 0)})
    return kept, summary


def write_csv(rows, columns, path):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def load_diseases(path=OUT_PATH):
    """정제된 data/diseases.csv를 읽는다 (웹 계산기용). 파일이 없으면 빈 리스트."""
    if not os.path.isfile(path):
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    raw = args[0] if args else RAW_PATH
    if not os.path.isfile(raw):
        print(f"원본 파일이 없습니다: {raw}")
        print("https://sciences.orphadata.com/natural-history/ 에서 en_product9_ages.xml을 내려받아 data/raw/에 넣으세요.")
        return None
    disorders = parse_disorders(raw)
    kept, summary = build(disorders)
    write_csv(kept, OUT_COLUMNS, OUT_PATH)
    write_csv(summary, ("category", "count"), SUMMARY_PATH)
    for row in summary:
        print(f"  {row['category']}: {row['count']:,}")
    print(f"-> {OUT_PATH}\n-> {SUMMARY_PATH}")
    print("출처: Orphanet/Orphadata, CC BY 4.0")
    return kept, summary


if __name__ == "__main__":
    main()
